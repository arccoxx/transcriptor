"""Transcriptor core: finite alphabets, dense Mealy tables, Chomsky tiers.

Pure Python. The standard library is the only dependency of this package.
NumPy and torch are not imported here.
"""

from .alphabet import Alphabet, Symbol
from .compose import compose, compose_pushdown, pair_state
from .cyk import CNFGrammar
from .dense import DenseRun, DenseTransducer
from .examples import all_bits, bounded_caesar_pairs, caesar, depth_bounded_brackets, hex_shift, nested_brackets, parity
from .family import T, alphabet_of_size, dense_rotation, rotation, sparse_unicode_rotation
from .lba import LinearBoundedAutomaton, NoncontractingGrammar
from .minimize import DFA, distinguishes, equivalent, hopcroft, minimize_mealy
from .stack import PushdownTransducer, Stack
from .table import MealyTransducer, Run
from .tiers import DIOPHANTINE, TIER_REGISTRY, Tier, instantiate
from .tm import TuringMachine

__all__ = [
    "Alphabet",
    "CNFGrammar",
    "DFA",
    "DIOPHANTINE",
    "DenseRun",
    "DenseTransducer",
    "LinearBoundedAutomaton",
    "MealyTransducer",
    "NoncontractingGrammar",
    "PushdownTransducer",
    "Run",
    "Stack",
    "Symbol",
    "T",
    "TIER_REGISTRY",
    "Tier",
    "TuringMachine",
    "all_bits",
    "alphabet_of_size",
    "bounded_caesar_pairs",
    "caesar",
    "compose",
    "compose_pushdown",
    "dense_rotation",
    "depth_bounded_brackets",
    "distinguishes",
    "equivalent",
    "hex_shift",
    "hopcroft",
    "instantiate",
    "minimize_mealy",
    "nested_brackets",
    "pair_state",
    "parity",
    "rotation",
    "sparse_unicode_rotation",
]
