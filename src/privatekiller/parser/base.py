"""What the language adapters share: the members of a parsed file that read the same in every
language, and the walk over a scope's own nodes."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import ClassVar

from tree_sitter import Node

LABEL_PLACEHOLDER = "..."


def own_nodes(scope: Node, function_node_types: set[str]) -> Iterator[Node]:
    """Depth-first traversal of `scope` that stays out of the functions nested in it: a nested
    function is yielded, the nodes inside it belong to that function."""
    stack = [scope]
    while stack:
        current = stack.pop()
        yield current
        if current.type not in function_node_types or current.id == scope.id:
            stack.extend(reversed(current.children))


@dataclass
class ParsedFile:
    """A parsed file, as far as every language reads it the same way. Each adapter names its node
    types; `_is_index` is the adapter's own."""

    path: str
    source: bytes
    root: Node

    call_node_types: ClassVar[set[str]]
    # Values written in the code, which a source label never shows; fixed indexes excepted.
    value_literal_types: ClassVar[set[str]]

    def text(self, node: Node) -> str:
        return self.source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

    def walk(self, node: Node | None = None) -> Iterator[Node]:
        """Depth-first traversal of every node."""
        stack = [node or self.root]
        while stack:
            current = stack.pop()
            yield current
            stack.extend(reversed(current.children))

    def label_text(self, node: Node, key: Node | None = None) -> str:
        """The text of `node` with every value written in the code replaced by `...`: string and
        number literals at any depth (`record("4111...").Email` -> `record(...).Email`), except `key`,
        the literal that names what is read (`Get("Authorization")`), and fixed indexes (`parts[1]`)."""
        pieces: list[str] = []
        cursor = node.start_byte
        for literal in self._value_literals(node, key):
            pieces.append(self.source[cursor : literal.start_byte].decode("utf-8", errors="replace"))
            pieces.append(LABEL_PLACEHOLDER)
            cursor = literal.end_byte
        pieces.append(self.source[cursor : node.end_byte].decode("utf-8", errors="replace"))
        return "".join(pieces)

    def _value_literals(self, node: Node, key: Node | None) -> Iterator[Node]:
        stack = [node]
        while stack:
            current = stack.pop()
            if current.type in self.value_literal_types and current != key and not self._is_index(current):
                yield current
                continue
            stack.extend(reversed(current.children))


@dataclass
class UnindexedFile(ParsedFile):
    """A parsed PHP or script file. It is scanned and dropped, so it keeps the list of its nodes,
    and it answers by walking up the tree what GoFile answers from its indexes."""

    function_node_types: ClassVar[set[str]]
    class_node_types: ClassVar[set[str]]
    index_node_types: ClassVar[set[str]]
    # Statement lists, and the statements whose bodies run on some paths only (see `covers`).
    statement_list_types: ClassVar[set[str]]
    branching_types: ClassVar[set[str]]

    _all_nodes: list[Node] | None = field(default=None, init=False, repr=False)

    def walk(self, node: Node | None = None) -> Iterator[Node]:
        """Depth-first traversal of every node. The nodes of the whole tree are listed once: the
        classifier and the scan each walk it several times."""
        if node is not None:
            return super().walk(node)
        if self._all_nodes is None:
            self._all_nodes = list(super().walk())
        return iter(self._all_nodes)

    def calls(self) -> Iterator[Node]:
        for node in self.walk():
            if node.type in self.call_node_types:
                yield node

    def enclosing_function(self, node: Node) -> Node | None:
        current = node.parent
        while current is not None:
            if current.type in self.function_node_types:
                return current
            current = current.parent
        return None

    def _enclosing_class(self, node: Node) -> Node | None:
        current = node.parent
        while current is not None and current.type not in self.class_node_types:
            current = current.parent
        return current

    def _is_index(self, literal: Node) -> bool:
        parent = literal.parent
        return (
            parent is not None
            and parent.type in self.index_node_types
            and parent.named_children[0] != literal
        )

    def result_position(self, _name: str, _value: Node) -> int:
        """A call has a single result."""
        return 0

    def covers(self, assigned: Node, use: Node) -> bool:
        """Whether an assignment holding `assigned` runs on every path to `use`: it is not part of a
        conditional expression (`_assigned_conditionally`, each language's own), and the innermost
        branch body around it contains `use`. Without braces a body is one statement, so
        `if (c) x = 1; else log(x);` does not cover the log call."""
        if self._assigned_conditionally(assigned):
            return False
        scope = self._branch_scope(assigned)
        return scope is None or (scope.start_byte <= use.start_byte and use.end_byte <= scope.end_byte)

    def _branch_scope(self, node: Node) -> Node | None:
        current = node
        while current.parent is not None:
            parent = current.parent
            if parent.type in self.statement_list_types:
                return parent
            if parent.type in self.branching_types and parent.child_by_field_name("condition") != current:
                return current
            current = parent
        return None
