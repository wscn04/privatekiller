"""Per-function data-flow summaries for inter-procedural Go analysis.

A summary records, for one function or method declared in the scanned repository:

- which parameters reach a log sink inside it (`func logValue(v string) { log.Print(v) }`), so a
  call passing sensitive data is reported at the call site;
- which parameters its result is derived from (`func describe(v string) string { return "v=" + v }`),
  so the call keeps its argument's sensitivity;
- whether it returns sensitive data by itself (`func bearer(r) string { return r.Header.Get(...) }`).

Summaries are computed by the analyzer (`build_summaries`) and resolved here the same way the type
index resolves types: `F(x)` in the file's own package (its directory), `pkg.F(x)` in every
directory whose package is named `pkg` (any of them that logs or returns a parameter counts), and
`obj.M(x)` only when a single method named `M` exists in the repository. A closure held in a local
variable (`logf := func(...) {...}`) is resolved by its position in its file.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from tree_sitter import Node

from ..parser.go import GoFile
from .classify import Sensitivity

PARAMETER_REASON = "parameter"
PARAMETER_LABEL_PREFIX = "param#"


@dataclass(frozen=True)
class SinkParameter:
    index: int
    sink: str  # the innermost sink reached, e.g. "std-log.Print"; stable across summary rounds
    severity: str
    via: str = ""  # the called helper when reported at a call site, e.g. "logValue"

    @property
    def label(self) -> str:
        return f"{self.via}->{self.sink}" if self.via else self.sink


@dataclass(frozen=True)
class ReturnedValue:
    """What result `position` of a function carries: some of its parameters, or a source of its own."""

    position: int
    parameters: frozenset[int] = frozenset()
    source: Sensitivity | None = None


@dataclass(frozen=True)
class FunctionSummary:
    sink_parameters: tuple[SinkParameter, ...] = ()
    returned: tuple[ReturnedValue, ...] = ()
    variadic_from: int | None = None  # index of a trailing `...T` parameter

    def is_empty(self) -> bool:
        return not (self.sink_parameters or self.returned)

    def returned_at(self, position: int) -> ReturnedValue | None:
        return next((value for value in self.returned if value.position == position), None)

    def returns_parameters(self) -> bool:
        return any(value.parameters for value in self.returned)

    def covers(self, parameter: int, argument: int) -> bool:
        """Argument `argument` binds to `parameter`; a variadic parameter takes every later argument."""
        if argument == parameter:
            return True
        return self.variadic_from is not None and parameter == self.variadic_from and argument > parameter


@dataclass
class GoSummaries:
    # (package, function name) -> directory -> summary; functions without any flow are left out
    functions: dict[tuple[str, str], dict[str, FunctionSummary]] = field(default_factory=dict)
    # method name -> "directory:package.Receiver" -> summary; every method is kept, so a name shared
    # by several receiver types is recognised as ambiguous and never resolved
    methods: dict[str, dict[str, FunctionSummary]] = field(default_factory=dict)
    # (file, byte offset of the literal, variable) -> summary of a closure held in a local variable
    closures: dict[tuple[str, int, str], FunctionSummary] = field(default_factory=dict)

    @classmethod
    def merged(cls, parts: Iterable[GoSummaries]) -> GoSummaries:
        combined = cls()
        for part in parts:
            for key, homes in part.functions.items():
                combined.functions.setdefault(key, {}).update(homes)
            combined.closures.update(part.closures)
            for name, owners in part.methods.items():
                combined.methods.setdefault(name, {}).update(owners)
        return combined

    def changed_names(self, other: GoSummaries) -> set[str]:
        """Function and method names whose resolved summary differs between the two sets."""
        changed = {
            key[1]
            for key in self.functions.keys() | other.functions.keys()
            if self.functions.get(key) != other.functions.get(key)
        }
        changed.update(
            key[2]
            for key in self.closures.keys() | other.closures.keys()
            if self.closures.get(key) != other.closures.get(key)
        )
        changed.update(
            name
            for name in self.methods.keys() | other.methods.keys()
            if self._resolved_method(name) != other._resolved_method(name)
        )
        return changed

    def _resolved_method(self, name: str) -> FunctionSummary | None:
        """What a call `obj.name(...)` resolves to; an empty summary and no summary behave the same."""
        owners = self.methods.get(name, {})
        if len(owners) != 1:
            return None
        summary = next(iter(owners.values()))
        return None if summary.is_empty() else summary

    def lookup(self, go: GoFile, call: Node) -> list[FunctionSummary]:
        """The summaries of every function `call` may reach: one, or one per same-named package for
        `pkg.F(x)`; each keeps its own parameters, so callers check every candidate."""
        name = go.method_name(call)
        kind = go.call_kind(call)
        literal = go.bound_literal(call) if kind == "function" else None
        if literal is not None:
            found = self.closures.get(closure_key(go, literal, name))
        elif kind == "function":
            found = self.functions.get((go.package_name, name), {}).get(summary_home(go))
        elif kind == "package":
            receiver = go.receiver(call) or ""
            return list(self.functions.get((go.import_packages.get(receiver, receiver), name), {}).values())
        else:
            found = self._resolved_method(name) if kind == "method" else None
        return [found] if found is not None else []


@dataclass
class FlowContext:
    """What the classifier knows beyond one file: repository summaries and, during the summary
    pass, which identifiers are parameters of their declaration ((declaration id, name) -> index)."""

    summaries: GoSummaries
    parameters: dict[tuple[int, str], int] | None = None


def summary_home(go: GoFile) -> str:
    """The directory of a file's package, the same for the summary pass and the scan."""
    return str(go.resolved_path.parent)


def closure_key(go: GoFile, literal: Node, name: str) -> tuple[str, int, str]:
    """The same for the summary pass and the scan, also when they parse a file separately."""
    return str(go.resolved_path), literal.start_byte, name


def parameter_label(index: int, scope: Node) -> str:
    """Parameter `index` of the declaration or named closure `scope`: a closure can use both its own
    parameters and those of the function around it."""
    return f"{PARAMETER_LABEL_PREFIX}{index}@{scope.id}"


def parameter_indices(label: str, scope: Node) -> set[int]:
    """`param#1@7`, `detail <- param#1@7` or `param#0@7 param#2@9` -> the indices that belong to `scope`."""
    indices: set[int] = set()
    suffix = f"@{scope.id}"
    for word in label.split():
        if not (word.startswith(PARAMETER_LABEL_PREFIX) and word.endswith(suffix)):
            continue
        index = word[len(PARAMETER_LABEL_PREFIX) : -len(suffix)]
        if index.isdigit():
            indices.add(int(index))
    return indices
