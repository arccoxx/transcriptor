"""Dense deterministic Mealy table. One cell read per input symbol.

The address is ``state_index * k + symbol_index``. States and symbols are
in the same UTF-8 order as the TTR1 encoding. A missing cell is stored, and
reading it is still one lookup; the run then abstains. A symbol the decoder
does not have a column for never touches the table.

The SHA-256 is of the canonical TTR1 bytes, not of a second layout.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from .alphabet import coerce_input
from .table import MealyTransducer, _UNKNOWN

_MISSING = -1


class DenseRun:
    """One dense-table run. ``lookups`` counts cell reads, not decoder misses."""

    __slots__ = ("final_state", "lookups", "output", "status", "trace", "trap_offset")

    def __init__(self, output, trace, final_state: str, lookups: int, trap_offset: int | None) -> None:
        self.output = output
        self.status = "unknown" if output == _UNKNOWN else "ok"
        self.trace = tuple(trace)
        self.final_state = final_state
        self.lookups = lookups
        self.trap_offset = trap_offset


class DenseTransducer:
    """Accelerator image of a conflict-free Mealy transducer."""

    def __init__(self, mealy: MealyTransducer) -> None:
        if not isinstance(mealy, MealyTransducer):
            raise TypeError("dense table is built from a MealyTransducer")
        if mealy._conflicts:
            raise ValueError("table has a conflict and has no dense encoding")
        states = mealy.states
        symbols = tuple(sym.name for sym in mealy.input_alphabet.sorted_symbols())
        state_index = {name: index for index, name in enumerate(states)}
        columns = {name: index for index, name in enumerate(symbols)}
        width = len(symbols)
        cells: list[tuple[int, tuple[str, ...]]] = [(_MISSING, ())] * (len(states) * width)
        for (state_name, symbol), (nxt, produced) in mealy._table.items():
            row = state_index[state_name]
            col = columns[symbol]
            cells[row * width + col] = (state_index[nxt], produced)
        self.mealy = mealy
        self.states = states
        self.symbols = symbols
        self.k = width
        self.start_index = state_index[mealy.start]
        self._columns = columns
        self._cells = cells
        self.level = "regular"

    @classmethod
    def from_mealy(cls, mealy: MealyTransducer) -> DenseTransducer:
        return cls(mealy)

    def __len__(self) -> int:
        return len(self._cells)

    def to_bytes(self) -> bytes:
        return self.mealy.to_bytes()

    def canonical_sha256(self) -> str:
        return hashlib.sha256(self.to_bytes()).hexdigest()

    def lookup(self, state: int, column: int) -> tuple[int, tuple[str, ...]]:
        """The only cell read. Callers that step a symbol call this once."""
        return self._cells[state * self.k + column]

    def reference_cell(self, state: str, symbol: str):
        """Dict interpreter for the same machine. Not used by ``run``."""
        return self.mealy._cell(state, symbol)

    def run(self, symbols: Sequence[str] | str, *, trace: bool = False) -> DenseRun:
        names = coerce_input(symbols, self.mealy.input_alphabet)
        state = self.start_index
        emitted: list[str] = []
        steps: list[tuple] = []
        lookups = 0
        for offset, symbol in enumerate(names):
            column = self._columns.get(symbol)
            if column is None:
                if trace:
                    steps.append((self.states[state], symbol, self.states[state], _UNKNOWN))
                return DenseRun(_UNKNOWN, steps, self.states[state], lookups, offset)
            lookups += 1
            nxt, produced = self.lookup(state, column)
            if nxt < 0:
                if trace:
                    steps.append((self.states[state], symbol, self.states[state], _UNKNOWN))
                return DenseRun(_UNKNOWN, steps, self.states[state], lookups, offset)
            if trace:
                steps.append((self.states[state], symbol, self.states[nxt], produced))
            emitted.extend(produced)
            state = nxt
        return DenseRun(tuple(emitted), steps, self.states[state], lookups, None)

    def transduce(self, symbols: Sequence[str] | str) -> tuple[str, ...] | str:
        return self.run(symbols).output
