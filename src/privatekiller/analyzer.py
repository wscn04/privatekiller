"""Core analysis: sinks x sources x data flow -> findings.

Flow kinds:
  direct       sensitive expression passed straight into a sink argument
  context-key  sensitive key or value inside the log context array / map literal
  taint-N      sensitive value assigned to a local variable N hops before reaching the sink

The analyzer is language-neutral: everything syntax-specific comes from the parsed file
(`PhpFile` / `GoFile`) and from the language's source classifier.
"""

from __future__ import annotations

from dataclasses import replace

from tree_sitter import Node

from .findings import Finding
from .parser import SourceFile
from .parser.go import GoFile
from .rules import Rules, SinkRule
from .sources.classify import Sensitivity, SourceClassifier
from .sources.dictionary import names_a_derived_attribute
from .sources.go_classify import GoSourceClassifier
from .sources.go_summaries import (
    PARAMETER_REASON,
    FlowContext,
    FunctionSummary,
    GoSummaries,
    ReturnedValue,
    SinkParameter,
    closure_key,
    parameter_indices,
    parameter_label,
    summary_home,
)
from .sources.go_types import GoTypeIndex
from .sources.javascript_classify import JavaScriptSourceClassifier

MAX_HOPS = 4  # plain copies, pass-through calls and container writes each count as one hop
SUMMARY_ROUNDS = 10  # helpers calling helpers: each round resolves one more level of the call chain


class Analyzer:
    def __init__(self, rules: Rules, type_index: GoTypeIndex | None = None):
        self.rules = rules
        self.type_index = type_index
        self._context: FlowContext | None = None

    def analyze(self, source: SourceFile) -> list[Finding]:
        return _FileScan(source, self.rules, self.type_index, self._flow_context(source)).findings()

    def _flow_context(self, source: SourceFile) -> FlowContext | None:
        """Summaries of every function in the type index, computed once per analyzer."""
        if source.language != "go" or self.type_index is None:
            return None
        if self._context is None:
            self._context = FlowContext(build_summaries(self.rules, self.type_index))
        return self._context


def build_summaries(rules: Rules, type_index: GoTypeIndex) -> GoSummaries:
    """Iterate until no summary changes, so a helper that calls a logging helper is summarised too.

    After the first round only files that call a function whose summary changed are scanned again.
    """
    summaries = GoSummaries()
    contributions: dict[int, GoSummaries] = {}
    called = {id(go): {go.method_name(call) for call in go.calls()} for go in type_index.files}
    pending = list(type_index.files)
    for _ in range(SUMMARY_ROUNDS):
        for go in pending:
            contribution = GoSummaries()
            _SummaryScan(go, rules, type_index, summaries).collect(contribution)
            contributions[id(go)] = contribution
        updated = GoSummaries.merged(contributions.values())
        changed = summaries.changed_names(updated)
        summaries = updated
        if not changed:
            break
        pending = [go for go in type_index.files if called[id(go)] & changed]
    return summaries


class _FileScan:
    """Analysis state for one parsed file: the classifier, the taint tracker and the sink rules."""

    def __init__(
        self, source: SourceFile, rules: Rules, type_index: GoTypeIndex | None, context: FlowContext | None
    ):
        self.source = source
        self.rules = rules
        self.context = context
        # Overlays (profiles, --rules-dir) are loaded last; they name the sink when several rules hit.
        self.sinks = list(reversed(rules.sinks_for(source.language)))
        self.classifier = self._make_classifier(type_index)
        self.taint = TaintTracker(source, self.classifier)
        self._reported: set[tuple[int, str]] = set()
        self._logger_words: dict[int, str | None] = {}  # call node id -> the classifier's evidence

    def _make_classifier(self, type_index: GoTypeIndex | None):
        if self.source.language == "go":
            index = type_index or GoTypeIndex(self.rules)
            return GoSourceClassifier(self.rules, self.source, index, self.context)
        if self.source.language == "javascript":
            return JavaScriptSourceClassifier(self.rules, self.source)
        return SourceClassifier(self.rules, self.source)

    def findings(self) -> list[Finding]:
        findings = [finding for call in self.source.calls() for finding in self._sink_call_findings(call)]
        findings.extend(self._error_construction_findings())
        return findings

    # ---- sinks --------------------------------------------------------

    def _sink_call_findings(self, call: Node) -> list[Finding]:
        """Every matching rule contributes; a wrapper profile and the generic rule may both apply."""
        findings: list[Finding] = []
        arguments = self.source.arguments(call)
        rules = self._matching_sinks(call)
        honored = self._honored_methods(call, rules) if rules else set()
        for rule in rules:
            sink = SinkParameter(0, f"{rule.id}.{self.source.method_name(call)}", rule.severity)
            for argument, role in zip(arguments, self._argument_roles(rule, arguments), strict=True):
                for hit, flow in self._argument_hits(role, argument, call):
                    if not hit.masked_by & honored:
                        self._report(findings, (call, argument), sink, hit, flow)
        findings.extend(self._summarised_sink_findings(call, arguments))
        return findings

    def _summarised_sink_findings(self, call: Node, arguments: list[Node]) -> list[Finding]:
        """`logValue(password)` where `logValue` logs its parameter: reported where the data enters."""
        if not isinstance(self.classifier, GoSourceClassifier):
            return []
        findings: list[Finding] = []
        callee = self.source.method_name(call)
        # Several functions the call may reach (same-named packages): any of them that logs counts.
        for summary in self.classifier.summaries_of(call):
            for parameter in summary.sink_parameters:
                sink = SinkParameter(parameter.index, parameter.sink, parameter.severity, via=callee)
                for position, argument in enumerate(arguments):
                    if not summary.covers(parameter.index, position):
                        continue
                    for hit, flow in self._value_hits(argument, call):
                        self._report(findings, (call, argument), sink, hit, flow)
        return findings

    def _report(
        self,
        findings: list[Finding],
        site: tuple[Node, Node],
        sink: SinkParameter,
        hit: Sensitivity,
        flow: str,
    ) -> None:
        call, argument = site
        key = (argument.start_byte, hit.label)
        if key in self._reported:
            return
        self._reported.add(key)
        self._record(call, sink, hit)
        findings.append(replace(self._finding(call, argument, sink.label, hit, flow), severity=sink.severity))

    def _record(self, call: Node, sink: SinkParameter, hit: Sensitivity) -> None:
        """Hook for the summary pass; a normal scan only reports."""

    def _error_construction_findings(self) -> list[Finding]:
        """PHP `new SomeException("... $card ...")`: the message ends up in a log sooner or later."""
        findings: list[Finding] = []
        for node, class_name, message in self.source.error_constructions():
            hit, flow = self._trace_expression(message, node)
            if hit:
                findings.append(self._finding(node, message, f"exception.{class_name}", hit, flow))
        return findings

    def _matching_sinks(self, call: Node) -> list[SinkRule]:
        """Rules by name and receiver words; when the logger's type is known (`slog *logrus.Logger`),
        the rules for that type, if any, decide how the arguments are read."""
        name = self.source.method_name(call)
        kind = self.source.call_kind(call)
        named = [rule for rule in self.sinks if name in rule.names and rule.kind == kind]
        if not named:
            return []  # no log call by its name: the receiver is not looked at
        receivers = self._receiver_words(call, kind)
        matching: list[SinkRule] = []
        for rule in named:
            if kind != "function" and not any(rule.matches_receiver(receiver) for receiver in receivers):
                continue
            if self._writes_to_log(rule, call):
                matching.append(rule)
        evidence = self._logger_word(call) if kind == "method" else None
        typed = [rule for rule in matching if evidence is not None and rule.matches_receiver(evidence)]
        return typed or matching

    def _honored_methods(self, call: Node, rules: list[SinkRule]) -> set[str]:
        """The self-masking methods the logger of `call` calls on a direct value; builders decide for
        the values they wrap. A method call needs the logger's type (`l *slog.Logger`) and only rules
        for that type count: a name finds log calls, it is no evidence of how they encode. A package
        call (`slog.Info`) is resolved through the import."""
        kind = self.source.call_kind(call)
        evidence = self._logger_word(call) if kind == "method" else None
        if kind == "method" and evidence is None:
            return set()
        words = [evidence] if evidence else self._receiver_words(call, kind)
        return {
            method
            for rule in rules
            if evidence is None or rule.matches_receiver(evidence)
            for method in rule.honored_methods(words)
        }

    def _receiver_words(self, call: Node, kind: str | None) -> list[str]:
        """The receiver's name, plus the logger kind its type or origin shows (`z *zap.SugaredLogger`)."""
        receiver = self.source.receiver(call)
        words = [receiver] if receiver is not None else []
        evidence = self._logger_word(call) if kind == "method" else None
        return [*words, evidence] if evidence else words

    def _logger_word(self, call: Node) -> str | None:
        """The classifier's evidence of the logger a method call is made on, read once per call."""
        if call.id not in self._logger_words:
            self._logger_words[call.id] = self.classifier.logger_word(call)
        return self._logger_words[call.id]

    def _writes_to_log(self, rule: SinkRule, call: Node) -> bool:
        if rule.writer_arg is None:
            return True
        arguments = self.source.arguments(call)
        if rule.writer_arg >= len(arguments):
            return False
        return rule.matches_writer(self.source.text(arguments[rule.writer_arg]))

    def _argument_roles(self, rule: SinkRule, arguments: list[Node]) -> list[str | None]:
        """Roles per argument; an Attr builder in the pairs takes one slot, so alternation restarts."""
        roles = [rule.argument_role(index) for index in range(len(arguments))]
        if rule.pairs_from is None:
            return roles
        expecting_key = True
        for index in range(rule.pairs_from, len(arguments)):
            if roles[index] not in {"pair-key", "value"}:
                continue
            if self._is_field_constructor(arguments[index]):
                roles[index] = "attr"
                continue
            roles[index] = "pair-key" if expecting_key else "value"
            expecting_key = not expecting_key
        return roles

    # ---- arguments ----------------------------------------------------

    def _argument_hits(self, role: str | None, argument: Node, call: Node) -> list[tuple[Sensitivity, str]]:
        if role is None:
            return []
        if role == "context":
            if self.source.is_pair_literal(argument):
                return self._pair_literal_hits(argument, call)
            return self._value_hits(argument, call)  # zap `With(zap.String(...))`: builders, not a literal
        if role in {"key", "pair-key"}:
            key_hit = self._sensitive_key(argument)
            return [(key_hit, "context-key")] if key_hit else self._value_in_key_slot(argument, call)
        if role in {"value", "attr"}:
            return self._value_hits(argument, call)
        hit, flow = self._trace_expression(argument, call)
        return [(hit, flow)] if hit else []

    def _value_in_key_slot(self, argument: Node, call: Node) -> list[tuple[Sensitivity, str]]:
        """Whatever a key slot holds is written: a value without a key (`slog.Info("event", value)`)
        as `!BADKEY`, a sugared zap logger's among its ignored pairs, and a key variable's content
        as the key itself."""
        hit, flow = self._trace_expression(argument, call)
        return [(hit, flow)] if hit is not None else []

    def _value_hits(self, argument: Node, call: Node) -> list[tuple[Sensitivity, str]]:
        """A logged value; `zap.String("key", value)`-style builders are split into key and value."""
        if self._is_field_constructor(argument):
            return self._field_constructor_hits(argument, call)
        hit, flow = self._trace_expression(argument, call)
        return [(hit, flow)] if hit else []

    def _is_sanitizer_call(self, node: Node) -> bool:
        return node.type in self.source.call_node_types and self.rules.is_sanitizer(
            self.source.method_name(node)
        )

    def _is_field_constructor(self, argument: Node) -> bool:
        return (
            argument.type in self.source.call_node_types
            and self.source.call_kind(argument) == "package"
            and self.source.method_name(argument) in self.rules.field_constructors
        )

    def _field_constructor_hits(self, constructor: Node, call: Node) -> list[tuple[Sensitivity, str]]:
        arguments = self.source.arguments(constructor)
        if not arguments:
            return []
        if self._qualified_builder(constructor) in self.rules.group_constructors:
            return self._group_hits(constructor, arguments[1:], call)
        key_hit = self._sensitive_key(arguments[0]) if len(arguments) > 1 else None
        if key_hit:
            return [(key_hit, "context-key")]
        hit, flow = self._trace_expression(arguments[-1], call)
        if hit is None or hit.masked_by & set(self._builder_masking(constructor)):
            return []
        # The builder decided how the value is encoded; the logger around it does not mask it again.
        return [(replace(hit, masked_by=frozenset()), "context-key" if flow == "direct" else flow)]

    def _group_hits(self, group: Node, fields: list[Node], call: Node) -> list[tuple[Sensitivity, str]]:
        """`slog.Group("g", attrs...)`, `zap.Dict("g", fields...)`: every field, each with its own
        builder; slog also takes `"key", value` pairs, whose values follow the group's masking."""
        hits: list[tuple[Sensitivity, str]] = []
        for field_node in fields:
            if self._is_field_constructor(field_node):
                hits.extend(self._field_constructor_hits(field_node, call))
                continue
            key_hit = self._sensitive_key(field_node) if self.source.string_literal(field_node) else None
            hit, flow = (key_hit, "context-key") if key_hit else self._trace_expression(field_node, call)
            if hit is not None and not hit.masked_by & set(self._builder_masking(group)):
                hits.append(
                    (replace(hit, masked_by=frozenset()), "context-key" if flow == "direct" else flow)
                )
        return hits

    def _qualified_builder(self, constructor: Node) -> str:
        return f"{self.source.receiver(constructor)}.{self.source.method_name(constructor)}"

    def _builder_masking(self, constructor: Node) -> list[str]:
        """`zap.Object` -> [MarshalLogObject]: the self-masking methods a field builder encodes through."""
        return self.rules.masking_constructors.get(self._qualified_builder(constructor), [])

    def _pair_literal_hits(self, literal: Node, call: Node) -> list[tuple[Sensitivity, str]]:
        hits: list[tuple[Sensitivity, str]] = []
        for key, value in self.source.pairs(literal):
            key_hit = self._sensitive_key(key) if key is not None else None
            if key_hit:
                hits.append((key_hit, "context-key"))
                continue
            hit, flow = self._trace_expression(value, call)
            if hit:
                hits.append((hit, "context-key" if flow == "direct" else flow))
        return hits

    def _sensitive_key(self, key: Node) -> Sensitivity | None:
        name = self.source.key_name(key)
        if name is None:
            return None
        hit = self.classifier.identifier(name)
        return Sensitivity(f"key '{name}'", hit.reason) if hit else None

    def _trace_expression(self, expression: Node, at: Node) -> tuple[Sensitivity | None, str]:
        """Direct classification first, then backward taint tracing from `at`."""
        if self._is_sanitizer_call(expression):
            return None, ""  # the sanitizer's own arguments are not followed
        hit = self.classifier.expression(expression)
        if hit:
            return hit, "direct"
        return self.taint.trace(expression, at)

    def _finding(self, call: Node, argument: Node, sink: str, hit: Sensitivity, flow: str) -> Finding:
        row, column = argument.start_point
        return Finding(
            file=self.source.path,
            line=row + 1,
            column=column + 1,
            sink=sink,
            source=hit.label,
            reason=hit.reason,
            flow=flow,
            function=self.source.function_name(call),
            log_text=self._fixed_text(call),
        )

    def _fixed_text(self, call: Node) -> str:
        """The first string literal the call is given, which Datadog can search the log line for."""
        literals = (self.source.string_literal(argument) for argument in self.source.arguments(call))
        return next((text for text in literals if text), "")


class _SummaryScan(_FileScan):
    """Summary pass over one Go file: every parameter counts as sensitive, and flows that start at
    a parameter are recorded per declaration instead of reported."""

    def __init__(self, source: GoFile, rules: Rules, type_index: GoTypeIndex, summaries: GoSummaries):
        self.parameters: dict[tuple[int, str], int] = {}
        self.variadic: dict[int, int | None] = {}
        # parameters that are sensitive by name or type: reported inside the function already
        self.intrinsic: set[tuple[int, int]] = set()
        for declaration in source.declarations():
            names, self.variadic[declaration.id] = source.parameters(declaration)
            written = source.parameter_types(declaration)
            self.intrinsic.update(
                (declaration.id, index)
                for index, name in enumerate(names)
                if rules.dictionary.matches(name)
                or type_index.is_sensitive_at(
                    source, written.get(name, ""), declaration, declaration.start_byte
                )
            )
            self.parameters.update(
                ((declaration.id, name), index) for index, name in enumerate(names) if name
            )
        super().__init__(source, rules, type_index, FlowContext(summaries, self.parameters))
        self.sink_parameters: dict[int, dict[int, SinkParameter]] = {}

    def _trace_expression(self, expression: Node, at: Node) -> tuple[Sensitivity | None, str]:
        """A parameter flow names every parameter the expression derives from, not only the first,
        each with the declaration or named closure it belongs to."""
        hit, flow = super()._trace_expression(expression, at)
        if hit is None or hit.reason != PARAMETER_REASON:
            return hit, flow
        scopes = self.source.declaration_scopes(at)
        reached = {
            (position, index)
            for position, scope in enumerate(scopes)
            for index in parameter_indices(hit.label, scope)
        }
        for name in self.taint.reachable(expression, at):
            owner = next(
                (position for position, scope in enumerate(scopes) if (scope.id, name) in self.parameters),
                None,
            )
            if owner is not None:
                reached.add((owner, self.parameters[(scopes[owner].id, name)]))
        label = " ".join(parameter_label(index, scopes[position]) for position, index in sorted(reached))
        return Sensitivity(label, PARAMETER_REASON), flow

    def _record(self, call: Node, sink: SinkParameter, hit: Sensitivity) -> None:
        if hit.reason != PARAMETER_REASON:
            return
        for scope in self.source.declaration_scopes(call):
            recorded = self.sink_parameters.setdefault(scope.id, {})
            for index in parameter_indices(hit.label, scope):
                if (scope.id, index) not in self.intrinsic:
                    recorded.setdefault(index, SinkParameter(index, sink.sink, sink.severity))

    def collect(self, summaries: GoSummaries) -> None:
        self.findings()  # fills sink_parameters through _record
        for name, literal in self.source.bound_literals():
            summary = self._summary(literal)
            if not summary.is_empty():
                summaries.closures[closure_key(self.source, literal, name)] = summary
        for declaration in self.source.declarations():
            name_node = declaration.child_by_field_name("name")
            if name_node is None:
                continue
            summary = self._summary(declaration)
            name = self.source.text(name_node)
            if declaration.type == "method_declaration":
                receiver = declaration.child_by_field_name("receiver")
                receiver_type = self.source.receiver_type(receiver) if receiver is not None else ""
                owner = f"{summary_home(self.source)}:{self.source.package_name}.{receiver_type}"
                summaries.methods.setdefault(name, {})[owner] = summary
            elif not summary.is_empty():
                homes = summaries.functions.setdefault((self.source.package_name, name), {})
                homes[summary_home(self.source)] = summary

    def _summary(self, declaration: Node) -> FunctionSummary:
        parameters: dict[int, set[int]] = {}
        sources: dict[int, Sensitivity] = {}
        for statement, position, expression in self.source.returned_expressions(declaration):
            hit, _ = self._trace_expression(expression, statement)
            if hit is not None and hit.reason == PARAMETER_REASON:
                parameters.setdefault(position, set()).update(parameter_indices(hit.label, declaration))
            elif hit is not None:
                sources.setdefault(position, hit)
        returned = tuple(
            ReturnedValue(position, frozenset(parameters.get(position, set())), sources.get(position))
            for position in sorted(parameters.keys() | sources.keys())
        )
        sinks = self.sink_parameters.get(declaration.id, {})
        return FunctionSummary(
            sink_parameters=tuple(sinks[index] for index in sorted(sinks)),
            returned=returned,
            variadic_from=self.variadic.get(declaration.id),
        )


class TaintTracker:
    """Backward tracing: does `expression` derive from a sensitive value within MAX_HOPS? Within the
    function, and from a closure into the function around it for the variables it captures."""

    def __init__(self, source: SourceFile, classifier: SourceClassifier | GoSourceClassifier):
        self.source = source
        self.classifier = classifier
        # function id -> [(variable, assigned value, byte offset)]
        self._assignments: dict[int, list[tuple[str, Node, int]]] = {}
        self._closure_effects: dict[tuple[int, str], tuple[list[tuple[Node, int]], bool]] = {}

    def trace(self, expression: Node, at: Node) -> tuple[Sensitivity | None, str]:
        # The flag: every step so far is a plain copy, so a source's masking still applies at the use;
        # a step through a call or an operator (`fmt.Sprintf("%+v", value)`) logs the value in full.
        copied = self.classifier.keeps_masking(expression)
        frontier = [(variable, 0, at.start_byte, at, copied) for variable in self._followed(expression)]
        visited: set[tuple[str, int, bool]] = set()
        found: tuple[Sensitivity, str] | None = None
        while frontier:
            variable, depth, before, use, copied = frontier.pop(0)
            if (variable, before, copied) in visited or depth >= MAX_HOPS:
                continue
            visited.add((variable, before, copied))
            sources, captured_at = self._sources(variable, before, use)
            if captured_at is not None:
                frontier.append((variable, depth, captured_at.start_byte, captured_at, copied))
            # Resolve the assigned value at assignment time, not at the later sink.
            for value, assigned_at in sources:
                hit = self.classifier.assigned_value(value, self.source.result_position(variable, value))
                if hit:
                    hit = hit if copied else replace(hit, masked_by=frozenset())
                    found = _merge_paths(
                        found, (replace(hit, label=f"{variable} <- {hit.label}"), f"taint-{depth + 1}")
                    )
                    if not found[0].masked_by:
                        return found
                    continue
                is_copy = copied and self.classifier.keeps_masking(value)
                frontier.extend(
                    (inner, depth + 1, assigned_at, value, is_copy)
                    for inner in self._followed(value, self.source.result_position(variable, value))
                )
                if self.source.is_append(value):
                    # Appending safe text does not remove earlier sensitive content.
                    frontier.append((variable, depth + 1, assigned_at, value, False))
        return found if found else (None, "")

    def reachable(self, expression: Node, at: Node) -> set[str]:
        """Every variable `expression` may derive from within MAX_HOPS (used by the summary pass)."""
        frontier = [(variable, 0, at.start_byte, at) for variable in self.classifier.variables(expression)]
        visited: set[tuple[str, int]] = set()
        names: set[str] = set()
        while frontier:
            variable, depth, before, use = frontier.pop(0)
            if (variable, before) in visited or depth > MAX_HOPS:
                continue
            visited.add((variable, before))
            names.add(variable)
            sources, captured_at = self._sources(variable, before, use)
            if captured_at is not None:
                frontier.append((variable, depth, captured_at.start_byte, captured_at))
            for value, assigned_at in sources:
                frontier.extend(
                    (inner, depth + 1, assigned_at, value)
                    for inner in self.classifier.assigned_variables(
                        value, self.source.result_position(variable, value)
                    )
                )
                if self.source.is_append(value):
                    frontier.append((variable, depth + 1, assigned_at, value))
        return names

    def _followed(self, expression: Node, position: int | None = None) -> list[str]:
        """Variables to trace back; `domain`, `mxHost` name a part of whatever they came from. With
        `position`, `expression` is an assigned value and the variables it carries to that target."""
        names = (
            self.classifier.variables(expression)
            if position is None
            else self.classifier.assigned_variables(expression, position)
        )
        return [name for name in names if not names_a_derived_attribute(name)]

    def _assignments_around(self, at: Node) -> list[tuple[str, Node, int]]:
        function_node = self.source.enclosing_function(at)
        function_id = function_node.id if function_node is not None else 0
        if function_id not in self._assignments:
            scope = function_node if function_node is not None else self.source.root
            # Closures that run where they stand assign in order with the function's own statements.
            self._assignments[function_id] = [
                *self.source.assignments(scope),
                *self.classifier.ordered_writes(scope),
            ]
        return self._assignments[function_id]

    def _sources(self, variable: str, before: int, use: Node) -> tuple[list[tuple[Node, int]], Node | None]:
        """The assignments whose value may reach `use`, and the closure through which `use` reads a
        variable of the function around it when no assignment in its own function settles it: the
        trace continues there. Writes that may run in any order (from closures, or after the closure
        that reads them is created) are added without settling anything."""
        reaching, is_settled = self._reaching_assignments(
            self._assignments_around(use), variable, before, use
        )
        if not is_settled:
            reaching += self.classifier.parameter_sources(variable, use)
        reaching += self.classifier.unordered_writes(variable, use, before)
        return reaching, None if is_settled else self.classifier.capture_point(variable, use)

    def _reaching_assignments(
        self,
        assignments: list[tuple[str, Node, int]],
        variable: str,
        before: int,
        use: Node,
        *,
        binding_at: Node | None = None,
    ) -> tuple[list[tuple[Node, int]], bool]:
        """Writes reaching a use, with each synchronous call's normal-return paths joined once."""
        reaching: list[tuple[Node, int]] = []
        visited: set[int] = set()
        for position, value in self._ordered_candidates(
            assignments, variable, before, use, binding_at=binding_at
        ):
            closure = self.classifier.projected_closure(value, use)
            if closure is None:
                sources, covers = [(value, position)], self.source.covers(value, use)
            else:
                if closure.id in visited:
                    continue
                visited.add(closure.id)
                sources, is_settled = self._closure_sources(variable, closure)
                covers = is_settled and self.source.covers(closure, use)
            reaching.extend(sources)
            if covers:
                return reaching, True
        return reaching, False

    def _closure_sources(self, variable: str, closure: Node) -> tuple[list[tuple[Node, int]], bool]:
        key = (closure.id, variable)
        if key not in self._closure_effects:
            self._closure_effects[key] = self._join_closure_exits(variable, closure)
        return self._closure_effects[key]

    def _join_closure_exits(self, variable: str, closure: Node) -> tuple[list[tuple[Node, int]], bool]:
        """A call overwrites an incoming value only when every normal exit assigns it."""
        exits = self.classifier.closure_exits(closure)
        body = closure.child_by_field_name("body")
        if body is None:
            return [], False
        assignments = self._assignments_around(body)
        if exits is None:
            candidates = self._ordered_candidates(
                assignments, variable, body.end_byte + 1, body, binding_at=closure
            )
            return [(value, position) for position, value in candidates], False
        sources: dict[tuple[int, int], tuple[Node, int]] = {}
        is_settled = bool(exits)
        for point in exits:
            reaching, settled = self._reaching_assignments(
                assignments, variable, point.end_byte + 1, point, binding_at=closure
            )
            sources.update(((value.id, position), (value, position)) for value, position in reaching)
            is_settled = is_settled and settled
        return list(sources.values()), is_settled

    def _ordered_candidates(
        self,
        assignments: list[tuple[str, Node, int]],
        variable: str,
        before: int,
        use: Node,
        *,
        binding_at: Node | None = None,
    ) -> list[tuple[int, Node]]:
        """Lexical write positions in execution order, restricted to one declaration. `binding_at`
        fixes a captured binding while `use` supplies the return point's order and branch context."""
        target = self.classifier.binding_key(variable, binding_at if binding_at is not None else use)
        earlier = sorted(
            (
                (order, position, value)
                for name, value, position in assignments
                if name == variable
                and self.classifier.assigned_key(variable, value, position) == target
                and (order := self.classifier.assignment_order(value, position, use)) < (before,)
            ),
            key=lambda entry: entry[0],
            reverse=True,
        )
        return [(position, value) for _, position, value in earlier]


def _merge_paths(
    found: tuple[Sensitivity, str] | None, hit: tuple[Sensitivity, str]
) -> tuple[Sensitivity, str]:
    """Several sensitive values may reach a use: it is masked only for the methods that every one of
    them has, so a single unmasked path (`value = password` before `if safe { value = r }`) reports."""
    if found is None:
        return hit
    return replace(found[0], masked_by=found[0].masked_by & hit[0].masked_by), found[1]
