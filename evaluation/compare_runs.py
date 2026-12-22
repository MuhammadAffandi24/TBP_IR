"""Bandingkan dua atau lebih B di split yang sama.

    python -m evaluation.compare_runs --split dev b0 b1

Untuk setiap seed dipakai run terbaru. B pertama menjadi pembanding.

Uji statistik (berpasangan per klaim, macro-F1 dirata-rata atas seed):
- selang 95%: paired bootstrap (Koehn 2004; Berg-Kirkpatrick dkk. 2012)
- nilai p dua sisi: approximate randomization (Noreen 1989; Riezler & Maxwell 2005; Dror dkk. 2018)
Koreksi untuk banyak perbandingan sekaligus ada di evaluation/stats_report.py (Holm 1979).
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from statistics import mean, stdev

from pipeline.common import LABELS
from pipeline.metrics import INVALID, _f1

RUNS = Path(__file__).resolve().parents[1] / "runs"
METRICS = ("macro_f1", "accuracy", "false_confident_rate", "invalid_rate", "format_error_rate", "latency_mean_s")


def load_runs(stage: str, split: str, root: Path = RUNS) -> dict[int, dict]:
    """Run terbaru per seed: {seed: {"metrics": ..., "rows": ...}}."""
    runs = {}
    for folder in sorted((root / stage / split).glob("*_seed*")):
        if not (folder / "metrics.json").exists():
            continue
        rows = [json.loads(line) for line in (folder / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
        runs[int(folder.name.rsplit("_seed", 1)[1])] = {
            "metrics": json.loads((folder / "metrics.json").read_text(encoding="utf-8")),
            "rows": rows,
        }
    if not runs:
        raise SystemExit(f"Belum ada run {stage} di split {split}")
    return runs


def macro_f1(gold: list[str], pred: list[str]) -> float:
    return mean(_f1(gold, pred, label) for label in LABELS)


def paired(base: dict, other: dict) -> tuple[list[str], list[list[list[str]]]]:
    """Label gold dan prediksi [sistem][seed][klaim] untuk seed yang ada di kedua sistem."""
    seeds = sorted(base.keys() & other.keys())
    if not seeds:
        raise SystemExit("Tidak ada seed yang sama untuk dibandingkan")
    reference = [(r["claim_id"], r["gold"]) for r in base[seeds[0]]["rows"]]
    for run in [group[s] for group in (base, other) for s in seeds]:
        if [(r["claim_id"], r["gold"]) for r in run["rows"]] != reference:
            raise SystemExit("Klaim atau label antar-run tidak sama")
    gold = [label for _, label in reference]
    return gold, [[[r["label"] or INVALID for r in group[s]["rows"]] for s in seeds] for group in (base, other)]


def score_difference(gold: list[str], preds) -> float:
    """Macro-F1 sistem kedua dikurangi sistem pertama, masing-masing dirata-rata atas seed."""
    return mean(macro_f1(gold, p) for p in preds[1]) - mean(macro_f1(gold, p) for p in preds[0])


def randomization_test(base: dict, other: dict, rounds: int = 5000) -> tuple[float, float]:
    """Selisih teramati dan nilai p dua sisi.

    H0: kedua sistem tidak berbeda, jadi jawaban keduanya untuk satu klaim boleh ditukar. Tiap putaran
    menukar jawaban (semua seed sekaligus) per klaim dengan peluang 1/2. p = (1 + #|d*| >= |d|) / (1 + R).
    """
    gold, preds = paired(base, other)
    observed = score_difference(gold, preds)
    rng = random.Random(0)
    extreme = 0
    for _ in range(rounds):
        swap = [rng.random() < 0.5 for _ in gold]
        shuffled = [[[run_b[i] if swap[i] else run_a[i] for i in range(len(gold))]
                     for run_a, run_b in zip(preds[k], preds[1 - k])] for k in (0, 1)]
        extreme += abs(score_difference(gold, shuffled)) >= abs(observed) - 1e-12
    return observed, (1 + extreme) / (1 + rounds)


def bootstrap_difference(base: dict, other: dict, rounds: int = 2000) -> tuple[float, float]:
    """Selang 95% selisih macro-F1 (rata-rata seed), klaim disampel ulang berpasangan."""
    gold, preds = paired(base, other)
    rng = random.Random(0)
    differences = []
    for _ in range(rounds):
        idx = rng.choices(range(len(gold)), k=len(gold))
        sample = [gold[i] for i in idx]
        scores = [mean(macro_f1(sample, [p[i] for i in idx]) for p in group) for group in preds]
        differences.append(scores[1] - scores[0])
    differences.sort()
    return differences[int(0.025 * rounds)], differences[int(0.975 * rounds)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stages", nargs="+")
    parser.add_argument("--split", default="dev")
    args = parser.parse_args()

    groups = {stage: load_runs(stage, args.split) for stage in args.stages}

    def row(name: str, pick) -> None:
        cells = []
        for runs in groups.values():
            values = [pick(run["metrics"]) for run in runs.values()]
            spread = stdev(values) if len(values) > 1 else 0.0
            cells.append(f"{mean(values):.3f} ± {spread:.3f}")
        print(f"{name:<32}" + "".join(f"{cell:>18}" for cell in cells))

    print(f"{'':<32}" + "".join(f"{f'{s} (n={len(r)} run)':>18}" for s, r in groups.items()))
    for name in METRICS:
        row(name, lambda m: m[name])
    for label in LABELS:
        row(f"F1 {label}", lambda m: m["f1_per_label"][label])
    first = next(iter(next(iter(groups.values())).values()))["metrics"]
    for name, info in first["slices"].items():
        row(f"akurasi {name} ({info['n']})", lambda m: m["slices"][name]["accuracy"])

    base, *others = args.stages
    for stage in others:
        low, high = bootstrap_difference(groups[base], groups[stage])
        observed, p_value = randomization_test(groups[base], groups[stage])
        print(f"\nSelisih macro-F1 {stage} - {base}: {observed:+.3f}, selang 95%: {low:+.3f} s.d. {high:+.3f}, "
              f"p = {p_value:.4f} (approximate randomization, belum dikoreksi)")


if __name__ == "__main__":
    main()
