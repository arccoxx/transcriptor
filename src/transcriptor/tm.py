"""Recursively enumerable tier: a Turing machine with a step budget.

Halting in an accept state accepts. Halting in a reject state rejects.
If the budget runs out, the result is ``unknown`` and the trace of the
steps that did run. That is not a reject. Membership is undecidable, and
the budget is not a decision procedure.

The Diophantine name in the tier registry is this same machine. A search
that stops early is ``unknown``, not a claim that no witness exists.
"""

from __future__ import annotations

from collections.abc import Sequence


class TuringRun:
    __slots__ = ("space_bound", "status", "steps", "trace")

    def __init__(self, status: str, steps: int, trace: tuple, space_bound: int) -> None:
        self.status = status
        self.steps = steps
        self.trace = trace
        self.space_bound = space_bound


class TuringMachine:
    """Deterministic single-tape machine. The tape grows to the right only.

    ``transitions[state][symbol]`` is ``(next_state, write, move)`` with
    ``move`` in ``{"L", "R", "S"}``. A missing transition inside the budget
    is ``unknown`` as well: the machine did not halt. It is not turned
    into a reject unless the table itself names a reject state and the
    run enters it.
    """

    def __init__(
        self,
        transitions: dict,
        start: str,
        accept: Sequence[str] = (),
        reject: Sequence[str] = (),
        *,
        blank: str = "_",
        name: str = "",
        step_budget: int | None = None,
    ) -> None:
        if not isinstance(start, str) or start == "":
            raise ValueError("start state must be a non-empty string")
        self.transitions = transitions
        self.start = start
        self.accept = frozenset(accept)
        self.reject = frozenset(reject)
        self.blank = blank
        self.name = name
        self.step_budget = step_budget
        self.level = "recursively-enumerable"

    def run(self, symbols: Sequence[str] | str, step_budget: int | None = None, *, trace: bool = True) -> TuringRun:
        budget = self.step_budget if step_budget is None else step_budget
        if isinstance(budget, bool) or not isinstance(budget, int) or budget < 0:
            raise ValueError("step budget must be a non-negative int")
        tape = list(symbols) if not isinstance(symbols, str) else list(symbols)
        if not tape:
            tape = [self.blank]
        head = 0
        state = self.start
        log: list[dict] = []
        for step in range(budget):
            if state in self.accept:
                return TuringRun("accept", step, tuple(log), len(tape))
            if state in self.reject:
                return TuringRun("reject", step, tuple(log), len(tape))
            if head >= len(tape):
                tape.append(self.blank)
            if head < 0:
                head = 0
            symbol = tape[head]
            trans = self.transitions.get(state, {}).get(symbol)
            if trans is None:
                if trace:
                    log.append({"state": state, "head": head, "read": symbol, "halt": "missing"})
                return TuringRun("unknown", step, tuple(log), len(tape))
            nxt, write, move = trans
            if trace:
                log.append(
                    {
                        "state": state,
                        "head": head,
                        "read": symbol,
                        "write": write,
                        "move": move,
                        "next": nxt,
                    }
                )
            tape[head] = write
            if move == "R":
                head += 1
            elif move == "L":
                head = max(0, head - 1)
            elif move != "S":
                raise ValueError(f"bad move {move!r}")
            state = nxt
        if state in self.accept:
            return TuringRun("accept", budget, tuple(log), len(tape))
        if state in self.reject:
            return TuringRun("reject", budget, tuple(log), len(tape))
        return TuringRun("unknown", budget, tuple(log), len(tape))

    def recognizes(self, symbols: Sequence[str] | str, step_budget: int | None = None) -> str:
        return self.run(symbols, step_budget, trace=False).status
