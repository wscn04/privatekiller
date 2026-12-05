from __future__ import annotations

from ..findings import Finding


def render_console(findings: list[Finding], **meta) -> str:
    lines: list[str] = []
    for f in sorted(findings, key=lambda x: (x.file, x.line)):
        where = f"{f.file}:{f.line}:{f.column}"
        fn = f" in {f.function}" if f.function else ""
        lines.append(f"{where}: [{f.rule_id}] {f.message()}{fn}")
    suppressed = meta.get("baseline_suppressed", 0)
    summary = f"{len(findings)} finding(s)"
    if suppressed:
        summary += f", {suppressed} hidden by baseline"
    if not meta.get("scan_complete", True):
        summary += ", SCAN INCOMPLETE (see PK901 diagnostics)"
    lines.append(summary)
    return "\n".join(lines) + "\n"
