# Benchmarks

Append-only. The first run is below. Later runs add a section and a line in `benchmarks/results.jsonl`. Commands were executed on CPU. No GPU was used.

Machine: Intel(R) Xeon(R) Processor, x86_64, CPython 3.12.3.

Code under test: `26c3800aa9f2c297d885a62a930fbb41563de4ed`.

## 2026-12-08T23:50:59Z tests

Command: `PYTHONPATH=src python3 -m unittest discover -s tests -q`

38 tests, 0 failed, 0 skipped, exit 0, 9.534s. The exhaustive regular-tier check is `OptimalityTests.test_exhaustive_small_dfas_are_minimal` inside that run.

## 2026-12-08T23:51:16Z held-out v2

Command: `PYTHONPATH=src python3 benchmarks/run_bench.py`

Held-out file sha256 `1d4003fe0ce6a1308bb52237ed39daae7d049fd8637958d85cfb14d1aeceb275`, 54 items. Log timestamp `2026-12-08T23:51:16Z`.

Exact accuracy is full-string match. Partial credit is 1 minus token edit distance over the longer string. `46/54 = 0.8518518518518519`. The published symbolic figure 0.852 is that fraction rounded to three decimals. This run does not beat it. The flat maps and a fresh symbolic-engine run on the same file produced the same fraction and the same partial credit.

| mode | exact | partial | g2p sim | spelling-to-sound | word-composition | phrasebook | ontology | p50 ms | p95 ms | tok/s | table or param bytes | peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| accelerator flat tables | 0.8518518518518519 | 0.9496913580246913 | 0.8868055555555556 | 0.6666666666666666 | 1 | 1 | 1 | 0.005888 | 0.011920 | 382212.2 | 33781256 | 470036480 |
| symbolic rerun | 0.8518518518518519 | 0.9496913580246913 | 0.8868055555555556 | 0.6666666666666666 | 1 | 1 | 1 | 0.011095 | 1.146009 | 6429.4 |  |  |
| symbolic frozen display | 0.852 | 0.950 | 0.887 | 0.667 | 1 | 1 | 1 |  |  |  |  |  |
| torch tiny transformer 2.15.0+cpu | 0.0 | 0.025617283950617284 | 0.01736111111111111 | 0 | 0 | 0 | 0 | 0.126151 | 0.152721 | 12684.0 | 45873 params | 470036480 |
| cybernetic_reservoir executed | 0.5185185185185185 | 0.5478395061728395 | 0.06597222222222222 | 0 | 1 | 0.75 | 1 | 0.065605 | 1.312097 | 3838.3 | 7961 params | 82386944 |

The accelerator tok/s is end-to-end on these 54 short strings, five repeats, not the gather kernel. Spelling-to-sound is two lookups per character (right-to-left annotation, then the rule table). Phrasebook, morphology, and ontology are one lookup per character plus the end marker. The transformer is the pure-symbolic-lm tiny recipe: one layer, d_model 32, 4 heads, feedforward 64, 6 epochs, SGD learning rate 0.05, seed 0. It ran. Exact accuracy 0 is the measurement. Spot checks predicted `M` for cat, dog, and fish. It is not a tuned model and it is not claimed to be a lower bound on transformers.

Reservoir command, on a copy of pure-symbolic-lm at `9f2c9117878fa29e9ae0931b68123fa444dbe704`, after a first call that raised `KeyError: 0` because `evaluate` returns a dict and the wrapper indexed `[0]`:

`python3 -c "from pslm.bench.reservoir_mode import evaluate; headline = evaluate(root, held, repeats=1)"`

`0.5185185185185185` is 28/54. The published 0.519 is that fraction rounded. Learned readout parameters 7961. Not reimplemented in this repository.

## Regular-tier microbenchmarks, same run

Reference is the Python list in `dense.py`. Flat serial is `array.array`. Batch is `FlatTable.batch_codes` (NumPy gather per timestep, no Python strings). Gather is `table[indices]` on one million random indices and is not a transduction.

| k | states | reference sym/s | flat serial sym/s | batch_codes sym/s | numpy gather lookups/s | table bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 9424093 | 2474996 | 10130657 | 1291395063 | 32 |
| 2 | 1 | 9987726 | 2435508 | 9998624 | 1305562709 | 48 |
| 26 | 1 | 9629547 | 2448390 | 9812998 | 1290858495 | 432 |
| 256 | 1 | 9262334 | 2347634 | 9937900 | 1286701347 | 4112 |

| states | k | reference sym/s | flat serial sym/s | table bytes |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 2 | 8225991 | 2392259 | 272 |
| 64 | 2 | 7928984 | 2336690 | 2064 |
| 256 | 4 | 7341140 | 2239560 | 16400 |

The flat serial loop is slower than the reference list. Indexing `array.array` boxes a Python int. The gather rate is about 1.3e9 lookups/s and does not include state dependence or decoding. `batch_codes` is about the same order as the reference on these letter-to-letter chains. That is the measured split. It is not a claim that the packed table is faster in a Python serial loop.

## Other tiers, same run

| tier | case | result |
| --- | --- | --- |
| context-free CYK | a^12 b^12 | accept, 165145 symbols/s |
| context-free CYK | a^24 b^24 | accept, 52108 symbols/s |
| context-sensitive grammar | a^3 b^3 c^3 | accept, 0.000517 s, space bound 9 |
| context-sensitive grammar | a^4 b^4 c^4 | accept, 0.003919 s, space bound 12 |
| context-sensitive LBA | n=3 | accept, 562235 symbols/s |
| context-sensitive LBA | n=4 | accept, 393780 symbols/s |
| Turing machine | budget 5 on a^20 | unknown, 4.23e6 steps/s accounted at the budget |
| Turing machine | budget 80 on a^20 | accept, 2.98e7 steps/s |

CYK is O(n^3 |G|). The context-sensitive runs are decidable inside the length bound and are not a claim about PSPACE. The budget-5 Turing result is `unknown`, not `reject`.
