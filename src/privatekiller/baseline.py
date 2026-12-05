"""Baseline: remember pre-existing findings so only new ones are reported."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from .findings import Finding


def write_baseline(findings: list[Finding], path: Path) -> None:
    payload = {
        "version": 1,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "count": len(findings),
        "findings": sorted(
            (
                {"fingerprint": f.fingerprint, "file": f.file, "sink": f.sink, "source": f.source}
                for f in findings
            ),
            key=lambda d: (d["file"], d["fingerprint"]),
        ),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")


def load_baseline(path: Path | None) -> Counter[str]:
    if path is None or not path.exists():
        return Counter()
    data = json.loads(path.read_text())
    return Counter(f["fingerprint"] for f in data.get("findings", []))


def filter_baseline(findings: list[Finding], known: Counter[str] | set[str]) -> tuple[list[Finding], int]:
    """Each baseline entry suppresses at most one occurrence, without mutating it."""
    remaining = Counter(known)
    new = []
    for finding in findings:
        if remaining[finding.fingerprint] > 0:
            remaining[finding.fingerprint] -= 1
        else:
            new.append(finding)
    return new, len(findings) - len(new)
