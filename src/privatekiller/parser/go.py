"""Go parsing via tree-sitter. Language-specific details live here only."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import ClassVar, NamedTuple

import tree_sitter_go
from tree_sitter import Language, Node, Parser

from .base import ParsedFile, own_nodes
from .errors import SourceParseError

_LANGUAGE = Language(tree_sitter_go.language())
_PARSER = Parser(_LANGUAGE)

FUNCTION_NODE_TYPES = {"function_declaration", "method_declaration", "func_literal"}
DECLARATION_NODE_TYPES = {"function_declaration", "method_declaration"}
CALL_NODE_TYPES = {"call_expression"}
ASSIGNMENT_NODE_TYPES = {
    "short_var_declaration",
    "assignment_statement",
    "var_spec",
    "range_clause",
    "receive_statement",  # `case v := <-ch` in a select
    "type_switch_statement",  # `switch v := x.(type)`: `v` holds `x` in every clause
}
# `name := value` forms whose value a later call through `name` can resolve to
BINDING_NODE_TYPES = {"short_var_declaration", "assignment_statement", "var_spec"}
# `m["k"] = v`, `t.Field = v`: the write goes into the container named by the root identifier.
CONTAINER_TARGET_TYPES = {"index_expression", "selector_expression"}
# `b.WriteString(v)`, `fmt.Fprintf(&b, ...)`: the call writes its arguments into the receiver.
WRITER_METHODS = {"Write", "WriteString", "WriteByte", "WriteRune"}
WRITER_FUNCTIONS = {"Fprint", "Fprintf", "Fprintln"}
RANGE_ELEMENT_POSITION = 1  # `for index, element := range items`
RANGE_KEY_POSITION = -1  # `result_position` of a map literal's range key: its keys, not its values
STRING_LITERAL_TYPES = {"interpreted_string_literal", "raw_string_literal"}
PARAMETER_NODE_TYPES = {"parameter_declaration", "variadic_parameter_declaration"}
KEY_IDENTIFIER_TYPES = {"identifier", "field_identifier"}
TYPE_PREFIXES = ("*", "[]", "...", "&")
COMPARISON_OPERATORS = {"==", "!=", "<", "<=", ">", ">=", "&&", "||"}
BLANK_IDENTIFIER = "_"
# Values written in the code, which a source label never shows; fixed indexes (`parts[1]`) excepted.
VALUE_LITERAL_TYPES = STRING_LITERAL_TYPES | {
    "int_literal",
    "float_literal",
    "imaginary_literal",
    "rune_literal",
}
INDEX_NODE_TYPES = {"index_expression", "slice_expression"}
# Statements that declare variables, and the nodes whose extent bounds a declaration's visibility.
DECLARING_NODE_TYPES = {
    "var_spec",
    "short_var_declaration",
    "range_clause",
    "receive_statement",
    "type_switch_statement",
}
TYPE_DECLARATION_NODE_TYPES = {"type_spec", "type_alias"}
LEXICAL_SCOPE_TYPES = {
    "block",
    "if_statement",
    "for_statement",
    "expression_switch_statement",
    "type_switch_statement",
    "select_statement",
    "expression_case",
    "default_case",
    "type_case",
    "communication_case",
    "function_declaration",
    "method_declaration",
    "func_literal",
}
# Where an assignment may run on some paths only: a block (`if`, `for` bodies) or a case clause.
BRANCH_SCOPE_TYPES = {"block", "expression_case", "default_case", "type_case", "communication_case"}
QUOTE_PAIR_LENGTH = 2
_MAJOR_VERSION = re.compile(r"v\d+")


class GoParseError(SourceParseError):
    language_label = "Go"


def _checked_file(path: str, source: bytes) -> GoFile:
    tree = _PARSER.parse(source)
    go = GoFile(path=path, source=source, root=tree.root_node)
    if tree.root_node.has_error:
        broken = next((node for node in go.walk() if node.type == "ERROR" or node.is_missing), tree.root_node)
        raise GoParseError(path, broken.start_point.row + 1, broken.start_point.column + 1)
    return go


def package_of_path(import_path: str) -> str:
    """The conventional package name of an import path: `github.com/redis/go-redis/v9` -> `redis`,
    `gopkg.in/yaml.v3` -> `yaml`, `github.com/rs/zerolog/log` -> `log`."""
    segments = [segment for segment in import_path.split("/") if segment]
    if len(segments) > 1 and _MAJOR_VERSION.fullmatch(segments[-1]):
        segments.pop()
    name = segments[-1].split(".")[0] if segments else ""
    return name.removeprefix("go-")


def qualified_type(type_text: str) -> str:
    """`*zap.Logger` -> `zap.Logger`; `[]*User` -> `User`: pointers and slices go, the package stays."""
    text = type_text.strip()
    while text.startswith(TYPE_PREFIXES):
        for prefix in TYPE_PREFIXES:
            if text.startswith(prefix):
                text = text[len(prefix) :]
    return text


def strip_type(type_text: str) -> str:
    """`[]*pkg.User` -> `User`; `...interface{}` -> `interface{}`; `map[string]any` stays as is."""
    text = qualified_type(type_text)
    if text.startswith("map["):
        return text
    return text.split(".")[-1]


class Binding(NamedTuple):
    """A variable declaration as seen from a use."""

    position: int  # where the declaration starts: the types it names are resolved there
    written: str  # the type as written, "" when inferred
    value: Node | None  # the value an inferred declaration (`x := f()`) takes
    key: tuple[int, int]  # identifies the declaration: (scope start, position)
    owner: Node | None = None  # the function that declares it; a closure reads its enclosing function's


class _Declaration(NamedTuple):
    name: str
    written: str  # the type as written, "" when inferred
    scope: Node  # the block it is visible in; a function's parameters share its body's block
    position: int  # where the declaring statement starts
    visible_from: int  # where the name comes into scope: after its statement, at once for a parameter
    value: Node | None  # the initial value of an inferred declaration

    def binding(self, owner: Node | None = None) -> Binding:
        return Binding(self.position, self.written, self.value, (self.scope.start_byte, self.position), owner)


@dataclass
class GoFile(ParsedFile):
    call_node_types: ClassVar[set[str]] = CALL_NODE_TYPES
    value_literal_types: ClassVar[set[str]] = VALUE_LITERAL_TYPES

    language: str = "go"
    # name used in this file (alias or package name) -> package name, `stdlog` -> `log`
    import_packages: dict[str, str] = field(default_factory=dict, init=False, repr=False)
    # values written into a container: the container keeps what it held before
    _accumulating: set[int] = field(default_factory=set, init=False, repr=False)
    # `status, body, err := f()`: (call node id, variable) -> index of the result the variable gets
    _result_positions: dict[tuple[int, str], int] = field(default_factory=dict, init=False, repr=False)
    # node id -> id of the innermost function around it (0 at file level), built in one tree walk
    _owners: dict[int, int] | None = field(default=None, init=False, repr=False)
    # function id -> the function node, recorded in the same walk
    _function_nodes: dict[int, Node] = field(default_factory=dict, init=False, repr=False)
    # (owner function id, variable) -> [(byte offset, value)] of plain `name := value` bindings
    _bindings: dict[tuple[int, str], list[tuple[int, Node]]] | None = field(
        default=None, init=False, repr=False
    )
    _bound_literals: list[tuple[str, Node]] | None = field(default=None, init=False, repr=False)
    _calls: list[Node] | None = field(default=None, init=False, repr=False)
    # call node id -> the name and the kind of the call: every pass and summary round asks again
    _method_names: dict[int, str] = field(default_factory=dict, init=False, repr=False)
    _call_kinds: dict[int, str | None] = field(default_factory=dict, init=False, repr=False)
    _assignment_cache: dict[int, list[tuple[str, Node, int]]] = field(
        default_factory=dict, init=False, repr=False
    )
    _declaration_cache: dict[int, list[_Declaration]] = field(default_factory=dict, init=False, repr=False)
    _nested_closure_cache: dict[int, list[Node]] = field(default_factory=dict, init=False, repr=False)
    _local_type_cache: dict[int, list[tuple[str, Node, Node]]] = field(
        default_factory=dict, init=False, repr=False
    )

    def __post_init__(self) -> None:
        self.import_packages = self._collect_imports()

    @cached_property
    def resolved_path(self) -> Path:
        """The absolute path, worked out once: summaries are kept by it and by its directory."""
        return Path(self.path).resolve()

    @cached_property
    def directory(self) -> str:
        """The directory as `path` writes it, not resolved: the type index keeps package-level
        declarations by it."""
        return str(Path(self.path).parent)

    @cached_property
    def package_name(self) -> str:
        for node in self.root.children:
            if node.type == "package_clause" and node.named_children:
                return self.text(node.named_children[0])
        return ""

    def calls(self) -> list[Node]:
        """Every call of the file; the summary pass asks for them once a round."""
        if self._calls is None:
            self._calls = [node for node in self.walk() if node.type in CALL_NODE_TYPES]
        return self._calls

    def enclosing_function(self, node: Node) -> Node | None:
        """The innermost function around `node`, which must be a node of this file's tree."""
        return self._function_nodes.get(self._function_id(node))

    def declaration_scopes(self, node: Node) -> list[Node]:
        """Named closures around `node`, innermost first, then the function or method holding them."""
        scopes: list[Node] = []
        current = node.parent
        while current is not None:
            if current.id in self._bound_literal_ids:
                scopes.append(current)
            if current.type in DECLARATION_NODE_TYPES:
                scopes.append(current)
                break
            current = current.parent
        return scopes

    def declarations(self) -> Iterator[Node]:
        """Functions and methods, then closures held in a local variable."""
        for node in self.root.children:
            if node.type in DECLARATION_NODE_TYPES:
                yield node
        for _, literal in self.bound_literals():
            yield literal

    def bound_literals(self) -> list[tuple[str, Node]]:
        """(variable, function literal) for every `name := func(...) {...}`, listed once."""
        if self._bound_literals is None:
            if self._bindings is None:
                self._bindings = self._index_bindings()
            self._bound_literals = [
                (name, value)
                for (_, name), entries in self._bindings.items()
                for _, value in entries
                if value.type == "func_literal"
            ]
        return self._bound_literals

    @cached_property
    def _bound_literal_ids(self) -> set[int]:
        return {literal.id for _, literal in self.bound_literals()}

    def parameters(self, declaration: Node) -> tuple[list[str], int | None]:
        """Parameter names in order ("" for an unnamed one) and the index of a `...T` parameter."""
        names: list[str] = []
        variadic: int | None = None
        parameter_list = declaration.child_by_field_name("parameters")
        for parameter in parameter_list.named_children if parameter_list is not None else []:
            if parameter.type not in PARAMETER_NODE_TYPES:
                continue
            for name_node in parameter.children_by_field_name("name") or [None]:
                if parameter.type == "variadic_parameter_declaration":
                    variadic = len(names)
                names.append(self.text(name_node) if name_node is not None else "")
        return names, variadic

    def returned_expressions(self, declaration: Node) -> Iterator[tuple[Node, int, Node]]:
        """(return statement, result position, expression) directly inside `declaration`."""
        for node in own_nodes(declaration, FUNCTION_NODE_TYPES):
            if node.type != "return_statement":
                continue
            for expression_list in node.named_children:
                for position, expression in enumerate(expression_list.named_children or [expression_list]):
                    yield node, position, expression

    def result_position(self, name: str, value: Node) -> int:
        """Which result of `value` the variable received; 0 unless several targets share one call."""
        return self._result_positions.get((value.id, name), 0)

    def parameter_arguments(self, name: str, use: Node) -> list[Node]:
        """Actual inputs of the parameter declaration visible at `use`, for a literal call."""
        binding = self.binding(name, use)
        closure = binding.owner if binding is not None else None
        if closure is None or closure.type != "func_literal" or binding.position != closure.start_byte:
            return []
        call = closure.parent
        if call is None or call.type != "call_expression" or self.callee(call) != closure:
            return []
        names, variadic = self.parameters(closure)
        if name not in names:
            return []
        position = names.index(name)
        arguments = self.arguments(call)
        return arguments[position:] if position == variadic else arguments[position : position + 1]

    def is_closure_argument(self, node: Node) -> bool:
        """Arguments cross a call boundary; their type evidence does not belong to the parameter."""
        arguments = node.parent
        call = arguments.parent if arguments is not None and arguments.type == "argument_list" else None
        function = self.callee(call) if call is not None and call.type == "call_expression" else None
        return function is not None and function.type == "func_literal"

    def function_name(self, node: Node) -> str:
        """`Type.Method`, `function`, `<closure>` or "" at file level."""
        function_node = self.enclosing_function(node)
        if function_node is None:
            return ""
        name_node = function_node.child_by_field_name("name")
        if name_node is None:
            return "<closure>"
        receiver = function_node.child_by_field_name("receiver")
        receiver_type = self.receiver_type(receiver) if receiver is not None else ""
        return f"{receiver_type}.{self.text(name_node)}" if receiver_type else self.text(name_node)

    def receiver_type(self, receiver: Node) -> str:
        for declaration in receiver.named_children:
            type_node = declaration.child_by_field_name("type")
            if type_node is not None:
                return strip_type(self.text(type_node))
        return ""

    # ---- call helpers -------------------------------------------------

    def callee(self, call: Node) -> Node | None:
        """The called expression; after `info := logger.Info`, the call `info(...)` calls `logger.Info`."""
        function = call.child_by_field_name("function")
        if function is None or function.type != "identifier":
            return function
        bound = self.bound_value(function)
        return bound if bound is not None and bound.type == "selector_expression" else function

    def bound_literal(self, call: Node) -> Node | None:
        """The function literal a local variable holds when it is called: `logf := func(...) {...}`."""
        function = call.child_by_field_name("function")
        if function is None or function.type != "identifier":
            return None
        bound = self.bound_value(function)
        return bound if bound is not None and bound.type == "func_literal" else None

    def bound_value(self, identifier: Node) -> Node | None:
        """The value last bound to `identifier` in the same function before it is used."""
        if self._bindings is None:
            self._bindings = self._index_bindings()
        entries = self._bindings.get((self._function_id(identifier), self.text(identifier)), [])
        before = identifier.start_byte
        earlier = [(position, value) for position, value in entries if value.end_byte <= before]
        return max(earlier, key=lambda entry: entry[0])[1] if earlier else None

    def method_name(self, call: Node) -> str:
        if call.id not in self._method_names:
            self._method_names[call.id] = self._resolve_method_name(call)
        return self._method_names[call.id]

    def _resolve_method_name(self, call: Node) -> str:
        function = self.callee(call)
        if function is None:
            return ""
        if function.type == "identifier":
            return self.text(function)
        if function.type == "selector_expression":
            field_node = function.child_by_field_name("field")
            return self.text(field_node) if field_node is not None else ""
        return ""

    def call_kind(self, call: Node) -> str | None:
        """`f(x)` -> function; `pkg.F(x)` -> package; `obj.M(x)`, `zap.L().Info(x)` -> method."""
        if call.id not in self._call_kinds:
            self._call_kinds[call.id] = self._resolve_call_kind(call)
        return self._call_kinds[call.id]

    def _resolve_call_kind(self, call: Node) -> str | None:
        function = self.callee(call)
        if function is None:
            return None
        if function.type == "identifier":
            return "function"
        if function.type != "selector_expression":
            return None
        operand = function.child_by_field_name("operand")
        if operand is None or operand.type != "identifier" or self.text(operand) not in self.import_packages:
            return "method"
        # `func f(slog *logrus.Logger) { slog.Info(...) }`: a local variable hides the import.
        return "method" if self.binding(self.text(operand), operand) is not None else "package"

    def receiver(self, call: Node) -> str | None:
        """The root object of a call chain: `logger.WithField(..).Info(..)` -> `logger`; an imported
        package by its package name, so `stdlog.Printf` has the receiver `log`."""
        function = self.callee(call)
        if function is None or function.type != "selector_expression":
            return None
        root = self.text(self._chain_root(function))
        return self.import_packages.get(root, root)

    @staticmethod
    def _chain_root(selector: Node) -> Node:
        operand = selector.child_by_field_name("operand")
        while operand is not None and operand.type == "call_expression":
            inner = operand.child_by_field_name("function")
            if inner is None or inner.type != "selector_expression":
                break
            operand = inner.child_by_field_name("operand")
        return operand if operand is not None else selector

    def arguments(self, call: Node) -> list[Node]:
        arguments_node = call.child_by_field_name("arguments")
        if arguments_node is None:
            return []
        return [child for child in arguments_node.named_children if child.type != "comment"]

    @staticmethod
    def _is_index(literal: Node) -> bool:
        parent = literal.parent
        return (
            parent is not None
            and parent.type in INDEX_NODE_TYPES
            and parent.child_by_field_name("operand") != literal
        )

    def error_constructions(self) -> Iterator[tuple[Node, str, Node]]:
        """Go builds errors with `fmt.Errorf` / `errors.New`, which the sink rules cover."""
        return iter(())

    # ---- expression helpers -------------------------------------------

    def is_pair_literal(self, node: Node) -> bool:
        return node.type == "composite_literal"

    def pairs(self, node: Node) -> list[tuple[Node | None, Node]]:
        """`T{Key: value, ...}` / `map[string]any{"key": value}` -> (key, value) pairs."""
        body = node.child_by_field_name("body")
        if body is None:
            return []
        result: list[tuple[Node | None, Node]] = []
        for element in body.named_children:
            if element.type == "keyed_element":
                parts = [self._unwrap_literal_element(part) for part in element.named_children]
                result.append((parts[0], parts[-1]) if len(parts) > 1 else (None, parts[0]))
            elif element.type != "comment":
                result.append((None, self._unwrap_literal_element(element)))
        return result

    @staticmethod
    def _unwrap_literal_element(node: Node) -> Node:
        if node.type == "literal_element" and node.named_children:
            return node.named_children[0]
        return node

    def string_literal(self, node: Node) -> str | None:
        if node.type in STRING_LITERAL_TYPES:
            raw = self.text(node)
            return raw[1:-1] if len(raw) >= QUOTE_PAIR_LENGTH else raw
        return None

    def key_name(self, key: Node) -> str | None:
        """String keys of maps and field names of struct literals both name the logged value."""
        if key.type in KEY_IDENTIFIER_TYPES:
            return self.text(key)
        return self.string_literal(key)

    def concat_parts(self, node: Node) -> list[Node]:
        """Flatten a chain of '+' concatenations into leaf expressions."""
        if node.type == "binary_expression":
            operator = node.child_by_field_name("operator")
            if operator is not None and self.text(operator) == "+":
                left = node.child_by_field_name("left")
                right = node.child_by_field_name("right")
                return self.concat_parts(left) + self.concat_parts(right)
        if node.type == "parenthesized_expression" and node.named_children:
            return self.concat_parts(node.named_children[0])
        return [node]

    # ---- declarations -------------------------------------------------

    def _collect_imports(self) -> dict[str, str]:
        """Name usable in this file (explicit alias or package name) -> package name."""
        names: dict[str, str] = {}
        # Imports stand at the top of the file: the rest of the tree is not walked for them.
        specifications = (
            node
            for declaration in self.root.children
            if declaration.type == "import_declaration"
            for node in self.walk(declaration)
            if node.type == "import_spec"
        )
        for node in specifications:
            alias = node.child_by_field_name("name")
            path_node = node.child_by_field_name("path")
            package = package_of_path(self.string_literal(path_node) or "") if path_node is not None else ""
            if alias is not None and self.text(alias) not in {BLANK_IDENTIFIER, "."}:
                names[self.text(alias)] = package
            elif alias is None and package:
                names[package] = package
        return names

    def binding(self, name: str, use: Node) -> Binding | None:
        """The declaration of `name` that `use` reads: the innermost one in scope there, in the function
        around `use` or, from a closure, in the functions around it. A declaration is in scope after
        its own statement, so the right-hand side of `value := value` reads the outer `value`."""
        function_node = self.enclosing_function(use)
        while True:
            best: _Declaration | None = None
            for declaration in self._declarations(function_node or self.root):
                scope = declaration.scope
                in_scope = scope.start_byte <= use.start_byte <= scope.end_byte
                visible = in_scope and declaration.visible_from <= use.start_byte
                key = (scope.start_byte, declaration.position)
                if declaration.name == name and visible and (best is None or key > best.binding().key):
                    best = declaration
            if best is not None:
                return best.binding(function_node)
            if function_node is None or function_node.type != "func_literal":
                return None
            function_node = self.enclosing_function(function_node)

    def runs_in_place(self, closure: Node, function_node: Node) -> bool:
        """`func() { ... }()` runs where it stands, as do the same nested in it; a closure stored for
        later, or started with `go` or `defer`, may run at any later point."""
        node = closure
        while node.id != function_node.id:
            call = node.parent
            invoked = call is not None and call.type == "call_expression"
            function = call.child_by_field_name("function") if invoked and call is not None else None
            if function is None or function.id != node.id or call.parent is None:
                return False
            if call.parent.type in {"go_statement", "defer_statement"}:
                return False
            outer = self.enclosing_function(node)
            if outer is None:
                return False
            node = outer
        return True

    def nested_closures(self, function_node: Node) -> list[Node]:
        """Every function literal inside `function_node`, at any depth. Cached per function: the
        taint tracker asks at every use of a variable."""
        if function_node.id not in self._nested_closure_cache:
            self._nested_closure_cache[function_node.id] = [
                node
                for node in self.walk(function_node)
                if node.type == "func_literal" and node.id != function_node.id
            ]
        return self._nested_closure_cache[function_node.id]

    def assignment_order(self, value: Node, position: int, use: Node) -> tuple[int, ...]:
        """Order a synchronous closure's writes at its completed call, with their internal order:
        argument calls complete before the callee's body. Keep lexical positions for tracing reads."""
        function_node = self.enclosing_function(use)
        owner = self.enclosing_function(value)
        order = (position,)
        while owner is not None and function_node is not None and owner.id != function_node.id:
            call = owner.parent
            if call is None or not self.runs_in_place(owner, function_node):
                return order
            order = (call.end_byte, *order)
            owner = self.enclosing_function(owner)
        return order

    def projected_closure(self, value: Node, use: Node) -> Node | None:
        """The outermost immediate closure supplying a write to the function containing `use`."""
        function_node = self.enclosing_function(use)
        owner = self.enclosing_function(value)
        projected = None
        while owner is not None and function_node is not None and owner.id != function_node.id:
            if not self.runs_in_place(owner, function_node):
                return None
            projected = owner
            owner = self.enclosing_function(owner)
        return projected

    def closure_exits(self, closure: Node) -> list[Node] | None:
        """Normal return points, including fallthrough; jumps and deferred recovery remain uncertain."""
        owned = [node for node in own_nodes(closure, FUNCTION_NODE_TYPES) if node.id != closure.id]
        if any(node.type in {"goto_statement", "defer_statement"} for node in owned):
            return None
        exits = [node for node in owned if node.type == "return_statement"]
        body = closure.child_by_field_name("body")
        if body is not None and self._can_fall_through(body):
            exits.append(body)
        return exits

    def _can_fall_through(self, statement: Node) -> bool:
        if statement.type == "return_statement":
            return False
        if statement.type in {"block", "statement_list"}:
            return all(self._can_fall_through(child) for child in statement.named_children)
        if statement.type == "if_statement":
            consequence = statement.child_by_field_name("consequence")
            alternative = statement.child_by_field_name("alternative")
            if consequence is not None and alternative is not None:
                return self._can_fall_through(consequence) or self._can_fall_through(alternative)
        return True

    def assigned_binding(self, name: str, value: Node, position: int) -> Binding | None:
        """The declaration an assignment of `value` to `name`, in the statement at `position`, writes:
        the one that statement declares, otherwise the one in scope there (`x = v`, and the names
        `x, y := v, 1` redeclares)."""
        function_node = self.enclosing_function(value)
        for declaration in self._declarations(function_node or self.root):
            if declaration.name == name and declaration.position == position:
                return declaration.binding()
        return self.binding(name, value)

    def parameter_types(self, declaration: Node) -> dict[str, str]:
        """Parameter name -> type as written, for a function, method or closure."""
        return {
            parameter.name: parameter.written
            for parameter in self._declarations(declaration)
            if parameter.position == declaration.start_byte
        }

    def local_type_at(self, name: str, at: Node, position: int) -> Node | None:
        """The `type name ...` declared in a function body that code at byte `position` (inside the
        top-level declaration around `at`) sees, the innermost one; None when `name` refers to a
        package-level type. A type is visible from its own name on, so it may refer to itself."""
        best: tuple[int, Node] | None = None
        for declared, specification, scope in self._local_types(at):
            visible = specification.start_byte <= position and scope.start_byte <= position <= scope.end_byte
            if declared == name and visible and (best is None or scope.start_byte > best[0]):
                best = (scope.start_byte, specification)
        return best[1] if best is not None else None

    def _declarations(self, function_node: Node) -> list[_Declaration]:
        """Every declaration owned by the function: parameters, `var`, `:=` and `range` variables."""
        if function_node.id not in self._declaration_cache:
            self._declaration_cache[function_node.id] = self._collect_declarations(function_node)
        return self._declaration_cache[function_node.id]

    def _collect_declarations(self, function_node: Node) -> list[_Declaration]:
        owner_id = function_node.id if function_node.type in FUNCTION_NODE_TYPES else 0
        found: list[_Declaration] = []
        for node in own_nodes(function_node, FUNCTION_NODE_TYPES):
            if node.type in PARAMETER_NODE_TYPES:
                declared_in = node.parent.parent if node.parent is not None else None
                type_node = node.child_by_field_name("type")
                if declared_in is not None and declared_in.id == owner_id and type_node is not None:
                    start = function_node.start_byte
                    written = self.text(type_node).strip()
                    found.extend(
                        _Declaration(self.text(name), written, function_node, start, start, None)
                        for name in node.children_by_field_name("name")
                    )
            elif self._is_declaring(node):
                found.extend(
                    declaration
                    for declaration in self._declared_here(node)
                    if node.type != "short_var_declaration" or not self._redeclares(declaration, found)
                )
        return found

    @staticmethod
    def _is_declaring(node: Node) -> bool:
        """`var`, `:=`, `for k, v := range`, `case v := <-ch` and `switch v := x.(type)`; the `=` forms
        assign variables declared before."""
        if node.type in {"range_clause", "receive_statement"}:
            return any(child.type == ":=" for child in node.children)
        if node.type == "type_switch_statement":
            return node.child_by_field_name("alias") is not None
        return node.type in DECLARING_NODE_TYPES

    @staticmethod
    def _redeclares(declaration: _Declaration, earlier: list[_Declaration]) -> bool:
        """`x, y := v, 1` declares only the names not yet declared in the same block: `x` is the
        earlier variable, assigned again (Go spec, short variable declarations)."""
        return any(
            other.name == declaration.name and other.scope.id == declaration.scope.id for other in earlier
        )

    def _local_types(self, use: Node) -> list[tuple[str, Node, Node]]:
        """(name, specification, scope) of the types declared in functions of the top-level
        declaration around `use`."""
        top = use
        while top.parent is not None and top.parent.type != "source_file":
            top = top.parent
        if top.id not in self._local_type_cache:
            self._local_type_cache[top.id] = [
                (self.text(name_node), node, self._lexical_scope(node))
                for node in self.walk(top)
                if node.type in TYPE_DECLARATION_NODE_TYPES
                and self.enclosing_function(node) is not None
                and (name_node := node.child_by_field_name("name")) is not None
            ]
        return self._local_type_cache[top.id]

    def _lexical_scope(self, node: Node) -> Node:
        """The block a declaration in `node` is visible in; a function body's block is the function's
        own, the one its parameters are declared in."""
        scope = node.parent
        while scope is not None and scope.type not in LEXICAL_SCOPE_TYPES:
            scope = scope.parent
        parent = scope.parent if scope is not None and scope.type == "block" else None
        if parent is not None and parent.type in FUNCTION_NODE_TYPES:
            return parent
        return scope or self.root

    def _declared_here(self, node: Node) -> list[_Declaration]:
        if node.type == "type_switch_statement":
            # The alias is declared in each clause: in scope from the end of the header on.
            header = node.child_by_field_name("value")
            visible_from = header.end_byte if header is not None else node.start_byte
            return [
                _Declaration(name, "", node, node.start_byte, visible_from, value)
                for name, value in self._assignment_pairs(node)
            ]
        scope = self._lexical_scope(node)
        if node.type == "range_clause":
            return self._range_declarations(node, scope)
        type_node = node.child_by_field_name("type") if node.type == "var_spec" else None
        if type_node is not None:
            written = self.text(type_node).strip()
            return [
                _Declaration(self.text(name), written, scope, node.start_byte, node.end_byte, None)
                for name in node.children_by_field_name("name")
            ]
        return [
            _Declaration(
                name, self._literal_type(value, str.strip) or "", scope, node.start_byte, node.end_byte, value
            )
            for name, value in self._assignment_pairs(node)
        ]

    def _literal_type(self, value: Node, normalize: Callable[[str], str]) -> str | None:
        if value.type == "unary_expression":
            operand = value.child_by_field_name("operand")
            return self._literal_type(operand, normalize) if operand is not None else None
        if value.type == "composite_literal":
            type_node = value.child_by_field_name("type")
            return normalize(self.text(type_node)) if type_node is not None else None
        if value.type == "call_expression" and self.method_name(value) == "new":
            arguments = self.arguments(value)
            return normalize(self.text(arguments[0])) if arguments else None
        return None

    # ---- data flow helpers (used by the taint tracker) -----------------

    def assignments(self, scope: Node) -> list[tuple[str, Node, int]]:
        """Cached per scope: the classifier, the taint tracker and every summary round share it."""
        if scope.id not in self._assignment_cache:
            self._assignment_cache[scope.id] = self._collect_assignments(scope)
        return self._assignment_cache[scope.id]

    def _collect_assignments(self, scope: Node) -> list[tuple[str, Node, int]]:
        """(variable, assigned value, byte offset) for every assignment directly inside `scope`.

        Writes into a container (`m["k"] = v`, `b.WriteString(v)`) count as assignments to the
        container that keep its earlier content (see `is_append`).
        """
        result: list[tuple[str, Node, int]] = []
        for node in own_nodes(scope, FUNCTION_NODE_TYPES):
            if node.type in ASSIGNMENT_NODE_TYPES:
                result.extend((name, value, node.start_byte) for name, value in self._assignment_pairs(node))
            elif node.type == "call_expression":
                result.extend(self._container_writes(node))
            elif node.type == "send_statement":
                result.extend(self._channel_send(node))
        return result

    def _channel_send(self, statement: Node) -> list[tuple[str, Node, int]]:
        """`ch <- v` writes `v` into `ch`, next to what it already holds; `<-ch` reads it back."""
        channel = statement.child_by_field_name("channel")
        value = statement.child_by_field_name("value")
        name = self._root_name(channel) if channel is not None else None
        if name is None or value is None:
            return []
        self._accumulating.add(value.id)
        return [(name, value, statement.start_byte)]

    def _container_writes(self, call: Node) -> list[tuple[str, Node, int]]:
        """`b.WriteString(v)` writes `v` into `b`; the call's own result is only a count or an error."""
        container = self._written_container(call)
        if container is None:
            return []
        arguments = self.arguments(call)
        written = arguments if self.call_kind(call) == "method" else arguments[1:]
        self._accumulating.update(argument.id for argument in written)
        return [(container, argument, argument.start_byte) for argument in written]

    def _written_container(self, call: Node) -> str | None:
        """`b` for `b.WriteString(v)` and `fmt.Fprintf(&b, ...)`; None for any other call."""
        name = self.method_name(call)
        kind = self.call_kind(call)
        if kind == "method" and name in WRITER_METHODS:
            function = call.child_by_field_name("function")
            operand = function.child_by_field_name("operand") if function is not None else None
            return self._root_name(operand) if operand is not None else None
        arguments = self.arguments(call)
        if kind == "package" and name in WRITER_FUNCTIONS and arguments:
            return self._root_name(arguments[0])
        return None

    def _root_name(self, target: Node) -> str | None:
        """`x` for `x`, `&x`, `x.f`, `x["k"]` and `x.f[i]`; None for a package or a blank target."""
        while target.type in CONTAINER_TARGET_TYPES or target.type == "unary_expression":
            inner = target.child_by_field_name("operand")
            if inner is None:
                return None
            target = inner
        if target.type != "identifier":
            return None
        name = self.text(target)
        return None if name == BLANK_IDENTIFIER or name in self.import_packages else name

    def _assignment_pairs(self, node: Node) -> list[tuple[str, Node]]:
        if node.type == "range_clause":
            return self._range_pairs(node)
        if node.type == "type_switch_statement":
            alias = node.child_by_field_name("alias")
            value = node.child_by_field_name("value")
            return self._pairs(alias.named_children[:1], [value]) if alias and value else []
        if node.type == "receive_statement":
            # `v, ok := <-ch`: `v` receives the value, `ok` only whether the channel was open.
            left = node.child_by_field_name("left")
            right = node.child_by_field_name("right")
            return self._pairs(left.named_children[:1], [right]) if left and right else []
        if node.type == "var_spec":
            values = node.child_by_field_name("value")
            names = node.children_by_field_name("name")
            return self._pairs(names, values.named_children) if values is not None else []
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        if left is None or right is None:
            return []
        return self._pairs(left.named_children, right.named_children)

    def _pairs(self, targets: list[Node], values: list[Node]) -> list[tuple[str, Node]]:
        pairs: list[tuple[str, Node]] = []
        for index, target in enumerate(targets):
            name = self._root_name(target) if target.type in CONTAINER_TARGET_TYPES else None
            if target.type == "identifier" and self.text(target) != BLANK_IDENTIFIER:
                name = self.text(target)
            value = _value_for_target(values, index, len(targets))
            if name is None or value is None:
                continue
            if len(values) == 1 and len(targets) > 1:
                self._result_positions[(value.id, name)] = index
            if target.type in CONTAINER_TARGET_TYPES:
                self._accumulating.add(value.id)
            pairs.append((name, value))
        return pairs

    def _range_declarations(self, node: Node, scope: Node) -> list[_Declaration]:
        """`for k, v := range items` declares both variables, whatever they receive."""
        left = node.child_by_field_name("left")
        collection = node.child_by_field_name("right")
        targets = left.named_children if left is not None else []
        return [
            _Declaration(
                self.text(target),
                "",
                scope,
                node.start_byte,
                node.end_byte,
                collection if index == RANGE_ELEMENT_POSITION else None,
            )
            for index, target in enumerate(targets)
            if target.type == "identifier" and self.text(target) != BLANK_IDENTIFIER
        ]

    def _range_pairs(self, node: Node) -> list[tuple[str, Node]]:
        """`for k, v := range items`: `v` is an element, `k` an index (a number) or, over a map, a key.
        Over a map literal the key carries its keys' data only (see `map_keys`); over a map variable,
        whose keys may come from any later write, the whole map."""
        left = node.child_by_field_name("left")
        collection = node.child_by_field_name("right")
        if left is None or collection is None:
            return []
        targets = left.named_children
        carrying = targets[RANGE_ELEMENT_POSITION : RANGE_ELEMENT_POSITION + 1]
        if targets and self._is_map(collection):
            carrying = [targets[0], *carrying]
            if collection.type == "composite_literal":
                self._result_positions[(collection.id, self.text(targets[0]))] = RANGE_KEY_POSITION
        return [
            (self.text(target), collection)
            for target in carrying
            if target.type == "identifier" and self.text(target) != BLANK_IDENTIFIER
        ]

    def map_keys(self, literal: Node) -> list[Node]:
        """The key expressions of a map literal, what a range over it gives its key variable."""
        return [key for key, _ in self.pairs(literal) if key is not None]

    def _is_map(self, collection: Node, seen: frozenset[tuple[int, int]] = frozenset()) -> bool:
        """A map literal, `make(map[...]...)`, or a variable whose declaration visible at the range is
        a map (its type, or a value that is one). `seen` holds declaration identities, so distinct
        same-named variables can be followed without revisiting a declaration."""
        if collection.type in {"composite_literal", "call_expression"}:
            type_node = collection.child_by_field_name("type")
            if collection.type == "call_expression":
                arguments = self.arguments(collection)
                type_node = arguments[0] if self.method_name(collection) == "make" and arguments else None
            return type_node is not None and type_node.type == "map_type"
        name = self.text(collection)
        binding = self.binding(name, collection) if collection.type == "identifier" else None
        if binding is None or binding.key in seen:
            return False
        if binding.written:
            return binding.written.startswith("map[")
        return binding.value is not None and self._is_map(binding.value, seen | {binding.key})

    def _function_id(self, node: Node) -> int:
        if self._owners is None:
            self._owners = self._index_owners()
        return self._owners.get(node.id, 0)

    def _index_owners(self) -> dict[int, int]:
        """One walk instead of a parent chase per node: a function owns everything below it, and
        the function node itself belongs to the function around it."""
        owners: dict[int, int] = {}
        stack: list[tuple[Node, int]] = [(self.root, 0)]
        while stack:
            node, owner = stack.pop()
            owners[node.id] = owner
            inner = owner
            if node.type in FUNCTION_NODE_TYPES:
                inner = node.id
                self._function_nodes[node.id] = node
            stack.extend((child, inner) for child in node.children)
        return owners

    def _index_bindings(self) -> dict[tuple[int, str], list[tuple[int, Node]]]:
        bindings: dict[tuple[int, str], list[tuple[int, Node]]] = {}
        for node in self.walk():
            if node.type not in BINDING_NODE_TYPES:
                continue
            targets, values = self._binding_sides(node)
            if len(targets) != len(values):
                continue
            owner = self._function_id(node)
            for target, value in zip(targets, values, strict=True):
                if target.type == "identifier":
                    bindings.setdefault((owner, self.text(target)), []).append((node.start_byte, value))
        return bindings

    @staticmethod
    def _binding_sides(node: Node) -> tuple[list[Node], list[Node]]:
        if node.type == "var_spec":
            values = node.child_by_field_name("value")
            return node.children_by_field_name("name"), values.named_children if values is not None else []
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        if left is None or right is None:
            return [], []
        return left.named_children, right.named_children

    def variables(self, expression: Node, follow_call: Callable[[Node], bool] | None = None) -> list[str]:
        """Identifiers whose value can flow into `expression`.

        Comparisons yield booleans and are skipped. A selector (`row.MerchantID`) carries the field,
        not its receiver, and is judged by name in the classifier. A call result carries its arguments
        only when `follow_call` says the callee passes data through (`fmt.Sprintf`, `io.ReadAll`);
        `err := json.Unmarshal(body, &out)` does not make `err` carry the body.
        """
        names: list[str] = []
        for node in self._data_carrying_nodes(expression, follow_call):
            if node.type != "identifier" or self._is_callee(node):
                continue
            name = self.text(node)
            if name != BLANK_IDENTIFIER and name not in self.import_packages and name not in names:
                names.append(name)
        return names

    def _data_carrying_nodes(
        self, expression: Node, follow_call: Callable[[Node], bool] | None
    ) -> Iterator[Node]:
        stack = [expression]
        while stack:
            current = stack.pop()
            if _is_comparison(current, self.text) or current.type == "selector_expression":
                continue
            yield current
            if current.type == "call_expression":
                if follow_call is not None and follow_call(current):
                    stack.extend(reversed(self.arguments(current)))
                    stack.extend(self.method_operand(current))
                continue
            stack.extend(reversed(current.children))

    def method_operand(self, call: Node) -> list[Node]:
        """`builder.String()`: the receiver's data flows into the result of a pass-through method."""
        if self.call_kind(call) != "method":
            return []
        function = self.callee(call)
        operand = function.child_by_field_name("operand") if function is not None else None
        return [operand] if operand is not None else []

    @staticmethod
    def _is_callee(identifier: Node) -> bool:
        parent = identifier.parent
        if parent is None or parent.type != "call_expression":
            return False
        return parent.child_by_field_name("function") == identifier

    def covers(self, assigned: Node, use: Node) -> bool:
        """Whether an assignment holding `assigned` runs on every path to `use`: its innermost branch
        contains `use`. Immediate closure bodies execute in place; their conditional branches still
        do not replace the value held on another path."""
        if self._in_loop_update(assigned):
            return False  # `for ...; ...; x = v`: runs after each pass of the body, and not before the first
        scope = self._assignment_scope(assigned, use)
        if scope is None:
            return True
        return scope.start_byte <= use.start_byte and use.end_byte <= scope.end_byte

    def _assignment_scope(self, assigned: Node, use: Node) -> Node | None:
        """The nearest branch bounding a write, through bodies of synchronously invoked closures."""
        scope = assigned.parent
        while scope is not None:
            if self._short_circuit_branch(scope, assigned):
                return scope
            if scope.type in BRANCH_SCOPE_TYPES and not self._is_in_place_body(scope, use):
                return scope
            scope = scope.parent
        return None

    def _short_circuit_branch(self, scope: Node, assigned: Node) -> bool:
        """A write in the right operand of `&&` or `||` may not execute."""
        if scope.type != "binary_expression":
            return False
        operator = scope.child_by_field_name("operator")
        right = scope.child_by_field_name("right")
        return (
            operator is not None
            and self.text(operator) in {"&&", "||"}
            and right is not None
            and right.start_byte <= assigned.start_byte < right.end_byte
        )

    def _is_in_place_body(self, scope: Node, use: Node) -> bool:
        closure = scope.parent
        function_node = self.enclosing_function(use)
        return (
            closure is not None
            and closure.type == "func_literal"
            and function_node is not None
            and self.runs_in_place(closure, function_node)
        )

    @staticmethod
    def _in_loop_update(node: Node) -> bool:
        statement: Node | None = node
        while (
            statement is not None and statement.parent is not None and statement.parent.type != "for_clause"
        ):
            statement = statement.parent
        if statement is None or statement.parent is None:
            return False
        update = statement.parent.child_by_field_name("update")
        return update is not None and update.id == statement.id

    def is_append(self, value: Node) -> bool:
        """`text += ...` and writes into a container keep whatever the variable held before."""
        if value.id in self._accumulating:
            return True
        expression_list = value.parent
        statement = expression_list.parent if expression_list is not None else None
        if statement is None or statement.type != "assignment_statement":
            return False
        operator = statement.child_by_field_name("operator")
        return operator is not None and operator.text == b"+="


def _value_for_target(values: list[Node], index: int, target_count: int) -> Node | None:
    """`a, b := 1, 2` pairs positionally. The results of one call carry its data except the last,
    which is `err` or `ok` by convention: `data, err := f()`, `user, pass, ok := r.BasicAuth()`."""
    if len(values) == target_count:
        return values[index]
    if len(values) != 1:
        return None
    return values[0] if index == 0 or index < target_count - 1 else None


def _is_comparison(node: Node, text: Callable[[Node], str]) -> bool:
    """`a != ""`, `x > 3`, `p && q`: the result is a boolean, never the operands' data."""
    if node.type == "unary_expression":
        operator = node.child_by_field_name("operator")
        return operator is not None and text(operator) == "!"
    if node.type != "binary_expression":
        return False
    operator = node.child_by_field_name("operator")
    return operator is not None and text(operator) in COMPARISON_OPERATORS


def parse_go(path: str | Path) -> GoFile:
    file_path = Path(path)
    return _checked_file(str(file_path), file_path.read_bytes())


def parse_go_source(source: str, path: str = "<memory>") -> GoFile:
    return _checked_file(path, source.encode())
