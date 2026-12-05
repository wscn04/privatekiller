"""Native machine-readable report for reproducible review sampling."""

import json

from .. import __version__


def render_json(findings, **meta):
    return (
        json.dumps(
            {
                "schema_version": 1,
                "tool_version": __version__,
                "scan_complete": meta.get("scan_complete", True),
                "files_scanned": meta.get("files_scanned"),
                "files_parsed": meta.get("files_parsed", meta.get("files_scanned")),
                "baseline_suppressed": meta.get("baseline_suppressed", 0),
                **{key: meta[key] for key in ("git_revision", "source_url") if key in meta},
                "profile": meta.get("profile"),
                "findings": [finding.to_dict() for finding in findings],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
