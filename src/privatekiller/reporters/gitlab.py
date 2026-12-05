"""GitLab Code Quality report (artifacts:reports:codequality). Shows inline on the MR diff."""

from __future__ import annotations

import json

from ..findings import Finding

_SEVERITY = {"high": "critical", "medium": "major", "low": "minor"}


def render_gitlab(findings: list[Finding], **_meta) -> str:
    """Code Quality has no report-level metadata; incomplete scans surface as PK901 rows instead."""
    items = [
        {
            "description": f.message(),
            "check_name": f.rule_id,
            "fingerprint": f.fingerprint,
            "severity": _SEVERITY.get(f.severity, "major"),
            "location": {"path": f.file, "lines": {"begin": f.line}},
        }
        for f in findings
    ]
    return json.dumps(items, indent=2) + "\n"
