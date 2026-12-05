"""Inline suppression: `// privatekiller-ignore: <reason>` on the flagged line or the line above.

A suppression without a reason is invalid and produces its own finding (PK900)
so the developer is forced to justify the exception.
"""

from __future__ import annotations

import re
from dataclasses import replace

from .findings import RULE_SUPPRESSION_WITHOUT_REASON, Finding

MARKER = "privatekiller-ignore"
_PATTERN = re.compile(rf"(?://|#|/\*)\s*{MARKER}\s*(?::\s*(?P<reason>.*?))?\s*(?:\*/)?\s*$")


def apply_suppressions(findings: list[Finding], source_lines: dict[str, list[str]]) -> list[Finding]:
    kept: list[Finding] = []
    for finding in findings:
        directive = _directive_at(source_lines.get(finding.file, []), finding.line)
        if directive is None:
            kept.append(finding)
            continue
        reason = (directive.group("reason") or "").strip()
        if not reason:
            kept.append(
                replace(
                    finding,
                    reason="suppression-without-reason",
                    severity="medium",
                    rule_id=RULE_SUPPRESSION_WITHOUT_REASON,
                )
            )
        # A suppression with a reason drops the finding.
    return kept


def _directive_at(lines: list[str], line_number: int) -> re.Match[str] | None:
    for candidate in (line_number, line_number - 1):
        if 1 <= candidate <= len(lines):
            match = _PATTERN.search(lines[candidate - 1])
            if match:
                return match
    return None
