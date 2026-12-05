"""Load rule files (YAML) from the bundled rules/ tree plus optional overlays.

Layout: `rules/dictionary.yaml` is shared; `rules/<language>/` holds the sinks and sources of one
language; `rules/profiles/<name>/` and `--rules-dir` directories are overlays loaded last, so
their sink rules win over the bundled ones.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import yaml

from .sources.dictionary import Dictionary, names_a_derivation

_PACKAGED_RULES_DIR = Path(__file__).resolve().parent / "_rules"
BUNDLED_RULES_DIR = (
    _PACKAGED_RULES_DIR if _PACKAGED_RULES_DIR.is_dir() else Path(__file__).resolve().parents[2] / "rules"
)
LANGUAGES = ("php", "go", "javascript")
DEFAULT_LANGUAGE = "php"

_TRAILING_IDENTIFIER = re.compile(r"(?:^|\$|->|\?->|::|\\|\.)([A-Za-z_]\w*)$")


@cache
def _identifier_words(identifier: str) -> tuple[str, ...]:
    """`auditLogger` / `audit_logger` / `HTTPLogger` -> ("audit", "logger") / ("http", "logger")."""
    identifier = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", identifier)
    identifier = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", identifier)
    return tuple(part.lower() for part in identifier.split("_") if part)


def ends_with_any(expression: str, patterns: list[str]) -> bool:
    """`$request->headers` ends with `headers`; trailing identifier words, not substrings."""
    match = _TRAILING_IDENTIFIER.search(expression.strip())
    if match is None:
        return False
    actual = _identifier_words(match.group(1))
    for pattern in patterns:
        expected = _identifier_words(pattern)
        if expected and len(actual) >= len(expected) and actual[-len(expected) :] == expected:
            return True
    return False


@dataclass
class SinkRule:
    id: str  # e.g. "monolog"
    kind: str  # function | method | static | package
    names: list[str]  # method or function names, e.g. ["info", "debug"]
    language: str = DEFAULT_LANGUAGE
    receivers: list[str] = field(default_factory=list)  # trailing identifier words; "*" = any expression
    message_arg: int | None = 0  # index of the message argument (checked for concat / direct vars)
    context_arg: int | None = None  # index of the context array / map literal
    all_args: bool = False  # var_dump-style: every argument is a sink
    values_from: int | None = None  # every argument at or after this index is a logged value
    pairs_from: int | None = None  # alternating key, value arguments start at this index (slog style)
    key_arg: int | None = None  # WithField(key, value): the key argument
    value_arg: int | None = None  # WithField(key, value): the value argument
    writer_arg: int | None = None  # fmt.Fprintf(w, ...): the destination argument
    writers: list[str] = field(default_factory=list)  # destinations that count as logs (`os.Stderr`)
    # self-masking methods the logger calls on a direct value -> receivers it applies to ("*" = any)
    honors: dict[str, list[str]] = field(default_factory=dict)
    severity: str = "high"

    def matches_receiver(self, receiver: str) -> bool:
        """`log` matches `$auditLog` and `$this->log` but not `$catalog`: trailing words, not substrings."""
        if not self.receivers or "*" in self.receivers:
            return True
        return ends_with_any(receiver, self.receivers)

    def honored_methods(self, receivers: list[str]) -> set[str]:
        """The self-masking methods this logger calls, given the call's receiver words."""
        return {
            method
            for method, applies_to in self.honors.items()
            if "*" in applies_to or any(ends_with_any(receiver, applies_to) for receiver in receivers)
        }

    def matches_writer(self, destination: str) -> bool:
        """`os.Stderr` is a log destination, `w http.ResponseWriter` and `&builder` are not."""
        return self.writer_arg is None or ends_with_any(destination.lstrip("&"), self.writers)

    def argument_role(self, index: int) -> str | None:
        """What the argument at `index` means to this sink: message, context, key, pair-key or value.

        Pair positions assume plain alternation; the analyzer re-counts them when an argument is an
        Attr builder (`slog.String(...)`), which takes one slot on its own.
        """
        if self.all_args:
            return "value"
        # Later entries win on a shared index, so list the lowest-priority role first.
        positional = {
            position: role
            for position, role in (
                (self.value_arg, "value"),
                (self.key_arg, "key"),
                (self.context_arg, "context"),
                (self.message_arg, "message"),
            )
            if position is not None
        }
        if index in positional:
            return positional[index]
        if index == self.writer_arg:
            return None
        if self.pairs_from is not None and index >= self.pairs_from:
            return "pair-key" if (index - self.pairs_from) % 2 == 0 else "value"
        if self.values_from is not None and index >= self.values_from:
            return "value"
        return None


@dataclass
class Rules:
    sinks: list[SinkRule]
    dictionary: Dictionary
    sensitive_types: list[str]  # class / struct short names whose instances are sensitive as a whole
    annotation: str = "sensitive"  # PHP: @sensitive / #[Sensitive]
    marker: str = "privatekiller:sensitive"  # Go: comment marker above a field or type
    sanitizers: list[str] = field(default_factory=list)  # functions whose result counts as cleaned
    accessors: list[str] = field(default_factory=list)  # fields / methods that expose raw request data
    getters: list[str] = field(default_factory=list)  # methods whose string argument names the value
    pass_through: list[str] = field(default_factory=list)  # functions that keep their arguments' data
    source_functions: list[str] = field(default_factory=list)  # Go: package calls returning raw data
    request_fields: list[str] = field(default_factory=list)  # Go: fields that are raw data on a Request
    superglobals: list[str] = field(default_factory=list)  # PHP: `$_POST`, `$_SERVER`
    request_receivers: list[str] = field(default_factory=list)  # PHP: objects that are requests
    request_accessors: list[str] = field(default_factory=list)  # PHP: `$request->all()`
    request_getters: list[str] = field(default_factory=list)  # PHP: `$request->input('password')`
    function_getters: list[str] = field(default_factory=list)  # PHP: `getenv('DB_PASSWORD')`
    script_pass_through: list[str] = field(default_factory=list)  # JS: `JSON.stringify(value)`
    script_pass_through_methods: list[str] = field(default_factory=list)  # JS: `email.trim()`
    script_getters: list[str] = field(default_factory=list)  # JS: `req.get('authorization')`
    script_request_objects: list[str] = field(default_factory=list)  # JS: `req`, `request`
    script_request_properties: list[str] = field(default_factory=list)  # JS: `req.body`, `req.headers`
    # Go: evidence that a receiver is a logger, mapped to the receiver word its rules are chosen by
    logger_types: dict[str, str] = field(default_factory=dict)  # `zap.SugaredLogger` -> `sugar`
    logger_constructors: dict[str, str] = field(default_factory=dict)  # `zap.NewExample` -> `zap`
    logger_conversions: dict[str, str] = field(default_factory=dict)  # `Sugar` -> `sugar`
    field_constructors: list[str] = field(default_factory=list)  # zap.String-style (key, value) builders
    # Go: self-masking method -> its interface signature, {"parameters": [...], "result": "..."}
    self_masking_methods: dict[str, dict] = field(default_factory=dict)
    group_constructors: list[str] = field(default_factory=list)  # Go: `slog.Group`, `zap.Dict`
    # Go: field builder (`zap.Object`) -> the self-masking methods it encodes its value through
    masking_constructors: dict[str, list[str]] = field(default_factory=dict)

    def is_sanitizer(self, function_name: str) -> bool:
        """A listed sanitizer, or a function whose name says it masks, hashes or extracts a part."""
        return function_name in self.sanitizers or names_a_derivation(function_name)

    def sinks_for(self, language: str) -> list[SinkRule]:
        return [rule for rule in self.sinks if rule.language == language]

    @classmethod
    def load(cls, rules_dir: Path | None = None, extra_dirs: list[Path] | None = None) -> Rules:
        base = rules_dir or BUNDLED_RULES_DIR
        directories = [base, *(base / language for language in LANGUAGES), *(extra_dirs or [])]
        loader = _RulesLoader()
        for directory in directories:
            loader.read_directory(directory)
        return loader.build()


class _RulesLoader:
    def __init__(self) -> None:
        self.sinks: list[SinkRule] = []
        self.contains: list[str] = []
        self.exact: list[str] = []
        self.ignored: list[str] = []  # dictionary entries a rules directory takes out again
        self.types: list[str] = []
        self.lists: dict[str, list[str]] = {
            "sanitizers": [],
            "accessors": [],
            "getters": [],
            "pass_through": [],
            "source_functions": [],
            "request_fields": [],
            "superglobals": [],
            "request_receivers": [],
            "request_accessors": [],
            "request_getters": [],
            "function_getters": [],
            "script_pass_through": [],
            "script_pass_through_methods": [],
            "script_getters": [],
            "script_request_objects": [],
            "script_request_properties": [],
            "field_constructors": [],
            "group_constructors": [],
        }
        self.annotation = "sensitive"
        self.marker = "privatekiller:sensitive"
        self.loggers: dict[str, dict[str, str]] = {
            "logger_types": {},
            "logger_constructors": {},
            "logger_conversions": {},
        }
        self.masking_constructors: dict[str, list[str]] = {}
        self.self_masking_methods: dict[str, dict] = {}

    def read_directory(self, directory: Path) -> None:
        self._read_sinks(directory)
        dictionary = _read(directory / "dictionary.yaml")
        self.contains += dictionary.get("contains", [])
        self.exact += dictionary.get("exact", [])
        self.ignored += dictionary.get("ignore", [])
        self.annotation = dictionary.get("annotation", self.annotation)
        self.marker = dictionary.get("marker", self.marker)
        self.types += _read(directory / "sensitive_classes.yaml").get("classes", [])
        sources = _read(directory / "sources.yaml")
        self.types += sources.get("sensitive_types", [])
        for key, values in self.lists.items():
            values.extend(sources.get(key, []))
        self.masking_constructors.update(sources.get("masking_constructors") or {})
        self.self_masking_methods.update(sources.get("self_masking_methods") or {})
        self.lists["sanitizers"].extend(_read(directory / "sanitizers.yaml").get("sanitizers", []))

    def _read_sinks(self, directory: Path) -> None:
        config = _read(directory / "sinks.yaml")
        directory_language = directory.name if directory.name in LANGUAGES else DEFAULT_LANGUAGE
        default_language = config.get("language", directory_language)
        for item in config.get("sinks", []):
            self.sinks.append(SinkRule(**{"language": default_language, **item}))
        for key, mapping in self.loggers.items():
            mapping.update(config.get(key) or {})

    def _dictionary(self) -> Dictionary:
        """`ignore` drops entries of the merged dictionary; an entry it does not know is a typo."""
        unknown = set(self.ignored) - set(self.contains) - set(self.exact)
        if unknown:
            raise ValueError(f"ignored terms not in the dictionary: {', '.join(sorted(unknown))}")
        ignored = set(self.ignored)
        return Dictionary.from_lists(
            [term for term in self.contains if term not in ignored],
            [term for term in self.exact if term not in ignored],
        )

    def build(self) -> Rules:
        return Rules(
            sinks=self.sinks,
            dictionary=self._dictionary(),
            sensitive_types=self.types,
            annotation=self.annotation,
            marker=self.marker,
            **self.lists,
            **self.loggers,
            masking_constructors=self.masking_constructors,
            self_masking_methods=self.self_masking_methods,
        )


# Every scan parses the rule files; libyaml does it several times faster than the Python parser.
# Both are safe loaders.
YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _read(path: Path) -> dict:
    """A missing rule file is an empty overlay, so per-repository overrides may ship only what they change."""
    if not path.exists():
        return {}
    with path.open() as handle:
        return yaml.load(handle, Loader=YAML_LOADER) or {}
