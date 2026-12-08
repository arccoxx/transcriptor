"""Context-sensitive tier. Decidable, with an explicit space bound.

Two machines:

- ``NoncontractingGrammar`` searches derivations and refuses any sentential
  form longer than ``factor * max(|input|, 1)``. Noncontracting productions
  cannot shrink, so length is a sound pruning bound. Membership of
  noncontracting grammars is decidable and PSPACE-complete in general.
  This search does not improve that worst case.
- ``LinearBoundedAutomaton`` is a deterministic Turing machine whose work
  tape has ``factor * max(|input|, 1)`` cells, plus a right endmarker that
  is not a work cell. The head cannot write the endmarker and cannot move
  past it. The configuration graph is finite, so the run accepts or rejects.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence


class Recognition:
    __slots__ = ("space_bound", "status", "steps", "trace")

    def __init__(self, status: str, space_bound: int, steps: int, trace: tuple = ()) -> None:
        self.status = status
        self.space_bound = space_bound
        self.steps = steps
        self.trace = trace


class NoncontractingGrammar:
    """Type-1 recognizer. Every production is at least as long on the right."""

    def __init__(self, productions: Sequence, start: str = "S", *, factor: int = 1, name: str = "") -> None:
        if not isinstance(start, str) or start == "":
            raise ValueError("start symbol must be a non-empty string")
        if isinstance(factor, bool) or not isinstance(factor, int) or factor < 1:
            raise ValueError("space factor must be a positive int")
        parsed: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
        for item in productions:
            if isinstance(item, dict):
                lhs, rhs = item["lhs"], item["rhs"]
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                lhs, rhs = item
            else:
                raise ValueError(f"bad production {item!r}")
            left = _symbols(lhs)
            right = _symbols(rhs)
            if len(left) == 0 or len(right) < len(left):
                raise ValueError(f"contracting production {left!r} -> {right!r}")
            parsed.append((left, right))
        self.productions = tuple(parsed)
        self.start = start
        self.factor = factor
        self.name = name
        self.level = "context-sensitive"

    def recognizes(self, symbols: Sequence[str] | str) -> str:
        return self.run(symbols).status

    def run(self, symbols: Sequence[str] | str) -> Recognition:
        target = _symbols(symbols)
        space_bound = self.factor * max(len(target), 1)
        start = (self.start,)
        if len(start) > space_bound and start != tuple(target):
            return Recognition("reject", space_bound, 0)
        queue: deque[tuple[str, ...]] = deque([start])
        seen = {start}
        steps = 0
        while queue:
            steps += 1
            form = queue.popleft()
            if form == tuple(target):
                return Recognition("accept", space_bound, steps)
            if len(form) > space_bound:
                continue
            for lhs, rhs in self.productions:
                width = len(lhs)
                if len(form) < width:
                    continue
                for index in range(len(form) - width + 1):
                    if form[index : index + width] != lhs:
                        continue
                    nxt = form[:index] + rhs + form[index + width :]
                    if len(nxt) > space_bound or nxt in seen:
                        continue
                    seen.add(nxt)
                    queue.append(nxt)
        return Recognition("reject", space_bound, steps)


class LinearBoundedAutomaton:
    """Deterministic LBA. Tape cells are ``factor * max(n, 1)``.

    ``transitions[state][symbol]`` is ``(next_state, write, move)`` with
    ``move`` in ``{"L", "R", "S"}``. The right end reads as ``endmarker``
    and has no write. Leaving the tape to the left, or moving right off the
    endmarker, rejects. Accept and reject states halt. A missing transition
    rejects. The run cannot return ``unknown``: the tape bound makes every
    configuration finite, and this machine is deterministic, so it halts
    or repeats a configuration, and a repeat rejects.
    """

    def __init__(
        self,
        transitions: dict,
        start: str,
        accept: Sequence[str],
        reject: Sequence[str] = (),
        *,
        factor: int = 1,
        blank: str = "_",
        endmarker: str = "$",
        name: str = "",
        kind: str = "lba",
    ) -> None:
        del kind
        if isinstance(factor, bool) or not isinstance(factor, int) or factor < 1:
            raise ValueError("space factor must be a positive int")
        if not isinstance(start, str) or start == "":
            raise ValueError("start state must be a non-empty string")
        self.transitions = transitions
        self.start = start
        self.accept = frozenset(accept)
        self.reject = frozenset(reject)
        self.factor = factor
        self.blank = blank
        self.endmarker = endmarker
        self.name = name
        self.level = "context-sensitive"

    def recognizes(self, symbols: Sequence[str] | str) -> str:
        return self.run(symbols).status

    def run(self, symbols: Sequence[str] | str, *, trace: bool = False) -> Recognition:
        raw = _symbols(symbols)
        space_bound = self.factor * max(len(raw), 1)
        if len(raw) > space_bound:
            return Recognition("reject", space_bound, 0)
        tape = list(raw) + [self.blank] * (space_bound - len(raw))
        left_end = "<"
        head = 0
        state = self.start
        steps = 0
        seen: set[tuple] = set()
        log: list[tuple] = []
        # Head -1 is the left endmarker. Head space_bound is the right endmarker.
        # Neither is a work cell. A repeated configuration rejects: the graph is finite.
        while True:
            if state in self.accept:
                return Recognition("accept", space_bound, steps, tuple(log))
            if state in self.reject:
                return Recognition("reject", space_bound, steps, tuple(log))
            if head < 0:
                reading = left_end
            elif head == space_bound:
                reading = self.endmarker
            else:
                reading = tape[head]
            key = (state, head, tuple(tape))
            if key in seen:
                return Recognition("reject", space_bound, steps, tuple(log))
            seen.add(key)
            trans = self.transitions.get(state, {}).get(reading)
            if trans is None:
                return Recognition("reject", space_bound, steps, tuple(log))
            nxt, write, move = trans
            if trace:
                log.append((state, reading, nxt, write, move, head))
            if head < 0:
                if write != left_end:
                    return Recognition("reject", space_bound, steps, tuple(log))
            elif head == space_bound:
                if write != self.endmarker:
                    return Recognition("reject", space_bound, steps, tuple(log))
            else:
                tape[head] = write
            if move == "R":
                head += 1
            elif move == "L":
                head -= 1
            elif move != "S":
                raise ValueError(f"bad move {move!r}")
            if head < -1 or head > space_bound:
                return Recognition("reject", space_bound, steps, tuple(log))
            state = nxt
            steps += 1


def _symbols(value) -> tuple[str, ...]:
    if isinstance(value, str):
        return tuple(value)
    return tuple(value)
