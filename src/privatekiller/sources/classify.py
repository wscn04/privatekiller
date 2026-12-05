"""Three-layer sensitivity classification.

Layer 1: field-name dictionary   -> variable names, property names, array keys
Layer 2: @sensitive annotation   -> docblock `@sensitive` or attribute `#[Sensitive]` on properties
Layer 3: sensitive class list    -> `new CreditCard(...)`, typed params `CreditCard $card`
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from tree_sitter import Node

from ..parser.php import PhpFile
from ..rules import Rules, ends_with_any

_CLASS_LIKE_NODE_TYPES = {"class_declaration", "trait_declaration", "enum_declaration", "anonymous_class"}
_PARAMETER_NODE_TYPES = {"simple_parameter", "property_promotion_parameter"}
_CONCATENATION_NODE_TYPES = ("encapsed_string", "binary_expression", "parenthesized_expression", "heredoc")
_REQUEST_CALL_TYPES = ("member_call_expression", "scoped_call_expression")


@dataclass(frozen=True)
class Sensitivity:
    label: str  # human-readable identifier that was flagged ("$cardNumber", "key 'cvv'")
    reason: str  # dictionary | annotation | class
    # self-masking methods of the value's type (`LogValue`): a logger that calls one sees a masked value
    masked_by: frozenset[str] = frozenset()


def _short_class_name(qualified_name: str) -> str:
    return qualified_name.lstrip("\\").split("\\")[-1]


class SourceClassifier:
    def __init__(self, rules: Rules, php: PhpFile):
        self.rules = rules
        self.php = php
        self._tag_pattern = re.compile(r"@" + re.escape(rules.annotation) + r"(?![\w\\])", re.IGNORECASE)
        self._annotated_properties = self._collect_annotated_properties()
        self._typed_parameters = self._collect_typed_parameters()
        self._local_classes = self._collect_local_classes()
        self._pass_through = {name.lower() for name in rules.pass_through}
        self._function_getters = {name.lower() for name in rules.function_getters}
        self._classifiers: dict[str, Callable[[Node], Sensitivity | None]] = {
            "variable_name": self._classify_variable,
            "member_access_expression": self._classify_member_access,
            "subscript_expression": self._classify_subscript,
            "object_creation_expression": self._classify_object_creation,
            "cast_expression": self._classify_cast,
            "function_call_expression": self._classify_call,
            **dict.fromkeys(_REQUEST_CALL_TYPES, self._classify_request_call),
            "array_creation_expression": self._classify_array,
            **dict.fromkeys(_CONCATENATION_NODE_TYPES, self._classify_concatenation),
        }

    # ---- public --------------------------------------------------------

    def identifier(self, name: str) -> Sensitivity | None:
        """Check a bare identifier (variable, property, key) against the dictionary."""
        return Sensitivity(name, "dictionary") if self.rules.dictionary.matches(name) else None

    def expression(self, node: Node) -> Sensitivity | None:
        """Classify an arbitrary expression node by dispatching on its node type."""
        classify = self._classifiers.get(node.type)
        return classify(node) if classify else None

    def logger_word(self, _call: Node) -> str | None:
        """PHP loggers are recognised by name only."""
        return None

    def assigned_value(self, value: Node, _position: int) -> Sensitivity | None:
        """PHP calls have a single result."""
        return self.expression(value)

    def assignment_order(self, _value: Node, position: int, _use: Node) -> tuple[int, ...]:
        """PHP assignments retain their source order."""
        return (position,)

    def projected_closure(self, _value: Node, _use: Node) -> Node | None:
        """PHP does not project immediate closure writes into its caller."""
        return None

    def closure_exits(self, _closure: Node) -> list[Node] | None:
        return None

    def variables(self, expression: Node) -> list[str]:
        """Variables the taint tracker follows backwards; PHP has no call-result narrowing yet."""
        return self.php.variables(expression)

    def assigned_variables(self, value: Node, _position: int) -> list[str]:
        return self.variables(value)

    def keeps_masking(self, _node: Node) -> bool:
        """PHP values carry no self-masking methods."""
        return False

    def binding_key(self, _name: str, _at: Node) -> tuple[int, int] | None:
        """A PHP variable is one per function: every assignment to the name is to the same variable."""
        return None

    def assigned_key(self, _name: str, _value: Node, _position: int) -> tuple[int, int] | None:
        return None

    def capture_point(self, _name: str, _use: Node) -> Node | None:
        """PHP closures receive outer variables through `use (...)`, as parameters."""
        return None

    def parameter_sources(self, _name: str, _use: Node) -> list[tuple[Node, int]]:
        return []

    def unordered_writes(self, _name: str, _use: Node, _before: int) -> list[tuple[Node, int]]:
        return []

    def ordered_writes(self, _function_node: Node) -> list[tuple[str, Node, int]]:
        return []

    # ---- per node type -------------------------------------------------

    def _classify_variable(self, node: Node) -> Sensitivity | None:
        name = self.php.text(node)
        if name in self.rules.superglobals:
            return Sensitivity(name, "accessor")
        declared_type = self._typed_parameters.get((self._function_id(node), name), "")
        if _short_class_name(declared_type) in self.rules.sensitive_types:
            return Sensitivity(name, "class")
        return self.identifier(name)

    def _classify_member_access(self, node: Node) -> Sensitivity | None:
        text = self.php.text(node)
        name_node = node.child_by_field_name("name")
        property_name = self.php.text(name_node) if name_node else ""
        receiver = node.child_by_field_name("object")
        owner = self._receiver_class(receiver) if receiver is not None else None
        if owner is not None and (owner.id, property_name) in self._annotated_properties:
            return Sensitivity(text, "annotation")
        hit = self.identifier(property_name)
        if hit:
            return Sensitivity(text, hit.reason)
        return self.expression(receiver) if receiver else None

    def _classify_subscript(self, node: Node) -> Sensitivity | None:
        """`$data['password']`: a sensitive key, otherwise whatever the base expression is."""
        for index_node in node.named_children[1:]:
            literal = self.php.string_literal(index_node)
            if literal is not None and self.identifier(literal):
                return Sensitivity(self.php.label_text(node), "dictionary")
        base = node.named_children[0] if node.named_children else None
        hit = self.expression(base) if base else None
        # `$_SERVER['REQUEST_URI']`: one harmless key of raw request data is not the whole of it.
        keys = [self.php.string_literal(index_node) for index_node in node.named_children[1:]]
        if hit is not None and hit.reason == "accessor" and keys and all(key is not None for key in keys):
            return None
        return hit

    def _classify_object_creation(self, node: Node) -> Sensitivity | None:
        class_name = self.php.constructed_class_name(node)
        if class_name and class_name in self.rules.sensitive_types:
            return Sensitivity(self.php.label_text(node), "class")
        return None

    def _classify_concatenation(self, node: Node) -> Sensitivity | None:
        return self._first_sensitive(part for part in self.php.concat_parts(node) if part is not node)

    def _classify_cast(self, node: Node) -> Sensitivity | None:
        return self.expression(node.named_children[-1]) if node.named_children else None

    def _classify_call(self, node: Node) -> Sensitivity | None:
        """Formatting, serialization and encodings keep their arguments' data (`rules.pass_through`).

        Arbitrary functions are not followed: they may redact or transform the value.
        """
        name = self.php.method_name(node).lower().lstrip("\\")
        arguments = self.php.arguments(node)
        if name == "compact":
            return self._compact(arguments)
        if name in self._function_getters:
            return self._named_by_literal(node, arguments)
        return self._first_sensitive(arguments) if name in self._pass_through else None

    def _compact(self, arguments: list[Node]) -> Sensitivity | None:
        """`compact('password')` builds an array keyed by variable names."""
        for argument in arguments:
            literal = self.php.string_literal(argument)
            if literal is not None and self.identifier(literal):
                return Sensitivity(f"compact('{literal}')", "dictionary")
        return None

    def _named_by_literal(self, call: Node, arguments: list[Node]) -> Sensitivity | None:
        """`getenv('DB_PASSWORD')`, `$request->input('password')`: the string argument names the value."""
        literal = self.php.string_literal(arguments[0]) if arguments else None
        if literal is not None and self.identifier(literal):
            return Sensitivity(self.php.label_text(call, arguments[0]), "dictionary")
        return None

    def _classify_request_call(self, node: Node) -> Sensitivity | None:
        """`$request->all()`, `$request->headers->all()`, `Request::input('password')`."""
        receiver = self.php.receiver(node)
        if receiver is None or not ends_with_any(receiver, self.rules.request_receivers):
            return None
        name = self.php.method_name(node)
        arguments = self.php.arguments(node)
        if arguments and name in self.rules.request_getters:
            literal = self.php.string_literal(arguments[0])
            if literal is None:
                return Sensitivity(self.php.label_text(node), "accessor")  # a dynamic key may select anything
            return self._named_by_literal(node, arguments)
        if name in self.rules.request_accessors:
            return Sensitivity(self.php.label_text(node), "accessor")
        return None

    def _classify_array(self, node: Node) -> Sensitivity | None:
        for key, value in self.php.pairs(node):
            literal = self.php.string_literal(key) if key is not None else None
            key_hit = self.identifier(literal) if literal is not None else None
            if key_hit:
                return Sensitivity(f"key '{literal}'", key_hit.reason)
            value_hit = self.expression(value)
            if value_hit:
                return value_hit
        return None

    def _first_sensitive(self, nodes: Iterable[Node]) -> Sensitivity | None:
        for node in nodes:
            hit = self.expression(node)
            if hit:
                return hit
        return None

    # ---- collection passes --------------------------------------------

    def _collect_annotated_properties(self) -> set[tuple[int, str]]:
        """(class node id, property name) for every property tagged @sensitive or #[Sensitive]."""
        annotated: set[tuple[int, str]] = set()
        for declaration in self.php.walk():
            if declaration.type != "property_declaration":
                continue
            owner = self._enclosing_class(declaration)
            if owner is None or not self._is_annotated(declaration):
                continue
            annotated.update((owner.id, name) for name in self._declared_property_names(declaration))
        return annotated

    def _is_annotated(self, declaration: Node) -> bool:
        return self._has_docblock_tag(declaration) or self._has_attribute(declaration)

    def _has_docblock_tag(self, declaration: Node) -> bool:
        """A `/** ... @sensitive ... */` docblock directly above the declaration."""
        previous = declaration.prev_sibling
        while previous is not None and previous.type in {"comment", "attribute_list"}:
            if previous.type == "comment":
                comment = self.php.text(previous).lower()
                if comment.startswith("/**") and self._tag_pattern.search(comment):
                    return True
            previous = previous.prev_sibling
        return False

    def _has_attribute(self, declaration: Node) -> bool:
        """A `#[Sensitive]` attribute attached to the declaration itself."""
        tag = self.rules.annotation.lower()
        for child in declaration.children:
            if child.type != "attribute_list":
                continue
            for attribute in self.php.walk(child):
                if attribute.type != "attribute" or not attribute.named_children:
                    continue
                if self.php.text(attribute.named_children[0]).lower() == tag:
                    return True
        return False

    def _declared_property_names(self, declaration: Node) -> list[str]:
        names: list[str] = []
        for element in declaration.named_children:
            if element.type != "property_element":
                continue
            variable = element.child_by_field_name("name") or (
                element.named_children[0] if element.named_children else None
            )
            if variable is not None:
                names.append(self.php.text(variable).lstrip("$"))
        return names

    def _collect_typed_parameters(self) -> dict[tuple[int, str], str]:
        """Declared type per (function id, parameter name). Assignments are handled by taint tracing."""
        typed: dict[tuple[int, str], str] = {}
        for parameter in self.php.walk():
            if parameter.type not in _PARAMETER_NODE_TYPES:
                continue
            type_node = parameter.child_by_field_name("type")
            name_node = parameter.child_by_field_name("name")
            if type_node is not None and name_node is not None:
                typed[(self._function_id(parameter), self.php.text(name_node))] = self.php.text(
                    type_node
                ).lstrip("?")
        return typed

    def _collect_local_classes(self) -> dict[str, list[Node]]:
        """Fully qualified name -> class declarations in this file."""
        classes: dict[str, list[Node]] = {}
        for candidate in self.php.walk():
            if candidate.type != "class_declaration":
                continue
            name_node = candidate.child_by_field_name("name")
            if name_node is None:
                continue
            qualified = "\\".join(filter(None, [self._namespace(candidate), self.php.text(name_node)]))
            classes.setdefault(qualified, []).append(candidate)
        return classes

    # ---- scope helpers ------------------------------------------------

    def _function_id(self, node: Node) -> int:
        owner = self.php.enclosing_function(node)
        return owner.id if owner is not None else 0

    @staticmethod
    def _enclosing_class(node: Node) -> Node | None:
        current = node.parent
        while current is not None:
            if current.type in _CLASS_LIKE_NODE_TYPES:
                return current
            current = current.parent
        return None

    def _namespace(self, node: Node) -> str:
        current = node.parent
        while current is not None:
            if current.type == "namespace_definition":
                name_node = current.child_by_field_name("name")
                return self.php.text(name_node) if name_node is not None else ""
            current = current.parent
        # Unbraced `namespace Foo;` applies to everything that follows it at file level.
        namespace = ""
        for sibling in self.php.root.named_children:
            if sibling.start_byte >= node.start_byte:
                break
            if sibling.type == "namespace_definition" and sibling.child_by_field_name("body") is None:
                name_node = sibling.child_by_field_name("name")
                namespace = self.php.text(name_node) if name_node is not None else ""
        return namespace

    def _receiver_class(self, receiver: Node) -> Node | None:
        if receiver.type != "variable_name":
            return None
        name = self.php.text(receiver)
        if name == "$this":
            return self._enclosing_class(receiver)
        declared_type = self._typed_parameters.get((self._function_id(receiver), name))
        if not declared_type:
            return None
        if declared_type.startswith("\\"):
            qualified = declared_type.lstrip("\\")
        else:
            qualified = "\\".join(filter(None, [self._namespace(receiver), declared_type]))
        # Only resolve explicit local declarations, never guess from a property name.
        matches = self._local_classes.get(qualified, [])
        return matches[0] if len(matches) == 1 else None
