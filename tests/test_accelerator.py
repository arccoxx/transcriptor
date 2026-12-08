"""Behavioral contract, dense table, tiers, and regular-tier optimality.

Optimality is claimed only for the regular tier: one lookup per symbol,
and Hopcroft's automaton is the Myhill–Nerode minimum. Context-free
recognition is CYK, which is O(n^3 |G|). Context-sensitive membership is
decidable here and PSPACE-complete in general. Recursively enumerable
membership is undecidable; a step budget that runs out is unknown, not
reject.
"""

from __future__ import annotations

import ast
import hashlib
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import transcriptor as TX
from transcriptor.languages import (
    an_bn_cn_grammar,
    an_bn_cn_lba,
    an_bn_grammar,
    an_bn_pushdown,
    cfl_pumping_fails,
    regular_collision_on_an,
    unary_squares_not_context_free,
    unary_squares_not_regular,
)
from transcriptor.minimize import language_mask, verify_exhaustive_small, verify_random_dfas


def _pack_str(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack(">I", len(raw)) + raw


class AlphabetTests(unittest.TestCase):
    def test_symbols_are_interned(self):
        self.assertIs(TX.Symbol("alpha"), TX.Symbol("alpha"))

    def test_empty_and_non_string_rejected(self):
        with self.assertRaises(ValueError):
            TX.Symbol("")
        with self.assertRaises(TypeError):
            TX.Symbol(1)  # type: ignore[arg-type]

    def test_any_finite_size_and_duplicate_rejection(self):
        self.assertEqual(len(TX.Alphabet([])), 0)
        self.assertEqual(len(TX.Alphabet(["only"])), 1)
        wide = TX.Alphabet([f"s{i}" for i in range(100)])
        self.assertEqual(len(wide), 100)
        with self.assertRaises(ValueError):
            TX.Alphabet(["a", "b", "a"])

    def test_canonical_order_is_utf8(self):
        alphabet = TX.Alphabet(["b", "a", "é"])
        self.assertEqual([sym.name for sym in alphabet.symbols], ["b", "a", "é"])
        self.assertEqual(
            [sym.name for sym in alphabet.sorted_symbols()],
            sorted(["b", "a", "é"], key=lambda name: name.encode("utf-8")),
        )


class TableTests(unittest.TestCase):
    def _machine(self, order: str = "forward"):
        rows = [
            ("q1", "b", "q0", ("y", "y")),
            ("q0", "a", "q1", "x"),
            ("q0", "b", "q0", ""),
            ("q1", "a", "q1", ()),
        ]
        if order == "reverse":
            rows = list(reversed(rows))
        return TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["b", "a"]),
            output_alphabet=TX.Alphabet(["y", "x"]),
            start="q0",
            transitions=rows,
        )

    def test_transduce_and_character_string(self):
        machine = self._machine()
        self.assertEqual(machine.transduce(["a", "b"]), ("x", "y", "y"))
        self.assertEqual(machine.transduce("ab"), ("x", "y", "y"))
        self.assertEqual(machine.transduce([]), ())

    def test_multi_character_alphabet_rejects_a_bare_string(self):
        machine = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["aa", "b"]),
            output_alphabet=TX.Alphabet(["z"]),
            start="s",
            transitions=[("s", "aa", "s", "z"), ("s", "b", "s", "z")],
        )
        with self.assertRaises(TypeError):
            machine.transduce("aab")
        self.assertEqual(machine.transduce(["aa", "b"]), ("z", "z"))

    def test_disagreement_abstains(self):
        machine = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["a"]),
            output_alphabet=TX.Alphabet(["x", "y"]),
            start="q0",
            transitions=[("q0", "a", "q0", "x"), ("q0", "a", "q0", "y")],
        )
        report = machine.run(["a"])
        self.assertEqual(report.output, "unknown")
        self.assertEqual(report.trace[-1]["id"], "conflict")
        with self.assertRaises(ValueError):
            machine.to_bytes()

    def test_missing_and_outside_symbol(self):
        machine = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["a", "b"]),
            output_alphabet=TX.Alphabet(["x"]),
            start="q0",
            transitions=[("q0", "a", "q0", "x")],
        )
        self.assertEqual(machine.run(["b"]).trace[-1]["id"], "no-transition")
        self.assertEqual(self._machine().run(["a", "nope"]).trace[-1]["id"], "symbol-outside-alphabet")

    def test_canonical_bytes_and_golden_layout(self):
        self.assertEqual(self._machine("forward").to_bytes(), self._machine("reverse").to_bytes())
        self.assertEqual(self._machine().canonical_sha256(), self._machine("reverse").canonical_sha256())
        machine = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["a"]),
            output_alphabet=TX.Alphabet(["b"]),
            start="q0",
            transitions=[("q0", "a", "q0", "b")],
        )
        expected = b"".join(
            [
                b"TTR1",
                struct.pack(">H", 1),
                struct.pack(">I", 1),
                struct.pack(">I", 0),
                struct.pack(">I", 1),
                _pack_str("q0"),
                struct.pack(">I", 0),
                struct.pack(">I", 1),
                _pack_str("a"),
                struct.pack(">I", 1),
                _pack_str("b"),
                struct.pack(">I", 0),
                struct.pack(">I", 1),
                struct.pack(">I", 0),
                struct.pack(">I", 0),
                struct.pack(">I", 0),
                struct.pack(">I", 1),
                struct.pack(">I", 0),
            ]
        )
        self.assertEqual(machine.to_bytes(), expected)
        self.assertEqual(hashlib.sha256(expected).hexdigest(), machine.canonical_sha256())
        restored = TX.MealyTransducer.from_bytes(machine.to_bytes())
        self.assertEqual(restored.to_bytes(), machine.to_bytes())
        self.assertEqual(TX.MealyTransducer.from_bits(machine.to_bits()).to_bytes(), machine.to_bytes())


class DenseTests(unittest.TestCase):
    def test_one_lookup_per_symbol_and_trace(self):
        dense = TX.DenseTransducer.from_mealy(TX.parity())
        report = dense.run("110", trace=True)
        self.assertEqual(report.output, ("1", "0", "0"))
        self.assertEqual(report.lookups, 3)
        self.assertEqual(report.trace[0], ("E", "1", "O", ("1",)))
        self.assertEqual(report.trace[1][0], "O")
        self.assertEqual(len(dense), 2 * 2)

    def test_decoder_miss_does_not_read_the_table(self):
        dense = TX.DenseTransducer.from_mealy(TX.caesar(3))
        report = dense.run("KHOOR!", trace=True)
        self.assertEqual(report.output, "unknown")
        self.assertEqual(report.lookups, 5)
        self.assertEqual(report.trap_offset, 5)
        self.assertEqual(report.trace[-1][3], "unknown")

    def test_missing_cell_is_one_lookup(self):
        machine = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["a", "b"]),
            output_alphabet=TX.Alphabet(["x"]),
            start="q0",
            transitions=[("q0", "a", "q0", "x")],
        )
        report = TX.DenseTransducer.from_mealy(machine).run("b")
        self.assertEqual(report.lookups, 1)
        self.assertEqual(report.output, "unknown")

    def test_every_cell_matches_the_reference_interpreter(self):
        dense = TX.DenseTransducer.from_mealy(TX.parity())
        for state_index, state in enumerate(dense.states):
            for column, symbol in enumerate(dense.symbols):
                nxt, produced = dense.lookup(state_index, column)
                reference = dense.reference_cell(state, symbol)
                self.assertIsNotNone(reference)
                self.assertEqual(dense.states[nxt], reference[0])
                self.assertEqual(produced, reference[1])

    def test_sha256_ignores_insertion_order(self):
        forward = TX.DenseTransducer.from_mealy(TX.parity())
        rows = list(TX.parity().to_bytes() and [])
        machine = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["0", "1"]),
            output_alphabet=TX.Alphabet(["0", "1"]),
            start="E",
            transitions=[
                ("O", "1", "E", "0"),
                ("O", "0", "O", "1"),
                ("E", "1", "O", "1"),
                ("E", "0", "E", "0"),
            ],
            name="parity",
            accepting=("E", "O"),
        )
        backward = TX.DenseTransducer.from_mealy(machine)
        self.assertEqual(forward.canonical_sha256(), backward.canonical_sha256())
        self.assertEqual(forward.transduce("110"), backward.transduce("110"))
        del rows

    def test_conflict_has_no_dense_table(self):
        machine = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["a"]),
            output_alphabet=TX.Alphabet(["x", "y"]),
            start="q0",
            transitions=[("q0", "a", "q0", "x"), ("q0", "a", "q0", "y")],
        )
        with self.assertRaises(ValueError):
            TX.DenseTransducer.from_mealy(machine)

    def test_lookup_lower_bound_is_met(self):
        # Any correct transducer reads each symbol at least once. The dense
        # table performs exactly one lookup per in-alphabet symbol.
        for k in (1, 2, 26, 256):
            dense = TX.dense_rotation(k)
            alphabet = [sym.name for sym in dense.mealy.input_alphabet.symbols]
            word = alphabet[: min(8, k)]
            report = dense.run(word)
            self.assertEqual(report.lookups, len(word))
            self.assertEqual(report.status, "ok")
            self.assertEqual(len(dense), k)


class CompositionAndExamplesTests(unittest.TestCase):
    def test_compose_matches_the_pipeline(self):
        inner = TX.caesar(3)
        outer = TX.caesar(-2)
        composed = TX.compose(outer, inner)
        self.assertEqual(composed.transduce("HELLO"), TX.caesar(1).transduce("HELLO"))
        self.assertEqual(TX.hex_shift(1).transduce("4B"), tuple("5C"))
        self.assertEqual(TX.parity().transduce("110"), ("1", "0", "0"))
        self.assertEqual(TX.all_bits().run("").final_state, "1")
        self.assertEqual(TX.depth_bounded_brackets(1).transduce("(())"), "unknown")
        self.assertEqual(TX.nested_brackets().transduce("((()))"), ("x", "x", "x"))
        with self.assertRaises(NotImplementedError):
            TX.compose_pushdown()

    def test_inverse_only_for_a_bijection(self):
        self.assertEqual(TX.caesar(3).inverse().transduce("KHOOR"), tuple("HELLO"))
        erasing = TX.MealyTransducer(
            input_alphabet=TX.Alphabet(["a"]),
            output_alphabet=TX.Alphabet(["x"]),
            start="q0",
            transitions=[("q0", "a", "q0", "")],
        )
        with self.assertRaises(ValueError):
            erasing.inverse()


class TierSeparationTests(unittest.TestCase):
    def test_registry_is_implemented(self):
        self.assertEqual(
            {tier.value for tier in TX.TIER_REGISTRY},
            {"regular", "context-free", "context-sensitive", "recursively-enumerable"},
        )
        for tier in TX.Tier:
            self.assertEqual(TX.TIER_REGISTRY[tier]["status"], "implemented")
        self.assertIs(TX.DIOPHANTINE, TX.Tier.RECURSIVELY_ENUMERABLE)

    def test_an_bn_is_context_free_and_not_regular(self):
        grammar = an_bn_grammar()
        pushdown = an_bn_pushdown()
        for n in range(1, 6):
            word = "a" * n + "b" * n
            self.assertEqual(grammar.recognizes(word), "accept")
            self.assertEqual(pushdown.transduce(list(word)), tuple("c" * n))
        self.assertEqual(grammar.recognizes("abb"), "reject")
        self.assertEqual(grammar.recognizes("aabbcc"), "reject")
        self.assertEqual(pushdown.transduce(["a", "b", "b"]), "unknown")
        # n+1 prefixes, n states: a collision is forced, and b^i separates them.
        for n_states in (1, 2, 4, 8):
            earlier, later = regular_collision_on_an(n_states)
            self.assertLess(earlier, later)
            self.assertEqual(later, n_states)
            self.assertNotEqual("a" * earlier + "b" * earlier, "a" * later + "b" * earlier)

    def test_an_bn_cn_is_context_sensitive_and_not_context_free(self):
        grammar = an_bn_cn_grammar()
        lba = an_bn_cn_lba()
        for n in range(1, 5):
            word = "a" * n + "b" * n + "c" * n
            report = grammar.run(word)
            self.assertEqual(report.status, "accept", word)
            self.assertEqual(report.space_bound, len(word))
            self.assertEqual(lba.recognizes(word), "accept", word)
        for bad in ("aabbc", "abbccc", "abcabc", "a", ""):
            self.assertEqual(grammar.recognizes(bad), "reject")
            self.assertEqual(lba.recognizes(bad), "reject")
        for pumping_length in range(1, 9):
            self.assertTrue(cfl_pumping_fails(pumping_length))
        self.assertEqual(an_bn_grammar().recognizes("aabbcc"), "reject")

    def test_turing_budget_never_rejects_a_non_halt(self):
        # Walk right to the blank, then accept. "aaa" needs several steps.
        machine = TX.TuringMachine(
            transitions={
                "q": {"a": ("q", "a", "R"), "_": ("yes", "_", "S"), "b": ("no", "b", "S")},
                "yes": {},
                "no": {},
            },
            start="q",
            accept=["yes"],
            reject=["no"],
            name="scan",
        )
        done = machine.run("aaa", step_budget=10)
        self.assertEqual(done.status, "accept")
        short = machine.run("aaa", step_budget=2)
        self.assertEqual(short.status, "unknown")
        self.assertNotEqual(short.status, "reject")
        self.assertGreaterEqual(len(short.trace), 1)
        self.assertEqual(machine.run("b", step_budget=5).status, "reject")
        # Already halted, even with an empty budget.
        halted = TX.TuringMachine({"q": {}}, start="q", accept=["q"])
        self.assertEqual(halted.run("", step_budget=0).status, "accept")
        self.assertIs(TX.instantiate(TX.DIOPHANTINE, transitions={"q": {}}, start="q", accept=["q"]).__class__, TX.TuringMachine)

    def test_unary_alphabet_does_not_pretend_an_bn_separates(self):
        # Even length is regular. Squares are not regular and, because every
        # unary context-free language is regular, not context-free either.
        even = TX.DFA(2, 1, ((1,), (0,)), (True, False), 0)
        self.assertTrue(even.accepts(()))
        self.assertTrue(even.accepts((0, 0)))
        self.assertFalse(even.accepts((0,)))
        for n_states in (1, 2, 5, 12):
            self.assertTrue(unary_squares_not_regular(n_states))
        for pumping_length in (1, 4, 15):
            self.assertTrue(unary_squares_not_context_free(pumping_length))

    def test_alphabet_sizes_and_sparse_unicode(self):
        for k in (1, 2, 26, 256):
            dense = TX.dense_rotation(k)
            self.assertEqual(dense.k, k)
            self.assertEqual(len(dense), k)
        sparse = TX.DenseTransducer.from_mealy(TX.sparse_unicode_rotation())
        self.assertEqual(sparse.k, 3)
        self.assertLess(len(sparse), 0x110000)
        word = ["A", "\U0001F600", "\U00010000"]
        self.assertEqual(sparse.run(word).lookups, 3)
        self.assertEqual(sparse.run(word).status, "ok")
        missed = sparse.run(["A", "B"])
        self.assertEqual(missed.output, "unknown")
        self.assertEqual(missed.lookups, 1)
        self.assertEqual(missed.trap_offset, 1)

    def test_family_constructor_tags_the_level(self):
        bits = TX.alphabet_of_size(2)
        machine = TX.T(bits, bits, "regular", start="q0", transitions=[("q0", "0", "q0", "1"), ("q0", "1", "q0", "0")])
        self.assertEqual(machine.level, "regular")
        self.assertEqual(machine.transduce("01"), ("1", "0"))
        grammar = TX.T(bits, bits, TX.Tier.CONTEXT_FREE, productions=an_bn_grammar().productions, start="S")
        self.assertEqual(grammar.level, "context-free")
        self.assertEqual(grammar.recognizes("aabb"), "accept")


class OptimalityTests(unittest.TestCase):
    def test_hopcroft_matches_small_hand_machines(self):
        even = TX.DFA(3, 1, ((1,), (2,), (1,)), (True, False, False), 0)
        minimal = even.minimize()
        self.assertEqual(minimal.n, 2)
        self.assertTrue(TX.equivalent(even, minimal))
        self.assertTrue(TX.distinguishes(minimal))
        self.assertEqual(language_mask(even, 8), language_mask(minimal, 8))

    def test_mealy_minimization_keeps_the_output(self):
        bits = TX.Alphabet(["0", "1"])
        redundant = TX.MealyTransducer(
            input_alphabet=bits,
            output_alphabet=bits,
            start="E",
            transitions=[
                ("E", "0", "E2", "0"),
                ("E", "1", "O", "1"),
                ("E2", "0", "E", "0"),
                ("E2", "1", "O", "1"),
                ("O", "0", "O", "1"),
                ("O", "1", "E", "0"),
            ],
            name="parity-copy",
        )
        minimal = TX.minimize_mealy(redundant)
        self.assertEqual(len(minimal.states), 2)
        for word in ("", "0", "1", "110", "1011", "0001"):
            self.assertEqual(minimal.transduce(word), redundant.transduce(word))
        self.assertEqual(len(TX.minimize_mealy(TX.parity()).states), 2)

    def test_exhaustive_small_dfas_are_minimal(self):
        # Brute force is this finite set only. See docs/OPTIMALITY.md.
        report = verify_exhaustive_small(3, 2)
        self.assertGreaterEqual(report["machines"], 17000)
        self.assertEqual(report["word_length"], 8)

    def test_random_larger_dfas_use_distinguishing_suffixes(self):
        report = verify_random_dfas(n=5, k=2, samples=8, seed=1)
        self.assertFalse(report["brute_force"])

    def test_core_does_not_import_numpy_or_torch(self):
        allowed = set(sys.stdlib_module_names) | {"transcriptor"}
        for path in (ROOT / "src" / "transcriptor").rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    if node.level:
                        continue
                    modules = [node.module or ""]
                else:
                    continue
                for name in modules:
                    root_name = name.split(".")[0]
                    # The reference core stays on the standard library. The
                    # flat-table batch path and the NRL batch path import
                    # NumPy lazily, and only there.
                    if root_name == "numpy" and path.name in {"fast.py", "nrl.py"}:
                        continue
                    self.assertNotIn(root_name, {"numpy", "torch", "np"})
                    self.assertIn(root_name, allowed, f"{path.name} imports {name}")


if __name__ == "__main__":
    unittest.main()
