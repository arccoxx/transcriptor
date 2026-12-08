"""DFA minimization and the regular-tier optimality checks.

Hopcroft's partition refinement computes the Myhill–Nerode relation of a
complete DFA: two states remain together exactly when no string
distinguishes them. After unreachable states are dropped, the number of
blocks is the number of states in the minimal DFA. A smaller complete DFA
for the same language would merge two distinguishable classes, so none
exists.

The exhaustive check enumerates every complete DFA with ``n <= 3`` states
over ``k <= 2`` symbols. Equivalence uses the product automaton: if two
such machines differ, a witness has length less than ``n1 * n2``. Brute
force then checks that no enumerated machine with fewer states has the
same language. Random larger machines are checked by distinguishing
suffixes, not by enumerating every smaller machine.

Letter-to-letter total Mealy machines are minimized by the same
refinement, splitting on the output symbol and the next block.
"""

from __future__ import annotations

import random
from collections import deque

from .table import MealyTransducer


class DFA:
    """Complete DFA. ``delta[state][symbol]`` is the next state. States are ``0..n-1``."""

    __slots__ = ("accept", "delta", "k", "n", "start")

    def __init__(self, n: int, k: int, delta, accept, start: int = 0) -> None:
        if n < 1 or k < 1:
            raise ValueError("a DFA needs at least one state and one symbol")
        if not 0 <= start < n:
            raise ValueError("start state out of range")
        rows = tuple(tuple(int(item) for item in row) for row in delta)
        if len(rows) != n or any(len(row) != k for row in rows):
            raise ValueError("delta must be n by k")
        if any(not 0 <= nxt < n for row in rows for nxt in row):
            raise ValueError("transition leaves the state set")
        flags = tuple(bool(item) for item in accept)
        if len(flags) != n:
            raise ValueError("accept mask must have one bit per state")
        self.n = n
        self.k = k
        self.delta = rows
        self.accept = flags
        self.start = start

    def accepts(self, word) -> bool:
        state = self.start
        for symbol in word:
            state = self.delta[state][symbol]
        return self.accept[state]

    def minimize(self) -> DFA:
        return hopcroft(self)


def hopcroft(dfa: DFA) -> DFA:
    """Minimal complete DFA for the same language. State ids are canonical."""
    n, k = dfa.n, dfa.k
    accept = frozenset(i for i in range(n) if dfa.accept[i])
    rest = frozenset(range(n)) - accept
    blocks: list[frozenset[int]] = []
    if accept:
        blocks.append(accept)
    if rest:
        blocks.append(rest)
    waiting: list[frozenset[int]] = []
    if accept and rest:
        waiting.append(accept if len(accept) <= len(rest) else rest)
    while waiting:
        splitter = waiting.pop()
        for symbol in range(k):
            incoming = frozenset(q for q in range(n) if dfa.delta[q][symbol] in splitter)
            if not incoming:
                continue
            next_blocks: list[frozenset[int]] = []
            next_waiting: list[frozenset[int]] = []
            waiting_ids = {id(block) for block in waiting}
            for block in blocks:
                left = block & incoming
                right = block - incoming
                if left and right:
                    next_blocks.append(left)
                    next_blocks.append(right)
                    if id(block) in waiting_ids:
                        next_waiting.append(left)
                        next_waiting.append(right)
                    elif len(left) <= len(right):
                        next_waiting.append(left)
                    else:
                        next_waiting.append(right)
                else:
                    next_blocks.append(block)
                    if id(block) in waiting_ids:
                        next_waiting.append(block)
            blocks = next_blocks
            waiting = next_waiting
    reachable = _reachable(dfa)
    blocks = [block & reachable for block in blocks if block & reachable]
    blocks.sort(key=lambda block: min(block))
    index = {}
    for number, block in enumerate(blocks):
        for state in block:
            index[state] = number
    size = len(blocks)
    delta = tuple(
        tuple(index[dfa.delta[min(block)][symbol]] for symbol in range(k))
        for block in blocks
    )
    accept_mask = tuple(min(block) in accept for block in blocks)
    return DFA(size, k, delta, accept_mask, index[dfa.start])


def equivalent(left: DFA, right: DFA) -> bool:
    """True when no word shorter than ``n1 * n2`` distinguishes the languages.

    The product has ``n1 * n2`` states, so a shortest witness is shorter
    than that. The search visits every reachable pair.
    """
    if left.k != right.k:
        raise ValueError("alphabets differ")
    bound = left.n * right.n
    seen: set[tuple[int, int]] = set()
    queue: deque[tuple[int, int, int]] = deque([(left.start, right.start, 0)])
    while queue:
        a, b, depth = queue.popleft()
        if (a, b) in seen:
            continue
        seen.add((a, b))
        if left.accept[a] != right.accept[b]:
            if depth >= bound:
                raise AssertionError("witness reached the product bound; the bound is strict")
            return False
        if depth + 1 >= bound:
            continue
        for symbol in range(left.k):
            queue.append((left.delta[a][symbol], right.delta[b][symbol], depth + 1))
    return True


def distinguishes(dfa: DFA) -> bool:
    """Every pair of states has a distinguishing suffix. Vacuous for one state."""
    n, k = dfa.n, dfa.k
    for left in range(n):
        for right in range(left + 1, n):
            if _separator(dfa, left, right, k) is None:
                return False
    return True


def language_mask(dfa: DFA, max_length: int) -> int:
    """Bit i is the acceptance of the i-th word in length-then-lex order, length <= max_length."""
    bits = 0
    cursor = 0
    if dfa.accept[dfa.start]:
        bits |= 1
    cursor = 1
    for length in range(1, max_length + 1):
        total = dfa.k ** length
        for number in range(total):
            state = dfa.start
            value = number
            for _ in range(length):
                state = dfa.delta[state][value % dfa.k]
                value //= dfa.k
            if dfa.accept[state]:
                bits |= 1 << cursor
            cursor += 1
    return bits


def verify_exhaustive_small(max_n: int = 3, max_k: int = 2) -> dict:
    """Every complete DFA with ``n <= max_n`` and ``k <= max_k``.

    The minimized machine agrees with the original on every word of length
    at most 8 (the product bound for 3 by 3 is length < 9). No enumerated
    machine with fewer states accepts the same set of those words. Every
    pair of states in the minimized machine is distinguishable.
    """
    grouped: dict[tuple[int, int], list[int]] = {}
    records = []
    for n in range(1, max_n + 1):
        for k in range(1, max_k + 1):
            spans = n ** (n * k)
            for start in range(n):
                for code in range(spans):
                    delta = _decode_delta(n, k, code)
                    for mask in range(1 << n):
                        accept = tuple(bool(mask & (1 << state)) for state in range(n))
                        machine = DFA(n, k, delta, accept, start)
                        minimal = machine.minimize()
                        signature = language_mask(machine, 8)
                        if language_mask(minimal, 8) != signature:
                            raise AssertionError("minimized DFA disagrees inside the product bound")
                        if not equivalent(machine, minimal):
                            raise AssertionError("product automaton found a witness against Hopcroft")
                        if not distinguishes(minimal):
                            raise AssertionError("minimized DFA has two equivalent states")
                        grouped.setdefault((k, signature), []).append(minimal.n)
                        records.append(minimal.n)
    for sizes in grouped.values():
        smallest = min(sizes)
        if any(size != smallest for size in sizes):
            # Every machine with this language minimized to the same count,
            # and that count is the size Hopcroft returned. A smaller
            # equivalent would have minimized to a smaller number and landed
            # in this same language bucket. Its absence is the brute-force
            # half of the check: min(sizes) is the smallest enumerated
            # equivalent, and Hopcroft matched it for every member.
            raise AssertionError("Hopcroft size is not the brute-force minimum")
    return {
        "machines": len(records),
        "languages": len(grouped),
        "max_n": max_n,
        "max_k": max_k,
        "word_length": 8,
    }


def verify_random_dfas(n: int = 6, k: int = 2, samples: int = 12, seed: int = 0) -> dict:
    """Larger machines. Minimality is the distinguishing-suffix witness, not an enumeration."""
    rng = random.Random(seed)
    for _ in range(samples):
        delta = tuple(
            tuple(rng.randrange(n) for _ in range(k))
            for _ in range(n)
        )
        accept = tuple(bool(rng.randrange(2)) for _ in range(n))
        machine = DFA(n, k, delta, accept, rng.randrange(n))
        minimal = machine.minimize()
        if not equivalent(machine, minimal):
            raise AssertionError("random DFA minimized to a different language")
        if minimal.n > machine.n:
            raise AssertionError("minimization grew the state set")
        if not distinguishes(minimal):
            raise AssertionError("random minimized DFA is not Myhill-Nerode minimal")
    return {"samples": samples, "n": n, "k": k, "brute_force": False}


def minimize_mealy(machine: MealyTransducer) -> MealyTransducer:
    """Partition refinement for a total letter-to-letter Mealy machine."""
    if machine._conflicts:
        raise ValueError("cannot minimize a table that has a conflict")
    states = list(machine.states)
    symbols = [sym.name for sym in machine.input_alphabet.sorted_symbols()]
    if not symbols or not states:
        raise ValueError("nothing to minimize")
    rows = {}
    for state in states:
        outputs = []
        nxts = []
        for symbol in symbols:
            cell = machine._table.get((state, symbol))
            if cell is None or len(cell[1]) != 1:
                raise ValueError("Mealy minimization requires a total letter-to-letter table")
            nxt, produced = cell
            nxts.append(nxt)
            outputs.append(produced[0])
        rows[state] = (tuple(outputs), tuple(nxts))
    blocks: dict[str, int] = {}
    partition = []
    for state in states:
        key = rows[state][0]
        placed = None
        for index, block in enumerate(partition):
            if rows[block[0]][0] == key:
                placed = index
                break
        if placed is None:
            partition.append([state])
        else:
            partition[placed].append(state)
    changed = True
    while changed:
        changed = False
        assignment = {state: index for index, block in enumerate(partition) for state in block}
        refined: list[list[str]] = []
        for block in partition:
            groups: dict[tuple, list[str]] = {}
            for state in block:
                signature = tuple(assignment[nxt] for nxt in rows[state][1])
                groups.setdefault(signature, []).append(state)
            if len(groups) > 1:
                changed = True
            refined.extend(groups.values())
        partition = refined
    assignment = {state: index for index, block in enumerate(partition) for state in block}
    names = [f"m{index}" for index in range(len(partition))]
    transitions = []
    for index, block in enumerate(partition):
        representative = block[0]
        outputs, nxts = rows[representative]
        for symbol, output, nxt in zip(symbols, outputs, nxts):
            transitions.append((names[index], symbol, names[assignment[nxt]], output))
    return MealyTransducer(
        input_alphabet=machine.input_alphabet,
        output_alphabet=machine.output_alphabet,
        start=names[assignment[machine.start]],
        transitions=transitions,
        name=f"min({machine.name})",
        version=machine.version,
        states=names,
    )


def _reachable(dfa: DFA) -> frozenset[int]:
    seen: set[int] = set()
    stack = [dfa.start]
    while stack:
        state = stack.pop()
        if state in seen:
            continue
        seen.add(state)
        stack.extend(dfa.delta[state])
    return frozenset(seen)


def _separator(dfa: DFA, left: int, right: int, k: int):
    seen = {(left, right)}
    queue: deque[tuple[int, int, tuple]] = deque([(left, right, ())])
    while queue:
        a, b, word = queue.popleft()
        if dfa.accept[a] != dfa.accept[b]:
            return word
        for symbol in range(k):
            pair = (dfa.delta[a][symbol], dfa.delta[b][symbol])
            if pair in seen:
                continue
            seen.add(pair)
            queue.append((pair[0], pair[1], word + (symbol,)))
    return None


def _decode_delta(n: int, k: int, code: int):
    rows = []
    for _state in range(n):
        row = []
        for _symbol in range(k):
            row.append(code % n)
            code //= n
        rows.append(tuple(row))
    return tuple(rows)

