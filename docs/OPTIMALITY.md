# Regular-tier optimality

This note is only about the regular tier. Context-free recognition here is Cocke–Younger–Kasami, O(n^3 |G|) on an input of length n. Context-sensitive membership is decidable for the noncontracting grammars and linear-bounded automata in `src/transcriptor/lba.py`, and it is PSPACE-complete in general. Recursively enumerable membership is undecidable. A Turing machine that exhausts its step budget returns `unknown`. That is not a reject, and it is not a decision procedure. None of those three tiers is claimed optimal.

## One lookup per symbol

A Mealy cell is an arbitrary function of the current state and the current symbol. An implementation that does not read symbol i has not obtained the index of that cell. For a table whose i-th column actually changes the next state or the output, the answer would be wrong. So any correct transducer performs at least one lookup per input symbol. `DenseTransducer.run` and `FlatTable.run` increment a counter once per in-alphabet symbol and read `cells[state * k + column]` once. A symbol with no column is a decoder trap and does not touch the table. The tests check the counter and the cell against the dict interpreter.

That bound is about lookups, not about wall time. On this machine the Python list reference walked symbols faster than the `array.array` serial loop, because indexing an `array.array` boxes a Python int. The NumPy gather rate in `BENCHMARKS.md` is memory traffic on an index array. It is not a transduction. The serial dependence of state on the previous symbol remains.

## State minimality

Myhill–Nerode: strings x and y are equivalent when, for every continuation z, xz is accepted exactly if yz is accepted. A complete DFA is minimal exactly when its reachable states are in bijection with those classes. Hopcroft's partition refinement computes the relation: two states stay in one block when no symbol string distinguishes them. After unreachable states are dropped, the number of blocks is the number of classes, so no smaller complete DFA accepts the same language.

`minimize.verify_exhaustive_small(3, 2)` enumerates every complete DFA with n ≤ 3 states over k ≤ 2 symbols (start state, total transition function, acceptance mask: 3 × 3^6 × 8 = 17496 machines for n = 3, k = 2, and the smaller pairs as well). For each machine the minimized automaton agrees on every word of length at most 8. Two machines of at most 3 states that differ have a witness shorter than n1 × n2, and 3 × 3 − 1 = 8, so that length is the product bound. The same language bucket is then checked by brute force: every enumerated machine for that language minimized to the same state count, which is the smallest count in the bucket. A smaller equivalent would have been enumerated and would have minimized smaller. Random machines with more states are checked by a distinguishing suffix for every pair of states in the minimized automaton, not by enumerating every smaller machine. The test module states that the brute-force half is only the small set.

Letter-to-letter total Mealy machines are minimized by the same refinement, splitting on the output symbol and the next block. The parity copy with a redundant state minimizes to two states and matches the original outputs.

## Every cell

`tests/test_accelerator.py` and `tests/test_fast.py` step every `(state, symbol)` of the parity table and of the flat image and compare the next state and the output with the reference. The flat batch path is checked on the same strings, including a row that leaves the alphabet.
