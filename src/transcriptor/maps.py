"""Finite lookup maps compiled to a flat transition table.

Phrasebook, morphology, and one-hop ontology are finite relations. The
oracle is an ordinary Python dict (one hash per symbol, or one hash per
whole key). The accelerator is a trie stored as a :class:`FlatTable`:
one contiguous-buffer read per character. A missing character abstains
with ``unknown``.
"""

from __future__ import annotations

import json
from pathlib import Path

from .alphabet import Alphabet
from .dense import DenseTransducer
from .fast import FlatTable
from .table import MealyTransducer

_PREFIXES = ("un", "re", "dis", "non", "pre", "mis")
_SUFFIXES = ("ness", "less", "ing", "ed", "ly", "er", "est", "s")
_Y_TO_I = {"ness", "less", "ly", "er", "est"}
_VOWELS = set("aeiou")


def _consonant_y(root: str) -> bool:
    return len(root) > 2 and root.endswith("y") and root[-2] not in _VOWELS


class MorphologyOracle:
    """The consumer's affix scan, copied so the trie can be checked against it."""

    def __init__(self, roots: set[str]) -> None:
        self.roots = roots

    def _root_for_suffix(self, stem: str, suffix: str) -> str | None:
        if stem in self.roots:
            if suffix in _Y_TO_I and _consonant_y(stem):
                return None
            return stem
        if suffix in _Y_TO_I and stem.endswith("i"):
            candidate = stem[:-1] + "y"
            if _consonant_y(candidate) and candidate in self.roots:
                return candidate
        return None

    def compose(self, word: str) -> str:
        text = word.strip().lower()
        if not text or not text.isalpha():
            return "unknown"
        if text in self.roots:
            return text
        prefix = ""
        stem = text
        for item in _PREFIXES:
            if text.startswith(item) and len(text) > len(item) + 1:
                prefix = item
                stem = text[len(item) :]
                break
        suffix = ""
        for item in _SUFFIXES:
            if stem.endswith(item) and len(stem) > len(item) + 1:
                suffix = item
                break
        if suffix:
            surface_stem = stem[: -len(suffix)]
            if suffix in _Y_TO_I and _consonant_y(surface_stem) and surface_stem in self.roots:
                return "unknown"
            root = self._root_for_suffix(surface_stem, suffix)
        else:
            root = stem if stem in self.roots else None
        if root and (prefix or suffix):
            parts = [part for part in (prefix, root, suffix) if part]
            return "+".join(parts)
        return "unknown"


def phrase_key(text: str) -> str:
    return " ".join(text.strip().lower().split())


def load_phrasebook(path: Path) -> dict[str, str]:
    entries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        row = json.loads(line)
        entries[phrase_key(row["k"])] = row["v"]
    return entries


def load_roots(path: Path) -> set[str]:
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def load_ontology(strings_path: Path, edges_path: Path) -> dict[str, str]:
    strings = strings_path.read_text(encoding="utf-8").splitlines()
    grouped: dict[tuple[int, int], list[int]] = {}
    for line in edges_path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        a, b, c = line.split("\t")
        grouped.setdefault((int(a), int(b)), []).append(int(c))
    table = {}
    for (subj, rel), objects in grouped.items():
        names = sorted({strings[index] for index in objects})
        if not names:
            continue
        key = f"{strings[subj]} {strings[rel]}"
        table[key] = "|".join(names)
    return table


class TrieOracle:
    """Dict trie. One hash per character. The flat table must match it."""

    def __init__(self, entries: dict[str, str]) -> None:
        self.entries = dict(entries)
        root: dict = {}
        for key, value in entries.items():
            node = root
            for char in key:
                node = node.setdefault(char, {})
            node["$"] = value
        self.root = root

    def lookup(self, text: str) -> str:
        node = self.root
        for char in text:
            nxt = node.get(char) if isinstance(node, dict) else None
            if not isinstance(nxt, dict):
                return "unknown"
            node = nxt
        value = node.get("$") if isinstance(node, dict) else None
        if not isinstance(value, str):
            return "unknown"
        return value


_END = "\u0001"


def compile_trie(entries: dict[str, str], name: str) -> tuple[TrieOracle, FlatTable]:
    """Build the dict oracle and the contiguous trie for the same pairs.

    Output is written on an end marker, not on the last character of the
    key. Otherwise a short key that is a prefix of a longer key (``care``
    and ``careing``) would either lose its output or emit it in the middle
    of the longer key.
    """
    oracle = TrieOracle(entries)
    nodes: dict[str, int] = {"": 0}
    edges: dict[tuple[int, str], tuple[int, tuple[str, ...]]] = {}
    for key, value in entries.items():
        prefix = ""
        for offset, char in enumerate(key):
            nxt = key[: offset + 1]
            if nxt not in nodes:
                nodes[nxt] = len(nodes)
            edges.setdefault((nodes[prefix], char), (nodes[nxt], ()))
            prefix = nxt
    sink = len(nodes)
    nodes["\u0001"] = sink
    for key, value in entries.items():
        edges[(nodes[key], _END)] = (sink, (value,))
    symbols = sorted({char for _state, char in edges}, key=lambda char: char.encode("utf-8"))
    columns = {char: index for index, char in enumerate(symbols)}
    state_names = [""] * len(nodes)
    for prefix, index in nodes.items():
        state_names[index] = prefix or "root"
    # Mealy names must be non-empty and unique. Prefixes can collide with "root" only for empty.
    used = set()
    for index, prefix in enumerate(state_names):
        label = prefix if prefix and prefix != "root" else f"n{index}"
        if label in used:
            label = f"n{index}:{label}"
        used.add(label)
        state_names[index] = label
    import array as array_mod

    width = len(symbols)
    count = len(nodes) * width
    nxt = array_mod.array("i", [-1]) * count
    off = array_mod.array("i", [0]) * count
    leng = array_mod.array("i", [0]) * count
    buf = array_mod.array("i")
    out_names: list[str] = []
    out_index: dict[str, int] = {}
    for (state, char), (follow, produced) in edges.items():
        index = state * width + columns[char]
        nxt[index] = follow
        off[index] = len(buf)
        leng[index] = len(produced)
        for name in produced:
            if name not in out_index:
                out_index[name] = len(out_names)
                out_names.append(name)
            buf.append(out_index[name])
    flat = FlatTable(state_names, symbols, 0, nxt, off, leng, buf, out_names)
    # Also keep a Mealy view only when the trie is small enough to be comfortable.
    if len(edges) <= 4000:
        rows = []
        id_name = state_names
        for (state, char), (follow, produced) in edges.items():
            rows.append((id_name[state], char, id_name[follow], produced if produced else ""))
        mealy = MealyTransducer(
            input_alphabet=Alphabet(symbols),
            output_alphabet=Alphabet(out_names or ["unknown"]),
            start=id_name[0],
            transitions=rows,
            name=name,
        )
        flat.mealy = mealy  # type: ignore[attr-defined]
        flat.dense = DenseTransducer.from_mealy(mealy)  # type: ignore[attr-defined]
    return oracle, flat


def flat_lookup(flat: FlatTable, text: str) -> str:
    """Run ``text`` plus the end marker. One cell read per character, plus the marker."""
    symbols = list(text) + [_END]
    if any(char not in flat._columns for char in symbols):
        return "unknown"
    report = flat.run(symbols)
    if report.output == "unknown" or not report.output:
        return "unknown"
    if len(report.output) != 1:
        return "unknown"
    return report.output[0]
