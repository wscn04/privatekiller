from .console import render_console
from .gitlab import render_gitlab
from .json_report import render_json
from .sarif import render_sarif

REPORTERS = {
    "console": render_console,
    "sarif": render_sarif,
    "gitlab": render_gitlab,
    "json": render_json,
}
REPORT_FILENAMES = {
    "console": "privatekiller-report.txt",
    "sarif": "gl-sast-report.sarif",
    "gitlab": "gl-code-quality-report.json",
    "json": "privatekiller-report.json",
}

__all__ = ["REPORTERS", "REPORT_FILENAMES", "render_console", "render_gitlab", "render_json", "render_sarif"]
