"""Cocke–Younger–Kasami recognition for Chomsky normal form.

Time is O(n^3 |G|) on an input of length n. That is the classical bound.
It is not claimed to be optimal, and it is not the regular-tier lookup bound.
"""

from __future__ import annotations

from collections.abc import Sequence


class CNFGrammar:
    """Context-free recognizer. Binary and terminal productions only.

    A production is ``(head, terminal)`` or ``(head, left, right)``. Strings
    of those lengths are accepted too. The empty string is accepted only
    when ``nullable`` is true. There is no epsilon production in the table.
    """

    def __init__(self, productions: Sequence, start: str = "S", *, nullable: bool = False, name: str = "") -> None:
        if not isinstance(start, str) or start == "":
            raise ValueError("start symbol must be a non-empty string")
        terminal: dict[str, set[str]] = {}
        binary: list[tuple[str, str, str]] = []
        for prod in productions:
            if isinstance(prod, (list, tuple)) and len(prod) == 2:
                head, symbol = prod
                if not isinstance(head, str) or not isinstance(symbol, str) or head == "" or symbol == "":
                    raise ValueError(f"bad terminal production {prod!r}")
                terminal.setdefault(symbol, set()).add(head)
            elif isinstance(prod, (list, tuple)) and len(prod) == 3:
                head, left, right = prod
                if not all(isinstance(item, str) and item != "" for item in (head, left, right)):
                    raise ValueError(f"bad binary production {prod!r}")
                binary.append((head, left, right))
            else:
                raise ValueError(f"production must have 2 or 3 fields, got {prod!r}")
        self.productions = tuple(productions)
        self.start = start
        self.nullable = bool(nullable)
        self.name = name
        self.level = "context-free"
        self._terminal = terminal
        self._binary = tuple(binary)

    def recognizes(self, symbols: Sequence[str] | str) -> str:
        return self.run(symbols).status

    def run(self, symbols: Sequence[str] | str):
        text = _as_symbols(symbols)
        if not text:
            status = "accept" if self.nullable else "reject"
            return _Decision(status, space_bound=0, steps=0)
        count = len(text)
        table: list[list[set[str]]] = [[set() for _ in range(count + 1)] for _ in range(count)]
        steps = 0
        for index, symbol in enumerate(text):
            table[index][1] = set(self._terminal.get(symbol, ()))
            steps += 1
        for length in range(2, count + 1):
            for start in range(0, count - length + 1):
                cell = table[start][length]
                for split in range(1, length):
                    left = table[start][split]
                    right = table[start + split][length - split]
                    steps += 1
                    if not left or not right:
                        continue
                    for head, first, second in self._binary:
                        if first in left and second in right:
                            cell.add(head)
        status = "accept" if self.start in table[0][count] else "reject"
        # The chart is O(n^2) cells. That is the space the recognizer uses.
        return _Decision(status, space_bound=count * count, steps=steps)


class _Decision:
    __slots__ = ("space_bound", "status", "steps", "trace")

    def __init__(self, status: str, space_bound: int, steps: int, trace: tuple = ()) -> None:
        self.status = status
        self.space_bound = space_bound
        self.steps = steps
        self.trace = trace


def _as_symbols(symbols: Sequence[str] | str) -> tuple[str, ...]:
    if isinstance(symbols, str):
        return tuple(symbols)
    return tuple(symbols)
