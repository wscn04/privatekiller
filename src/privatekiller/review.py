"""Deterministic simple-random sampling and explicit manual-review accounting."""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter

from .findings import RULE_SENSITIVE_FLOW

SCHEMA_VERSION = 1
PRECISION_SAMPLE_SIZE = 50
PRECISION_TARGET = 0.8
VERDICTS = {"TP", "FP", "unsure", "pending"}


def sample_report(report: dict, size: int = PRECISION_SAMPLE_SIZE, seed: int = 0) -> dict:
    if size <= 0:
        raise ValueError("sample size must be positive")
    if report.get("schema_version") != SCHEMA_VERSION or report.get("scan_complete") is not True:
        raise ValueError("sampling requires a complete native JSON scan report")
    population = [finding for finding in report["findings"] if finding["rule_id"] == RULE_SENSITIVE_FLOW]
    # Sort before sampling so filesystem traversal order cannot bias the sample.
    population.sort(
        key=lambda finding: tuple(finding[key] for key in ("file", "line", "column", "fingerprint", "source"))
    )
    canonical = json.dumps(population, sort_keys=True, ensure_ascii=False)
    selected = sorted(random.Random(seed).sample(range(len(population)), min(size, len(population))))
    return {
        "schema_version": SCHEMA_VERSION,
        "source": {
            key: report.get(key) for key in ("source_url", "git_revision", "tool_version", "files_scanned")
        },
        "population_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "population_size": len(population),
        "requested_sample_size": size,
        "sample_size": len(selected),
        "seed": seed,
        "sampling": "simple random without replacement",
        "baseline_suppressed": report.get("baseline_suppressed", 0),
        "rows": [
            {
                "id": index + 1,
                "finding": population[index],
                "verdict": "pending",
                "reason": "",
                "reviewer": "",
            }
            for index in selected
        ],
    }


def summarize_review(review: dict) -> dict:
    if review.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported review schema")
    rows = review["rows"]
    size = review["sample_size"]
    population_size = review["population_size"]
    if len(rows) != size or size != min(review["requested_sample_size"], population_size):
        raise ValueError("review rows do not match declared sample size")
    if len({row["id"] for row in rows}) != size:
        raise ValueError("duplicate review row IDs")
    counts = _count_verdicts(rows, population_size)
    resolved = counts["TP"] + counts["FP"]
    precision = counts["TP"] / resolved if resolved else None
    is_complete = size > 0 and resolved == size
    meets_target = bool(is_complete and size >= PRECISION_SAMPLE_SIZE and precision >= PRECISION_TARGET)
    return {
        "sample_size": size,
        "true_positives": counts["TP"],
        "false_positives": counts["FP"],
        "unsure": counts["unsure"],
        "pending": counts["pending"],
        "resolved_precision": precision,
        "precision_is_provisional": not is_complete,
        "all_rows_resolved": is_complete,
        "meets_numeric_50_sample_80_percent_target": meets_target,
        "limitation": (
            "Numeric target only. Source suitability and independent human labels must be verified; "
            "this does not establish recall."
        ),
    }


def _count_verdicts(rows: list[dict], population_size: int) -> Counter:
    """Validate every row and count verdicts; a reviewed row needs a reason and a reviewer."""
    counts: Counter = Counter()
    for row in rows:
        if not isinstance(row["id"], int) or not 1 <= row["id"] <= population_size:
            raise ValueError("invalid review row ID")
        verdict = row["verdict"]
        if verdict not in VERDICTS:
            raise ValueError(f"invalid verdict: {verdict}")
        is_reviewed = verdict != "pending"
        if is_reviewed and (not row.get("reason", "").strip() or not row.get("reviewer", "").strip()):
            raise ValueError("each reviewed row needs a reason and reviewer")
        counts[verdict] += 1
    return counts
