"""Sensitivity classification for Go expressions.

Layer 1: dictionary           -> identifiers, struct fields, map keys, json tags, getter arguments
Layer 2: marker comment       -> `// privatekiller:sensitive` above a struct field or type
Layer 3: sensitive types      -> listed types, or structs whose fields hit layers 1-2 (GoTypeIndex)
Plus accessors of raw request data (`r.Body`, `r.Header`, `r.Cookies()`) and pass-through
functions (`fmt.Sprintf`, `string(...)`, `io.ReadAll`) that keep their argument's data.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace

from tree_sitter import Node

from ..parser.go import RANGE_KEY_POSITION, Binding, GoFile, qualified_type, strip_type
from ..rules import Rules
from .classify import Sensitivity
from .go_summaries import PARAMETER_REASON, FlowContext, FunctionSummary, parameter_label
from .go_types import GoTypeIndex, ReturnType

_CONVERSION_FUNCTIONS = {"string"}
# A slice or an array encodes each element; a builder that calls the elements' method says so with
# this prefix (`[]MarshalLogObject` for zap.Objects). Maps and channels have neither.
SEQUENCE_TYPE_PREFIXES = ("[", "...")
CONTAINER_TYPE_PREFIXES = ("map[", "chan", "<-chan")
ELEMENT_MASKING_PREFIX = "[]"
_REQUEST_TYPE = "Request"
_LOGGER_EVIDENCE_DEPTH = 6  # assignments and chains followed back when looking for a logger
_DIRECT_READ_TYPES = {
    "call_expression",
    "selector_expression",
    "index_expression",
    "type_assertion_expression",
}


class GoSourceClassifier:
    def __init__(self, rules: Rules, go: GoFile, type_index: GoTypeIndex, context: FlowContext | None = None):
        self.rules = rules
        self.go = go
        self.types = type_index
        self.context = context
        self._classifiers: dict[str, Callable[[Node], Sensitivity | None]] = {
            "identifier": self._classify_identifier,
            "selector_expression": self._classify_selector,
            "call_expression": self._classify_call,
            "type_conversion_expression": self._classify_conversion,
            "composite_literal": self._classify_composite,
            "unary_expression": self._classify_unary,
            "parenthesized_expression": self._classify_parenthesized,
            "binary_expression": self._classify_concatenation,
            "index_expression": self._classify_index,
            "slice_expression": self._classify_conversion,
            "variadic_argument": self._classify_parenthesized,
            "type_assertion_expression": self._classify_conversion,
        }

    # ---- public --------------------------------------------------------

    def identifier(self, name: str) -> Sensitivity | None:
        """Check a bare name (variable, field, key, tag) against the dictionary."""
        return Sensitivity(name, "dictionary") if self.rules.dictionary.matches(name) else None

    def expression(self, node: Node) -> Sensitivity | None:
        classify = self._classifiers.get(node.type)
        hit = classify(node) if classify else None
        return hit if hit is None or self.keeps_masking(node) else _without_masking(hit)

    def binding_key(self, name: str, at: Node) -> tuple[int, int] | None:
        """Which declaration of `name` code at `at` reads: an inner `var value string` is another
        variable than the outer `value := password`. None for one declared outside the function."""
        binding = self.go.binding(name, at)
        return binding.key if binding is not None else None

    def assigned_key(self, name: str, value: Node, position: int) -> tuple[int, int] | None:
        """Which declaration the assignment of `value` to `name` in the statement at `position`
        writes: `value := value` a new one, `value, count := value, 1` the earlier `value`."""
        binding = self.go.assigned_binding(name, value, position)
        return binding.key if binding is not None else None

    def assignment_order(self, value: Node, position: int, use: Node) -> tuple[int, ...]:
        """Execution order at `use`, apart from the original position used to resolve bindings."""
        return self.go.assignment_order(value, position, use)

    def projected_closure(self, value: Node, use: Node) -> Node | None:
        return self.go.projected_closure(value, use)

    def closure_exits(self, closure: Node) -> list[Node] | None:
        return self.go.closure_exits(closure)

    def capture_point(self, name: str, use: Node) -> Node | None:
        """The closure around `use` when `name` there is a variable of a function around it (Go
        closures capture by reference): its value comes from that function."""
        function_node = self.go.enclosing_function(use)
        binding = self.go.binding(name, use)
        if function_node is None or function_node.type != "func_literal" or binding is None:
            return None
        return function_node if binding.owner is None or binding.owner.id != function_node.id else None

    def parameter_sources(self, name: str, use: Node) -> list[tuple[Node, int]]:
        """Parameters copy actual arguments evaluated in the caller, before the closure body runs."""
        return [(argument, argument.start_byte) for argument in self.go.parameter_arguments(name, use)]

    def ordered_writes(self, function_node: Node) -> list[tuple[str, Node, int]]:
        """Writes to captured variables in immediate closures, at their original positions: reads
        of local sources and assignment destinations still resolve within the closure."""
        writes: list[tuple[str, Node, int]] = []
        for closure in self.go.nested_closures(function_node):
            if not self.go.runs_in_place(closure, function_node):
                continue
            writes.extend(
                (name, value, position)
                for name, value, position in self.go.assignments(closure)
                if self.assigned_key(name, value, position) == self.binding_key(name, closure)
            )
        return writes

    def unordered_writes(self, name: str, use: Node, before: int) -> list[tuple[Node, int]]:
        """Writes to the variable `use` reads that may come before it in any order: assignments in
        closures created before `use` (they may have run), and, where `use` is a closure capturing
        the variable, every other closure's assignments and the function's own after the closure is
        created (it may run later)."""
        binding = self.go.binding(name, use)
        if binding is None:
            return []
        function_node = self.go.enclosing_function(use) or self.go.root
        is_capture = use.type == "func_literal"
        writes: list[tuple[Node, int]] = []
        for closure in self.go.nested_closures(function_node):
            inside_use = use.start_byte <= closure.start_byte and closure.end_byte <= use.end_byte
            if inside_use or (closure.start_byte >= before and not is_capture):
                continue
            if self.go.runs_in_place(closure, function_node) and closure.start_byte < use.start_byte:
                continue  # ordered with the function's own assignments (`ordered_writes`)
            writes.extend(self._writes_to(name, binding, self.go.assignments(closure)))
        if is_capture:
            later = [entry for entry in self.go.assignments(function_node) if entry[2] > use.end_byte]
            writes.extend(self._writes_to(name, binding, later))
        return writes

    def _writes_to(
        self, name: str, binding: Binding, assignments: list[tuple[str, Node, int]]
    ) -> list[tuple[Node, int]]:
        return [
            (value, position)
            for variable, value, position in assignments
            if variable == name and self.assigned_key(variable, value, position) == binding.key
        ]

    def keeps_masking(self, node: Node) -> bool:
        """Masking is evidence about one variable's own type: whatever is built from it (a literal, a
        call result, a formatted string) is logged in full."""
        return node.type == "identifier" and not self.go.is_closure_argument(node)

    def assigned_variables(self, value: Node, position: int) -> list[str]:
        """The variables an assigned value carries; a map literal's range key, those of its keys."""
        if position == RANGE_KEY_POSITION:
            return [name for key in self.go.map_keys(value) for name in self.variables(key)]
        return self.variables(value)

    def variables(self, expression: Node) -> list[str]:
        """Variables the taint tracker follows backwards; only pass-through calls forward their arguments."""
        return self.go.variables(expression, self._is_pass_through_call)

    def assigned_value(self, value: Node, position: int) -> Sensitivity | None:
        """`status, body, err := f()`: judge the result the variable received, not the whole call;
        `for k := range map[string]int{password: 1}`: the keys, not the values."""
        if position == RANGE_KEY_POSITION:
            hit = self._first_sensitive(self.go.map_keys(value))
            return _without_masking(hit) if hit else None
        summaries = self.summaries_of(value) if value.type == "call_expression" else []
        if position == 0 or not summaries or self.rules.is_sanitizer(self.go.method_name(value)):
            return self.expression(value)
        hit = self._summarised_result(value, summaries, self.go.arguments(value), position)
        return _without_masking(hit) if hit else None

    def logger_word(self, call: Node) -> str | None:
        """The receiver word of the logger `call` is made on, from evidence rather than its name:
        `lg := zap.NewExample()`, `z *zap.SugaredLogger`, `s.l` with `l *zap.Logger`."""
        function = self.go.callee(call)
        operand = function.child_by_field_name("operand") if function is not None else None
        return self._logger_evidence(operand, _LOGGER_EVIDENCE_DEPTH) if operand is not None else None

    def _logger_evidence(self, node: Node, depth: int) -> str | None:
        """Walk down a call chain to its root, stopping at a logger constructor or conversion."""
        while node.type == "call_expression" and depth > 0:
            word = self._constructed_logger(node)
            if word is not None:
                return word
            function = node.child_by_field_name("function")
            operand = function.child_by_field_name("operand") if function is not None else None
            if function is None or function.type != "selector_expression" or operand is None:
                return None
            node, depth = operand, depth - 1
        if node.type == "identifier" and depth > 0:
            return self._identifier_logger(node, depth)
        if node.type == "selector_expression":
            return self._field_logger(node)
        return None

    def _constructed_logger(self, call: Node) -> str | None:
        name = self.go.method_name(call)
        if self.go.call_kind(call) == "method":
            return self.rules.logger_conversions.get(name)
        package = self.go.receiver(call) if self.go.call_kind(call) == "package" else None
        qualified = self.rules.logger_constructors.get(f"{package}.{name}") if package else None
        return qualified or self.rules.logger_constructors.get(name)

    def _identifier_logger(self, identifier: Node, depth: int) -> str | None:
        name = self.go.text(identifier)
        binding = self.go.binding(name, identifier)
        if name in self.go.import_packages and binding is None:
            return None
        if binding is not None and binding.written:
            return self._logger_type(self.go, qualified_type(binding.written))
        value = self._last_value(name, identifier)
        return self._logger_evidence(value, depth - 1) if value is not None else None

    def _field_logger(self, selector: Node) -> str | None:
        """`s.l` where `s` is a struct of this repository whose field `l` is a logger."""
        operand = selector.child_by_field_name("operand")
        field_node = selector.child_by_field_name("field")
        if operand is None or field_node is None or operand.type != "identifier":
            return None
        words = {
            self._logger_type(declaring, qualified_type(field_type))
            for declaring, field_type in self._field_types(operand, self.go.text(field_node))
        }
        return words.pop() if len(words) == 1 else None  # every candidate holder must agree

    def _logger_type(self, go: GoFile, type_text: str) -> str | None:
        """`zap.Logger` -> `zap`; the qualifier is read through the import aliases of `go`, the file
        that writes the type."""
        qualifier, _, short = type_text.rpartition(".")
        package = go.import_packages.get(qualifier, qualifier)
        return self.rules.logger_types.get(f"{package}.{short}" if package else short)

    def _is_pass_through_call(self, call: Node) -> bool:
        name = self.go.method_name(call)
        if self.rules.is_sanitizer(name):
            return False
        if name in self.rules.pass_through or name in _CONVERSION_FUNCTIONS:
            return True
        return any(summary.returns_parameters() for summary in self.summaries_of(call))

    def summaries_of(self, call: Node) -> list[FunctionSummary]:
        """The repository summaries of every function a call may reach (`pkg.F` in each same-named
        package). A method called on a value whose type is an external one (`k.p.CreateIdentity`
        on a library persister) never takes a repository method's summary, even when the method
        name is unique in the repository."""
        if self.context is None:
            return []
        if self.go.call_kind(call) == "method" and self._has_external_receiver(call):
            return []
        return self.context.summaries.lookup(self.go, call)

    def _has_external_receiver(self, call: Node) -> bool:
        function = self.go.callee(call)
        operand = function.child_by_field_name("operand") if function is not None else None
        receiver_type = self._receiver_type(operand) if operand is not None else None
        return receiver_type is not None and not self.types.declares(receiver_type)

    def _receiver_type(self, operand: Node) -> str | None:
        """The declared type of `x` or of the struct field `x.f`, when it can be read."""
        if operand.type == "identifier":
            binding = self.go.binding(self.go.text(operand), operand)
            return binding.written if binding is not None and binding.written else None
        inner = operand.child_by_field_name("operand") if operand.type == "selector_expression" else None
        field_node = operand.child_by_field_name("field") if operand.type == "selector_expression" else None
        if inner is None or field_node is None or inner.type != "identifier":
            return None
        found = self._field_types(inner, self.go.text(field_node))
        return found[0][1] if found else None

    def _field_types(self, owner: Node, field_name: str) -> list[tuple[GoFile, str]]:
        """`s.l`: the type of field `l` in each struct the written type of `s` may denote, with the
        file that writes it."""
        binding = self.go.binding(self.go.text(owner), owner)
        if binding is None or not binding.written:
            return []
        return self.types.field_types_at(self.go, binding.written, owner, binding.position, field_name)

    # ---- per node type -------------------------------------------------

    def _classify_identifier(self, node: Node) -> Sensitivity | None:
        name = self.go.text(node)
        binding = self.go.binding(name, node)
        if name in self.go.import_packages and binding is None:
            return None
        parameter = self._assumed_parameter(node, name)
        if parameter is not None:
            return Sensitivity(parameter_label(*parameter), PARAMETER_REASON)
        hit = self.identifier(name)
        if hit:
            return hit
        return self._classify_bound(node, name, binding) if binding is not None else None

    def _classify_bound(self, node: Node, name: str, binding: Binding) -> Sensitivity | None:
        """The declaration visible here decides, its type read where it is written; a type inferred
        from a call result (`x := load()`) makes a value sensitive but is no evidence of masking."""
        if binding.written:
            if not self.types.is_sensitive_at(self.go, binding.written, node, binding.position):
                return None
            return Sensitivity(name, "type", self._masking_of(node, binding))
        if any(result.is_sensitive(self.types) for result in self._inferred_types(binding)):
            return Sensitivity(name, "type")
        return None

    def _inferred_types(self, binding: Binding) -> list[ReturnType]:
        """The result types a declaration `x := f()` may take, read where each function declares it."""
        value = binding.value
        if value is None or value.type != "call_expression":
            return []
        return self.types.return_types_of_call(self.go, value)

    def _assumed_parameter(self, node: Node, name: str) -> tuple[int, Node] | None:
        """Summary pass only: the parameter `name` refers to, as (index, declaration or closure);
        a closure's own parameter hides one of the same name around it."""
        if self.context is None or self.context.parameters is None:
            return None
        for scope in self.go.declaration_scopes(node):
            index = self.context.parameters.get((scope.id, name))
            if index is not None:
                return index, scope
        return None

    def _masking_of(self, node: Node, binding: Binding) -> frozenset[str]:
        """Masking on evidence only: the binding visible here must have its type written in the code
        (`r Record`, `var r *Record`, `r := Record{}`), not inferred from a call, and a method
        declared on `*T` counts for a pointer only. A slice has element-wise masking
        (`[]LogValue`), a map or a channel none."""
        written = binding.written
        if not written or written.startswith(CONTAINER_TYPE_PREFIXES):
            return frozenset()
        if not written.startswith(SEQUENCE_TYPE_PREFIXES):
            return self._methods_of(written, node, binding.position)
        element = written[written.index("]") + 1 :] if "]" in written else written.removeprefix("...")
        methods = self._methods_of(element, node, binding.position)
        return frozenset(ELEMENT_MASKING_PREFIX + method for method in methods)

    def _methods_of(self, written: str, node: Node, position: int) -> frozenset[str]:
        """The masking methods of the declaration the written type denotes where it is written."""
        pointer = written.startswith("*")
        return self.types.masking_at(self.go, written, node, position, through_pointer=pointer)

    def _classify_selector(self, node: Node) -> Sensitivity | None:
        """`record.Email` by field name, `r.Body` by accessor list; the receiver itself is not followed."""
        field_node = node.child_by_field_name("field")
        if field_node is None:
            return None
        field_name = self.go.text(field_node)
        if self.identifier(field_name):
            return Sensitivity(self.go.label_text(node), "dictionary")
        if field_name in self.rules.accessors:
            return Sensitivity(self.go.label_text(node), "accessor")
        if field_name in self.rules.request_fields and self._is_request(node.child_by_field_name("operand")):
            return Sensitivity(self.go.label_text(node), "accessor")
        return self._field_of_raw_data(node)

    def _is_request(self, operand: Node | None) -> bool:
        """`r` declared as *http.Request, or a `.Request` field such as gin's `c.Request`."""
        if operand is None:
            return False
        if operand.type == "selector_expression":
            field_node = operand.child_by_field_name("field")
            return field_node is not None and self.go.text(field_node) == _REQUEST_TYPE
        if operand.type != "identifier":
            return False
        binding = self.go.binding(self.go.text(operand), operand)
        if binding is None:
            return False
        if binding.written:
            return strip_type(binding.written) == _REQUEST_TYPE
        return any(strip_type(result.type_text) == _REQUEST_TYPE for result in self._inferred_types(binding))

    def _field_of_raw_data(self, selector: Node) -> Sensitivity | None:
        """`cookie.Value` after `cookie, _ := r.Cookie("session")`: a field of raw request data."""
        operand = selector.child_by_field_name("operand")
        if operand is None or operand.type != "identifier":
            return None
        value = self._last_value(self.go.text(operand), operand)
        # Only an object read directly from the request: not a struct literal with one such field,
        # and not the result of a repository helper, which usually decodes a response.
        if value is None or value.type not in _DIRECT_READ_TYPES:
            return None
        if value.type == "call_expression" and self.summaries_of(value):
            return None
        hit = self.expression(value)
        if hit is None or hit.reason != "accessor":
            return None
        return Sensitivity(self.go.label_text(selector), "accessor")

    def _last_value(self, name: str, at: Node) -> Node | None:
        """The value last assigned to the `name` visible at `at` that is complete before it, from a
        closure in the function around it; `x = f(x.a)` is skipped."""
        scope = self.go.enclosing_function(at) or self.go.root
        # Only assignments to the variable `at` sees: an inner `logger := ...` is another variable.
        target = self.binding_key(name, at)
        earlier = [
            (position, value)
            for variable, value, position in self.go.assignments(scope)
            if variable == name
            and value.end_byte <= at.start_byte
            and self.assigned_key(name, value, position) == target
        ]
        if earlier:
            return max(earlier, key=lambda entry: entry[0])[1]
        captured_at = self.capture_point(name, at)  # a closure's variable of the function around it
        return self._last_value(name, captured_at) if captured_at is not None else None

    def _classify_call(self, node: Node) -> Sensitivity | None:
        name = self.go.method_name(node)
        arguments = self.go.arguments(node)
        if self.rules.is_sanitizer(name):
            return None
        if name in self.rules.field_constructors and self.go.call_kind(node) == "package":
            return self._field_constructor(node, arguments)
        summaries = [summary for summary in self.summaries_of(node) if not summary.is_empty()]
        if summaries:
            return self._summarised_result(node, summaries, arguments)
        if name in self.rules.pass_through or name in _CONVERSION_FUNCTIONS:
            return self._first_sensitive([*arguments, *self.go.method_operand(node)])
        return self._raw_data_call(node, name, arguments)

    def _raw_data_call(self, node: Node, name: str, arguments: list[Node]) -> Sensitivity | None:
        """Calls that read raw request or process data: dumps, getters and accessors."""
        if name in self.rules.source_functions and self.go.call_kind(node) == "package":
            return Sensitivity(self.go.label_text(node), "accessor")
        # `r.URL.Query()` is the whole query; `c.Query("page")` is a getter with a harmless key.
        if name in self.rules.getters and arguments:
            return self._getter_call(node, arguments)
        if name in self.rules.accessors and self.go.call_kind(node) == "method":
            return Sensitivity(self.go.label_text(node), "accessor")
        return None

    def _getter_call(self, call: Node, arguments: list[Node]) -> Sensitivity | None:
        """A literal key names the value; a dynamic key on an accessor may select any of its entries."""
        hit = self._getter_hit(call, arguments)
        if hit:
            return hit
        if self.go.string_literal(arguments[0]) is None and self._accessor_receiver(call):
            return Sensitivity(self.go.label_text(call), "accessor")
        return None

    def _summarised_result(
        self, call: Node, summaries: list[FunctionSummary], arguments: list[Node], position: int = 0
    ) -> Sensitivity | None:
        """Result `position` of whichever function the call reaches, when one of them returns a
        source of its own or one of its arguments."""
        for summary in summaries:
            hit = self._returned_hit(call, summary, arguments, position)
            if hit:
                return hit
        return None

    def _returned_hit(
        self, call: Node, summary: FunctionSummary, arguments: list[Node], position: int
    ) -> Sensitivity | None:
        returned = summary.returned_at(position)
        if returned is None:
            return None
        if returned.source is not None:
            function = call.child_by_field_name("function")
            label = f"{self.go.label_text(function)}()" if function is not None else returned.source.label
            return Sensitivity(label, returned.source.reason)
        carried = [
            argument
            for index, argument in enumerate(arguments)
            if any(summary.covers(parameter, index) for parameter in returned.parameters)
        ]
        return self._first_sensitive(carried)

    def _field_constructor(self, builder: Node, arguments: list[Node]) -> Sensitivity | None:
        """`zap.String("password", v)` built ahead of the log call: the key names the value, and the
        builder decides whether a value's self-masking method is used (`zap.Object` yes, `zap.Reflect` no)."""
        key = self.go.string_literal(arguments[0]) if len(arguments) > 1 else None
        if key is not None and self.identifier(key):
            return Sensitivity(f"key '{key}'", "dictionary")
        qualified = f"{self.go.receiver(builder)}.{self.go.method_name(builder)}"
        masking = set(self.rules.masking_constructors.get(qualified, []))
        for value in arguments[1:] or arguments:
            hit = self.expression(value)
            if hit and not hit.masked_by & masking:
                return hit
        return None

    def _accessor_receiver(self, call: Node) -> bool:
        function = self.go.callee(call)
        if function is None or function.type != "selector_expression":
            return False
        receiver = function.child_by_field_name("operand")
        hit = self.expression(receiver) if receiver is not None else None
        return hit is not None and hit.reason == "accessor"

    def _getter_hit(self, call: Node, arguments: list[Node]) -> Sensitivity | None:
        """`r.Header.Get("Authorization")`, `c.Query("token")`: the string argument names the value."""
        for argument in arguments:
            literal = self.go.string_literal(argument)
            if literal is not None and self.identifier(literal):
                return Sensitivity(self.go.label_text(call, argument), "dictionary")
        return None

    def _classify_conversion(self, node: Node) -> Sensitivity | None:
        operand = node.child_by_field_name("operand")
        return self.expression(operand) if operand is not None else None

    def _classify_composite(self, node: Node) -> Sensitivity | None:
        for key, value in self.go.pairs(node):
            key_name = self.go.key_name(key) if key is not None else None
            if key_name is not None and self.identifier(key_name):
                return Sensitivity(f"key '{key_name}'", "dictionary")
            hit = self.expression(value)
            if hit:
                return hit
        return None

    def _classify_unary(self, node: Node) -> Sensitivity | None:
        operator = node.child_by_field_name("operator")
        if operator is not None and self.go.text(operator) == "!":
            return None
        operand = node.child_by_field_name("operand")
        return self.expression(operand) if operand is not None else None

    def _classify_parenthesized(self, node: Node) -> Sensitivity | None:
        return self.expression(node.named_children[0]) if node.named_children else None

    def _classify_concatenation(self, node: Node) -> Sensitivity | None:
        return self._first_sensitive(part for part in self.go.concat_parts(node) if part is not node)

    def _classify_index(self, node: Node) -> Sensitivity | None:
        """`form["password"]`: the literal index names the value; `passwords[0]` inherits the collection."""
        index = node.child_by_field_name("index")
        literal = self.go.string_literal(index) if index is not None else None
        if literal is not None and self.identifier(literal):
            return Sensitivity(self.go.label_text(node), "dictionary")
        operand = node.child_by_field_name("operand")
        hit = self.expression(operand) if operand is not None else None
        # `r.Header["X-Request-Id"]`: one key of an accessor map is not the whole map.
        if hit is None or (literal is not None and hit.reason == "accessor"):
            return None
        return Sensitivity(self.go.label_text(node), hit.reason)

    def _first_sensitive(self, nodes: Iterable[Node]) -> Sensitivity | None:
        for node in nodes:
            hit = self.expression(node)
            if hit:
                return hit
        return None


def _without_masking(hit: Sensitivity) -> Sensitivity:
    return replace(hit, masked_by=frozenset()) if hit.masked_by else hit
