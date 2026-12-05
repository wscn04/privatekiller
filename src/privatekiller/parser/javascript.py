"""TypeScript and JavaScript parsing via tree-sitter. Language-specific details live here only.

`.ts` files are read with the TypeScript grammar, where `<T>value` is a type assertion; every other
suffix may hold JSX and is read with the TSX grammar, which also reads plain JavaScript.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

from .base import UnindexedFile, own_nodes
from .errors import SourceParseError

TYPESCRIPT_SUFFIXES = {".ts", ".mts", ".cts"}
SCRIPT_SUFFIXES = TYPESCRIPT_SUFFIXES | {".tsx", ".js", ".jsx", ".mjs", ".cjs"}

_TYPESCRIPT_PARSER = Parser(Language(tree_sitter_typescript.language_typescript()))
_TSX_PARSER = Parser(Language(tree_sitter_typescript.language_tsx()))

FUNCTION_NODE_TYPES = {
    "function_declaration",
    "generator_function_declaration",
    "function_expression",
    "function",
    "generator_function",
    "arrow_function",
    "method_definition",
}
CALL_NODE_TYPES = {"call_expression"}
CLASS_NODE_TYPES = {"class_declaration", "abstract_class_declaration", "class"}
MEMBER_TYPES = {"member_expression", "subscript_expression"}
PATTERN_ELEMENT_TYPES = {"shorthand_property_identifier_pattern", "pair_pattern", "object_assignment_pattern"}
PARAMETER_TYPES = {"required_parameter", "optional_parameter"}
VALUE_LITERAL_TYPES = {"string", "template_string", "number", "regex"}
INDEX_NODE_TYPES = {"subscript_expression"}
ANONYMOUS_FUNCTION = "<anonymous>"
# Statement lists: an assignment in one runs whenever the list does (a function body, a block, a case).
STATEMENT_LIST_TYPES = {"statement_block", "switch_case", "switch_default", "program"}
# Statements whose bodies run on some paths only; without braces a body is a single statement.
BRANCHING_TYPES = {
    "if_statement",
    "else_clause",
    "while_statement",
    "do_statement",
    "for_statement",
    "for_in_statement",
}
# Operators that evaluate their right operand on some paths only: `c && (x = 1)`, `x ??= 1`.
CONDITIONAL_OPERATORS = {"&&", "||", "??"}
CONDITIONAL_ASSIGNMENTS = {"??=", "||=", "&&="}
APPEND_OPERATOR = "+="
# Operators whose result is a boolean or a type name, never the operand's value.
COMPARISON_OPERATORS = {"==", "===", "!=", "!==", "<", "<=", ">", ">=", "instanceof", "in"}
VALUELESS_UNARY_OPERATORS = {"!", "typeof", "void", "delete"}
ERROR_CLASS_SUFFIXES = ("Error", "Exception")
QUOTE_PAIR_LENGTH = 2  # opening and closing quote of a string literal


class JavaScriptParseError(SourceParseError):
    language_label = "TypeScript/JavaScript"


def _checked_file(path: str, source: bytes) -> JavaScriptFile:
    parser = _TYPESCRIPT_PARSER if Path(path).suffix in TYPESCRIPT_SUFFIXES else _TSX_PARSER
    tree = parser.parse(source)
    script = JavaScriptFile(path=path, source=source, root=tree.root_node)
    if tree.root_node.has_error:
        broken = next(
            (
                node
                for node in script.walk()
                if (node.type == "ERROR" or node.is_missing) and not _is_known_grammar_gap(script, node)
            ),
            None,
        )
        if broken is not None:
            raise JavaScriptParseError(path, broken.start_point.row + 1, broken.start_point.column + 1)
    return script


def _is_known_grammar_gap(script: JavaScriptFile, node: Node) -> bool:
    """Code TypeScript and React accept that tree-sitter-typescript 0.23 cannot read. Each gap is
    recovered locally, so the rest of the file is read correctly."""
    return _is_generic_tagged_template(node) or _is_jsx_text_ampersand(script, node)


def _is_jsx_text_ampersand(script: JavaScriptFile, node: Node) -> bool:
    """`<b>Support & services</b>`: the grammar reads `&` as the start of an HTML entity and rejects
    the text after it; React renders it as text."""
    parent = node.parent
    return (
        node.type == "ERROR"
        and parent is not None
        and parent.type in {"jsx_element", "jsx_fragment"}
        and script.text(node).startswith("&")
        and all(child.type != "jsx_expression" for child in script.walk(node))
    )


def _is_generic_tagged_template(node: Node) -> bool:
    """styled-components' `styled.div<Props>` followed by a template string: the grammar cannot read
    type arguments before a template string and inserts a missing `!` there; the rest of the tree is
    read correctly."""
    parent = node.parent
    return (
        node.is_missing
        and node.type == "!"
        and parent is not None
        and parent.type == "non_null_expression"
        and parent.next_named_sibling is not None
        and parent.next_named_sibling.type == "template_string"
    )


@dataclass
class JavaScriptFile(UnindexedFile):
    call_node_types: ClassVar[set[str]] = CALL_NODE_TYPES
    function_node_types: ClassVar[set[str]] = FUNCTION_NODE_TYPES
    class_node_types: ClassVar[set[str]] = CLASS_NODE_TYPES
    value_literal_types: ClassVar[set[str]] = VALUE_LITERAL_TYPES
    index_node_types: ClassVar[set[str]] = INDEX_NODE_TYPES
    statement_list_types: ClassVar[set[str]] = STATEMENT_LIST_TYPES
    branching_types: ClassVar[set[str]] = BRANCHING_TYPES

    language: str = "javascript"
    # values written into a property or an element: the variable keeps what it held before
    _accumulating: set[int] = field(default_factory=set, init=False, repr=False)

    def function_name(self, node: Node) -> str:
        """`Class.method`, `function`, the variable an arrow function is assigned to, `<anonymous>`,
        or "" at file level."""
        function_node = self.enclosing_function(node)
        if function_node is None:
            return ""
        name_node = function_node.child_by_field_name("name") or self._assigned_name(function_node)
        if name_node is None:
            return ANONYMOUS_FUNCTION
        class_node = self._enclosing_class(function_node)
        class_name_node = class_node.child_by_field_name("name") if class_node is not None else None
        if function_node.type == "method_definition" and class_name_node is not None:
            return f"{self.text(class_name_node)}.{self.text(name_node)}"
        return self.text(name_node)

    @staticmethod
    def _assigned_name(function_node: Node) -> Node | None:
        """`Profile` of `const Profile = () => ...`."""
        parent = function_node.parent
        if parent is None or parent.type != "variable_declarator":
            return None
        name_node = parent.child_by_field_name("name")
        return name_node if name_node is not None and name_node.type == "identifier" else None

    # ---- call helpers -------------------------------------------------

    def method_name(self, call: Node) -> str:
        callee = call.child_by_field_name("function")
        if callee is None:
            return ""
        if callee.type == "member_expression":
            name_node = callee.child_by_field_name("property")
            return self.text(name_node) if name_node is not None else ""
        return self.text(callee) if callee.type == "identifier" else ""

    def call_kind(self, call: Node) -> str | None:
        callee = call.child_by_field_name("function")
        if callee is None:
            return None
        if callee.type == "member_expression":
            return "method"
        return "function" if callee.type == "identifier" else None

    def receiver(self, call: Node) -> str | None:
        """The object a method is called on: `this.logger` of `this.logger?.warn(...)`."""
        callee = call.child_by_field_name("function")
        if callee is None or callee.type != "member_expression":
            return None
        receiver_node = callee.child_by_field_name("object")
        return self.text(receiver_node) if receiver_node is not None else None

    def qualified_name(self, call: Node) -> str:
        """`JSON.stringify`, `Buffer.from`, `String`: the callee as written."""
        callee = call.child_by_field_name("function")
        return self.text(callee) if callee is not None else ""

    def receiver_node(self, call: Node) -> Node | None:
        callee = call.child_by_field_name("function")
        return (
            callee.child_by_field_name("object")
            if callee is not None and callee.type == "member_expression"
            else None
        )

    def arguments(self, call: Node) -> list[Node]:
        arguments_node = call.child_by_field_name("arguments")
        if arguments_node is None:
            return []
        return [argument for argument in arguments_node.named_children if argument.type != "comment"]

    def error_constructions(self) -> Iterator[tuple[Node, str, Node]]:
        """`new Error(message)`, `new ValidationError(message)`: (node, class name, message)."""
        for node in self.walk():
            if node.type != "new_expression":
                continue
            constructor = node.child_by_field_name("constructor")
            class_name = self.text(constructor).split(".")[-1] if constructor is not None else ""
            arguments = self.arguments(node)
            if class_name.endswith(ERROR_CLASS_SUFFIXES) and arguments:
                yield node, class_name, arguments[0]

    # ---- expression helpers -------------------------------------------

    def is_pair_literal(self, node: Node) -> bool:
        return node.type == "object"

    def pairs(self, node: Node) -> list[tuple[Node | None, Node]]:
        """(key, value) of an object literal; `{ email }` is its own key and value, `...rest` has no key."""
        if node.type != "object":
            return []
        result: list[tuple[Node | None, Node]] = []
        for element in node.named_children:
            if element.type == "pair":
                key, value = element.child_by_field_name("key"), element.child_by_field_name("value")
                if key is not None and value is not None:
                    result.append((key, value))
            elif element.type == "shorthand_property_identifier":
                result.append((element, element))
            elif element.type == "spread_element":
                result.append((None, element))
        return result

    def string_literal(self, node: Node) -> str | None:
        if node.type == "string" or (
            node.type == "template_string"
            and not any(child.type == "template_substitution" for child in node.named_children)
        ):
            raw = self.text(node)
            return raw[1:-1] if len(raw) >= QUOTE_PAIR_LENGTH else raw
        return None

    def key_name(self, key: Node) -> str | None:
        """The name a key contributes to dictionary matching: `email:`, `"email":`, `{ email }`."""
        if key.type in {
            "property_identifier",
            "shorthand_property_identifier",
            "shorthand_property_identifier_pattern",
        }:
            return self.text(key)
        return self.string_literal(key)

    def concat_parts(self, node: Node) -> list[Node]:
        """Flatten `+` chains and template strings into the expressions they are built from."""
        if node.type == "binary_expression":
            operator = node.child_by_field_name("operator")
            if operator is not None and self.text(operator) == "+":
                left = node.child_by_field_name("left")
                right = node.child_by_field_name("right")
                return self.concat_parts(left) + self.concat_parts(right)
        if node.type == "template_string":
            substitutions = [
                child.named_children[0]
                for child in node.named_children
                if child.type == "template_substitution" and child.named_children
            ]
            return substitutions or [node]
        if node.type == "parenthesized_expression" and node.named_children:
            return self.concat_parts(node.named_children[0])
        return [node]

    def destructured(self, element: Node) -> tuple[str, Node | None]:
        """For a destructuring element (`{ body }`, `{ password: pw }`, `{ token = '' }`): the
        property it reads and the object it reads it from, None for a function parameter."""
        if element.type == "object_assignment_pattern":
            element = element.child_by_field_name("left") or element
        key_node = element.child_by_field_name("key") if element.type == "pair_pattern" else element
        source = element.parent
        while source is not None and source.type == "object_pattern":
            source = source.parent
        value = None
        if source is not None and source.type == "variable_declarator":
            value = source.child_by_field_name("value")
        elif source is not None and source.type == "assignment_expression":
            value = source.child_by_field_name("right")
        return (self.key_name(key_node) or "") if key_node is not None else "", value

    # ---- data flow helpers (used by the taint tracker) -----------------

    def assignments(self, scope: Node) -> list[tuple[str, Node, int]]:
        """(variable, assigned value, byte offset) for every assignment directly inside `scope`.

        A write into a property or an element is an assignment to the root variable that keeps its
        earlier content; `for (const item of items)` assigns the collection to `item`; a
        destructured name is assigned its destructuring element, which the classifier reads.
        """
        result: list[tuple[str, Node, int]] = []
        for node in own_nodes(scope, FUNCTION_NODE_TYPES):
            result.extend(self._assignment_pairs(node))
        return result

    def _assignment_pairs(self, node: Node) -> list[tuple[str, Node, int]]:
        if node.type == "variable_declarator":
            return self._bound(node.child_by_field_name("name"), node.child_by_field_name("value"), node)
        if node.type in {"assignment_expression", "augmented_assignment_expression"}:
            return self._written(node)
        if node.type == "for_in_statement":
            return self._bound(node.child_by_field_name("left"), node.child_by_field_name("right"), node)
        if node.type in PARAMETER_TYPES:
            return self._bound(node.child_by_field_name("pattern"), node.child_by_field_name("value"), node)
        return []

    def _bound(self, target: Node | None, value: Node | None, at: Node) -> list[tuple[str, Node, int]]:
        if target is None:
            return []
        if target.type == "identifier":
            return [(self.text(target), value, at.start_byte)] if value is not None else []
        if target.type == "object_pattern":
            return [
                (name, element, at.start_byte)
                for element in target.named_children
                if element.type in PATTERN_ELEMENT_TYPES and (name := self._pattern_name(element))
            ]
        return []

    def _pattern_name(self, element: Node) -> str | None:
        """The variable a destructuring element declares: `body`, `pw` of `password: pw`."""
        if element.type == "object_assignment_pattern":
            element = element.child_by_field_name("left") or element
        if element.type == "pair_pattern":
            value = element.child_by_field_name("value")
            if value is not None and value.type == "assignment_pattern":
                value = value.child_by_field_name("left")
            return self.text(value) if value is not None and value.type == "identifier" else None
        return self.text(element) if element.type == "shorthand_property_identifier_pattern" else None

    def _written(self, node: Node) -> list[tuple[str, Node, int]]:
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        if left is None or right is None:
            return []
        if left.type == "object_pattern" or (left.type == "parenthesized_expression" and left.named_children):
            return self._bound(left if left.type == "object_pattern" else left.named_children[0], right, node)
        name = self._root_variable(left)
        if name is None:
            return []
        if left.type in MEMBER_TYPES:
            self._accumulating.add(right.id)
        return [(name, right, node.start_byte)]

    def _root_variable(self, target: Node) -> str | None:
        """`ctx` for `ctx`, `ctx.a.b` and `ctx[key]`; None for `this.x`."""
        while target.type in MEMBER_TYPES:
            base = target.child_by_field_name("object")
            if base is None:
                return None
            target = base
        return self.text(target) if target.type == "identifier" else None

    def variables(self, expression: Node, follow_call: Callable[[Node], bool] | None = None) -> list[str]:
        """Variables whose value can flow into `expression`.

        Comparisons, `!` and `typeof` yield booleans and type names and are skipped. A property read
        (`res.status`) carries that property, which the classifier judges by name, not its object. A
        call result carries its arguments and the object a method is called on only when
        `follow_call` says the call passes data through (`JSON.stringify`, `email.trim()`): the
        response of `await fetch(url, { headers })` does not carry the request headers.
        """
        names: list[str] = []
        stack = [expression]
        while stack:
            current = stack.pop()
            if self._is_valueless(current) or current.type == "member_expression":
                continue
            if current.type == "call_expression":
                if follow_call is not None and follow_call(current):
                    receiver = self.receiver_node(current)
                    stack.extend([*([receiver] if receiver is not None else []), *self.arguments(current)])
                continue
            if current.type in {"identifier", "shorthand_property_identifier"} and not self._is_callee(
                current
            ):
                name = self.text(current)
                if name not in names:
                    names.append(name)
            stack.extend(reversed(current.children))
        return names

    def _is_valueless(self, node: Node) -> bool:
        operator = node.child_by_field_name("operator")
        if operator is None:
            return False
        if node.type == "binary_expression":
            return self.text(operator) in COMPARISON_OPERATORS
        return node.type == "unary_expression" and self.text(operator) in VALUELESS_UNARY_OPERATORS

    @staticmethod
    def _is_callee(node: Node) -> bool:
        parent = node.parent
        return (
            parent is not None
            and parent.type == "new_expression"
            and parent.child_by_field_name("constructor") == node
        )

    def declares(self, function_node: Node, name: str) -> bool:
        """Whether `function_node` has its own variable `name`: a parameter or a declaration in its
        body, not in a function nested inside it."""
        parameter = function_node.child_by_field_name("parameter")  # `value => ...`
        if parameter is not None and self.text(parameter) == name:
            return True
        return any(
            name in self._declared_names(target)
            for node in own_nodes(function_node, FUNCTION_NODE_TYPES)
            if node.id != function_node.id
            for target in self._declaration_targets(node)
        )

    @staticmethod
    def _declaration_targets(node: Node) -> list[Node | None]:
        if node.type in PARAMETER_TYPES:
            return [node.child_by_field_name("pattern")]
        if node.type in {"variable_declarator", "function_declaration", "class_declaration"}:
            return [node.child_by_field_name("name")]
        if node.type == "for_in_statement":
            return [node.child_by_field_name("left")]
        if node.type == "catch_clause":
            return [node.child_by_field_name("parameter")]
        return []

    def _declared_names(self, target: Node | None) -> set[str]:
        if target is None:
            return set()
        if target.type in {"identifier", "type_identifier"}:
            return {self.text(target)}
        if target.type != "object_pattern":
            return set()
        return {
            name
            for element in target.named_children
            if element.type in PATTERN_ELEMENT_TYPES and (name := self._pattern_name(element))
        }

    def _assigned_conditionally(self, assigned: Node) -> bool:
        """`x ??= v`, `c && (x = v)`, `c ? (x = v) : null`: the assignment may not happen."""
        assignment = assigned.parent
        operator = assignment.child_by_field_name("operator") if assignment is not None else None
        if operator is not None and self.text(operator) in CONDITIONAL_ASSIGNMENTS:
            return True
        current = assignment
        while current is not None and not current.type.endswith(("_statement", "_declaration")):
            if current.type == "ternary_expression":
                return True
            operator = (
                current.child_by_field_name("operator") if current.type == "binary_expression" else None
            )
            if operator is not None and self.text(operator) in CONDITIONAL_OPERATORS:
                return True
            current = current.parent
        return False

    def is_append(self, value: Node) -> bool:
        """`text += ...` and writes into a property or an element keep what the variable held before."""
        if value.id in self._accumulating:
            return True
        assignment = value.parent
        if assignment is None or assignment.type != "augmented_assignment_expression":
            return False
        operator = assignment.child_by_field_name("operator")
        return operator is not None and self.text(operator) == APPEND_OPERATOR


def parse_javascript(path: str | Path) -> JavaScriptFile:
    file_path = Path(path)
    return _checked_file(str(file_path), file_path.read_bytes())


def parse_javascript_source(source: str, path: str = "<memory>.ts") -> JavaScriptFile:
    return _checked_file(path, source.encode())
