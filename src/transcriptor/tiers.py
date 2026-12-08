"""Chomsky tiers. All four levels are runnable. None of them is faked.

Type-3 (regular) is the Mealy transducer. Type-2 (context-free) is the
one-stack pushdown machine, and a CNF grammar is recognized by CYK when
``productions`` is passed. Type-1 (context-sensitive) is a noncontracting
grammar or a linear-bounded automaton, both decidable inside an explicit
space bound. Type-0 (recursively enumerable), including the Diophantine
name, is a Turing machine with a step budget: exhausting the budget returns
``unknown`` and does not reject.

The vendored copy in pure-symbolic-lm raised NotImplementedError for type-1
and type-0. This repository is where those tiers are implemented.
"""

from __future__ import annotations

import enum

from .stack import PushdownTransducer
from .table import MealyTransducer

_CONTEXT_SENSITIVE = (
    "Chomsky tier context-sensitive (type-1) is a linear-bounded automaton "
    "or a noncontracting grammar. Membership is decidable inside the stated "
    "space bound. It is PSPACE-complete in general; this runner does not "
    "claim a better worst case."
)
_RECURSIVELY_ENUMERABLE = (
    "Chomsky tier recursively-enumerable (type-0) is a Turing machine with "
    "a step budget. The architecture's Diophantine tier (MRDP) is this same "
    "tier. Exhausting the budget returns unknown. A bounded search is not "
    "reported as a reject, and it is not a decision procedure."
)


class Tier(enum.Enum):
    REGULAR = "regular"
    CONTEXT_FREE = "context-free"
    CONTEXT_SENSITIVE = "context-sensitive"
    RECURSIVELY_ENUMERABLE = "recursively-enumerable"


TIER_REGISTRY = {
    Tier.REGULAR: {
        "status": "implemented",
        "chomsky_type": 3,
        "factory": MealyTransducer,
        "message": "",
    },
    Tier.CONTEXT_FREE: {
        "status": "implemented",
        "chomsky_type": 2,
        "factory": PushdownTransducer,
        "message": "",
    },
    Tier.CONTEXT_SENSITIVE: {
        "status": "implemented",
        "chomsky_type": 1,
        "factory": "context-sensitive",
        "message": _CONTEXT_SENSITIVE,
    },
    Tier.RECURSIVELY_ENUMERABLE: {
        "status": "implemented",
        "chomsky_type": 0,
        "factory": "recursively-enumerable",
        "message": _RECURSIVELY_ENUMERABLE,
    },
}


# The architecture's name for the unrestricted tier. Same refusal as type-0.
DIOPHANTINE = Tier.RECURSIVELY_ENUMERABLE


def instantiate(tier: Tier, *args, **kwargs):
    """Build the device for a tier.

    Regular builds a Mealy transducer. Context-free builds a pushdown
    transducer, unless ``productions`` is set, in which case it builds a
    CNF grammar for CYK. Context-sensitive builds a linear-bounded automaton
    when ``kind="lba"`` or ``transitions`` is set, and a noncontracting
    grammar otherwise. Recursively enumerable, including ``DIOPHANTINE``,
    builds a Turing machine.
    """
    if not isinstance(tier, Tier):
        raise TypeError(f"unknown tier {tier!r}; expected a Tier")
    if tier is Tier.REGULAR:
        return MealyTransducer(*args, **kwargs)
    if tier is Tier.CONTEXT_FREE:
        if "productions" in kwargs:
            from .cyk import CNFGrammar

            return CNFGrammar(*args, **kwargs)
        return PushdownTransducer(*args, **kwargs)
    if tier is Tier.CONTEXT_SENSITIVE:
        kind = kwargs.get("kind")
        if kind == "lba" or ("transitions" in kwargs and "productions" not in kwargs):
            from .lba import LinearBoundedAutomaton

            return LinearBoundedAutomaton(*args, **kwargs)
        from .lba import NoncontractingGrammar

        return NoncontractingGrammar(*args, **kwargs)
    from .tm import TuringMachine

    return TuringMachine(*args, **kwargs)
