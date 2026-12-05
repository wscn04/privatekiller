"""Language adapters. Everything syntax-specific lives here; the analyzer only sees `SourceFile`."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Protocol

from tree_sitter import Node

from .go import GoFile, GoParseError, parse_go, parse_go_source
from .javascript import (
    SCRIPT_SUFFIXES,
    JavaScriptFile,
    JavaScriptParseError,
    parse_javascript,
    parse_javascript_source,
)
from .php import PhpFile, PhpParseError, parse_php, parse_php_source

GO_SUFFIXES = {".go"}
PHP_SUFFIXES = {".php", ".phtml", ".inc"}


class SourceFile(Protocol):
    """What the analyzer, taint tracker and classifiers need from a parsed file."""

    path: str
    source: bytes
    root: Node
    language: str
    call_node_types: set[str]

    def text(self, node: Node) -> str: ...
    def walk(self, node: Node | None = None) -> Iterator[Node]: ...
    def calls(self) -> Iterable[Node]: ...
    def enclosing_function(self, node: Node) -> Node | None: ...
    def function_name(self, node: Node) -> str: ...
    def method_name(self, call: Node) -> str: ...
    def call_kind(self, call: Node) -> str | None: ...
    def receiver(self, call: Node) -> str | None: ...
    def arguments(self, call: Node) -> list[Node]: ...
    def error_constructions(self) -> Iterator[tuple[Node, str, Node]]: ...
    def is_pair_literal(self, node: Node) -> bool: ...
    def pairs(self, node: Node) -> list[tuple[Node | None, Node]]: ...
    def string_literal(self, node: Node) -> str | None: ...
    def key_name(self, key: Node) -> str | None: ...
    def concat_parts(self, node: Node) -> list[Node]: ...
    def assignments(self, scope: Node) -> list[tuple[str, Node, int]]: ...
    def variables(self, expression: Node) -> list[str]: ...
    def is_append(self, value: Node) -> bool: ...
    def covers(self, assigned: Node, use: Node) -> bool: ...
    def result_position(self, name: str, value: Node) -> int: ...


def language_of(path: str | Path) -> str | None:
    suffix = Path(path).suffix
    if suffix in GO_SUFFIXES:
        return "go"
    if suffix in PHP_SUFFIXES:
        return "php"
    if suffix in SCRIPT_SUFFIXES:
        return "javascript"
    return None


def parse_source(path: str | Path) -> SourceFile:
    """Parse a file by suffix; raises a SourceParseError (PhpParseError, ...) on malformed input."""
    language = language_of(path)
    if language == "go":
        return parse_go(path)
    if language == "javascript":
        return parse_javascript(path)
    return parse_php(path)


__all__ = [
    "GO_SUFFIXES",
    "PHP_SUFFIXES",
    "SCRIPT_SUFFIXES",
    "GoFile",
    "GoParseError",
    "JavaScriptFile",
    "JavaScriptParseError",
    "PhpFile",
    "PhpParseError",
    "SourceFile",
    "language_of",
    "parse_go",
    "parse_go_source",
    "parse_javascript",
    "parse_javascript_source",
    "parse_php",
    "parse_php_source",
    "parse_source",
]
