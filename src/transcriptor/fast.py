"""Contiguous regular-tier table.

The reference interpreter is :class:`transcriptor.dense.DenseTransducer`:
a Python list of cells. This module is the same transition function stored
as flat ``array.array('i')`` buffers, addressed by ``state * k + symbol``.

The serial ``run`` walks those buffers. Indexing an ``array.array`` still
returns a Python ``int``, so that loop includes interpreter overhead.
``batch`` keeps the per-symbol work in NumPy gathers: one fancy index per
time step across the whole batch, no dict and no per-symbol object. NumPy
is imported only when ``batch`` is called.

Outputs are bit-identical to the reference, including ``unknown`` on a
missing cell or a symbol the decoder does not have a column for.
"""

from __future__ import annotations

import array
from collections.abc import Sequence

from .alphabet import coerce_input
from .dense import DenseRun, DenseTransducer
from .table import _UNKNOWN


class FlatTable:
    """Dense int32 image of a conflict-free Mealy transducer."""

    def __init__(
        self,
        states: Sequence[str],
        symbols: Sequence[str],
        start: int,
        nxt: array.array,
        off: array.array,
        leng: array.array,
        buf: array.array,
        out_symbols: Sequence[str],
    ) -> None:
        width = len(symbols)
        cells = len(states) * width
        if not (len(nxt) == len(off) == len(leng) == cells):
            raise ValueError("flat columns must have one entry per cell")
        if any(len(item) != width for item in ()):  # keep the shape check local
            raise ValueError("bad width")
        self.states = tuple(states)
        self.symbols = tuple(symbols)
        self.k = width
        self.start = start
        self.next = nxt
        self.off = off
        self.leng = leng
        self.buf = buf
        self.out_symbols = tuple(out_symbols)
        self._columns = {name: index for index, name in enumerate(self.symbols)}
        self._numpy = None
        self.level = "regular"

    @classmethod
    def from_dense(cls, dense: DenseTransducer) -> FlatTable:
        out_names: list[str] = []
        out_index: dict[str, int] = {}
        buf = array.array("i")
        nxt = array.array("i")
        off = array.array("i")
        leng = array.array("i")
        for cell_next, produced in dense._cells:
            nxt.append(cell_next)
            off.append(len(buf))
            leng.append(len(produced))
            for name in produced:
                if name not in out_index:
                    out_index[name] = len(out_names)
                    out_names.append(name)
                buf.append(out_index[name])
        return cls(dense.states, dense.symbols, dense.start_index, nxt, off, leng, buf, out_names)

    def cell(self, state: int, column: int) -> tuple[int, tuple[str, ...]]:
        """One buffer read. The index is ``state * k + column``."""
        index = state * self.k + column
        produced = tuple(
            self.out_symbols[self.buf[self.off[index] + offset]]
            for offset in range(self.leng[index])
        )
        return self.next[index], produced

    def to_bytes(self) -> bytes:
        """Little-endian int32 image. This is the packed table, not TTR1."""
        header = array.array("I", [len(self.states), self.k, self.start, len(self.buf)])
        return b"".join(part.tobytes() for part in (header, self.next, self.off, self.leng, self.buf))

    def run(self, symbols: Sequence[str] | str, *, trace: bool = False) -> DenseRun:
        names = coerce_input(symbols, _AlphabetView(self.symbols))
        state = self.start
        emitted: list[str] = []
        steps: list[tuple] = []
        lookups = 0
        width = self.k
        nxt, off, leng, buf = self.next, self.off, self.leng, self.buf
        outs = self.out_symbols
        for offset, symbol in enumerate(names):
            column = self._columns.get(symbol)
            if column is None:
                if trace:
                    steps.append((self.states[state], symbol, self.states[state], _UNKNOWN))
                return DenseRun(_UNKNOWN, steps, self.states[state], lookups, offset)
            lookups += 1
            index = state * width + column
            follow = nxt[index]
            if follow < 0:
                if trace:
                    steps.append((self.states[state], symbol, self.states[state], _UNKNOWN))
                return DenseRun(_UNKNOWN, steps, self.states[state], lookups, offset)
            produced = tuple(outs[buf[off[index] + item]] for item in range(leng[index]))
            if trace:
                steps.append((self.states[state], symbol, self.states[follow], produced))
            emitted.extend(produced)
            state = follow
        return DenseRun(tuple(emitted), steps, self.states[state], lookups, None)

    def numpy_tables(self):
        """Columnar int32 copies used by the vectorized batch path."""
        if self._numpy is None:
            import numpy as np

            self._numpy = (
                np.asarray(self.next, dtype=np.int32),
                np.asarray(self.off, dtype=np.int32),
                np.asarray(self.leng, dtype=np.int32),
                np.asarray(self.buf, dtype=np.int32),
            )
        return self._numpy

    def batch(self, rows: Sequence[Sequence[str]]) -> list[tuple[str, ...] | str]:
        """Vectorized batch. One NumPy gather per time step across the batch.

        Variable output lengths are decoded after the gather. A row that
        leaves the alphabet or the table is ``unknown``, matching ``run``.
        """
        import numpy as np

        nxt, off, leng, buf = self.numpy_tables()
        encoded: list[np.ndarray] = []
        for row in rows:
            codes = []
            bad = False
            for symbol in row:
                column = self._columns.get(symbol)
                if column is None:
                    bad = True
                    break
                codes.append(column)
            encoded.append(None if bad else np.asarray(codes, dtype=np.int32))
        valid = [row for row in encoded if row is not None]
        outputs: list[tuple[str, ...] | str] = ["unknown"] * len(rows)
        if not valid:
            return outputs
        width = max(int(row.shape[0]) for row in valid)
        batch = len(rows)
        symbols = np.zeros((batch, width), dtype=np.int32)
        lengths = np.zeros(batch, dtype=np.int32)
        alive = np.zeros(batch, dtype=bool)
        for index, row in enumerate(encoded):
            if row is None:
                continue
            alive[index] = True
            lengths[index] = row.shape[0]
            if row.shape[0]:
                symbols[index, : row.shape[0]] = row
        state = np.full(batch, self.start, dtype=np.int32)
        # Collected output ids per row. Decode happens after the timestep loop.
        collected: list[list[int]] = [[] for _ in range(batch)]
        failed = ~alive
        k = self.k
        for time in range(width):
            active = alive & ~failed & (time < lengths)
            if not bool(active.any()):
                continue
            index = state[active] * k + symbols[active, time]
            follow = nxt[index]
            begin = off[index]
            count = leng[index]
            bad = follow < 0
            # Scatter. The gather above is the lookup; this loop only decodes.
            positions = np.flatnonzero(active)
            for slot, row_index in enumerate(positions.tolist()):
                if bool(bad[slot]):
                    failed[row_index] = True
                    continue
                start = int(begin[slot])
                number = int(count[slot])
                if number:
                    collected[row_index].extend(int(item) for item in buf[start : start + number])
            state[active] = np.where(bad, state[active], follow)
        names = self.out_symbols
        for index, row in enumerate(encoded):
            if row is None or bool(failed[index]):
                outputs[index] = _UNKNOWN
            else:
                outputs[index] = tuple(names[item] for item in collected[index])
        return outputs

    def batch_codes(self, codes):
        """Letter-to-letter batch. ``codes`` is an int array of shape ``(batch, time)``.

        The loop is over time, because the next state depends on the previous
        one. Each iteration is one NumPy gather. It does not build Python
        strings. Every cell must be defined and emit exactly one symbol id.
        """
        import numpy as np

        codes = np.asarray(codes, dtype=np.int32)
        nxt, off, _leng, buf = self.numpy_tables()
        batch, width = codes.shape
        state = np.full(batch, self.start, dtype=np.int32)
        out = np.empty((batch, width), dtype=np.int32)
        k = np.int32(self.k)
        for time in range(width):
            index = state * k + codes[:, time]
            state = nxt[index]
            out[:, time] = buf[off[index]]
        return out


class _AlphabetView:
    """Just enough of an alphabet for ``coerce_input`` (single-character symbols)."""

    def __init__(self, symbols: Sequence[str]) -> None:
        self.symbols = tuple(_Name(name) for name in symbols)

    def __contains__(self, item: object) -> bool:
        if isinstance(item, str):
            return any(sym.name == item for sym in self.symbols)
        return False


class _Name:
    def __init__(self, name: str) -> None:
        self.name = name
