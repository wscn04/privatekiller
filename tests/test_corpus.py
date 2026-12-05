"""Recall / precision gate over the seeded corpus, per language.

Each corpus file declares `// EXPECT: N` = the number of findings it must produce (>= 1 for
positives, 0 for negatives) and optionally `// PROFILE: <name>` to enable a bundled rule overlay.
Target: recall >= 90% on positives, zero false positives on negatives.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import pytest

from privatekiller.analyzer import Analyzer
from privatekiller.findings import RULE_SENSITIVE_FLOW
from privatekiller.parser import parse_source
from privatekiller.rules import BUNDLED_RULES_DIR, Rules
from privatekiller.sources.go_types import GoTypeIndex
from privatekiller.suppression import apply_suppressions

CORPUS = Path(__file__).parent / "corpus"
RECALL_TARGET = 0.90
MINIMUM_LEAK_CASES = 30
# An invalid suppression is a policy diagnostic (PK900), not a detected data leak.
POLICY_ONLY_CASES = {"14_suppression_no_reason.php"}

PHP_POSITIVES = sorted((CORPUS / "positive").glob("*.php"))
PHP_NEGATIVES = sorted((CORPUS / "negative").glob("*.php"))
GO_POSITIVES = sorted((CORPUS / "go" / "positive").glob("*.go"))
GO_NEGATIVES = sorted((CORPUS / "go" / "negative").glob("*.go"))
SCRIPT_POSITIVES = sorted((CORPUS / "javascript" / "positive").glob("*.*"))
SCRIPT_NEGATIVES = sorted((CORPUS / "javascript" / "negative").glob("*.*"))


@cache
def _rules(profile: str | None) -> Rules:
    return Rules.load(extra_dirs=[BUNDLED_RULES_DIR / "profiles" / profile] if profile else None)


def _rules_for(text: str) -> Rules:
    match = re.search(r"// PROFILE: ([\w-]+)", text)
    return _rules(match.group(1) if match else None)


def _run(path: Path):
    source = parse_source(path)
    text = source.source.decode()
    rules = _rules_for(text)
    type_index = None
    if source.language == "go":
        type_index = GoTypeIndex(rules)
        type_index.add_file(source)
    findings = Analyzer(rules, type_index).analyze(source)
    return apply_suppressions(findings, {source.path: text.splitlines()})


def _expected(path: Path) -> int:
    match = re.search(r"EXPECT:\s*(\d+)", path.read_text())
    assert match, f"{path} lacks an EXPECT marker"
    return int(match.group(1))


@pytest.mark.parametrize(
    "path", PHP_POSITIVES + GO_POSITIVES + SCRIPT_POSITIVES, ids=lambda p: f"{p.parent.parent.name}/{p.stem}"
)
def test_positive_detected(path: Path):
    findings = _run(path)
    assert len(findings) >= _expected(path), f"missed leak in {path.name}: {[f.to_dict() for f in findings]}"


@pytest.mark.parametrize(
    "path", PHP_NEGATIVES + GO_NEGATIVES + SCRIPT_NEGATIVES, ids=lambda p: f"{p.parent.parent.name}/{p.stem}"
)
def test_negative_clean(path: Path):
    findings = _run(path)
    assert len(findings) == 0, f"false positive in {path.name}: {[f.message() for f in findings]}"


@pytest.mark.parametrize(
    "positives", [PHP_POSITIVES, GO_POSITIVES, SCRIPT_POSITIVES], ids=["php", "go", "javascript"]
)
def test_recall_threshold(positives: list[Path]):
    leak_cases = [path for path in positives if path.name not in POLICY_ONLY_CASES]
    assert len(leak_cases) >= MINIMUM_LEAK_CASES, "acceptance requires at least 30 seeded leak cases"
    detected = sum(1 for path in leak_cases if any(f.rule_id == RULE_SENSITIVE_FLOW for f in _run(path)))
    recall = detected / len(leak_cases)
    assert recall >= RECALL_TARGET, f"recall {recall:.0%} below 90% ({detected}/{len(leak_cases)})"
