"""privatekiller CLI.

privatekiller scan PATH...  [--format console|sarif|gitlab|json] [--baseline FILE] [--mode warning|blocking]
privatekiller scan --changed-since origin/main --repo . --profile custom
privatekiller baseline PATH... --output .privatekiller-baseline.json
privatekiller review-sample scan.json --output review.json
privatekiller review-summary review.json
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .analyzer import Analyzer
from .baseline import filter_baseline, load_baseline, write_baseline
from .discovery import changed_files, discover, excluded_files, repository_provenance
from .findings import RULE_PARSE_FAILURE, RULE_SENSITIVE_FLOW, SEVERITY_ORDER, Finding
from .parser import language_of, parse_source
from .parser.errors import SourceParseError
from .reporters import REPORT_FILENAMES, REPORTERS
from .review import PRECISION_SAMPLE_SIZE, sample_report, summarize_review
from .rules import BUNDLED_RULES_DIR, Rules
from .settings import load_settings
from .sources.go_types import GoTypeIndex
from .suppression import apply_suppressions

EXIT_CLEAN = 0
EXIT_NEW_FINDINGS = 1
EXIT_INCOMPLETE = 2


@dataclass
class _ScanResult:
    findings: list[Finding] = field(default_factory=list)
    sources: dict[str, list[str]] = field(default_factory=dict)
    parse_failures: list[SourceParseError] = field(default_factory=list)

    def diagnostics(self) -> list[Finding]:
        return [
            Finding.parse_failure(failure.path, failure.line, failure.column)
            for failure in self.parse_failures
        ]

    def require_complete(self) -> None:
        """Strict modes refuse to continue on a partial parse."""
        if self.parse_failures:
            raise self.parse_failures[0]


def _collect(paths: list[Path], rules: Rules, type_index: GoTypeIndex | None) -> _ScanResult:
    analyzer = Analyzer(rules, type_index)
    # The index parsed every Go file of the repository; a file is not read and parsed a second time.
    indexed = {go.path: go for go in type_index.files} if type_index else {}
    result = _ScanResult()
    for path in paths:
        try:
            source = indexed.get(str(path)) or parse_source(path)
        except SourceParseError as failure:
            result.parse_failures.append(failure)
            continue
        found = analyzer.analyze(source)
        if found:
            # Ignore comments are looked up only in a file with findings.
            result.sources[source.path] = source.source.decode("utf-8", errors="replace").splitlines()
        result.findings.extend(found)
    return result


def _has_go(paths: list[Path]) -> bool:
    return any(language_of(path) == "go" for path in paths)


def _type_index(rules: Rules, paths: list[Path], repository_files: list[Path]) -> GoTypeIndex | None:
    """Go struct types are indexed over the whole repository, not only over the scanned files."""
    if not _has_go(paths):
        return None
    return GoTypeIndex.build(rules, [path for path in repository_files if language_of(path) == "go"])


def _apply_settings(args: argparse.Namespace) -> None:
    """`--settings`: the repository's lists add to the command line's; its paths and min_severity
    apply when the command line gives none."""
    args.settings_dictionary = {}
    if args.settings is None:
        return
    settings = load_settings(Path(args.settings))
    args.profile += settings.profiles
    args.paths = args.paths or list(settings.paths)
    args.settings_dictionary = settings.dictionary()
    if hasattr(args, "exclude"):
        args.exclude += settings.exclude_paths
        args.min_severity = args.min_severity or settings.min_severity


def _load_rules(args: argparse.Namespace) -> Rules:
    extra_dirs = [Path(directory) for directory in args.rules_dir]
    for name in args.profile:
        profile_dir = BUNDLED_RULES_DIR / "profiles" / name
        if not profile_dir.is_dir():
            available = ", ".join(sorted(child.name for child in (BUNDLED_RULES_DIR / "profiles").iterdir()))
            raise ValueError(f"unknown profile '{name}' (available: {available})")
        extra_dirs.append(profile_dir)
    if not args.settings_dictionary:
        return Rules.load(extra_dirs=extra_dirs)
    # The settings' terms load as one more rules directory, the way the scheduled scan passes them.
    with tempfile.TemporaryDirectory(prefix="privatekiller-settings-") as directory:
        (Path(directory) / "dictionary.yaml").write_text(yaml.safe_dump(args.settings_dictionary))
        return Rules.load(extra_dirs=[*extra_dirs, Path(directory)])


def _resolve_paths(args: argparse.Namespace) -> tuple[list[Path], list[Path]]:
    """The files to scan, and the files the Go type index is built from: everything a full scan
    discovers, also what --exclude leaves out of the scan; with --changed-since the whole
    repository, which is listed only when a Go file changed."""
    found = (
        _changed_within(args.repo, args.changed_since, args.paths)
        if args.changed_since
        else discover(args.paths or ["."])
    )
    patterns = getattr(args, "exclude", [])
    paths = [path for path in found if not _is_excluded(path, patterns)]
    if not args.changed_since:
        return paths, found
    return paths, discover([args.repo]) if _has_go(paths) else []


def _changed_within(repo: str, base_ref: str, roots: list[str]) -> list[Path]:
    """Changed files, only those under `roots` when any are given."""
    changed = changed_files(repo, base_ref)
    if not roots:
        return changed
    resolved = [Path(root).resolve() for root in roots]
    return [path for path in changed if any(path.resolve().is_relative_to(root) for root in resolved)]


def _is_excluded(path: Path, patterns: list[str]) -> bool:
    """`internal/demo/` excludes that directory; any other pattern is a glob on the whole path."""
    text = path.as_posix().removeprefix("./")
    return any(
        text.startswith(pattern) if pattern.endswith("/") else fnmatch.fnmatch(text, pattern)
        for pattern in patterns
    )


def _at_least(findings: list[Finding], minimum: str) -> list[Finding]:
    """Leak findings below `minimum` are dropped; policy diagnostics (PK900) always stay."""
    rank = SEVERITY_ORDER.index(minimum)
    return [
        finding
        for finding in findings
        if finding.rule_id != RULE_SENSITIVE_FLOW or SEVERITY_ORDER.index(finding.severity) >= rank
    ]


def _write_report(report: str, output: str | None) -> None:
    if output:
        Path(output).write_text(report)
    else:
        sys.stdout.write(report)


def _write_reports(reports: dict[str, str], output_dir: str) -> None:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    for report_format, report in reports.items():
        (directory / REPORT_FILENAMES[report_format]).write_text(report)


def _render_reports(formats: list[str], findings: list[Finding], meta: dict) -> dict[str, str]:
    return {report_format: REPORTERS[report_format](findings, **meta) for report_format in formats}


def _report_meta(args: argparse.Namespace, formats: list[str], counts: tuple[int, int, int]) -> dict:
    """Counts for every report; the JSON report also records what was scanned, with which rules."""
    hidden, scanned, parsed = counts
    meta: dict = {
        "baseline_suppressed": hidden,
        "files_scanned": scanned,
        "files_parsed": parsed,
        "scan_complete": parsed == scanned,
    }
    if "json" in formats:
        meta["profile"] = ",".join(args.profile) or None
        meta.update(repository_provenance(args.repo))
    return meta


def _print_summary(mode: str, scanned: int, new_findings: int, parse_failures: int, elapsed: float) -> None:
    print(
        f"privatekiller: scanned {scanned} file(s) in {elapsed:.2f}s, "
        f"{new_findings} new finding(s), mode={mode}",
        file=sys.stderr,
    )
    if parse_failures:
        print(
            f"privatekiller: scan incomplete; {parse_failures} file(s) failed parsing "
            f"({RULE_PARSE_FAILURE}); warning mode does not block",
            file=sys.stderr,
        )


def _print_excluded(roots: list[str]) -> None:
    """Say what the default exclusions left out, so a skipped directory is visible in the job log."""
    counts = excluded_files(roots)
    if counts:
        detail = ", ".join(f"{directory} {count}" for directory, count in sorted(counts.items()))
        print(
            f"privatekiller: {sum(counts.values())} source file(s) in excluded directories: {detail}",
            file=sys.stderr,
        )


def cmd_scan(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    formats = _resolve_formats(args)
    _apply_settings(args)
    rules = _load_rules(args)
    paths, repository_files = _resolve_paths(args)
    result = _collect(paths, rules, _type_index(rules, paths, repository_files))
    minimum = args.min_severity or SEVERITY_ORDER[0]
    findings = _at_least(apply_suppressions(result.findings, result.sources), minimum)
    findings, hidden = filter_baseline(findings, _load_baseline(args.baseline))
    diagnostics = result.diagnostics()
    # Completeness diagnostics are never hidden by a baseline or an ignore comment.
    findings.extend(diagnostics)
    meta = _report_meta(args, formats, (hidden, len(paths), len(paths) - len(diagnostics)))
    reports = _render_reports(formats, findings, meta)
    if len(formats) > 1:
        _write_reports(reports, args.output_dir)
    else:
        _write_report(reports[formats[0]], args.output)
    _print_summary(args.mode, len(paths), len(findings), len(diagnostics), time.perf_counter() - started)
    if not args.changed_since:
        _print_excluded(args.paths or ["."])
    if args.mode == "blocking" and result.parse_failures:
        return EXIT_INCOMPLETE
    if args.mode == "blocking" and findings:
        return EXIT_NEW_FINDINGS
    return EXIT_CLEAN


def _resolve_formats(args: argparse.Namespace) -> list[str]:
    formats = args.format or ["console"]
    if len(formats) > 1 and args.output:
        raise ValueError("--output cannot be combined with repeated --format; use --output-dir")
    if len(formats) > 1 and not args.output_dir:
        raise ValueError("repeated --format requires --output-dir")
    if len(formats) == 1 and args.output_dir:
        raise ValueError("--output-dir requires repeated --format")
    return formats


def _load_baseline(path_value: str | None) -> Counter[str]:
    if path_value is None:
        return load_baseline(None)
    path = Path(path_value)
    if not path.exists():
        print(
            f"privatekiller: baseline file not found at {path}; treating baseline as empty",
            file=sys.stderr,
        )
        return load_baseline(None)
    return load_baseline(path)


def cmd_baseline(args: argparse.Namespace) -> int:
    _apply_settings(args)
    rules = _load_rules(args)
    paths = discover(args.paths or ["."])
    result = _collect(paths, rules, _type_index(rules, paths, paths))
    result.require_complete()
    findings = apply_suppressions(result.findings, result.sources)
    write_baseline(findings, Path(args.output))
    print(
        f"privatekiller: baseline written to {args.output} with {len(findings)} finding(s)", file=sys.stderr
    )
    return EXIT_CLEAN


def cmd_review_sample(args: argparse.Namespace) -> int:
    report = json.loads(Path(args.report).read_text())
    sample = sample_report(report, args.size, args.seed)
    # Never overwrite human labels accidentally.
    with Path(args.output).open("x") as output:
        output.write(json.dumps(sample, indent=2, ensure_ascii=False) + "\n")
    print(
        f"privatekiller: sampled {sample['sample_size']} of {sample['population_size']} "
        f"{RULE_SENSITIVE_FLOW} findings",
        file=sys.stderr,
    )
    return EXIT_CLEAN


def cmd_review_summary(args: argparse.Namespace) -> int:
    review = json.loads(Path(args.review).read_text())
    print(json.dumps(summarize_review(review), indent=2, ensure_ascii=False))
    return EXIT_CLEAN


def _add_path_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("paths", nargs="*", help="files or directories to scan (default: .)")
    parser.add_argument("--rules-dir", action="append", default=[], help="extra rules directory (repeatable)")
    parser.add_argument(
        "--profile",
        action="append",
        default=[],
        metavar="NAME",
        help="bundled rule overlay from rules/profiles/NAME, e.g. custom (repeatable)",
    )
    parser.add_argument(
        "--settings",
        metavar="FILE",
        help="repository settings (.privatekiller.yml): the sensitivity keys of a scheduled-scan target",
    )


def _add_scan_command(subparsers: argparse._SubParsersAction) -> None:
    scan = subparsers.add_parser("scan", help="scan files and report findings")
    _add_path_arguments(scan)
    scan.add_argument(
        "--format",
        choices=sorted(REPORTERS),
        action="append",
        help="report format; repeat to write several reports with --output-dir",
    )
    scan.add_argument("--output", "-o", help="write report to this file instead of stdout")
    scan.add_argument("--output-dir", help="directory for reports when --format is repeated")
    scan.add_argument("--baseline", help="baseline JSON; findings listed there are hidden")
    scan.add_argument(
        "--mode",
        choices=["warning", "blocking"],
        default="warning",
        help="blocking exits 1 when new findings exist",
    )
    scan.add_argument("--changed-since", metavar="REF", help="only scan files changed vs this git ref")
    scan.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATTERN",
        help="skip files whose path matches; a pattern ending in / names a directory (repeatable)",
    )
    scan.add_argument(
        "--min-severity",
        choices=SEVERITY_ORDER,
        help="report only findings of this severity or higher (default: the settings', else low)",
    )
    scan.add_argument("--repo", default=".", help="repository root for --changed-since and the Go type index")
    scan.set_defaults(func=cmd_scan)


def _add_baseline_command(subparsers: argparse._SubParsersAction) -> None:
    baseline = subparsers.add_parser("baseline", help="record current findings as the baseline")
    _add_path_arguments(baseline)
    baseline.add_argument("--output", "-o", default=".privatekiller-baseline.json")
    baseline.set_defaults(func=cmd_baseline)


def _add_review_commands(subparsers: argparse._SubParsersAction) -> None:
    sample = subparsers.add_parser(
        "review-sample", help="draw a reproducible random sample from a native JSON scan report"
    )
    sample.add_argument("report")
    sample.add_argument("--size", type=int, default=PRECISION_SAMPLE_SIZE)
    sample.add_argument("--seed", type=int, default=0)
    sample.add_argument("--output", "-o", required=True)
    sample.set_defaults(func=cmd_review_sample)

    summary = subparsers.add_parser(
        "review-summary", help="summarize manual labels; pending/unsure cannot pass the numeric target"
    )
    summary.add_argument("review")
    summary.set_defaults(func=cmd_review_summary)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="privatekiller", description="Find sensitive data flowing into logs."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    _add_scan_command(subparsers)
    _add_baseline_command(subparsers)
    _add_review_commands(subparsers)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Process boundary: expected failures become a one-line message and exit code 2.

    Programming errors are deliberately not caught so their traceback survives.
    """
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as error:  # SourceParseError is a ValueError
        print(f"privatekiller: {error}", file=sys.stderr)
        return EXIT_INCOMPLETE


if __name__ == "__main__":
    sys.exit(main())
