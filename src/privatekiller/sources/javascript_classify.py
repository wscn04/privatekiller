"""Sensitivity of TypeScript and JavaScript expressions.

Names are matched against the dictionary (`password`, `user.email`, `{ phone }`, `data["token"]`);
raw request data (`req.body`, `req.headers`) is sensitive as a whole; calls are followed only when
their result keeps their data (`JSON.stringify`, `email.trim()`, `users.map(u => u.email)`).
"""

from __future__ import annotations

from collections.abc import Callable

from tree_sitter import Node

from ..parser.javascript import PATTERN_ELEMENT_TYPES, JavaScriptFile
from ..rules import Rules, ends_with_any
from .classify import Sensitivity, SourceClassifier
from .dictionary import names_a_derived_attribute

# Expressions that hold the value of the expression inside them.
UNWRAPPED_TYPES = {
    "parenthesized_expression",
    "await_expression",
    "as_expression",
    "satisfies_expression",
    "non_null_expression",
    "type_assertion",
    "spread_element",
}
# Properties that describe a value without holding it: `password.length`.
DESCRIPTIVE_PROPERTIES = {"length", "size"}
# `a || b`, `a ?? b`, `a && b` evaluate to one of their operands.
OPERAND_OPERATORS = {"||", "??", "&&"}
CONCATENATION_OPERATOR = "+"


class JavaScriptSourceClassifier(SourceClassifier):
    """The PHP classifier's flow defaults with TypeScript/JavaScript node types. Its constructor is
    not called: it collects PHP declarations (docblocks, typed parameters) this language lacks."""

    def __init__(self, rules: Rules, script: JavaScriptFile):
        self.rules = rules
        self.script = script
        self._pass_through = set(rules.script_pass_through)
        self._pass_through_methods = set(rules.script_pass_through_methods)
        self._getters = set(rules.script_getters)
        self._classifiers: dict[str, Callable[[Node], Sensitivity | None]] = {
            "identifier": self._classify_identifier,
            "shorthand_property_identifier": self._classify_identifier,
            "member_expression": self._classify_member,
            "subscript_expression": self._classify_subscript,
            "call_expression": self._classify_call,
            "object": self._classify_object,
            "array": self._classify_array,
            "template_string": self._classify_concatenation,
            "binary_expression": self._classify_binary,
            "ternary_expression": self._classify_ternary,
            "arrow_function": self._classify_arrow,
            **dict.fromkeys(UNWRAPPED_TYPES, self._classify_inner),
            **dict.fromkeys(PATTERN_ELEMENT_TYPES, self._classify_destructured),
        }

    # ---- data flow ------------------------------------------------------

    def variables(self, expression: Node) -> list[str]:
        """Variables the taint tracker follows backwards; only pass-through calls forward their data."""
        return self.script.variables(expression, lambda call: self._passed_through(call) is not None)

    def assigned_variables(self, value: Node, _position: int) -> list[str]:
        """A destructured name holds one property, not the whole object it was taken from."""
        return [] if value.type in PATTERN_ELEMENT_TYPES else self.variables(value)

    def capture_point(self, name: str, use: Node) -> Node | None:
        """A function reads a variable it does not declare from the code around it: the trace goes
        on before the function, in the function or module that holds it."""
        function_node = self.script.enclosing_function(use)
        if function_node is None or self.script.declares(function_node, name):
            return None
        return function_node

    # ---- per node type -------------------------------------------------

    def _classify_identifier(self, node: Node) -> Sensitivity | None:
        return self.identifier(self.script.text(node))

    def _classify_member(self, node: Node) -> Sensitivity | None:
        """`user.email` by its property name, `req.body` as raw request data, otherwise whatever
        the object is; `password.length` and `email.domain` describe the value without holding it."""
        property_node = node.child_by_field_name("property")
        receiver = node.child_by_field_name("object")
        property_name = self.script.text(property_node) if property_node is not None else ""
        if property_name in DESCRIPTIVE_PROPERTIES or names_a_derived_attribute(property_name):
            return None
        hit = self.identifier(property_name)
        if hit:
            return Sensitivity(self.script.label_text(node), hit.reason)
        if receiver is None:
            return None
        if self._is_request_data(self.script.text(receiver), property_name):
            return Sensitivity(self.script.label_text(node), "accessor")
        return self.expression(receiver)

    def _is_request_data(self, receiver: str, property_name: str) -> bool:
        return property_name in self.rules.script_request_properties and ends_with_any(
            receiver, self.rules.script_request_objects
        )

    def _classify_subscript(self, node: Node) -> Sensitivity | None:
        """`data["password"]`: a sensitive key, otherwise whatever the object is."""
        index = node.child_by_field_name("index")
        literal = self.script.string_literal(index) if index is not None else None
        if literal is not None and self.identifier(literal):
            return Sensitivity(self.script.label_text(node, index), "dictionary")
        base = node.child_by_field_name("object")
        return self.expression(base) if base is not None else None

    def _classify_call(self, node: Node) -> Sensitivity | None:
        """`JSON.stringify(value)` and `email.trim()` keep the data; `req.get("authorization")` names
        it. Other calls are not followed: they may mask or transform the value."""
        kept = self._passed_through(node)
        if kept is not None:
            return self._first_sensitive(kept)
        arguments = self.script.arguments(node)
        if self.script.method_name(node) in self._getters and arguments:
            literal = self.script.string_literal(arguments[0])
            if literal is not None and self.identifier(literal):
                return Sensitivity(self.script.label_text(node, arguments[0]), "dictionary")
        return None

    def _passed_through(self, call: Node) -> list[Node] | None:
        """The values a call's result keeps: the arguments of `JSON.stringify(value)`, the object and
        arguments of `email.concat(suffix)`; None when the call is not followed."""
        method = self.script.method_name(call)
        if self.rules.is_sanitizer(method):
            return None
        arguments = self.script.arguments(call)
        if self.script.qualified_name(call) in self._pass_through or (
            self.script.call_kind(call) == "function" and method in self._pass_through
        ):
            return arguments
        receiver = self.script.receiver_node(call)
        if receiver is not None and method in self._pass_through_methods:
            return [receiver, *arguments]
        return None

    def _classify_object(self, node: Node) -> Sensitivity | None:
        for key, value in self.script.pairs(node):
            name = self.script.key_name(key) if key is not None else None
            if name is not None and self.identifier(name):
                return Sensitivity(f"key '{name}'", "dictionary")
            hit = self.expression(value)
            if hit:
                return hit
        return None

    def _classify_array(self, node: Node) -> Sensitivity | None:
        return self._first_sensitive(node.named_children)

    def _classify_concatenation(self, node: Node) -> Sensitivity | None:
        return self._first_sensitive(part for part in self.script.concat_parts(node) if part is not node)

    def _classify_binary(self, node: Node) -> Sensitivity | None:
        """`"a" + token` and `token ?? ""` hold the operand's data; comparisons and arithmetic do not."""
        operator = node.child_by_field_name("operator")
        text = self.script.text(operator) if operator is not None else ""
        if text == CONCATENATION_OPERATOR:
            return self._classify_concatenation(node)
        if text in OPERAND_OPERATORS:
            return self._first_sensitive(
                operand
                for operand in (node.child_by_field_name("left"), node.child_by_field_name("right"))
                if operand is not None
            )
        return None

    def _classify_ternary(self, node: Node) -> Sensitivity | None:
        branches = (node.child_by_field_name("consequence"), node.child_by_field_name("alternative"))
        return self._first_sensitive(branch for branch in branches if branch is not None)

    def _classify_inner(self, node: Node) -> Sensitivity | None:
        """`(value)`, `await value`, `value as T`, `value!`, `<T>value`, `...value`."""
        inner = (
            node.named_children[-1 if node.type == "type_assertion" else 0] if node.named_children else None
        )
        return self.expression(inner) if inner is not None else None

    def _classify_arrow(self, node: Node) -> Sensitivity | None:
        """`user => user.email`, as passed to `map`: the expression it returns."""
        body = node.child_by_field_name("body")
        return self.expression(body) if body is not None and body.type != "statement_block" else None

    def _classify_destructured(self, node: Node) -> Sensitivity | None:
        """`const { password: pw } = form` reads `form.password`; `const { body } = req` reads raw
        request data."""
        key, source = self.script.destructured(node)
        source_text = self.script.text(source) if source is not None else ""
        label = f"{source_text}.{key}" if source_text else key
        hit = self.identifier(key)
        if hit:
            return Sensitivity(label, hit.reason)
        if source_text and self._is_request_data(source_text, key):
            return Sensitivity(label, "accessor")
        return None
