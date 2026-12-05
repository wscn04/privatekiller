"""Repository-wide index of Go type declarations: which types carry sensitive fields, and which
implement a self-masking method.

Built from every `.go` file under the scan root so a struct declared in one package is known when a
value of that type is logged in another. Without `go build` a type is identified by its declaration:
a package-level type by (directory, package, name), a type declared in a function body by its file
and position. A type name is resolved where it is written (`resolve`): an unqualified name to the
local type visible there or to the type of the same directory's package, `pkg.Type` to every
directory whose package is named `pkg` (import paths are not resolved). With several candidates,
one sensitive candidate makes a value sensitive, and a method exempts it only when every candidate
declares it: an unrelated declaration of the same name may neither hide a leak nor grant masking.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from tree_sitter import Node

from ..parser.go import (
    TYPE_DECLARATION_NODE_TYPES,
    GoFile,
    GoParseError,
    parse_go,
    qualified_type,
    strip_type,
)
from ..rules import Rules

_JSON_TAG_NAME = re.compile(r'json:"([^",]*)')


@dataclass(frozen=True)
class StructField:
    name: str  # "" for embedded fields
    type_name: str  # as written, qualifier kept: `pkg.Type`, `*Type`, `[]Type`
    tag: str
    is_marked: bool  # `// privatekiller:sensitive` on the line above


class TypeKey(NamedTuple):
    """The identity of a type declaration: `home` is the directory of a package-level type, or the
    file and offset of a type declared in a function body."""

    home: str
    package: str
    name: str


class ReturnType(NamedTuple):
    """The first result type of a function, as written in its declaration."""

    go: GoFile
    declaration: Node
    type_text: str

    def is_sensitive(self, index: GoTypeIndex) -> bool:
        return index.is_sensitive_at(self.go, self.type_text, self.declaration, self.declaration.start_byte)


@dataclass(frozen=True)
class TypeDeclaration:
    go: GoFile
    specification: Node
    fields: tuple[StructField, ...] | None  # None for a type that is not a struct
    is_marked: bool


def _first_result_type(go: GoFile, result: Node | None) -> str:
    """`func F() *T` -> "*T"; `func F() (*T, error)` -> "*T" (the first target of `x, err := F()`)."""
    if result is None:
        return ""
    if result.type != "parameter_list":
        return go.text(result)
    for declaration in result.named_children:
        type_node = declaration.child_by_field_name("type")
        if type_node is not None:
            return go.text(type_node)
    return ""


class GoTypeIndex:
    def __init__(self, rules: Rules):
        self.rules = rules
        self._declarations: dict[TypeKey, TypeDeclaration] = {}
        # (package, name) -> package-level declarations of that name, one per directory
        self._package_types: dict[tuple[str, str], list[TypeKey]] = {}
        # (package, function name) -> directory -> the declaration and its first result type ("*Context")
        self._function_results: dict[tuple[str, str], dict[str, ReturnType]] = {}
        # self-masking method (LogValue, MarshalLogObject) -> declared on `*T`, per receiver type
        self._masking: dict[TypeKey, dict[str, bool]] = {}
        self._memo: dict[TypeKey, bool] = {}
        self.files: list[GoFile] = []  # every indexed file, for the inter-procedural summary pass
        self._declared_type_names: set[str] = set()  # every type the repository declares, by short name

    @classmethod
    def build(cls, rules: Rules, paths: Iterable[Path]) -> GoTypeIndex:
        index = cls(rules)
        for path in paths:
            try:
                index.add_file(parse_go(path))
            except GoParseError:
                continue  # the scan itself reports the parse failure
        return index

    def add_file(self, go: GoFile) -> None:
        self.files.append(go)
        for node in go.walk():
            if node.type in TYPE_DECLARATION_NODE_TYPES:
                self._add_type(go, node)
            elif node.type == "function_declaration":
                self._add_function(go, node)
            elif node.type == "method_declaration":
                self._add_method(go, node)
        self._memo.clear()

    def _add_type(self, go: GoFile, node: Node) -> None:
        name_node = node.child_by_field_name("name")
        if name_node is None:
            return
        self._declared_type_names.add(go.text(name_node))
        key = _key_of(go, node)
        self._declarations[key] = self._declaration(go, node)
        if go.enclosing_function(node) is None:
            self._package_types.setdefault((key.package, key.name), []).append(key)

    def _declaration(self, go: GoFile, node: Node) -> TypeDeclaration:
        type_node = node.child_by_field_name("type")
        is_struct = node.type == "type_spec" and type_node is not None and type_node.type == "struct_type"
        fields = self._fields(go, type_node) if is_struct and type_node is not None else None
        declaration = node.parent if node.parent is not None else node
        return TypeDeclaration(go, node, fields, self._is_marked(go, declaration))

    def _add_function(self, go: GoFile, node: Node) -> None:
        """Package-level functions only; methods need the receiver's type, which is not resolved."""
        name_node = node.child_by_field_name("name")
        result_type = _first_result_type(go, node.child_by_field_name("result"))
        if name_node is not None and result_type:
            homes = self._function_results.setdefault((go.package_name, go.text(name_node)), {})
            homes[go.directory] = ReturnType(go, node, result_type)

    def _add_method(self, go: GoFile, node: Node) -> None:
        """`func (a Account) LogValue() slog.Value`: the type controls its own log representation."""
        name_node = node.child_by_field_name("name")
        receiver = node.child_by_field_name("receiver")
        signature = self.rules.self_masking_methods.get(go.text(name_node)) if name_node is not None else None
        if signature is None or receiver is None or not _has_signature(go, node, signature):
            return
        receiver_type = go.receiver_type(receiver)
        if receiver_type:
            methods = self._masking.setdefault(TypeKey(go.directory, go.package_name, receiver_type), {})
            methods[go.text(name_node)] = _is_pointer_receiver(go, receiver)

    # ---- resolution ----------------------------------------------------

    def resolve(self, go: GoFile, type_text: str, at: Node, position: int) -> list[TypeKey]:
        """The declarations `type_text`, written in `go` at byte `position` (inside the top-level
        declaration around `at`), may denote; pointers, slices and `...` are looked through."""
        text = qualified_type(type_text)
        qualifier, _, name = text.rpartition(".")
        if not name.isidentifier():
            return []  # a map, a channel, a function or a literal type
        if qualifier:
            return list(self._package_types.get((go.import_packages.get(qualifier, qualifier), name), []))
        local = go.local_type_at(name, at, position)
        if local is not None:
            key = _key_of(go, local)
            self._declarations.setdefault(key, self._declaration(go, local))
            return [key]
        key = TypeKey(go.directory, go.package_name, name)
        return [key] if key in self._declarations else []

    def is_sensitive_at(self, go: GoFile, type_text: str, at: Node, position: int) -> bool:
        """A type is sensitive when it is listed, marked, or (transitively) has a field that is.

        A type that implements a self-masking method stays sensitive: whether a log call masks it
        depends on the logger (`masking_at`, `SinkRule.honors`).
        """
        if strip_type(type_text) in self.rules.sensitive_types:
            return True
        return any(self._is_sensitive(key) for key in self.resolve(go, type_text, at, position))

    def masking_at(
        self, go: GoFile, type_text: str, at: Node, position: int, *, through_pointer: bool = False
    ) -> frozenset[str]:
        """The self-masking methods a value of the type has: those declared on `T`, and on `*T` too
        when the value is a pointer (Go method sets). Only methods every candidate declares count; a
        local type has none (methods are declared at package level only)."""
        declared = [self._masking.get(key, {}) for key in self.resolve(go, type_text, at, position)]
        if not declared:
            return frozenset()
        common = set.intersection(*(set(methods) for methods in declared))
        return frozenset(
            method for method in common if through_pointer or not any(methods[method] for methods in declared)
        )

    def field_types_at(
        self, go: GoFile, type_text: str, at: Node, position: int, field_name: str
    ) -> list[tuple[GoFile, str]]:
        """(declaring file, type as written) of `field_name` in each struct the type may denote; the
        type text is read in that file (its imports, its local types)."""
        found: list[tuple[GoFile, str]] = []
        for key in self.resolve(go, type_text, at, position):
            declaration = self._declarations[key]
            for field in declaration.fields or ():
                if field.name == field_name:
                    found.append((declaration.go, field.type_name))
        return found

    def is_sensitive(self, type_text: str, package: str = "") -> bool:
        """By name, for callers without a use site: `pkg.Type`, or `Type` in `package` (any package
        when empty); sensitive when any declaration of that name is."""
        return strip_type(type_text) in self.rules.sensitive_types or any(
            self._is_sensitive(key) for key in self._named(type_text, package)
        )

    def masking_methods(
        self, type_text: str, package: str = "", *, through_pointer: bool = False
    ) -> frozenset[str]:
        """By name, like `is_sensitive`: the methods every declaration of that name has."""
        declared = [self._masking.get(key, {}) for key in self._named(type_text, package)]
        if not declared:
            return frozenset()
        common = set.intersection(*(set(methods) for methods in declared))
        return frozenset(
            method for method in common if through_pointer or not any(methods[method] for methods in declared)
        )

    def _named(self, type_text: str, package: str) -> list[TypeKey]:
        qualifier, _, name = qualified_type(type_text).rpartition(".")
        owner = qualifier or package
        return [
            key
            for keys in self._package_types.values()
            for key in keys
            if key.name == name and (not owner or key.package == owner)
        ]

    def _is_sensitive(self, key: TypeKey) -> bool:
        if key in self._memo:
            return self._memo[key]
        declaration = self._declarations.get(key)
        if declaration is None or declaration.fields is None:
            return False
        self._memo[key] = False  # guards recursive types while their fields are examined
        self._memo[key] = declaration.is_marked or any(
            self._field_is_sensitive(field, declaration) for field in declaration.fields
        )
        return self._memo[key]

    def _field_is_sensitive(self, field: StructField, declaration: TypeDeclaration) -> bool:
        if field.is_marked:
            return True
        if field.name and self.rules.dictionary.matches(field.name):
            return True
        tag_name = _JSON_TAG_NAME.search(field.tag)
        if tag_name and self.rules.dictionary.matches(tag_name.group(1)):
            return True
        specification = declaration.specification
        return self.is_sensitive_at(declaration.go, field.type_name, specification, specification.start_byte)

    def declares(self, type_text: str) -> bool:
        """Whether the repository declares the type (struct, interface or other), by short name."""
        return strip_type(type_text) in self._declared_type_names

    def return_types_of_call(self, go: GoFile, call: Node) -> list[ReturnType]:
        """`x := GetLogContext(c)` / `x := pkg.Load()`: the first result of each function the call may
        reach, with the declaration its type is read in (a caller's own `Record` is another type)."""
        kind = go.call_kind(call)
        name = go.method_name(call)
        if kind == "function":
            found = self._function_results.get((go.package_name, name), {}).get(go.directory)
            return [found] if found is not None else []
        if kind != "package":
            return []
        receiver = go.receiver(call) or ""
        package = go.import_packages.get(receiver, receiver)
        return list(self._function_results.get((package, name), {}).values())

    def _fields(self, go: GoFile, struct_node: Node) -> tuple[StructField, ...]:
        """Fields of the struct, including those of anonymous nested structs."""
        fields: list[StructField] = []
        for declaration in go.walk(struct_node):
            if declaration.type != "field_declaration":
                continue
            type_node = declaration.child_by_field_name("type")
            tag_node = declaration.child_by_field_name("tag")
            type_name = go.text(type_node) if type_node is not None else ""
            tag = go.text(tag_node) if tag_node is not None else ""
            marked = self._is_marked(go, declaration)
            names = [go.text(name) for name in declaration.children_by_field_name("name")] or [""]
            fields.extend(StructField(name, type_name, tag, marked) for name in names)
        return tuple(fields)

    def _is_marked(self, go: GoFile, node: Node) -> bool:
        previous = node.prev_sibling
        while previous is not None and previous.type == "comment":
            if self.rules.marker in go.text(previous):
                return True
            previous = previous.prev_sibling
        return False


def _key_of(go: GoFile, specification: Node) -> TypeKey:
    name_node = specification.child_by_field_name("name")
    name = go.text(name_node) if name_node is not None else ""
    if go.enclosing_function(specification) is None:
        return TypeKey(go.directory, go.package_name, name)
    return TypeKey(f"{go.path}:{specification.start_byte}", go.package_name, name)


def _is_pointer_receiver(go: GoFile, receiver: Node) -> bool:
    """`func (r *Record) LogValue()`: the method belongs to `*Record` only."""
    for declaration in receiver.named_children:
        type_node = declaration.child_by_field_name("type")
        if type_node is not None:
            return go.text(type_node).lstrip().startswith("*")
    return False


def _has_signature(go: GoFile, method: Node, signature: dict) -> bool:
    """`LogValue() slog.Value` matches {parameters: [], result: slog.Value}. Types are compared by
    package name, so an import alias (`s.Value`) still matches; names do not count (`(v slog.Value)`),
    a variadic `...T` is not `T` (Go type identity)."""
    result = method.child_by_field_name("result")
    if result is None:
        results = []
    elif result.type == "parameter_list":
        results = _parameter_types(go, result)
    else:
        results = [_canonical_type(go, go.text(result))]
    expected = [signature["result"]] if signature.get("result") else []
    parameters = _parameter_types(go, method.child_by_field_name("parameters"))
    return parameters == list(signature.get("parameters", [])) and results == expected


def _parameter_types(go: GoFile, parameter_list: Node | None) -> list[str]:
    """`(a, b T, rest ...U)` -> ["T", "T", "...U"]."""
    types: list[str] = []
    for parameter in parameter_list.named_children if parameter_list is not None else []:
        type_node = parameter.child_by_field_name("type")
        if type_node is None:
            continue
        variadic = "..." if parameter.type == "variadic_parameter_declaration" else ""
        count = len(parameter.children_by_field_name("name")) or 1
        types.extend([variadic + _canonical_type(go, go.text(type_node))] * count)
    return types


def _canonical_type(go: GoFile, type_text: str) -> str:
    qualifier, dot, name = type_text.strip().rpartition(".")
    return f"{go.import_packages.get(qualifier, qualifier)}.{name}" if dot else type_text.strip()
