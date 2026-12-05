"""SARIF 2.1.0 output. Consumed by GitLab SAST, GitHub code scanning, VS Code."""

from __future__ import annotations

import json

from .. import __version__
from ..findings import RULE_PARSE_FAILURE, RULE_SENSITIVE_FLOW, RULE_SUPPRESSION_WITHOUT_REASON, Finding

_LEVEL = {"high": "error", "medium": "warning", "low": "note"}
_RULES = {
    RULE_SENSITIVE_FLOW: ("SensitiveDataToLog", "Sensitive data may reach a logging sink"),
    RULE_SUPPRESSION_WITHOUT_REASON: ("SuppressionWithoutReason", "Suppression requires a reason"),
    RULE_PARSE_FAILURE: ("ParseFailure", "Source parsing failed; scan is incomplete"),
}


def render_sarif(findings: list[Finding], **meta) -> str:
    rules = {}
    results = []
    for f in findings:
        name, description = _RULES.get(f.rule_id, (f.rule_id, f.reason))
        rules.setdefault(
            f.rule_id,
            {
                "id": f.rule_id,
                "name": name,
                "shortDescription": {"text": description},
                "defaultConfiguration": {"level": _LEVEL.get(f.severity, "warning")},
            },
        )
        results.append(
            {
                "ruleId": f.rule_id,
                "level": _LEVEL.get(f.severity, "warning"),
                "message": {"text": f.message()},
                "partialFingerprints": {"privatekiller/v1": f.fingerprint},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": f.file},
                            "region": {"startLine": f.line, "startColumn": f.column},
                        },
                        "logicalLocations": [{"name": f.function, "kind": "function"}] if f.function else [],
                    }
                ],
                "properties": {"sink": f.sink, "source": f.source, "reason": f.reason, "flow": f.flow},
            }
        )
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "privatekiller",
                        "version": __version__,
                        "informationUri": "https://github.com/wscn04/privatekiller",
                        "rules": list(rules.values()),
                    }
                },
                "results": results,
                "properties": {"scan_complete": meta.get("scan_complete", True)},
            }
        ],
    }
    return json.dumps(doc, indent=2) + "\n"
