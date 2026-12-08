"""The family ``T(Σ_in, Σ_out, level)``, parameterized by alphabet size.

``k = 1, 2, 26, 256`` are the same kind of argument. A Unicode-sized
alphabet is a decoder from code point to a short column index. The dense
table has one column per declared symbol, not one column per scalar value.
"""

from __future__ import annotations

from .alphabet import Alphabet
from .dense import DenseTransducer
from .table import MealyTransducer
from .tiers import Tier, instantiate


def alphabet_of_size(k: int) -> Alphabet:
    """A concrete alphabet with ``k`` symbols. ``k = 26`` is ``A``..``Z``.

    ``k = 256`` is the byte alphabet ``chr(0)`` .. ``chr(255)``, each one
    character, so a ``str`` is a legal input. Other sizes use ``s0`` ..
    ``s{k-1}`` except ``k = 1`` (``a``) and ``k = 2`` (``0``, ``1``).
    """
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("alphabet size must be a positive int")
    if k == 1:
        names = ["a"]
    elif k == 2:
        names = ["0", "1"]
    elif k == 26:
        names = [chr(ord("A") + i) for i in range(26)]
    elif k == 256:
        names = [chr(i) for i in range(256)]
    else:
        names = [f"s{i}" for i in range(k)]
    return Alphabet(names, name=f"k{k}")


def rotation(k: int) -> MealyTransducer:
    """One-state map sending symbol ``i`` to symbol ``i + 1`` (mod ``k``)."""
    alphabet = alphabet_of_size(k)
    names = [sym.name for sym in alphabet.symbols]
    rows = [("q0", names[i], "q0", names[(i + 1) % k]) for i in range(k)]
    return MealyTransducer(
        input_alphabet=alphabet,
        output_alphabet=alphabet,
        start="q0",
        transitions=rows,
        name=f"rotate-{k}",
        accepting=("q0",),
    )


def sparse_unicode_rotation() -> MealyTransducer:
    """Three columns for code points that sit far apart in Unicode.

    The declared alphabet is the column set. A dense table over all scalar
    values is not allocated.
    """
    names = ["A", "\U0001F600", "\U00010000"]
    alphabet = Alphabet(names, name="unicode-sparse")
    rows = [("q0", names[i], "q0", names[(i + 1) % 3]) for i in range(3)]
    return MealyTransducer(
        input_alphabet=alphabet,
        output_alphabet=alphabet,
        start="q0",
        transitions=rows,
        name="unicode-sparse-rotate",
    )


def T(sigma_in: Alphabet, sigma_out: Alphabet, level: Tier | str, **kwargs):
    """Build ``T(Σ_in, Σ_out, level)``.

    ``level`` is a :class:`Tier` or one of ``regular``, ``context-free``,
    ``context-sensitive``, ``recursively-enumerable``. The remaining
    keyword arguments are the machine: transitions for a transducer or a
    Turing machine, productions for a grammar.
    """
    if isinstance(level, str):
        level = Tier(level)
    if level is Tier.CONTEXT_FREE and "productions" in kwargs:
        return instantiate(level, productions=kwargs.pop("productions"), **kwargs)
    if level in {Tier.CONTEXT_SENSITIVE, Tier.RECURSIVELY_ENUMERABLE} and "productions" in kwargs:
        return instantiate(level, **kwargs)
    if level is Tier.CONTEXT_SENSITIVE and kwargs.get("kind") == "lba":
        return instantiate(level, **kwargs)
    if level is Tier.RECURSIVELY_ENUMERABLE or (level is Tier.CONTEXT_SENSITIVE and "transitions" in kwargs):
        return instantiate(level, **kwargs)
    return instantiate(
        level,
        input_alphabet=sigma_in,
        output_alphabet=sigma_out,
        **kwargs,
    )


def dense_rotation(k: int) -> DenseTransducer:
    return DenseTransducer.from_mealy(rotation(k))
