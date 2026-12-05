"""File discovery: full scan of paths, or only files changed vs a git ref."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from .parser import GO_SUFFIXES, PHP_SUFFIXES, SCRIPT_SUFFIXES

SUFFIXES = PHP_SUFFIXES | GO_SUFFIXES | SCRIPT_SUFFIXES
GO_TEST_SUFFIX = "_test.go"
# `user.test.ts`, `api.spec.js`, `Button.stories.tsx`, `types.d.ts`, `vendor.min.js`,
# `swagger-ui-bundle.js`, `main.4f3a.chunk.js`: tests, stories, type declarations and bundles, not
# code written in the repository.
SCRIPT_NON_SOURCE_MARKERS = (
    ".test.",
    ".spec.",
    ".stories.",
    ".story.",
    ".d.",
    ".min.",
    ".bundle.",
    "-bundle.",
    ".chunk.",
)
# A bundle under any name: minified code is one line of many thousand characters; written code,
# even with a long literal, is not. Only the start of a file is read.
MINIFIED_LINE_LENGTH = 5000
MINIFIED_PROBE_BYTES = 64 * 1024
DEFAULT_EXCLUDES = {
    "vendor",
    "node_modules",
    ".git",
    "tests",
    ".validation-sources",
    "testdata",
    "mocks",
    "mock",
    "fakes",
}
# `cmd/mock-login`, `mock_server`: local test doubles, not code that runs in production.
EXCLUDED_PREFIXES = ("mock-", "mock_", "fake-", "fake_")
# Generated PHP framework directories (Laravel `storage/`, compiled `cache/`). In Go these names are
# ordinary packages (`src/storage/gredis`), so they are skipped for PHP files only.
PHP_GENERATED_DIRECTORIES = {"storage", "cache"}
PHP_EXCLUDES = DEFAULT_EXCLUDES | PHP_GENERATED_DIRECTORIES
# Build output, static assets and test suites of TypeScript/JavaScript projects. Go and PHP keep
# ordinary packages under these names (`internal/build`), so they are skipped for scripts only.
SCRIPT_GENERATED_DIRECTORIES = {
    "dist",
    "build",
    "out",
    "coverage",
    "public",
    "static",
    ".next",
    ".nuxt",
    "storybook-static",
    "__tests__",
    "__mocks__",
    "e2e",
    "cypress",
    "playwright",
}
SCRIPT_EXCLUDES = DEFAULT_EXCLUDES | SCRIPT_GENERATED_DIRECTORIES


def is_scannable(path: Path) -> bool:
    """Source files of a supported language; test files are fixtures, not production code."""
    if path.suffix in SCRIPT_SUFFIXES:
        return not any(marker in path.name for marker in SCRIPT_NON_SOURCE_MARKERS) and not _is_minified(path)
    return path.suffix in SUFFIXES and not path.name.endswith(GO_TEST_SUFFIX)


def _is_minified(path: Path) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as handle:
        start = handle.read(MINIFIED_PROBE_BYTES)
    return any(len(line) >= MINIFIED_LINE_LENGTH for line in start.split(b"\n"))


def discover(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for entry in paths:
        root = Path(entry)
        if root.is_file():
            if is_scannable(root):
                found.append(root)
            continue
        for candidate in root.rglob("*"):
            if is_scannable(candidate) and _excluding_directory(root, candidate) is None:
                found.append(candidate)
    return sorted(set(found))


def excluded_files(paths: list[str]) -> dict[str, int]:
    """Source files a full scan leaves out, counted by the directory that excludes them."""
    counts: dict[str, int] = {}
    for entry in paths:
        root = Path(entry)
        if root.is_file():
            continue
        for candidate in root.rglob("*"):
            # The directory first: `is_scannable` opens a script, and `discover` read the ones it took.
            directory = _excluding_directory(root, candidate) if candidate.suffix in SUFFIXES else None
            if directory is not None and is_scannable(candidate):
                counts[directory] = counts.get(directory, 0) + 1
    return counts


def _excluding_directory(root: Path, candidate: Path) -> str | None:
    """The first directory below `root` that excludes `candidate`; exclusions never apply to `root`."""
    excluded = _excluded_for(candidate)
    for directory in candidate.relative_to(root).parts[:-1]:
        if directory in excluded or directory.startswith(EXCLUDED_PREFIXES):
            return directory
    return None


def _excluded_for(path: Path) -> set[str]:
    if path.suffix in PHP_SUFFIXES:
        return PHP_EXCLUDES
    return SCRIPT_EXCLUDES if path.suffix in SCRIPT_SUFFIXES else DEFAULT_EXCLUDES


def changed_files(repo: str, base_ref: str) -> list[Path]:
    """Source files added, modified, renamed or copied between base_ref and the working tree.

    `-z` prints names as they are: by default git quotes non-ASCII and special names (`"\346..."`),
    which then match no file and drop out of the scan. A renamed file is listed by its new name.
    A git failure (unknown ref, unsafe repository ownership, missing history) is a usage error
    reported with git's own message, not a traceback.
    """
    result = subprocess.run(
        ["git", "-C", repo, "diff", "-z", "--name-only", "--diff-filter=AMRC", base_ref],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        # git appends its full usage text on some errors; the first line carries the reason.
        first_line = next((line for line in result.stderr.splitlines() if line.strip()), "")
        detail = first_line.strip() or f"exit status {result.returncode}"
        raise ValueError(f"git diff against '{base_ref}' failed in {repo}: {detail}")
    files = [Path(repo) / name for name in result.stdout.split("\0") if name]
    return sorted(candidate for candidate in files if is_scannable(candidate) and candidate.exists())


def repository_provenance(repo: str) -> dict[str, str]:
    """`git_revision` and `source_url` of a git checkout, for reproducible reports; {} outside git.

    The remote URL is written without user name or password: a clone URL may embed a token.
    """
    if shutil.which("git") is None:
        return {}
    provenance: dict[str, str] = {}
    revision = _git_output(repo, "rev-parse", "HEAD")
    if revision:
        provenance["git_revision"] = revision
    remote = _git_output(repo, "remote", "get-url", "origin")
    if remote:
        provenance["source_url"] = without_credentials(remote)
    return provenance


def without_credentials(url: str) -> str:
    """`https://user:token@host/group/repo.git` -> `https://host/group/repo`."""
    parts = urlsplit(url)
    if parts.scheme and parts.hostname:
        host = parts.hostname if parts.port is None else f"{parts.hostname}:{parts.port}"
        url = urlunsplit((parts.scheme, host, parts.path, "", ""))
    return url.removesuffix(".git")


def _git_output(repo: str, *arguments: str) -> str | None:
    result = subprocess.run(["git", "-C", repo, *arguments], capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else None
