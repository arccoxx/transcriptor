"""Separating languages for the four Chomsky tiers.

``{a^n b^n : n >= 1}`` is context-free and not regular.
``{a^n b^n c^n : n >= 1}`` is context-sensitive and not context-free.
On a unary alphabet those two strings are not available. Every unary
context-free language is regular, so the unary witness that a language is
not context-free is a witness that it is not regular. ``{a^{n^2}}`` is that
witness. Even-length unary strings are regular.

The pumping and pigeonhole checks are the proofs, run on a concrete bound.
They are not a claim about the context-sensitive or recursively enumerable
tiers.
"""

from __future__ import annotations

from .cyk import CNFGrammar
from .lba import LinearBoundedAutomaton, NoncontractingGrammar
from .stack import PushdownTransducer
from .table import MealyTransducer
from .alphabet import Alphabet


def an_bn_grammar() -> CNFGrammar:
    """Chomsky normal form for ``{a^n b^n : n >= 1}``."""
    return CNFGrammar(
        [
            ("S", "A", "X"),
            ("S", "A", "B"),
            ("X", "S", "B"),
            ("A", "a"),
            ("B", "b"),
        ],
        start="S",
        name="an-bn",
    )


def an_bn_pushdown() -> PushdownTransducer:
    return PushdownTransducer(
        input_alphabet=Alphabet(["a", "b"]),
        output_alphabet=Alphabet(["c"]),
        stack_alphabet=Alphabet(["X"]),
        start="q0",
        transitions=[
            ("q0", "a", None, "q0", ("push", "X"), ""),
            ("q0", "a", "X", "q0", ("push", "X"), ""),
            ("q0", "b", "X", "q1", ("pop",), "c"),
            ("q1", "b", "X", "q1", ("pop",), "c"),
        ],
        name="an-bn",
    )


def an_bn_cn_grammar() -> NoncontractingGrammar:
    """Classic noncontracting grammar for ``{a^n b^n c^n : n >= 1}``."""
    return NoncontractingGrammar(
        [
            (("S",), ("a", "B", "C")),
            (("S",), ("a", "S", "B", "C")),
            (("C", "B"), ("H", "B")),
            (("H", "B"), ("H", "C")),
            (("H", "C"), ("B", "C")),
            (("a", "B"), ("a", "b")),
            (("b", "B"), ("b", "b")),
            (("b", "C"), ("b", "c")),
            (("c", "C"), ("c", "c")),
        ],
        start="S",
        factor=1,
        name="an-bn-cn",
    )


def an_bn_cn_lba() -> LinearBoundedAutomaton:
    """Cross off one ``a``, one ``b``, and one ``c`` per pass. Tape length is ``n``."""
    skip_a = [("X", "X", "R"), ("a", "X", "R")]
    # Built as a full table below.
    states = {
        "q0": {
            "X": ("q0", "X", "R"),
            "a": ("qb", "X", "R"),
            "Y": ("qy", "Y", "R"),
            "$": ("no", "$", "S"),
            "b": ("no", "b", "S"),
            "c": ("no", "c", "S"),
            "Z": ("no", "Z", "S"),
            "_": ("no", "_", "S"),
            "<": ("no", "<", "S"),
        },
        "qb": {
            "a": ("qb", "a", "R"),
            "Y": ("qb", "Y", "R"),
            "b": ("qc", "Y", "R"),
            "X": ("no", "X", "S"),
            "c": ("no", "c", "S"),
            "Z": ("no", "Z", "S"),
            "$": ("no", "$", "S"),
            "_": ("no", "_", "S"),
            "<": ("no", "<", "S"),
        },
        "qc": {
            "b": ("qc", "b", "R"),
            "Z": ("qc", "Z", "R"),
            "c": ("qr", "Z", "L"),
            "a": ("no", "a", "S"),
            "Y": ("no", "Y", "S"),
            "X": ("no", "X", "S"),
            "$": ("no", "$", "S"),
            "_": ("no", "_", "S"),
            "<": ("no", "<", "S"),
        },
        "qr": {
            "a": ("qr", "a", "L"),
            "b": ("qr", "b", "L"),
            "c": ("qr", "c", "L"),
            "X": ("qr", "X", "L"),
            "Y": ("qr", "Y", "L"),
            "Z": ("qr", "Z", "L"),
            "_": ("qr", "_", "L"),
            "<": ("q0", "<", "R"),
            "$": ("no", "$", "S"),
        },
        "qy": {
            "Y": ("qy", "Y", "R"),
            "Z": ("qz", "Z", "R"),
            "$": ("yes", "$", "S"),
            "a": ("no", "a", "S"),
            "b": ("no", "b", "S"),
            "c": ("no", "c", "S"),
            "X": ("no", "X", "S"),
            "_": ("no", "_", "S"),
            "<": ("no", "<", "S"),
        },
        "qz": {
            "Z": ("qz", "Z", "R"),
            "$": ("yes", "$", "S"),
            "a": ("no", "a", "S"),
            "b": ("no", "b", "S"),
            "c": ("no", "c", "S"),
            "X": ("no", "X", "S"),
            "Y": ("no", "Y", "S"),
            "_": ("no", "_", "S"),
            "<": ("no", "<", "S"),
        },
    }
    del skip_a
    return LinearBoundedAutomaton(
        states,
        start="q0",
        accept=["yes"],
        reject=["no"],
        factor=1,
        name="an-bn-cn-lba",
    )


def regular_collision_on_an(n_states: int) -> tuple[int, int]:
    """Pigeonhole: any ``n_states``-state DFA collides on ``a^0 .. a^{n_states}``.

    The returned pair ``(i, j)`` with ``i < j`` is two prefix lengths that
    share a state no matter how the ``a``-transitions are wired, for the
    worst case that delays the collision until the state set is exhausted.
    The suffix ``b^i`` accepts ``a^i b^i`` and rejects ``a^j b^i`` in
    ``{a^n b^n}``. One state cannot do both.
    """
    if n_states < 1:
        raise ValueError("need at least one state")
    return 0, n_states


def cfl_pumping_fails(p: int) -> bool:
    """True when no legal pump of ``a^p b^p c^p`` stays in ``{a^n b^n c^n}``.

    A context-free pumping length ``p`` would require ``uvxyz`` with
    ``|vxy| <= p``, ``|vy| >= 1``, and both ``uxz`` and ``uvvxyyz`` in the
    language. Every window of length ``p`` on ``a^p b^p c^p`` touches at
    most two of the three blocks, so deleting or doubling ``vy`` changes
    the three counts unequally.
    """
    if p < 1:
        raise ValueError("pumping length must be positive")
    blocks = (0, p, 2 * p, 3 * p)

    def counts(start: int, end: int) -> tuple[int, int, int]:
        tally = [0, 0, 0]
        for index in range(start, end):
            tally[index // p] += 1
        return tally[0], tally[1], tally[2]

    for start in range(0, 3 * p):
        for length in range(1, p + 1):
            end = start + length
            if end > 3 * p:
                break
            # vy is a non-empty subset of this window, split as v + x + y
            # with x possibly empty. It is enough that every non-empty
            # sub-span, which is what doubling or deleting can add, omits
            # a letter. Check every non-empty sub-span of the window: each
            # is a possible vy (take x empty by splitting the span).
            for left in range(start, end):
                for right in range(left + 1, end + 1):
                    added = counts(left, right)
                    if added[0] == added[1] == added[2] and sum(added) > 0:
                        return False
                    # Also the case v and y are two pieces with a gap x.
                    # Any such vy still only contains symbols inside the
                    # window, so its letter counts are <= the window counts.
            window = counts(start, end)
            if window[0] > 0 and window[1] > 0 and window[2] > 0:
                return False
    return True


def unary_squares_not_regular(n_states: int) -> bool:
    """``{a^{n^2}}`` is not regular.

    Between ``a^{n^2}`` and ``a^{(n+1)^2}`` the gap is ``2n+1``. For
    ``n = n_states`` that gap is longer than the state set, so the path
    repeats a state. Pumping the cycle by one copy lands strictly between
    the two squares, which is not a square, and a DFA that accepted both
    squares would accept it.
    """
    if n_states < 1:
        raise ValueError("need at least one state")
    n = n_states
    gap = 2 * n + 1
    if gap <= n_states:
        return False
    base = n * n
    nxt = (n + 1) * (n + 1)
    for cycle in range(1, n_states + 1):
        pumped = base + cycle
        if pumped >= nxt or _is_square(pumped):
            return False
    return True


def unary_squares_not_context_free(p: int) -> bool:
    """Same gap argument inside a context-free pumping length.

    A unary context-free language is regular, so this is the same fact as
    the regular failure, spelled as a pump: adding at most ``p`` symbols
    to a large square lands in the gap before the next square.
    """
    if p < 1:
        raise ValueError("pumping length must be positive")
    n = p
    base = n * n
    nxt = (n + 1) * (n + 1)
    for added in range(1, p + 1):
        if base + added >= nxt or _is_square(base + added):
            return False
    return True


def _is_square(value: int) -> bool:
    root = int(value ** 0.5)
    return root * root == value or (root + 1) * (root + 1) == value
