"""Word-based matching of identifiers, keys and tags against the sensitive-name dictionary.

`password` matches `$userPassword`, `user_password` and `passwords`, but `pan` does not match
`company` or `span`: entries match whole words, never substrings. Names that merely describe a
secret (`setUserPasswordURI`, `has_token`, `token_count`, `email_sent`) or a derived, transformed
copy of it (`email_domain`, `masked_pan`) do not match either.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_SEPARATORS = re.compile(r"[^A-Za-z0-9]+")
_MIN_PLURAL_LENGTH = 4

# `hasToken`, `is_email_valid`: a flag about the secret, not the secret; `ErrInvalidPageToken`: an
# error sentinel; `pageToken`: a pagination cursor.
FLAG_PREFIXES = frozenset({"has", "is", "can", "should", "needs", "was", "were", "err", "page", "pagination"})
# `maskedPan`, `hashed_password`: a copy transformed before it reaches the log.
TRANSFORMED_PREFIXES = frozenset({"masked", "redacted", "hashed", "obfuscated", "sanitized"})
# `passwordURI`, `token_count`, `email_sent`: the address, size, type or state of the secret;
# `email_domain`, `pan_last4`, `pan_masked`: a part or a transformed copy of it;
# `passwordPolicy`, `password_rules`: the requirements for it; `apiKeyID`, `credentialsFile`,
# `tokenExpiryHours`: its identifier, location or lifetime. A describing word counts right after
# the match (`CredentialTypeCodeAuth`) or at the end of the name.
DESCRIPTOR_SUFFIXES = frozenset(
    {
        "uri", "url", "path", "endpoint", "route", "type", "kind", "name", "label", "title",
        "count", "total", "num", "len", "length", "size", "limit", "ttl", "expiry", "expires",
        "format", "template", "pattern", "regex", "prefix", "suffix", "field", "column", "param",
        "sent", "enabled", "disabled", "exists", "found", "valid", "invalid", "verified", "required",
        "allowed", "changed", "updated", "expired", "present", "missing",
        "domain", "last4", "masked", "redacted", "hashed",
        "id", "ids", "uuid", "file", "files", "dir",
        "duration", "timeout", "hours", "minutes", "seconds", "days",
        "policy", "policies", "rule", "rules", "strength",
    }
)  # fmt: skip
_SKIPPED_PREFIXES = FLAG_PREFIXES | TRANSFORMED_PREFIXES
# `ChannelTypeEmail`, `CredentialTypeLookupSecret`: an enum value named after a kind of thing.
ENUM_WORDS = frozenset({"type", "kind"})


def words(identifier: str) -> list[str]:
    """`$userPassword` -> ["user", "password"]; `HTTPHeader` -> ["http", "header"]."""
    spaced = _CAMEL_BOUNDARY.sub("_", identifier)
    return [part.lower() for part in _SEPARATORS.split(spaced) if part]


def _singular(word: str) -> str:
    if len(word) >= _MIN_PLURAL_LENGTH and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _match_span(tokens: list[str], sequence: tuple[str, ...]) -> tuple[int, int] | None:
    """(start, end) of the first occurrence of `sequence` in `tokens`, or None."""
    length = len(sequence)
    if length == 0 or length > len(tokens):
        return None
    for start in range(len(tokens) - length + 1):
        if tuple(tokens[start : start + length]) == sequence:
            return start, start + length
    return None


@dataclass(frozen=True)
class Dictionary:
    contains: tuple[tuple[str, ...], ...]  # word sequences that may appear anywhere in the identifier
    exact: frozenset[str]  # whole-identifier matches only (too short or generic for `contains`)
    # identifier -> whether it matches: a scan asks about the same names again and again
    _matched: dict[str, bool] = field(default_factory=dict, init=False, repr=False, compare=False)

    @classmethod
    def from_lists(cls, contains: list[str], exact: list[str]) -> Dictionary:
        return cls(
            tuple(tuple(_singular(word) for word in words(entry)) for entry in contains),
            frozenset("_".join(words(entry)) for entry in exact),
        )

    def matches(self, identifier: str) -> bool:
        if identifier not in self._matched:
            self._matched[identifier] = self._match(identifier)
        return self._matched[identifier]

    def _match(self, identifier: str) -> bool:
        tokens = words(identifier)
        if not tokens:
            return False
        if "_".join(tokens) in self.exact:
            return True
        normalised = [_singular(token) for token in tokens]
        for entry in self.contains:
            span = _match_span(normalised, entry)
            if span is None:
                continue
            start, end = span
            # `http.has_token`, `masked_pan`: a flag or transformation word before the match.
            if any(token in _SKIPPED_PREFIXES for token in tokens[:start]):
                continue
            if any(token in ENUM_WORDS for token in tokens[:start]):
                continue
            # `passwordURI`, `token_count`, `CredentialTypeCodeAuth`: a descriptor after the match.
            following = tokens[end:]
            if not following or (
                following[0] not in DESCRIPTOR_SUFFIXES and following[-1] not in DESCRIPTOR_SUFFIXES
            ):
                return True
        return False


# `maskKey(secret)`, `hashPassword(p)`, `domainFromEmail(e)`, `hostname(address)`: a function whose
# name says it masks, hashes or extracts a part returns something other than the input.
DERIVING_WORDS = frozenset(
    {
        "mask",
        "masked",
        "redact",
        "redacted",
        "obfuscate",
        "obfuscated",
        "hash",
        "hashed",
        "domain",
        "hostname",
        "fingerprint",
    }
)
# `domain := strings.Split(email, "@")[1]`, `mxHost`: a variable named after a part of the value.
DERIVED_ATTRIBUTE_WORDS = frozenset({"domain", "host", "hostname"})


def names_a_derivation(function_name: str) -> bool:
    return any(word in DERIVING_WORDS for word in words(function_name))


def names_a_derived_attribute(variable: str) -> bool:
    tokens = words(variable)
    return bool(tokens) and tokens[-1] in DERIVED_ATTRIBUTE_WORDS
