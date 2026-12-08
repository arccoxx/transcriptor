# Accelerator implementation status

Paused and queued on 2026-12-08. Not abandoned. This file is a handoff, not an implementation and not a claim that the accelerator exists.

Do not merge this branch, do not tag, and do not push `main` until the delivery checklist at the bottom is actually finished and CI is green. A cursor[bot] 403 on a tag or `main` push is a hard stop: report the command and the error, leave the PR open, and do not try another remote path.

## Queue

Resume this work as soon as the reservoir core has landed on [arccoxx/pure-symbolic-lm](https://github.com/arccoxx/pure-symbolic-lm) `main`.

Checked at pause time, 2026-12-08:

- `main` was still `b1f4349aade50e64a18e26ba402e820f1a4cf7c3` ("Merge PR #8: cybernetic core and math layer").
- No branch name contained `reservoir`. Code search of that repository found no `reservoir` hit. The shallow clone used for reading had none either.
- The reservoir API is unknown here. On resume, read the new commits after `b1f4349` before writing code. Do not invent a reservoir interface. Use it only where it changes the vendored transcriptor, the held-out tasks, or the frozen scores. Do not widen this task past the accelerator delivery below.

If a resume starts and the reservoir core is still absent from `main`, stop. Do not implement against the pre-reservoir tree.

## Where this note sits

- Repository: [arccoxx/transcriptor](https://github.com/arccoxx/transcriptor)
- Branch: `cursor/finite-state-accelerator-spec-9024`
- Spec head before this note: `2e17dba0445978030439b8e07e1660dce3cd897e`
- Open pull request: https://github.com/arccoxx/transcriptor/pull/2 against `main`
- `origin/main` at pause: `9d2641e177e05a6f3342acfd6030d589d5867a4a` (merge of PR #1, concept docs). This branch does not contain that merge. It is based on `3c14215`. Do not rebase during a casual resume. A later `--no-ff` merge into `main` is what carries the spec commits onto `main`.
- Owner: Aidan Collins (arccoxx)
- Nothing in this pause was pushed to pure-symbolic-lm. Do not push there on resume either.

Spec commits already on this branch, which must remain ancestors of `main` after the eventual merge:

- `fc42704` Add a finite-state accelerator design and a language spec.
- `7399e76` Document pure-symbolic-lm as a consumer of the transcriptor substrate.
- `2e17dba` Record that pure-symbolic-lm vendors the transcriptor core.

Files that exist today: `README.md`, `docs/CORE_CIRCUIT.md`, `docs/LANGUAGE_SCOPE.md`, `docs/RELATED_HARDWARE.md`, `docs/CONSUMERS.md`, and this note. No `src/`, no `tests/`, no `.github/`, no benchmark log.

## What was read

Reference clone, read-only, not a dependency of this repo: `https://github.com/arccoxx/pure-symbolic-lm` at `b1f4349`. The next VM will not have `/tmp/ref/pure-symbolic-lm`. Clone again.

Vendored core, the port source:

- `vendor/transcriptor/__init__.py`
- `vendor/transcriptor/alphabet.py`
- `vendor/transcriptor/table.py` — deterministic Mealy tables, canonical `TTR1` bytes
- `vendor/transcriptor/compose.py`
- `vendor/transcriptor/stack.py` — one real-time deterministic stack
- `vendor/transcriptor/tiers.py` — regular implemented, context-free is the pushdown interface, context-sensitive and recursively enumerable raise `NotImplementedError`
- `vendor/transcriptor/examples.py` — Caesar, hex, parity, AND-fold, bounded brackets, nested brackets
- `vendor/transcriptor/UPSTREAM.md` — says a mirror belongs at `src/transcriptor/` in this repository
- `tests/test_vendor_transcriptor.py` — behavioral contract, including the golden `TTR1` byte string for the one-state `a → b` machine

Behavior the port must keep:

- Symbols are interned. Alphabets are finite, ordered, any size including 0 and 1. Canonical symbol order is UTF-8 byte order. A `str` input is a character sequence only when every input symbol is one character; otherwise the caller must pass a sequence of names.
- A cell is `(state, input) → (next, output string)`. Output may be empty or several symbols. Duplicate identical rows are fine. Two disagreeing rows are a conflict: `run` returns `"unknown"` with trace id `conflict`, and `to_bytes` raises. Missing row: trace id `no-transition`. Symbol outside the alphabet: trace id `symbol-outside-alphabet`. No nearby-symbol guess. Trace keys are `id`, `input`, `map`, `next`, `offset`, `output`, `state`.
- `TTR1` layout is big-endian: magic, u16 format version 1, u32 map version, name, states, start index, input symbols, output symbols, accepting indices, then transitions in state-major input-minor order. `to_bits` is MSB-first. Round-trip must match the golden vector in the vendor test (`test_golden_ttr1_layout`).
- `compose(outer, inner)` is one Mealy table. `compose_pushdown` stays `NotImplementedError` (pushdown relations are not closed under composition).
- Letter-to-letter inverse only for a total bijection per state. Caesar checks: `caesar(3)("HELLO") = KHOOR`, `caesar(-2)("KHOOR") = IFMMP`, `caesar(1)("Y") = Z`, `hex_shift(1)("4B") = 5C`, `parity()("110") = 100`, `all_bits()` empty run stays in final state `1`, `depth_bounded_brackets(1)("(())")` is `unknown`, `nested_brackets()("((()))")` emits three `x`.
- `bounded_caesar_pairs` only enumerates `k ∈ {-1,0,1}` inside `x,y ∈ 0..25`. It is not the Diophantine tier.

The vendor tests that assert context-sensitive and recursively enumerable `NotImplementedError` belong to pure-symbolic-lm's copy. This repository's job is to implement those tiers. Do not copy those two refusal assertions into this repo's suite. Do not change pure-symbolic-lm to match.

## Implementation to write on resume

Stdlib only under `src/transcriptor/`. NumPy is allowed only in benchmark scripts. No GPU, no torch import in the core. Tests run with `python -m unittest discover -s tests`.

Port the vendor modules into `src/transcriptor/` with the behavior above, then extend. Planned new modules:

- `dense.py` — the accelerator. Build it only from a conflict-free `MealyTransducer`. Store a dense cell array addressed by `state_index * k + symbol_index` (UTF-8 state order, UTF-8 symbol order, same order as `TTR1`). One array read per in-alphabet symbol. Count those reads. A symbol outside the alphabet traps in the decoder with zero table reads, status `unknown`, the offset recorded, and no invented output. A missing cell is one read and then `no-transition`. Optional trace entries are `(state, symbol, next, output)`. `sha256` is over the canonical `TTR1` bytes, not over a second layout.
- `family.py` — runnable `T(Σ_in, Σ_out, level)` parameterized by alphabet size `k`. Levels: `regular`, `context-free`, `context-sensitive`, `recursively-enumerable`. Constructors for `k = 1, 2, 26, 256`. Unicode-sized sparse alphabets use a decoder from code point to a small column index. Do not allocate a column per Unicode scalar. Unknown code points trap.
- `cyk.py` — Cocke–Younger–Kasami for Chomsky normal form. The algorithm already in pure-symbolic-lm `pslm/math/chomsky.py` (`_cyk`) is a usable reference. Empty input accepts only when the grammar is nullable.
- `lba.py` — decidable context-sensitive tier. Noncontracting grammar recognizer: breadth-first derivations, explicit space bound, drop any sentential form longer than `factor * max(|input|, 1)` (default factor 1, unless the grammar names a larger constant). Also a linear-bounded automaton whose tape length is that bound plus endmarkers and whose head cannot leave the tape. Configurations are finite, so membership is accept or reject, not a budget guess. Record the bound on the result.
- `tm.py` — recursively enumerable tier. Deterministic Turing machine with an explicit step budget. Entering an accept state inside the budget accepts. Entering a reject state inside the budget rejects. Exhausting the budget returns `unknown` with a step trace and must not be reported as reject.
- `minimize.py` — Hopcroft minimization for complete DFAs. Letter-to-letter Mealy minimization by partition refinement on the output symbol and the next block (Moore-style). Drop unreachable states.

`tiers.instantiate` must build the real device for all four levels. Keep `DIOPHANTINE` as the name of the recursively enumerable tier. A bounded Caesar search is still not that tier.

Append implementation notes to the existing spec docs. Do not rewrite them. `docs/CORE_CIRCUIT.md` still says "Still not built here"; append a dated section that points at `src/transcriptor` once the code exists. Same for `docs/LANGUAGE_SCOPE.md` and `docs/CONSUMERS.md`.

### Tests to write first

- Port the vendor behavioral tests (alphabet, `TTR1` golden bytes, conflict, composition, stack, Caesar, hex, parity, brackets, inverse) minus the two tier-refusal tests and minus `IsolationTests`, which only apply inside pure-symbolic-lm.
- Dense table: lookups equal the number of in-alphabet symbols consumed; every `(state, symbol)` cell matches a reference interpreter that walks the dict; trace shape; sha256 stable across insertion order; trap offset.
- Separating languages, over `k = 2` and embedded in `k = 26` and `k = 256`: `{a^n b^n}` is context-free and not regular (Myhill–Nerode: the prefixes `a^0 … a^n` are pairwise distinguishable by `b^i`, so no `n`-state DFA is correct). `{a^n b^n c^n}` is context-sensitive and not context-free (executable pumping check: for a pumping length `p`, no split of `a^p b^p c^p` stays in the language). For `k = 1`, unary context-free languages are regular, so do not pretend `a^n b^n` separates tiers on a one-letter alphabet. Use a unary regular language (even length) and a unary non-context-free language such as `{a^{n^2}}` with an explicit bounded witness, and say so.
- Context-free: the pushdown machine and CYK on the CNF grammar for `{a^n b^n : n ≥ 1}` accept `aabb` and reject `abb` and `aabbcc`.
- Context-sensitive: the noncontracting grammar for `{a^n b^n c^n}` (productions are in pure-symbolic-lm `data/math/grammars/a_n_b_n_c_n.json`) accepts inside the length bound and rejects `aabbcc` wait, accepts `aabbcc` and rejects `aabbc` and `abbccc`. The CYK grammar for `{a^n b^n}` rejects `aabbcc`.
- Recursively enumerable: a machine that halts inside the budget; a machine that would accept after the budget returns `unknown` with a non-empty trace and not `reject`; a machine that enters its reject state inside the budget returns `reject`.
- Sparse Unicode: a handful of far-apart code points, dense table sized by the declared alphabet, a code point outside the decoder traps.
- Optimality, in `docs/OPTIMALITY.md` plus executable checks:
  1. Any correct transducer reads each input symbol at least once, so one table lookup per symbol is optimal in lookups. Assert the counter.
  2. Minimized DFAs are equivalent to the originals on all strings shorter than `n1 * n2` (product automaton; a difference is reachable in fewer than `n1 * n2` steps). Myhill–Nerode: every pair of states in the minimized machine has a distinguishing suffix. Exhaustive brute force that no smaller equivalent DFA exists, for every complete DFA with `n ≤ 3` states over `k ≤ 2` (about 18306 machines: `n=3,k=2` is `3 * 3^6 * 8 = 17496`). Represent acceptance of strings of length `≤ 8` as a bitset so the comparison stays cheap. Add random larger DFAs and prove those by distinguishing suffixes, not by enumerating every smaller machine. Say that the brute-force enumeration is only the small set.
  3. Every dense-table cell is stepped and checked against the reference interpreter.
- State plainly, in the doc and in a test docstring, that this optimality is only the regular tier. CYK is `O(n^3 |G|)`. Context-sensitive membership is PSPACE-complete in general. Recursively enumerable membership is undecidable. The step budget is a semi-decision procedure, not a decision procedure.

### Benchmarks to run after the tests pass

Same 54-item frozen held-out v2. Manifest field `heldout_sha256` at pause was `1d4003fe0ce6a1308bb52237ed39daae7d049fd8637958d85cfb14d1aeceb275` (`data/heldout/v2_manifest.json` in pure-symbolic-lm). Recompute the hash on resume. If the reservoir work replaces the file, say so and score both the old file and the new file rather than silently switching.

Task counts at pause: 24 spelling-to-sound, 12 word-composition, 8 phrasebook, 10 ontology.

Frozen symbolic result to cite, from pure-symbolic-lm `BENCHMARKS.md` row `2026-12-08T20:43:43Z`: exact `0.852`, partial `0.950`, g2p similarity `0.887`. Per-task exact: spelling-to-sound `0.667`, word-composition `1.000`, phrasebook `1.000`, ontology `1.000`. If a newer symbolic run on the same items differs, report the new number beside `0.852`. Do not claim a win that the table does not show.

Compile what is actually regular, from the consumer's data, not from the held-out answers:

- Phrasebook: 16 exact keys in `data/stack/phrasebook.jsonl`. Trie transducer. Missing keys are `unknown`.
- Morphology: 45 roots in `data/stack/morph_roots.txt`, prefixes `un re dis non pre mis`, suffixes `ness less ing ed ly er est s`, with the `y→i` rule in `pslm/core/morphology.py`. Finite, so it is an FST.
- Ontology: `ontology_edges.tsv` has 78984 edges, 4851 strings, 8067 `(subject, relation)` keys, about 110476 characters of key text. One-hop lookup returning sorted unique objects joined by `|`, matching `Ontology.traverse`. A trie fits. Do not special-case the 10 held-out queries.
- Spelling-to-sound: 329 NRL rules in `data/stack/nrl_rules.json`. 35 distinct left patterns, 44 distinct right patterns, currents up to length 7. Class `:` is consonants-star and `#` is vowels-plus, so context is regular but not a fixed window. Do not memorize training or held-out spellings. Build a pipeline of two deterministic tables (right-context annotation, then left-to-right first-match), which is the composition in `docs/CORE_CIRCUIT.md`. Materialize the product only if it fits a declared state budget. If it does not fit, those items abstain with `unknown` and the report says the table did not fit. Matching the symbolic engine's outputs is the right check; the symbolic engine itself only scores `0.667` exact on this task against CMUdict gold.

Scoring copy: `pslm/bench/scoring.py`. Exact is full-string equality. Partial is `1 - token_levenshtein / max(len(pred), len(gold))`, and `unknown` or `contradiction` against a different string scores 0. Report exact and partial per task, latency p50 and p95, tokens/sec, peak RSS, and canonical table bytes.

Transformer baseline: `pslm/baselines/transformer.py` `TinyTransformer` (one-layer torch encoder, character ids, 6 epochs, seed 0). Train on `data/train/train_v2.jsonl` (360 rows at pause). This VM did not have torch; NumPy 1.26.4 was present. `TinyTransformer` has no NumPy fallback in that file. On resume, install CPU torch if a wheel exists. If it does not, record the skip and the exception class. Do not invent a transformer score. Search the post-reservoir tree again before concluding there is still no NumPy fallback.

Microbenchmarks, same machine, in the JSONL row: regular-tier symbols/sec against alphabet size and state count; context-free, context-sensitive, and recursively enumerable throughput with the budgets used. Append one JSON object per run to `benchmarks/results.jsonl` (UTC timestamp, CPU model from `/proc/cpuinfo`, commit SHA). Append a section to `BENCHMARKS.md`. Do not rewrite older rows. There is no benchmark log in this repo yet, so the first section starts the file.

### CI, tag, and merge (only after the code and tests exist)

Add `.github/workflows/ci.yml`: `ubuntu-latest` (x86) and `ubuntu-24.04-arm`, Python 3.12, `python -m unittest discover -s tests`. The unit suite must not need torch. A benchmark job may skip torch and must not fail the branch for that skip.

When CI on the implementation head is green:

- Annotated tag `pre-merge-2026-12-08-accelerator` if that is still the date, otherwise the real UTC date, on the branch head.
- `git merge --no-ff` into `main`. No squash, no rebase, no force-push.
- Push `main`.
- `git merge-base --is-ancestor` for every commit on this branch, and for `fc42704`, `7399e76`, and `2e17dba`, against `origin/main`. Report N of N.

Prefer adding the implementation commits to this branch so PR #2 stays the pull request against `main`. A new branch, if one is required, must match `cursor/<descriptive-name>-b966` and be based on this branch. Do not open that branch during a pause.

## Done

- Spec on PR #2 read.
- Vendor core, vendor tests, held-out v2, scoring, and the tiny transformer read at `b1f4349`.
- This handoff.

## Not done

- No production code, no tests, no optimality proof, no benchmark numbers, no CI, no tag, no merge.
- Reservoir core not on pure-symbolic-lm `main` at pause.
- Torch not installed here. No accelerator-versus-0.852 number exists. Do not quote one.

## Update 2026-12-08: resumed after reservoir merge `9f2c911`

The code, tests, optimality note, benchmark log, and CI live in this branch after this handoff. Numbers and blockers are in `BENCHMARKS.md` and `AUDIT.md`. This section does not replace those files. The pause text above stays.
