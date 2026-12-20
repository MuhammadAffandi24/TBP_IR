"""Kualitas vs biaya untuk ablation A6 (pencarian tetap vs adaptif) dan A7 (anggaran konteks).

    python -m ablation.cost --split dev b4_fixed b4          # A6
    python -m ablation.cost --split dev b4 b4_k6             # A7

Per B (rata-rata atas seed): macro-F1, akurasi per slice, panggilan LLM, token prompt dan keluaran per klaim,
latensi rata-rata dan p95, serta biaya per jawaban benar (detik dan token prompt). B pertama menjadi
pembanding: selisih macro-F1 dengan selang 95% dan p, seperti evaluation/compare_runs.py.
Hasil: runs/ablation/cost/{split}_{b1}_{b2}....json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from evaluation.compare_runs import bootstrap_difference, load_runs, randomization_test

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/ablation/cost"


def summarize(runs: dict) -> dict:
    per_seed = []
    for run in runs.values():
        rows, metrics = run["rows"], run["metrics"]
        n = len(rows)
        correct = sum(r["label"] == r["gold"] for r in rows)
        seconds = sum(sum(c["latency_s"] for c in r["calls"]) + r.get("retrieval_s", 0.0) for r in rows)
        prompt = sum(c["prompt_tokens"] for r in rows for c in r["calls"])
        per_seed.append({
            "macro_f1": metrics["macro_f1"],
            "accuracy": metrics["accuracy"],
            "false_confident_rate": metrics["false_confident_rate"],
            "llm_calls_per_claim": sum(len(r["calls"]) for r in rows) / n,
            "prompt_tokens_per_claim": prompt / n,
            "output_tokens_per_claim": sum(c["output_tokens"] for r in rows for c in r["calls"]) / n,
            "max_prompt_tokens": max(c["prompt_tokens"] for r in rows for c in r["calls"]),
            "latency_mean_s": metrics["latency_mean_s"],
            "latency_p95_s": metrics["latency_p95_s"],
            "seconds_per_correct": seconds / max(correct, 1),
            "prompt_tokens_per_correct": prompt / max(correct, 1),
            "slices": {name: s["accuracy"] for name, s in metrics["slices"].items()},
        })
    summary = {key: mean(s[key] for s in per_seed) for key in per_seed[0] if key != "slices"}
    summary["max_prompt_tokens"] = max(s["max_prompt_tokens"] for s in per_seed)
    summary["slices"] = {name: mean(s["slices"][name] for s in per_seed) for name in per_seed[0]["slices"]}
    summary["seeds"] = sorted(runs)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("stages", nargs="+", help="nama folder di runs/, mis. b4 b4_fixed b4_k6")
    args = parser.parse_args()

    runs = {stage: load_runs(stage, args.split) for stage in args.stages}
    report = {"split": args.split, "stages": {stage: summarize(r) for stage, r in runs.items()}, "selisih": {}}
    base = args.stages[0]
    for stage in args.stages[1:]:
        low, high = bootstrap_difference(runs[base], runs[stage])
        diff, p = randomization_test(runs[base], runs[stage])
        report["selisih"][f"{stage} - {base}"] = {"macro_f1": diff, "ci95": [low, high], "p": p}

    keys = [k for k in report["stages"][base] if k not in ("slices", "seeds")]
    print(f"{args.split}" + "".join(f"{s:>16}" for s in args.stages))
    for key in keys:
        print(f"{key:<28}" + "".join(f"{report['stages'][s][key]:>16.3f}" for s in args.stages))
    for name in report["stages"][base]["slices"]:
        print(f"{'akurasi ' + name:<28}" + "".join(f"{report['stages'][s]['slices'].get(name, float('nan')):>16.3f}"
                                                   for s in args.stages))
    for name, d in report["selisih"].items():
        print(f"\nSelisih macro-F1 {name}: {d['macro_f1']:+.3f}, selang 95%: {d['ci95'][0]:+.3f} s.d. "
              f"{d['ci95'][1]:+.3f}, p = {d['p']:.4f} (belum dikoreksi)")

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{args.split}_{'_'.join(args.stages)}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
