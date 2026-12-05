"""PHP parsing via tree-sitter. Language-specific details live here only."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import tree_sitter_php
from tree_sitter import Language, Node, Parser

from .base import UnindexedFile, own_nodes
from .errors import SourceParseError

_LANGUAGE = Language(tree_sitter_php.language_php())
_PARSER = Parser(_LANGUAGE)

FUNCTION_NODE_TYPES = {"function_definition", "method_declaration", "anonymous_function", "arrow_function"}
CALL_NODE_TYPES = {"function_call_expression", "member_call_expression", "scoped_call_expression"}
CLASS_NODE_TYPES = {"class_declaration", "trait_declaration", "enum_declaration"}
INTERPOLATED_LEAF_TYPES = {"variable_name", "member_access_expression"}
# Values written in the code, which a source label never shows; fixed indexes (`$parts[1]`) excepted.
VALUE_LITERAL_TYPES = {"string", "encapsed_string", "heredoc", "nowdoc", "integer", "float"}
INDEX_NODE_TYPES = {"subscript_expression"}
# Statement lists: an assignment in one runs whenever the list does (a function body, a block, a case).
STATEMENT_LIST_TYPES = {"compound_statement", "colon_block", "case_statement", "default_statement"}
# Statements whose bodies run on some paths only; without braces a body is a single statement.
BRANCHING_TYPES = {
    "if_statement",
    "else_clause",
    "else_if_clause",
    "while_statement",
    "do_statement",
    "for_statement",
    "foreach_statement",
}
# Expressions that evaluate an operand on some paths only: `a && (x = 1)`, `c ? (x = 1) : null`.
CONDITIONAL_OPERATORS = {"&&", "||", "and", "or", "xor", "??"}
NULL_COALESCING_ASSIGNMENT = "??="
ASSIGNMENT_NODE_TYPES = {"assignment_expression", "augmented_assignment_expression"}
# `$ctx['k'] = $v`, `$ctx[] = $v`, `$o->k = $v`: the write goes into the container's root variable.
CONTAINER_TARGET_TYPES = {"subscript_expression", "member_access_expression"}
EXCEPTION_BASE_CLASSES = {"Error", "Throwable"}

CALL_KIND_BY_NODE_TYPE = {
    "function_call_expression": "function",
    "member_call_expression": "method",
    "scoped_call_expression": "static",
}

COMPARISON_OPERATORS = {
    "==",
    "===",
    "!=",
    "!==",
    "<>",
    "<",
    "<=",
    ">",
    ">=",
    "<=>",
    "&&",
    "||",
    "and",
    "or",
    "xor",
}

NAMESPACE_SEPARATOR = "\\"
KEY_VALUE_PAIR_LENGTH = 2  # `key => value` array element
QUOTE_PAIR_LENGTH = 2  # opening and closing quote of a string literal


class PhpParseError(SourceParseError):
    language_label = "PHP"


def _checked_file(path: str, source: bytes) -> PhpFile:
    tree = _PARSER.parse(source)
    php = PhpFile(path=path, source=source, root=tree.root_node)
    if tree.root_node.has_error:
        broken = next(
            (node for node in php.walk() if node.type == "ERROR" or node.is_missing), tree.root_node
        )
        raise PhpParseError(path, broken.start_point.row + 1, broken.start_point.column + 1)
    return php


def _is_exception_class(class_name: str) -> bool:
    return bool(class_name) and (class_name.endswith("Exception") or class_name in EXCEPTION_BASE_CLASSES)


@dataclass
class PhpFile(UnindexedFile):
    call_node_types: ClassVar[set[str]] = CALL_NODE_TYPES
    function_node_types: ClassVar[set[str]] = FUNCTION_NODE_TYPES
    class_node_types: ClassVar[set[str]] = CLASS_NODE_TYPES
    value_literal_types: ClassVar[set[str]] = VALUE_LITERAL_TYPES
    index_node_types: ClassVar[set[str]] = INDEX_NODE_TYPES
    statement_list_types: ClassVar[set[str]] = STATEMENT_LIST_TYPES
    branching_types: ClassVar[set[str]] = BRANCHING_TYPES

    language: str = "php"
    # values written into an array element or property: the variable keeps what it held before
    _accumulating: set[int] = field(default_factory=set, init=False, repr=False)

    def function_name(self, node: Node) -> str:
        """`Class::method`, `function`, `<closure>` or "" at file level."""
        function_node = self.enclosing_function(node)
        if function_node is None:
            return ""
        name_node = function_node.child_by_field_name("name")
        if name_node is None:
            return "<closure>"
        class_node = self._enclosing_class(function_node)
        class_name_node = class_node.child_by_field_name("name") if class_node is not None else None
        if class_name_node is not None:
            return f"{self.text(class_name_node)}::{self.text(name_node)}"
        return self.text(name_node)

    # ---- call helpers -------------------------------------------------

    def callee(self, call: Node) -> str:
        """Normalised callee string.

        function_call_expression  -> "error_log"
        member_call_expression    -> "$this->logger->info"  (object text + method)
        scoped_call_expression    -> "Log::info"
        """
        if call.type == "function_call_expression":
            function_node = call.child_by_field_name("function")
            return self.text(function_node).lstrip(NAMESPACE_SEPARATOR) if function_node else ""
        name_node = call.child_by_field_name("name")
        if call.type == "member_call_expression":
            receiver_node = call.child_by_field_name("object")
            return (
                f"{self.text(receiver_node)}->{self.text(name_node)}" if receiver_node and name_node else ""
            )
        if call.type == "scoped_call_expression":
            scope_node = call.child_by_field_name("scope")
            if scope_node and name_node:
                return f"{self.text(scope_node).lstrip(NAMESPACE_SEPARATOR)}::{self.text(name_node)}"
        return ""

    def method_name(self, call: Node) -> str:
        if call.type == "function_call_expression":
            return self.callee(call)
        name_node = call.child_by_field_name("name")
        return self.text(name_node) if name_node else ""

    def call_kind(self, call: Node) -> str | None:
        return CALL_KIND_BY_NODE_TYPE.get(call.type)

    def receiver(self, call: Node) -> str | None:
        """The object expression of a method call, or the short class name of a static call."""
        if call.type == "member_call_expression":
            receiver_node = call.child_by_field_name("object")
            if receiver_node is not None and receiver_node.type == "function_call_expression":
                return self.callee(receiver_node)  # Laravel `logger()->info(...)`
            return self.text(receiver_node) if receiver_node is not None else None
        if call.type == "scoped_call_expression":
            scope_node = call.child_by_field_name("scope")
            return self.text(scope_node).split(NAMESPACE_SEPARATOR)[-1] if scope_node is not None else None
        return None

    @staticmethod
    def _arguments_node(call: Node) -> Node | None:
        arguments_node = call.child_by_field_name("arguments")
        if arguments_node is not None:
            return arguments_node
        # object_creation_expression exposes `arguments` as a plain child, not a field
        return next((child for child in call.children if child.type == "arguments"), None)

    def arguments(self, call: Node) -> list[Node]:
        arguments_node = self._arguments_node(call)
        if arguments_node is None:
            return []
        expressions: list[Node] = []
        for argument in arguments_node.children:
            if argument.type == "argument":
                # argument -> [name ':'] expression ; take the last named child
                expressions.append(argument.named_children[-1] if argument.named_children else argument)
        return expressions

    def constructed_class_name(self, object_creation: Node) -> str:
        """Short class name of a `new Foo(...)` expression, "" when it cannot be read."""
        for child in object_creation.named_children:
            if child.type in {"name", "qualified_name"}:
                return self.text(child).split(NAMESPACE_SEPARATOR)[-1]
        return ""

    def error_constructions(self) -> Iterator[tuple[Node, str, Node]]:
        """`new SomeException(message, ...)`: (node, class name, message expression)."""
        for node in self.walk():
            if node.type != "object_creation_expression":
                continue
            class_name = self.constructed_class_name(node)
            arguments = self.arguments(node)
            if _is_exception_class(class_name) and arguments:
                yield node, class_name, arguments[0]

    # ---- expression helpers -------------------------------------------

    def is_pair_literal(self, node: Node) -> bool:
        return node.type == "array_creation_expression"

    def pairs(self, node: Node) -> list[tuple[Node | None, Node]]:
        """For array_creation_expression return (key, value) pairs; key is None for list items."""
        if node.type != "array_creation_expression":
            return []
        result: list[tuple[Node | None, Node]] = []
        for element in node.named_children:
            if element.type != "array_element_initializer":
                continue
            parts = element.named_children
            if len(parts) >= KEY_VALUE_PAIR_LENGTH:
                result.append((parts[0], parts[1]))
            elif parts:
                result.append((None, parts[0]))
        return result

    def string_literal(self, node: Node) -> str | None:
        if node.type in {"string", "encapsed_string"}:
            raw = self.text(node)
            return raw[1:-1] if len(raw) >= QUOTE_PAIR_LENGTH else raw
        return None

    def key_name(self, key: Node) -> str | None:
        """The name a key expression contributes to dictionary matching; PHP keys are string literals."""
        return self.string_literal(key)

    def concat_parts(self, node: Node) -> list[Node]:
        """Flatten a chain of '.' concatenations into leaf expressions."""
        if node.type == "binary_expression":
            operator = node.child_by_field_name("operator")
            if operator is not None and self.text(operator) == ".":
                left = node.child_by_field_name("left")
                right = node.child_by_field_name("right")
                return self.concat_parts(left) + self.concat_parts(right)
        if node.type == "encapsed_string":
            # "text $var text" -> interpolated variables are leaves
            return [child for child in node.named_children if child.type in INTERPOLATED_LEAF_TYPES] or [node]
        if node.type == "heredoc":
            body = node.child_by_field_name("value")
            leaves = (
                [child for child in body.named_children if child.type in INTERPOLATED_LEAF_TYPES]
                if body
                else []
            )
            return leaves or [node]
        if node.type == "parenthesized_expression" and node.named_children:
            return self.concat_parts(node.named_children[0])
        return [node]

    # ---- data flow helpers (used by the taint tracker) -----------------

    def assignments(self, scope: Node) -> list[tuple[str, Node, int]]:
        """(variable, assigned value, byte offset) for every assignment directly inside `scope`.

        A write into an array element or a property is an assignment to the root variable that
        keeps its earlier content; `foreach ($items as $item)` assigns an element to `$item`.
        """
        result: list[tuple[str, Node, int]] = []
        for node in own_nodes(scope, FUNCTION_NODE_TYPES):
            if node.type == "foreach_statement":
                result.extend(self._foreach_pair(node))
            elif node.type in ASSIGNMENT_NODE_TYPES:
                result.extend(self._assignment_pair(node))
        return result

    def _assignment_pair(self, node: Node) -> list[tuple[str, Node, int]]:
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        if left is None or right is None:
            return []
        name = self._root_variable(left)
        if name is None:
            return []
        if left.type in CONTAINER_TARGET_TYPES:
            self._accumulating.add(right.id)
        return [(name, right, node.start_byte)]

    def _foreach_pair(self, node: Node) -> list[tuple[str, Node, int]]:
        """`foreach ($items as $item)` / `as $key => $item`: the element variable gets the collection."""
        parts = node.named_children
        if len(parts) < KEY_VALUE_PAIR_LENGTH:
            return []
        collection, target = parts[0], parts[1]
        if target.type == "pair" and target.named_children:
            target = target.named_children[-1]
        if target.type != "variable_name":
            return []
        return [(self.text(target), collection, node.start_byte)]

    def _root_variable(self, target: Node) -> str | None:
        """`$ctx` for `$ctx`, `$ctx['a']['b']`, `$ctx[]` and `$ctx->k`; None for `$this`."""
        while target.type in CONTAINER_TARGET_TYPES:
            base = target.child_by_field_name("object") if target.type == "member_access_expression" else None
            base = base or (target.named_children[0] if target.named_children else None)
            if base is None:
                return None
            target = base
        if target.type != "variable_name" or self.text(target) == "$this":
            return None
        return self.text(target)

    def variables(self, expression: Node) -> list[str]:
        """Variables whose value can flow into `expression`; comparisons yield booleans and are skipped."""
        names: list[str] = []
        stack = [expression]
        while stack:
            current = stack.pop()
            if self._is_comparison(current):
                continue
            name = self.text(current) if current.type == "variable_name" else None
            if name is not None and name != "$this" and name not in names:
                names.append(name)
            stack.extend(reversed(current.children))
        return names

    def _is_comparison(self, node: Node) -> bool:
        if node.type != "binary_expression":
            return False
        operator = node.child_by_field_name("operator")
        return operator is not None and self.text(operator) in COMPARISON_OPERATORS

    def _assigned_conditionally(self, assigned: Node) -> bool:
        """`$x ??= v`, `$c && ($x = v)`, `$c ? ($x = v) : null`: the assignment may not happen."""
        assignment = assigned.parent
        operator = assignment.child_by_field_name("operator") if assignment is not None else None
        if operator is not None and self.text(operator) == NULL_COALESCING_ASSIGNMENT:
            return True
        current = assignment
        while current is not None and not current.type.endswith("_statement"):
            if current.type == "conditional_expression":
                return True
            operator = (
                current.child_by_field_name("operator") if current.type == "binary_expression" else None
            )
            if operator is not None and self.text(operator).lower() in CONDITIONAL_OPERATORS:
                return True
            current = current.parent
        return False

    def is_append(self, value: Node) -> bool:
        """`$text .= ...` and writes into an array element keep whatever the variable held before."""
        if value.id in self._accumulating:
            return True
        assignment = value.parent
        if assignment is None or assignment.type != "augmented_assignment_expression":
            return False
        operator = assignment.child_by_field_name("operator")
        return operator is not None and operator.text == b".="


def parse_php(path: str | Path) -> PhpFile:
    file_path = Path(path)
    return _checked_file(str(file_path), file_path.read_bytes())


def parse_php_source(source: str, path: str = "<memory>") -> PhpFile:
    return _checked_file(path, source.encode())
