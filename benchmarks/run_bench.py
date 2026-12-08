"""Held-out v2 and regular-tier microbenchmarks.

Scores the flat accelerator against the frozen symbolic baseline (exact
0.852 / partial 0.950 on this file) and a torch tiny transformer with the
same architecture as pure-symbolic-lm ``pslm/baselines/transformer.py``.
The reservoir row is the measurement published in that repository at
``9f2c911``; it is not re-fit here.

Python-loop time and NumPy gather time are reported separately. The gather
rate is the memory lookup, not a full transduction.
"""

from __future__ import annotations

import json
import platform
import random
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from transcriptor.dense import DenseTransducer
from transcriptor.family import rotation
from transcriptor.fast import FlatTable
from transcriptor.languages import an_bn_cn_grammar, an_bn_cn_lba, an_bn_grammar
from transcriptor.maps import (
    MorphologyOracle,
    compile_trie,
    flat_lookup,
    load_ontology,
    load_phrasebook,
    load_roots,
    phrase_key,
)
from transcriptor.nrl import NrlAccelerator
from transcriptor.table import MealyTransducer
from transcriptor.alphabet import Alphabet
from transcriptor.tm import TuringMachine

FIXTURES = ROOT / "benchmarks" / "fixtures"
HELD_SHA = "1d4003fe0ce6a1308bb52237ed39daae7d049fd8637958d85cfb14d1aeceb275"
SYMBOLIC_EXACT = 0.852
SYMBOLIC_PARTIAL = 0.950
RESERVOIR_COMMIT = "9f2c9117878fa29e9ae0931b68123fa444dbe704"


def tokens(text: str) -> list[str]:
    if text in {"unknown", "contradiction"}:
        return [text]
    return [part for part in text.split() if part]


def levenshtein(left: list[str], right: list[str]) -> int:
    if left == right:
        return 0
    previous = list(range(len(right) + 1))
    for i, item in enumerate(left, 1):
        current = [i]
        for j, other in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (item != other)))
        previous = current
    return previous[-1]


def similarity(predicted: str, gold: str) -> float:
    if predicted == gold:
        return 1.0
    if predicted in {"unknown", "contradiction"} or gold in {"unknown", "contradiction"}:
        return 0.0
    a, b = tokens(predicted), tokens(gold)
    if not a and not b:
        return 1.0
    return 1.0 - levenshtein(a, b) / max(len(a), len(b), 1)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return ordered[index]


def cpu_model() -> str:
    path = Path("/proc/cpuinfo")
    if not path.exists():
        return platform.processor() or platform.machine()
    for line in path.read_text(errors="replace").splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return platform.machine()


def peak_rss() -> int:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss * 1024 if rss < 10**9 else rss


def load_heldout() -> list[dict]:
    rows = [json.loads(line) for line in (FIXTURES / "heldout_v2.jsonl").read_text().splitlines() if line]
    digest = __import__("hashlib").sha256((FIXTURES / "heldout_v2.jsonl").read_bytes()).hexdigest()
    if digest != HELD_SHA:
        raise SystemExit(f"held-out sha changed: {digest}")
    return rows


def morph_pairs(roots: set[str]) -> dict[str, str]:
    oracle = MorphologyOracle(roots)
    prefixes = ["", "un", "re", "dis", "non", "pre", "mis"]
    suffixes = ["", "ness", "less", "ing", "ed", "ly", "er", "est", "s"]
    pairs = {}
    for root in roots:
        for prefix in prefixes:
            for suffix in suffixes:
                surfaces = [prefix + root + suffix]
                if suffix in {"ness", "less", "ly", "er", "est"} and len(root) > 2 and root.endswith("y") and root[-2] not in "aeiou":
                    surfaces.append(prefix + root[:-1] + "i" + suffix)
                for text in surfaces:
                    if not text:
                        continue
                    got = oracle.compose(text)
                    if got != "unknown":
                        pairs[text] = got
    return pairs


def build_maps():
    nrl = NrlAccelerator(FIXTURES / "nrl_rules.json")
    phrase_oracle, phrase = compile_trie(load_phrasebook(FIXTURES / "phrasebook.jsonl"), "phrasebook")
    morph_oracle, morph = compile_trie(morph_pairs(load_roots(FIXTURES / "morph_roots.txt")), "morph")
    onto_oracle, onto = compile_trie(
        load_ontology(FIXTURES / "ontology_strings.txt", FIXTURES / "ontology_edges.tsv"),
        "ontology",
    )
    return nrl, phrase, morph, onto, phrase_oracle, morph_oracle, onto_oracle


def answer(item, nrl, phrase, morph, onto) -> str:
    task, text = item["task"], item["input"]
    if task == "spelling-to-sound":
        return nrl.transduce(text)
    if task == "word-composition":
        return flat_lookup(morph, text.strip().lower())
    if task == "phrasebook":
        return flat_lookup(phrase, phrase_key(text))
    if task == "ontology":
        parts = text.strip().split()
        if len(parts) != 2:
            return "unknown"
        return flat_lookup(onto, parts[0].lower() + " " + parts[1])
    return "unknown"


def score_items(held, predict) -> dict:
    per = {task: {"n": 0, "correct": 0, "partial": 0.0} for task in ("spelling-to-sound", "word-composition", "phrasebook", "ontology")}
    for item in held:
        output = predict(item)
        bucket = per[item["task"]]
        bucket["n"] += 1
        bucket["partial"] += similarity(output, item["gold"])
        bucket["correct"] += output == item["gold"]
    total = sum(bucket["n"] for bucket in per.values())
    correct = sum(bucket["correct"] for bucket in per.values())
    partial = sum(bucket["partial"] for bucket in per.values())
    g2p = per["spelling-to-sound"]
    return {
        "accuracy": correct / total,
        "partial": partial / total,
        "g2p_similarity": (g2p["partial"] / g2p["n"]) if g2p["n"] else None,
        "by_task_exact": {task: (bucket["correct"] / bucket["n"]) if bucket["n"] else None for task, bucket in per.items()},
        "by_task_partial": {task: (bucket["partial"] / bucket["n"]) if bucket["n"] else None for task, bucket in per.items()},
        "n": total,
    }


def time_predict(held, predict, repeats: int = 5) -> dict:
    latencies = []
    token_count = 0
    started = time.perf_counter()
    for _ in range(repeats):
        for item in held:
            t0 = time.perf_counter()
            output = predict(item)
            latencies.append((time.perf_counter() - t0) * 1000.0)
            token_count += max(1, len(str(output).split()))
    elapsed = time.perf_counter() - started
    return {
        "latency_ms_p50": percentile(latencies, 0.50),
        "latency_ms_p95": percentile(latencies, 0.95),
        "tokens_per_second": token_count / elapsed if elapsed else None,
        "elapsed_s": elapsed,
    }


def chain(n: int, k: int) -> FlatTable:
    symbols = [f"s{i}" for i in range(k)]
    states = [f"q{i}" for i in range(n)]
    rows = []
    for state in range(n):
        for symbol in range(k):
            rows.append((states[state], symbols[symbol], states[(state + 1) % n], symbols[symbol]))
    mealy = MealyTransducer(
        input_alphabet=Alphabet(symbols),
        output_alphabet=Alphabet(symbols),
        start=states[0],
        transitions=rows,
        name=f"chain-{n}-{k}",
    )
    return FlatTable.from_dense(DenseTransducer.from_mealy(mealy)), mealy


def micro_regular() -> list[dict]:
    import numpy as np

    rows = []
    rng = np.random.default_rng(0)
    for k in (1, 2, 26, 256):
        mealy = rotation(k)
        dense = DenseTransducer.from_mealy(mealy)
        flat = FlatTable.from_dense(dense)
        names = [sym.name for sym in mealy.input_alphabet.symbols]
        word = "".join(names[i % k] for i in range(4000))
        for _ in range(3):
            dense.run(word)
            flat.run(word)
        t0 = time.perf_counter()
        iters = 20
        for _ in range(iters):
            dense.run(word)
        dense_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        for _ in range(iters):
            flat.run(word)
        flat_s = time.perf_counter() - t0
        batch_word = [list(word)] * 32
        codes = np.tile(np.asarray([flat._columns[char] for char in word], dtype=np.int32), (32, 1))
        for _ in range(2):
            flat.batch_codes(codes)
        t0 = time.perf_counter()
        batch_iters = 10
        for _ in range(batch_iters):
            flat.batch_codes(codes)
        batch_s = time.perf_counter() - t0
        del batch_word
        table = flat.numpy_tables()[0]
        idx = rng.integers(0, table.shape[0], size=1_000_000)
        for _ in range(2):
            table[idx]
        t0 = time.perf_counter()
        gather_iters = 8
        for _ in range(gather_iters):
            table[idx]
        gather_s = time.perf_counter() - t0
        symbols = iters * len(word)
        rows.append(
            {
                "kind": "micro_regular",
                "k": k,
                "states": len(dense.states),
                "symbols": len(word),
                "reference_symbols_per_s": symbols / dense_s,
                "flat_serial_symbols_per_s": symbols / flat_s,
                "flat_batch_symbols_per_s": (batch_iters * 32 * len(word)) / batch_s,
                "numpy_gather_lookups_per_s": (gather_iters * idx.shape[0]) / gather_s,
                "table_bytes": len(flat.to_bytes()),
                "note": "gather is memory lookups only, not a transduction; flat_batch is batch_codes (NumPy gather per timestep, no Python strings); flat_serial is array.array and includes interpreter overhead",
            }
        )
    for n, k in ((8, 2), (64, 2), (256, 4)):
        flat, mealy = chain(n, k)
        dense = DenseTransducer.from_mealy(mealy)
        symbols = [f"s{i % k}" for i in range(2000)]
        for _ in range(2):
            flat.run(symbols)
            dense.run(symbols)
        t0 = time.perf_counter()
        iters = 15
        for _ in range(iters):
            dense.run(symbols)
        dense_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        for _ in range(iters):
            flat.run(symbols)
        flat_s = time.perf_counter() - t0
        rows.append(
            {
                "kind": "micro_states",
                "k": k,
                "states": n,
                "reference_symbols_per_s": (iters * len(symbols)) / dense_s,
                "flat_serial_symbols_per_s": (iters * len(symbols)) / flat_s,
                "table_bytes": len(flat.to_bytes()),
            }
        )
    return rows


def micro_higher() -> list[dict]:
    rows = []
    grammar = an_bn_grammar()
    for n in (12, 24):
        word = "a" * n + "b" * n
        t0 = time.perf_counter()
        reps = 20
        for _ in range(reps):
            grammar.recognizes(word)
        elapsed = time.perf_counter() - t0
        rows.append({"kind": "micro_cf_cyk", "n": n, "status": grammar.recognizes(word), "symbols_per_s": reps * len(word) / elapsed, "note": "CYK O(n^3 |G|); not claimed optimal"})
    csg = an_bn_cn_grammar()
    lba = an_bn_cn_lba()
    for n in (3, 4):
        word = "a" * n + "b" * n + "c" * n
        t0 = time.perf_counter()
        status = csg.recognizes(word)
        elapsed = time.perf_counter() - t0
        rows.append({"kind": "micro_cs_grammar", "n": n, "status": status, "seconds": elapsed, "space_bound": csg.run(word).space_bound, "note": "decidable inside the length bound; PSPACE-complete in general"})
        t0 = time.perf_counter()
        reps = 50
        for _ in range(reps):
            lba.recognizes(word)
        elapsed = time.perf_counter() - t0
        rows.append({"kind": "micro_cs_lba", "n": n, "status": lba.recognizes(word), "symbols_per_s": reps * len(word) / elapsed})
    machine = TuringMachine(
        {"q": {"a": ("q", "a", "R"), "_": ("yes", "_", "S")}},
        start="q",
        accept=["yes"],
        reject=[],
    )
    for budget, label in ((5, "unknown_budget"), (80, "halt")):
        word = "a" * 20
        t0 = time.perf_counter()
        reps = 100
        status = None
        for _ in range(reps):
            status = machine.recognizes(word, step_budget=budget)
        elapsed = time.perf_counter() - t0
        rows.append({"kind": "micro_tm", "budget": budget, "label": label, "status": status, "steps_per_s": reps * budget / elapsed, "note": "budget exhaustion is unknown, not reject; RE membership is undecidable"})
    return rows


def train_transformer(held_tasks_from_train: list[dict]) -> dict:
    """Tiny transformer. Architecture copied from pure-symbolic-lm at 9f2c911.

    One encoder layer, d_model 32, 4 heads, feedforward 64, 6 epochs, SGD
    lr 0.05, seed 0. CPU torch. This is not a NumPy fallback; torch imported.
    """
    import torch
    import torch.nn as nn

    def split_gold(task: str, gold: str) -> list[str]:
        if task == "word-composition" and gold not in {"unknown", "contradiction"}:
            return gold.split("+")
        if task == "spelling-to-sound" and gold not in {"unknown", "contradiction"}:
            return gold.split()
        return [gold]

    def chars(text: str, width: int = 16) -> list[int]:
        ids = [(ord(char) % 29) + 1 for char in text.lower()[:width]]
        return (ids or [1]) + [0] * (width - len(ids or [1]))

    class Net(nn.Module):
        def __init__(self, vocab_size: int):
            super().__init__()
            dim = 32
            self.embed = nn.Embedding(30, dim)
            layer = nn.TransformerEncoderLayer(d_model=dim, nhead=4, dim_feedforward=64, batch_first=True, dropout=0.0)
            self.encoder = nn.TransformerEncoder(layer, num_layers=1)
            self.prev = nn.Embedding(vocab_size, dim)
            self.out = nn.Linear(dim * 2, vocab_size)

        def encode(self, tokens):
            return self.encoder(self.embed(tokens)).mean(dim=1)

        def next(self, pooled, prev_id):
            return self.out(torch.cat([pooled, self.prev(prev_id)], dim=-1))

    grouped: dict[str, list[dict]] = {}
    for row in held_tasks_from_train:
        grouped.setdefault(row["task"], []).append(row)
    models = {}
    params = 0
    for task, rows in grouped.items():
        torch.manual_seed(0)
        vocab = ["EOS", "unknown", "BOS", "+"]
        for row in rows:
            for token in split_gold(task, row["gold"]):
                if token not in vocab:
                    vocab.append(token)
        model = Net(len(vocab))
        opt = torch.optim.SGD(model.parameters(), lr=0.05)
        loss_fn = nn.CrossEntropyLoss()
        stoi = {token: index for index, token in enumerate(vocab)}
        model.train()
        for _epoch in range(6):
            opt.zero_grad()
            losses = []
            for row in rows:
                produced = split_gold(task, row["gold"]) + ["EOS"]
                encoded = torch.tensor([chars(row["input"])], dtype=torch.long)
                pooled = model.encode(encoded)
                prev = stoi["BOS"]
                step_losses = []
                for token in produced:
                    logits = model.next(pooled, torch.tensor([prev]))
                    step_losses.append(loss_fn(logits, torch.tensor([stoi[token]])))
                    prev = stoi[token]
                losses.append(torch.stack(step_losses).mean())
            loss = torch.stack(losses).mean()
            loss.backward()
            opt.step()
        model.eval()
        params += sum(int(p.detach().numel()) for p in model.parameters())
        models[task] = (model, vocab, stoi)

    def predict(item):
        task = item["task"]
        if task not in models:
            return "unknown"
        model, vocab, stoi = models[task]
        limit = 1 if task in {"phrasebook", "ontology"} else 12
        prev = stoi["BOS"]
        produced = []
        with torch.no_grad():
            encoded = torch.tensor([chars(item["input"])], dtype=torch.long)
            pooled = model.encode(encoded)
            for _ in range(limit):
                logits = model.next(pooled, torch.tensor([prev]))
                if not produced and task not in {"phrasebook", "ontology"}:
                    logits = logits.clone()
                    logits[0, vocab.index("EOS")] = -1e9
                choice = int(logits.argmax(dim=-1)[0])
                token = vocab[choice]
                if token == "EOS":
                    break
                produced.append(token)
                prev = choice
                if task in {"phrasebook", "ontology"}:
                    break
        if not produced or produced == ["unknown"]:
            return "unknown"
        if task == "word-composition":
            parts = [token for token in produced if token != "+"]
            return "+".join(parts) if parts else "unknown"
        if task in {"phrasebook", "ontology"}:
            return produced[0]
        return " ".join(produced)

    return {"predict": predict, "parameters": params, "backend": f"torch {torch.__version__} cpu", "torch": torch.__version__}


def symbolic_predict(held):
    ref = Path("/tmp/ref/pure-symbolic-lm")
    if not (ref / "pslm" / "core" / "engine.py").exists():
        return None
    sys.path.insert(0, str(ref))
    from pslm.core.engine import Engine

    engine = Engine(ref / "data" / "stack")

    def predict(item):
        return engine.answer(item["task"], item["input"])["output"]

    return predict


def main() -> None:
    held = load_heldout()
    train = [json.loads(line) for line in (FIXTURES / "train_v2.jsonl").read_text().splitlines() if line]
    print("building maps", flush=True)
    nrl, phrase, morph, onto, *_rest = build_maps()
    table_bytes = nrl.table_bytes + len(phrase.to_bytes()) + len(morph.to_bytes()) + len(onto.to_bytes())

    def predict(item):
        return answer(item, nrl, phrase, morph, onto)

    print("scoring accelerator", flush=True)
    scored = score_items(held, predict)
    timed = time_predict(held, predict, repeats=5)
    sym_fn = symbolic_predict(held)
    symbolic = None
    if sym_fn is not None:
        print("scoring symbolic engine", flush=True)
        symbolic = score_items(held, sym_fn)
        symbolic.update(time_predict(held, sym_fn, repeats=3))
    print("training transformer", flush=True)
    transformer = train_transformer(train)
    t_score = score_items(held, transformer["predict"])
    t_time = time_predict(held, transformer["predict"], repeats=2)
    print("microbenchmarks", flush=True)
    micros = micro_regular() + micro_higher()
    sha = __import__("subprocess").check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    hardware = {"cpu_model": cpu_model(), "machine": platform.machine(), "python": platform.python_version()}
    record = {
        "utc": now,
        "commit": sha,
        "hardware": hardware,
        "heldout_sha256": HELD_SHA,
        "heldout_n": len(held),
        "accelerator": {**scored, **timed, "table_bytes": table_bytes, "peak_rss_bytes": peak_rss(), "g2p_lookups_per_symbol": 2, "lookup_maps_lookups_per_symbol": 1},
        "symbolic_rerun": symbolic,
        "symbolic_frozen": {"exact": SYMBOLIC_EXACT, "partial": SYMBOLIC_PARTIAL, "source": "pure-symbolic-lm BENCHMARKS.md 2026-12-08T23:17:53Z"},
        "transformer": {**t_score, **t_time, "parameters": transformer["parameters"], "backend": transformer["backend"], "peak_rss_bytes": peak_rss()},
        "reservoir_cited": {
            "exact": 0.519,
            "partial": 0.548,
            "g2p_similarity": 0.066,
            "by_task_exact": {"spelling-to-sound": 0.0, "word-composition": 1.0, "phrasebook": 0.75, "ontology": 1.0},
            "commit": RESERVOIR_COMMIT,
            "note": "Published cybernetic_reservoir row at pure-symbolic-lm 9f2c911 on this held-out sha. Not re-fit in this process.",
        },
        "micro": micros,
    }
    log = ROOT / "benchmarks" / "results.jsonl"
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    print(json.dumps({k: record[k] for k in ("accelerator", "symbolic_rerun", "transformer", "reservoir_cited")}, indent=2))
    print("wrote", log, "commit", sha)


if __name__ == "__main__":
    main()
