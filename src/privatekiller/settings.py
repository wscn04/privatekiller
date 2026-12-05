"""A repository's own sensitivity settings, `.privatekiller.yml` beside its code.

The keys are those of a target in the scheduled scan's `config.yaml`, so a target's entry on the
Configure page can be copied into the repository and the merge request job scans with the same
settings: profiles, extra_terms, exact_terms, ignored_terms, min_severity, paths, exclude_paths.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .findings import SEVERITY_ORDER

SETTING_KEYS = (
    "profiles",
    "extra_terms",
    "exact_terms",
    "ignored_terms",
    "min_severity",
    "paths",
    "exclude_paths",
)


@dataclass(frozen=True)
class RepositorySettings:
    profiles: tuple[str, ...] = ()
    extra_terms: tuple[str, ...] = ()  # sensitive as whole words, on top of the dictionary
    exact_terms: tuple[str, ...] = ()  # sensitive only as the whole name
    ignored_terms: tuple[str, ...] = ()  # dictionary entries that do not count in this repository
    min_severity: str | None = None
    paths: tuple[str, ...] = ()  # directories or files to scan; the whole repository when empty
    exclude_paths: tuple[str, ...] = ()

    def dictionary(self) -> dict[str, list[str]]:
        """The `dictionary.yaml` of a rules directory holding these terms; empty when there are none."""
        entries = {"contains": self.extra_terms, "exact": self.exact_terms, "ignore": self.ignored_terms}
        return {key: list(terms) for key, terms in entries.items() if terms}


def term(item: str | dict) -> str:
    """`ignored_terms` entries are `{term, reason}`; the reason is for people and the config check."""
    return str(item["term"] if isinstance(item, dict) else item)


def load_settings(path: Path) -> RepositorySettings:
    """An unknown key is an error: a misspelt `ignored_terms` must not silently scan with defaults."""
    entry = yaml.safe_load(path.read_text()) or {}
    if not isinstance(entry, dict):
        raise ValueError(f"{path}: expected a mapping of {', '.join(SETTING_KEYS)}")
    unknown = sorted(set(entry) - set(SETTING_KEYS))
    if unknown:
        raise ValueError(f"{path}: unknown key(s) {', '.join(unknown)} (known: {', '.join(SETTING_KEYS)})")
    min_severity = entry.get("min_severity")
    if min_severity is not None and min_severity not in SEVERITY_ORDER:
        known = ", ".join(SEVERITY_ORDER)
        raise ValueError(f"{path}: min_severity must be one of {known}, got {min_severity!r}")

    def terms(key: str) -> tuple[str, ...]:
        return tuple(term(item) for item in entry.get(key) or [])

    return RepositorySettings(
        profiles=terms("profiles"),
        extra_terms=terms("extra_terms"),
        exact_terms=terms("exact_terms"),
        ignored_terms=terms("ignored_terms"),
        min_severity=min_severity,
        paths=terms("paths"),
        exclude_paths=terms("exclude_paths"),
    )
