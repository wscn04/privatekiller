"""Finding data model, rule identifiers and stable fingerprinting."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field

RULE_SENSITIVE_FLOW = "PK001"  # sensitive data may reach a logging sink
RULE_SUPPRESSION_WITHOUT_REASON = "PK900"  # `privatekiller-ignore` without a justification
RULE_PARSE_FAILURE = "PK901"  # the file could not be parsed, so the scan is incomplete

SEVERITY_ORDER = ("low", "medium", "high")  # sink severities, least serious first

PARSE_FAILURE_MESSAGE = "Parse failed; this file was not analyzed and the scan is incomplete"


@dataclass
class Finding:
    file: str
    line: int  # 1-based
    column: int  # 1-based
    sink: str  # e.g. "monolog.info", "php.var_dump"
    source: str  # what was flagged, e.g. "$cardNumber", "key 'password'"
    reason: str  # which detection layer fired: dictionary / annotation / class
    flow: str  # direct / context-key / taint-1 / taint-2
    function: str = ""  # enclosing function or method name, "" at top level
    log_text: str = ""  # the first string literal of the call: the fixed text its log line carries
    severity: str = "high"
    rule_id: str = RULE_SENSITIVE_FLOW
    tags: list[str] = field(default_factory=list)

    @classmethod
    def parse_failure(cls, path: str, line: int, column: int) -> Finding:
        """Diagnostic emitted when a file cannot be parsed; never hidden by a baseline."""
        return cls(
            file=path,
            line=line,
            column=column,
            sink="parser",
            source="source parser",
            reason="parse-error",
            flow="incomplete",
            severity="medium",
            rule_id=RULE_PARSE_FAILURE,
        )

    @property
    def fingerprint(self) -> str:
        """Stable id that survives line shifts: path + sink + source + function."""
        raw = "|".join([self.file, self.sink, self.source, self.function, self.flow])
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def message(self) -> str:
        if self.rule_id == RULE_PARSE_FAILURE:
            return PARSE_FAILURE_MESSAGE
        return f"{self.source} ({self.reason}) reaches log sink {self.sink} via {self.flow}"

    def to_dict(self) -> dict:
        serialized = asdict(self)
        serialized["fingerprint"] = self.fingerprint
        serialized["message"] = self.message()
        return serialized
