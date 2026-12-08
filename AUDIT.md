# Audit

Status values are only `spec-only`, `code-written-untested`, `built-and-run-with-numbers`, or `merged-to-main`. This file was written after the CPU runs and before the merge, so nothing is `merged-to-main` yet. A later main commit may change that word. It must not be changed in advance of the merge.

Numbers below are from executed commands. The accelerator and the tiny transformer were run from transcriptor `26c3800aa9f2c297d885a62a930fbb41563de4ed`. The reservoir was run from pure-symbolic-lm `9f2c9117878fa29e9ae0931b68123fa444dbe704` on a copy. Tests: `PYTHONPATH=src python3 -m unittest discover -s tests -q` at `2026-12-08T23:50:59Z`, 38 passed, 0 failed, 0 skipped, exit 0, 9.534s. Held-out benchmark: `PYTHONPATH=src python3 benchmarks/run_bench.py`, log utc `2026-12-08T23:51:16Z`. CPU Intel(R) Xeon(R) Processor, x86_64, CPython 3.12.3. No test used `skip`, `SkipTest`, or pytest.

| item | implementation path | benchmark number | commit SHA that produced it | tests pass/fail | status |
| --- | --- | --- | --- | --- | --- |
| regular tier, reference dense Mealy table | `src/transcriptor/dense.py`, `table.py` | held-out exact 0.8518518518518519 (46/54), partial 0.9496913580246913; k=26 reference 9629547 sym/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (38/38, including every-cell and lookup-counter tests) | built-and-run-with-numbers |
| regular tier, flat backend and NumPy `batch_codes` | `src/transcriptor/fast.py` | flat serial k=26 2448390 sym/s; `batch_codes` k=26 9812998 sym/s; gather 1290858495 lookups/s (not a transduction) | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (bit-identical to the reference, including batch) | built-and-run-with-numbers |
| regular tier, NRL pipeline and lookup tries | `src/transcriptor/nrl.py`, `maps.py` | same held-out row; g2p exact 0.6666666666666666; two lookups per spelling character; table bytes 33781256; p50 0.005888 ms, p95 0.011920 ms | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (regex oracle and dict tries) | built-and-run-with-numbers |
| context-free tier | `src/transcriptor/cyk.py`, `stack.py` | CYK a^24 b^24 accept, 52108 sym/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | built-and-run-with-numbers |
| context-sensitive tier | `src/transcriptor/lba.py` | grammar a^4 b^4 c^4 accept in 0.003919 s, space bound 12; LBA n=4 393780 sym/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | built-and-run-with-numbers |
| recursively enumerable tier (Turing machine) | `src/transcriptor/tm.py` | budget 5 on a^20 returns unknown; budget 80 returns accept, 2.98e7 steps/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | built-and-run-with-numbers |
| regular-tier optimality proof and exhaustive check | `docs/OPTIMALITY.md`, `src/transcriptor/minimize.py` | exhaustive complete DFAs n≤3, k≤2 inside the 38-test run (9.534s total) | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | built-and-run-with-numbers |
| held-out vs symbolic 0.852 | `benchmarks/run_bench.py` against pure-symbolic-lm engine at `9f2c911` | accelerator 0.8518518518518519 exact / 0.9496913580246913 partial; symbolic rerun identical; frozen display 0.852 / 0.950 is 46/54 rounded. Does not beat 0.852 | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | built-and-run-with-numbers |
| tiny transformer baseline | `benchmarks/run_bench.py` (torch 2.15.0+cpu, recipe from `pslm/baselines/transformer.py`) | exact 0.0, partial 0.025617283950617284, 45873 parameters, p50 0.126151 ms | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (the bench ran; the model did not fit the set) | built-and-run-with-numbers |
| cybernetic_reservoir comparison | `pslm/bench/reservoir_mode.py` on a copy of pure-symbolic-lm | exact 0.5185185185185185, partial 0.5478395061728395, per-task 0 / 1 / 0.75 / 1, 7961 learned parameters | `9f2c9117878fa29e9ae0931b68123fa444dbe704` | the scorer returned; not part of transcriptor's unittest | built-and-run-with-numbers |
| related-hardware note | `docs/RELATED_HARDWARE.md` | none | `fc42704` for the original note | not a test | spec-only |
| L0 verb sketch | `docs/LANGUAGE_SCOPE.md` section "A minimal language" | none | `fc42704` | not a test | spec-only |

## Blockers

No tier was skipped.

- Torch: installed and imported (`torch 2.15.0+cpu`). Not a blocker. The score is 0 because that 6-epoch SGD recipe did not fit, not because the import failed.
- Held-out file: present, sha256 checked inside `benchmarks/run_bench.py`. Not a blocker.
- Unittest skips: there are none. `rg` over the tree found no `skipTest`, `pytest.skip`, or `unittest.skip`.
- Reservoir first command: `headline = evaluate(...); headline` was indexed with `[0]`. Error: `KeyError: 0`. Reason: `evaluate` returns a dict. Workaround: read `headline["accuracy"]`. The rerun on the same copy succeeded and is the row above. The copy was `/tmp/pslm-reservoir`, not a push to pure-symbolic-lm.
- Flat serial speed: slower than the reference list (about 2.4e6 vs 9.6e6 sym/s at k=26). This is a measurement, not a skipped run. The gather figure is not quoted as transduction throughput.
- CI on GitHub has not been observed yet at the time of this paragraph. Local CPU tests have. If a later push of a tag or of `main` is denied, that error will be reported and not retried through another remote.

## Branches at the time of this file

Ancestor means `git merge-base --is-ancestor <head> origin/main` against `origin/main` `9d2641e177e05a6f3342acfd6030d589d5867a4a`, before this branch was merged.

| branch | head | ancestor of origin/main |
| --- | --- | --- |
| `main` | `9d2641e177e05a6f3342acfd6030d589d5867a4a` | yes |
| `cursor/transcriptor-concept-docs-9024` | `674b1e5d228604f2d07781faf8f2963452ce3bed` | yes |
| `cursor/finite-state-accelerator-spec-9024` (remote, before the implementation push) | `c34017c31e3e38ba5cc148b292532372be9f85c4` | no |
| `cursor/finite-state-accelerator-spec-9024` (local implementation) | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | no |

## Follow-up 2026-12-08: after the merge

`origin/main` is `3c2d1153675ad5655c0dfc3bbce743f23b0dfc01`, a merge commit whose parents are `9d2641e177e05a6f3342acfd6030d589d5867a4a` and `4d3f64a0fca8adef08a0c1da2afa07cd11b1463f`. The annotated tag `pre-merge-2026-12-08-accelerator` points at `4d3f64a0fca8adef08a0c1da2afa07cd11b1463f`. `git merge-base --is-ancestor` against that `origin/main` succeeded for all 7 commits reachable from the tag, and for `fc42704`, `7399e76`, `2e17dba`, and `674b1e5d228604f2d07781faf8f2963452ce3bed`. x86 `test-x86` and ARM `test-arm` on `4d3f64a` both completed with conclusion `success` (run 48190863257). The rows below replace the status word only. The numbers are the same executed runs.

| item | implementation path | benchmark number | commit SHA that produced it | tests pass/fail | status |
| --- | --- | --- | --- | --- | --- |
| regular tier, reference dense Mealy table | `src/transcriptor/dense.py`, `table.py` | held-out exact 0.8518518518518519 (46/54), partial 0.9496913580246913; k=26 reference 9629547 sym/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (38/38, including every-cell and lookup-counter tests) | merged-to-main |
| regular tier, flat backend and NumPy `batch_codes` | `src/transcriptor/fast.py` | flat serial k=26 2448390 sym/s; `batch_codes` k=26 9812998 sym/s; gather 1290858495 lookups/s (not a transduction) | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (bit-identical to the reference, including batch) | merged-to-main |
| regular tier, NRL pipeline and lookup tries | `src/transcriptor/nrl.py`, `maps.py` | same held-out row; g2p exact 0.6666666666666666; two lookups per spelling character; table bytes 33781256; p50 0.005888 ms, p95 0.011920 ms | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (regex oracle and dict tries) | merged-to-main |
| context-free tier | `src/transcriptor/cyk.py`, `stack.py` | CYK a^24 b^24 accept, 52108 sym/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | merged-to-main |
| context-sensitive tier | `src/transcriptor/lba.py` | grammar a^4 b^4 c^4 accept in 0.003919 s, space bound 12; LBA n=4 393780 sym/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | merged-to-main |
| recursively enumerable tier (Turing machine) | `src/transcriptor/tm.py` | budget 5 on a^20 returns unknown; budget 80 returns accept, 2.98e7 steps/s | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | merged-to-main |
| regular-tier optimality proof and exhaustive check | `docs/OPTIMALITY.md`, `src/transcriptor/minimize.py` | exhaustive complete DFAs n≤3, k≤2 inside the 38-test run (9.534s total) | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | merged-to-main |
| held-out vs symbolic 0.852 | `benchmarks/run_bench.py` against pure-symbolic-lm engine at `9f2c911` | accelerator 0.8518518518518519 exact / 0.9496913580246913 partial; symbolic rerun identical; frozen display 0.852 / 0.950 is 46/54 rounded. Does not beat 0.852 | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass | merged-to-main |
| tiny transformer baseline | `benchmarks/run_bench.py` (torch 2.15.0+cpu, recipe from `pslm/baselines/transformer.py`) | exact 0.0, partial 0.025617283950617284, 45873 parameters, p50 0.126151 ms | `26c3800aa9f2c297d885a62a930fbb41563de4ed` | pass (the bench ran; the model did not fit the set) | merged-to-main |
| cybernetic_reservoir comparison | `pslm/bench/reservoir_mode.py` on a copy of pure-symbolic-lm | exact 0.5185185185185185, partial 0.5478395061728395, per-task 0 / 1 / 0.75 / 1, 7961 learned parameters | `9f2c9117878fa29e9ae0931b68123fa444dbe704` | the scorer returned; not part of transcriptor's unittest | merged-to-main |
| related-hardware note | `docs/RELATED_HARDWARE.md` | none | `fc42704` for the original note | not a test | spec-only |
| L0 verb sketch | `docs/LANGUAGE_SCOPE.md` section "A minimal language" | none | `fc42704` | not a test | spec-only |
