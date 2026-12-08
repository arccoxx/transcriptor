"""Naval Research Lab letter-to-sound rules as two flat tables.

The correctness oracle is the same left-to-right, first-match scan the
consumer runs with Python regular expressions (Elovitz 1976, via the
public rule table). The accelerator does not call ``re`` on the hot path.

Two contiguous tables, each addressed by ``state * k + symbol``:

- Right to left.  The state is the reachable summary of "which rule
  patterns match a prefix of the suffix". One lookup per character.
- Left to right.  The left-context product (a few hundred states) plus
  ``win[left, annotation]`` chooses the rule. One lookup per character.

That is a pipeline of two deterministic tables, which is the composition
in the core-circuit note. It is not one product table: the paired input
alphabet would be characters times annotation states. Lookups are two per
character, and the benchmark says so. A missing rule abstains with
``unknown`` and does not invent a phoneme.
"""

from __future__ import annotations

import array
import json
import re
from collections import deque
from pathlib import Path

_CLASSES = {
    "#": "[AEIOUY]+",
    ".": "[BDVGJLMNRWZ]",
    "%": "(?:ER|E|ES|ED|ING|ELY)",
    "&": "(?:S|C|G|Z|X|J|CH|SH)",
    "@": "(?:T|S|R|D|L|Z|N|J|TH|CH|SH)",
    "^": "[BCDFGHJKLMNPQRSTVWXZ]",
    "+": "[EIY]",
    ":": "[BCDFGHJKLMNPQRSTVWXZ]*",
}
_CLASS_RE = re.compile("([#.%&@^+:])")
_RULE_RE = re.compile(r"^([#.%&@^+: A-Z']*)\[([^]]+)\]([#.%&@^+: A-Z']*)=(.+)$")


def _subst(text: str) -> str:
    return _CLASS_RE.sub(lambda match: _CLASSES[match.group(1)], text)


def _phonemes(result: str) -> tuple[str, ...]:
    body = result[1:] if result.startswith("=") else result
    body = body.strip()
    if body.startswith("/") and body.endswith("/") and len(body) >= 2:
        body = body[1:-1]
    tokens = []
    for token in body.split():
        if token.startswith("<") and token.endswith(">"):
            continue
        tokens.append(token)
    return tuple(tokens)


def normalize(text: str) -> str:
    """Same padding and punctuation split as the consumer rule runner."""
    normalized = " " + text.upper() + " "
    normalized = re.sub(r"([^A-Z ]+)", r" \1 ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    if not normalized.startswith(" "):
        normalized = " " + normalized
    if not normalized.endswith(" "):
        normalized += " "
    return normalized


def _parse(regex: str):
    index = 0

    def peek():
        return regex[index] if index < len(regex) else None

    def atom():
        nonlocal index
        char = peek()
        if char == "(":
            index += 1
            if regex.startswith("?:", index):
                index += 2
            node = alt()
            if peek() != ")":
                raise ValueError(f"unbalanced {regex!r}")
            index += 1
            return node
        if char == "[":
            index += 1
            chars = []
            while peek() not in (None, "]"):
                chars.append(regex[index])
                index += 1
            index += 1
            return ("class", frozenset(chars))
        if char is None:
            raise ValueError(f"truncated {regex!r}")
        index += 1
        return ("any",) if char == "." else ("lit", char)

    def factor():
        nonlocal index
        node = atom()
        while peek() in {"*", "+", "?"}:
            op = regex[index]
            index += 1
            node = (op, node)
        return node

    def concat():
        nodes = []
        while peek() not in (None, ")", "|"):
            nodes.append(factor())
        node = ("eps",)
        for nxt in nodes:
            node = nxt if node[0] == "eps" else ("cat", node, nxt)
        return node

    def alt():
        nonlocal index
        node = concat()
        while peek() == "|":
            index += 1
            node = ("alt", node, concat())
        return node

    tree = alt()
    if peek() is not None:
        raise ValueError(f"tail {regex[index:]!r} in {regex!r}")
    return tree


class _NFA:
    def __init__(self) -> None:
        self.n = 0
        self.edges: list[tuple] = []

    def fresh(self) -> int:
        made = self.n
        self.n += 1
        return made

    def add(self, src: int, symbol, dst: int) -> None:
        self.edges.append((src, symbol, dst))


def _add(nfa: _NFA, tree, src: int, dst: int) -> None:
    kind = tree[0]
    if kind == "eps":
        nfa.add(src, None, dst)
    elif kind == "lit":
        nfa.add(src, tree[1], dst)
    elif kind == "any":
        nfa.add(src, "ANY", dst)
    elif kind == "class":
        for char in tree[1]:
            nfa.add(src, char, dst)
    elif kind == "cat":
        mid = nfa.fresh()
        _add(nfa, tree[1], src, mid)
        _add(nfa, tree[2], mid, dst)
    elif kind == "alt":
        left_s, left_t, right_s, right_t = nfa.fresh(), nfa.fresh(), nfa.fresh(), nfa.fresh()
        nfa.add(src, None, left_s)
        nfa.add(src, None, right_s)
        _add(nfa, tree[1], left_s, left_t)
        _add(nfa, tree[2], right_s, right_t)
        nfa.add(left_t, None, dst)
        nfa.add(right_t, None, dst)
    elif kind == "*":
        loop_s, loop_t = nfa.fresh(), nfa.fresh()
        nfa.add(src, None, loop_s)
        nfa.add(src, None, dst)
        _add(nfa, tree[1], loop_s, loop_t)
        nfa.add(loop_t, None, loop_s)
        nfa.add(loop_t, None, dst)
    elif kind == "+":
        loop_s, loop_t = nfa.fresh(), nfa.fresh()
        nfa.add(src, None, loop_s)
        _add(nfa, tree[1], loop_s, loop_t)
        nfa.add(loop_t, None, loop_s)
        nfa.add(loop_t, None, dst)
    elif kind == "?":
        loop_s, loop_t = nfa.fresh(), nfa.fresh()
        nfa.add(src, None, loop_s)
        nfa.add(src, None, dst)
        _add(nfa, tree[1], loop_s, loop_t)
        nfa.add(loop_t, None, dst)
    else:
        raise ValueError(kind)


def _determinize(nfa: _NFA, alphabet: tuple[str, ...], accept_of: dict[int, int]):
    eps = [[] for _ in range(nfa.n)]
    trans: list[dict] = [{} for _ in range(nfa.n)]
    any_dest = [[] for _ in range(nfa.n)]
    for src, symbol, dst in nfa.edges:
        if symbol is None:
            eps[src].append(dst)
        elif symbol == "ANY":
            any_dest[src].append(dst)
        else:
            trans[src].setdefault(symbol, []).append(dst)

    def close(seeds):
        stack = list(seeds)
        seen = set(seeds)
        while stack:
            state = stack.pop()
            for dst in eps[state]:
                if dst not in seen:
                    seen.add(dst)
                    stack.append(dst)
        return frozenset(seen)

    start = close([0] if 0 in accept_of or True else [])
    # start id is passed separately; caller uses node 0 only when it built it so.
    return eps, trans, any_dest, close


def _compile_dfa(nfa: _NFA, start: int, alphabet: tuple[str, ...], accept_bits_of: dict[int, int]):
    eps = [[] for _ in range(nfa.n)]
    trans: list[dict] = [{} for _ in range(nfa.n)]
    any_dest = [[] for _ in range(nfa.n)]
    for src, symbol, dst in nfa.edges:
        if symbol is None:
            eps[src].append(dst)
        elif symbol == "ANY":
            any_dest[src].append(dst)
        else:
            trans[src].setdefault(symbol, []).append(dst)

    def close(seeds):
        stack = list(seeds)
        seen = set(seeds)
        while stack:
            state = stack.pop()
            for dst in eps[state]:
                if dst not in seen:
                    seen.add(dst)
                    stack.append(dst)
        return frozenset(seen)

    start_set = close([start])
    index = {start_set: 0}
    order = [start_set]
    queue = deque([start_set])
    rows: list[list[int]] = []
    bits: list[int] = []
    while queue:
        current = queue.popleft()
        mask = 0
        for state in current:
            bit = accept_bits_of.get(state)
            if bit is not None:
                mask |= 1 << bit
        bits.append(mask)
        row = []
        for char in alphabet:
            dest = []
            for state in current:
                dest.extend(trans[state].get(char, ()))
                dest.extend(any_dest[state])
            nxt = close(dest) if dest else frozenset()
            if nxt not in index:
                index[nxt] = len(index)
                order.append(nxt)
                queue.append(nxt)
            row.append(index[nxt])
        rows.append(row)
    return rows, bits


def _load_rules(table: dict) -> list[dict]:
    rules = []
    for group in sorted(table, key=lambda key: (-len(key), key)):
        for line in table[group]:
            match = _RULE_RE.match(line.strip())
            if not match:
                continue
            left, current, right, result = match.groups()
            rules.append(
                {
                    "left": left,
                    "current": current,
                    "right": right,
                    "left_re": re.compile(_subst(left) + r"$"),
                    "right_re": re.compile("^" + re.escape(current) + _subst(right)),
                    "n": len(current),
                    "phon": _phonemes(result),
                }
            )
    return rules


def reference_g2p(table: dict, text: str) -> str:
    """Python-``re`` scan. This is the oracle the flat tables are checked against."""
    rules = table["_compiled"] if isinstance(table, dict) and "_compiled" in table else None
    if rules is None:
        rules = _load_rules(table)
    normalized = normalize(text)
    index = 1
    pieces: list[str] = []
    missed = False
    while index < len(normalized):
        if normalized[index] == " ":
            index += 1
            continue
        prefix = normalized[:index]
        rest = normalized[index:]
        chosen = None
        for rule in rules:
            if rule["left_re"].search(prefix) and rule["right_re"].search(rest):
                chosen = rule
                break
        if chosen is None:
            missed = True
            index += 1
            continue
        pieces.extend(chosen["phon"])
        index += chosen["n"]
    output = " ".join(pieces).strip()
    if missed or not output:
        return "unknown"
    return output


class NrlAccelerator:
    """Two flat tables for the NRL rule list."""

    def __init__(self, path: Path | str) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.rules = _load_rules(raw)
        if len(self.rules) < 300:
            raise ValueError(f"expected the NRL table, loaded {len(self.rules)} rules")
        alphabet = _alphabet(self.rules)
        self.alphabet = alphabet
        self.columns = {char: index for index, char in enumerate(alphabet)}
        self.space = self.columns[" "]
        forward, accept_bits = _right_dfa(self.rules, alphabet)
        self._build_right(forward, accept_bits, alphabet)
        self._build_left(alphabet)
        self._build_win()
        self.level = "regular"

    def _build_right(self, forward, accept_bits, alphabet) -> None:
        delta, _bits = forward
        width = len(alphabet)
        count = len(delta)
        init = tuple(accept_bits)
        states = {init: 0}
        queue = deque([init])
        next_rows: list[list[int]] = []
        out_bits = [init[0]]
        while queue:
            vector = queue.popleft()
            row = [0] * width
            for column in range(width):
                nxt = tuple(accept_bits[state] | vector[delta[state][column]] for state in range(count))
                ident = states.get(nxt)
                if ident is None:
                    ident = len(states)
                    states[nxt] = ident
                    out_bits.append(nxt[0])
                    queue.append(nxt)
                row[column] = ident
            next_rows.append(row)
        self.right_bits = out_bits
        self.r_next = array.array("i", (item for row in next_rows for item in row))
        self.n_right = len(next_rows)
        self.k = width

    def _build_left(self, alphabet) -> None:
        patterns = []
        seen = set()
        for rule in self.rules:
            if rule["left"] and rule["left"] not in seen:
                seen.add(rule["left"])
                patterns.append(rule["left"])
        self.left_patterns = patterns
        machines = []
        for pattern in patterns:
            rows, bits = _single_dfa("(?:.*(?:" + _subst(pattern) + "))", alphabet)
            accept_states = {index for index, mask in enumerate(bits) if mask}
            machines.append((rows, accept_states))
        start = tuple(0 for _ in machines)
        index = {start: 0}
        queue = deque([start])
        masks = []
        next_rows = []
        width = len(alphabet)
        while queue:
            current = queue.popleft()
            mask = 0
            for slot, state in enumerate(current):
                if state in machines[slot][1]:
                    mask |= 1 << slot
            masks.append(mask)
            row = []
            for column in range(width):
                nxt = tuple(machines[slot][0][current[slot]][column] for slot in range(len(machines)))
                ident = index.get(nxt)
                if ident is None:
                    ident = len(index)
                    index[nxt] = ident
                    queue.append(nxt)
                row.append(ident)
            next_rows.append(row)
        self.left_mask = masks
        self.l_next = array.array("i", (item for row in next_rows for item in row))
        self.n_left = len(next_rows)
        self.pattern_id = {name: slot for slot, name in enumerate(patterns)}

    def _build_win(self) -> None:
        lit = array.array("i")
        self.phonemes: list[tuple[str, ...]] = []
        meta = []
        for rule in self.rules:
            meta.append(self.pattern_id[rule["left"]] if rule["left"] else -1)
            lit.append(rule["n"])
            self.phonemes.append(rule["phon"])
        self.lit_len = lit
        win = array.array("i")
        for left in range(self.n_left):
            mask = self.left_mask[left]
            for ann in range(self.n_right):
                bits = self.right_bits[ann]
                chosen = -1
                for rule_id, left_id in enumerate(meta):
                    if left_id >= 0 and (mask >> left_id) & 1 == 0:
                        continue
                    if (bits >> rule_id) & 1 == 0:
                        continue
                    chosen = rule_id
                    break
                win.append(chosen)
        self.win = win

    def _codes(self, text: str) -> array.array | None:
        normalized = normalize(text)
        codes = array.array("i")
        for char in normalized:
            column = self.columns.get(char)
            if column is None:
                return None
            codes.append(column)
        return codes

    def annotation(self, codes: array.array) -> list[int]:
        """Right-to-left pass. One ``r_next`` read per character."""
        state = 0
        width = self.k
        table = self.r_next
        ann = [0] * len(codes)
        for index in range(len(codes) - 1, -1, -1):
            state = table[state * width + codes[index]]
            ann[index] = state
        return ann

    def run(self, text: str) -> tuple[str, int, int]:
        """Return ``(output, rtl_lookups, ltr_lookups)``."""
        codes = self._codes(text)
        if codes is None:
            return "unknown", 0, 0
        ann = self.annotation(codes)
        rtl = len(codes)
        left = 0
        skip = 0
        pieces: list[str] = []
        ltr = 0
        width = self.k
        l_next = self.l_next
        win = self.win
        n_right = self.n_right
        space = self.space
        for index, column in enumerate(codes):
            ltr += 1
            if skip == 0 and column != space:
                rule = win[left * n_right + ann[index]]
                if rule < 0:
                    return "unknown", rtl, ltr
                pieces.extend(self.phonemes[rule])
                skip = self.lit_len[rule]
            left = l_next[left * width + column]
            if skip:
                skip -= 1
        output = " ".join(pieces).strip()
        if not output:
            return "unknown", rtl, ltr
        return output, rtl, ltr

    def transduce(self, text: str) -> str:
        return self.run(text)[0]

    def batch(self, texts: list[str]) -> list[str]:
        """NumPy batch. Right-to-left and the rule lookup are gathers."""
        import numpy as np

        encoded = [self._codes(text) for text in texts]
        if any(row is None for row in encoded):
            # Fall back per row so an odd character does not poison the batch.
            return [self.transduce(text) for text in texts]
        assert all(row is not None for row in encoded)
        width = max(len(row) for row in encoded) if encoded else 0
        batch = len(encoded)
        if batch == 0:
            return []
        symbols = np.zeros((batch, max(width, 1)), dtype=np.int32)
        lengths = np.zeros(batch, dtype=np.int32)
        for index, row in enumerate(encoded):
            assert row is not None
            lengths[index] = len(row)
            if len(row):
                symbols[index, : len(row)] = row
        r_next = np.asarray(self.r_next, dtype=np.int32).reshape(self.n_right, self.k)
        l_next = np.asarray(self.l_next, dtype=np.int32).reshape(self.n_left, self.k)
        win = np.asarray(self.win, dtype=np.int32).reshape(self.n_left, self.n_right)
        lit = np.asarray(self.lit_len, dtype=np.int32)
        state = np.zeros(batch, dtype=np.int32)
        ann = np.zeros((batch, max(width, 1)), dtype=np.int32)
        for index in range(width - 1, -1, -1):
            active = index < lengths
            state[active] = r_next[state[active], symbols[active, index]]
            ann[active, index] = state[active]
        left = np.zeros(batch, dtype=np.int32)
        skip = np.zeros(batch, dtype=np.int32)
        failed = np.zeros(batch, dtype=bool)
        collected: list[list[str]] = [[] for _ in range(batch)]
        space = self.space
        for index in range(width):
            active = index < lengths
            if not bool(active.any()):
                continue
            column = symbols[:, index]
            decide = active & ~failed & (skip == 0) & (column != space)
            if bool(decide.any()):
                rules = win[left[decide], ann[decide, index]]
                bad = rules < 0
                positions = np.flatnonzero(decide)
                for slot, row in enumerate(positions.tolist()):
                    if bool(bad[slot]):
                        failed[row] = True
                        continue
                    rule = int(rules[slot])
                    collected[row].extend(self.phonemes[rule])
                    skip[row] = lit[rule]
            stepping = active & ~failed
            left[stepping] = l_next[left[stepping], column[stepping]]
            skip[stepping] = np.maximum(skip[stepping] - 1, 0)
        outputs = []
        for index in range(batch):
            if bool(failed[index]) or not collected[index]:
                outputs.append("unknown")
            else:
                outputs.append(" ".join(collected[index]))
        return outputs

    @property
    def table_bytes(self) -> int:
        return (
            len(self.r_next) * self.r_next.itemsize
            + len(self.l_next) * self.l_next.itemsize
            + len(self.win) * self.win.itemsize
            + len(self.lit_len) * self.lit_len.itemsize
        )


def _alphabet(rules: list[dict]) -> tuple[str, ...]:
    chars = set(" ABCDEFGHIJKLMNOPQRSTUVWXYZ'")
    for rule in rules:
        for char in rule["current"] + rule["left"] + rule["right"]:
            if char not in _CLASSES:
                chars.add(char)
        expanded = _subst(rule["left"]) + _subst(rule["right"]) + rule["current"]
        for char in re.findall(r"[A-Z']", expanded):
            chars.add(char)
    # Punctuation the rule file spells as literals inside brackets.
    chars.update(".,?!-")
    ordered = sorted(chars, key=lambda char: char.encode("utf-8"))
    if " " not in ordered:
        ordered.insert(0, " ")
    return tuple(ordered)


def _right_dfa(rules: list[dict], alphabet: tuple[str, ...]):
    nfa = _NFA()
    start = nfa.fresh()
    accepts: dict[int, int] = {}
    for rule_id, rule in enumerate(rules):
        tree = ("eps",)
        for char in rule["current"]:
            node = ("lit", char)
            tree = node if tree == ("eps",) else ("cat", tree, node)
        if rule["right"]:
            right = _parse(_subst(rule["right"]))
            tree = ("cat", tree, right) if tree != ("eps",) else right
        acc = nfa.fresh()
        _add(nfa, tree, start, acc)
        accepts[acc] = rule_id
    rows, bits = _compile_dfa(nfa, start, alphabet, accepts)
    return (rows, bits), bits


def _single_dfa(regex: str, alphabet: tuple[str, ...]):
    nfa = _NFA()
    start = nfa.fresh()
    acc = nfa.fresh()
    _add(nfa, _parse(regex), start, acc)
    return _compile_dfa(nfa, start, alphabet, {acc: 0})


def compiled_rules(path: Path | str) -> list[dict]:
    return _load_rules(json.loads(Path(path).read_text(encoding="utf-8")))
