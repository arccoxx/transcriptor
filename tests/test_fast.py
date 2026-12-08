"""Flat table is bit-identical to the reference dense interpreter."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import transcriptor as TX
from transcriptor.fast import FlatTable
from transcriptor.maps import (
    MorphologyOracle,
    compile_trie,
    flat_lookup,
    load_ontology,
    load_phrasebook,
    load_roots,
    phrase_key,
)
from transcriptor.nrl import NrlAccelerator, compiled_rules, reference_g2p

FIXTURES = ROOT / "benchmarks" / "fixtures"


class FlatTests(unittest.TestCase):
    def test_every_cell_and_every_string_match_the_reference(self):
        dense = TX.DenseTransducer.from_mealy(TX.parity())
        flat = FlatTable.from_dense(dense)
        for state in range(len(flat.states)):
            for column in range(flat.k):
                self.assertEqual(flat.cell(state, column), dense.lookup(state, column))
        for word in ("", "0", "1", "110", "1011001"):
            self.assertEqual(flat.run(word).output, dense.run(word).output)
            self.assertEqual(flat.run(word).lookups, dense.run(word).lookups)
        outside = flat.run("1102")
        self.assertEqual(outside.output, "unknown")
        self.assertEqual(outside.lookups, dense.run("1102").lookups)

    def test_batch_matches_serial_reference(self):
        dense = TX.DenseTransducer.from_mealy(TX.rotation(26))
        flat = FlatTable.from_dense(dense)
        rows = ["ABC", "Z", "HELLO", "Q", ""]
        batched = flat.batch([list(row) for row in rows])
        for row, got in zip(rows, batched):
            self.assertEqual(got, dense.run(row).output)
        # A symbol outside the alphabet abstains for that row only.
        mixed = flat.batch([list("AB"), ["A", "a"]])
        self.assertEqual(mixed[0], dense.run("AB").output)
        self.assertEqual(mixed[1], "unknown")
        import numpy as np

        codes = np.asarray([[flat._columns[char] for char in "HELLO"]], dtype=np.int32)
        ids = flat.batch_codes(codes)
        names = [flat.out_symbols[int(item)] for item in ids[0]]
        self.assertEqual(tuple(names), dense.run("HELLO").output)

    def test_sha_of_logical_table_is_unchanged(self):
        mealy = TX.caesar(3)
        flat = FlatTable.from_dense(TX.DenseTransducer.from_mealy(mealy))
        self.assertEqual(flat.run("HELLO").output, tuple("KHOOR"))
        self.assertEqual(mealy.canonical_sha256(), TX.DenseTransducer.from_mealy(mealy).canonical_sha256())


class NrlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.acc = NrlAccelerator(FIXTURES / "nrl_rules.json")
        cls.rules = {"_compiled": compiled_rules(FIXTURES / "nrl_rules.json")}

    def test_flat_tables_match_the_regex_oracle(self):
        words = [
            "cat",
            "dog",
            "fish",
            "ship",
            "phone",
            "light",
            "house",
            "water",
            "green",
            "black",
            "small",
            "quick",
            "brown",
            "tree",
            "book",
            "happy",
            "music",
            "river",
            "bread",
            "chair",
            "horse",
            "cloud",
            "stone",
            "school",
            "the",
            "queen",
            "rhythm",
            "a",
            "I",
            "aught",
            "hello",
            "xyzzy",
        ]
        for word in words:
            self.assertEqual(self.acc.transduce(word), reference_g2p(self.rules, word), word)
        self.assertEqual(self.acc.batch(words), [reference_g2p(self.rules, word) for word in words])
        output, rtl, ltr = self.acc.run("cat")
        self.assertEqual(output, "K AE T")
        # Two pipeline stages, one lookup each, over the padded string " CAT ".
        self.assertEqual(rtl, 5)
        self.assertEqual(ltr, 5)

    def test_two_lookups_is_the_pipeline_not_a_single_product(self):
        self.assertGreater(self.acc.n_right, 1)
        self.assertGreater(self.acc.n_left, 1)
        self.assertLess(self.acc.table_bytes, 2_000_000)


class MapTests(unittest.TestCase):
    def test_phrasebook_trie_matches_the_dict(self):
        entries = load_phrasebook(FIXTURES / "phrasebook.jsonl")
        oracle, flat = compile_trie(entries, "phrasebook")
        for key, value in entries.items():
            self.assertEqual(oracle.lookup(key), value)
            self.assertEqual(flat_lookup(flat, key), value)
            self.assertEqual(flat.run(list(key) + ["\u0001"]).lookups, len(key) + 1)
        self.assertEqual(flat_lookup(flat, phrase_key("xyzzy plugh")), "unknown")
        self.assertEqual(oracle.lookup("no such phrase"), "unknown")

    def test_morphology_trie_matches_the_affix_oracle(self):
        roots = load_roots(FIXTURES / "morph_roots.txt")
        oracle = MorphologyOracle(roots)
        pairs = {}
        prefixes = ["", "un", "re", "dis", "non", "pre", "mis"]
        suffixes = ["", "ness", "less", "ing", "ed", "ly", "er", "est", "s"]
        for root in roots:
            for prefix in prefixes:
                for suffix in suffixes:
                    if suffix in {"ness", "less", "ly", "er", "est"} and len(root) > 2 and root.endswith("y") and root[-2] not in "aeiou":
                        surface = prefix + root[:-1] + "i" + suffix
                        illegal = prefix + root + suffix
                    else:
                        surface = prefix + root + suffix
                        illegal = None
                    for text in (surface, illegal):
                        if not text:
                            continue
                        got = oracle.compose(text)
                        if got != "unknown":
                            pairs[text] = got
        _dict_oracle, flat = compile_trie(pairs, "morph")
        for text, expected in pairs.items():
            self.assertEqual(flat_lookup(flat, text), expected, text)
        for held in ("unbig", "biging", "bigness", "calling", "careing", "happyness"):
            self.assertEqual(flat_lookup(flat, held), oracle.compose(held), held)

    def test_ontology_sample_matches_the_edge_dict(self):
        table = load_ontology(FIXTURES / "ontology_strings.txt", FIXTURES / "ontology_edges.tsv")
        # The full trie is checked in the benchmark. Here, a handful of keys,
        # including misses, must agree. Building the full flat table is the
        # benchmark's job and is also checked below on the held-out keys only
        # by compiling just those keys plus one extra, which is NOT the
        # benchmark map. Compile the real table: it is the accelerator.
        oracle, flat = compile_trie(table, "ontology")
        self.assertGreater(len(table), 1000)
        for key in ("a IsA", "aaron IsA", "zzzz IsA", "not-a-key RelatedTo"):
            self.assertEqual(flat_lookup(flat, key), oracle.lookup(key), key)


if __name__ == "__main__":
    unittest.main()
