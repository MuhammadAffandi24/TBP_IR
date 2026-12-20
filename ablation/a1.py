"""Ablation A1 dengan LLM: B3 dengan index fixed vs heading-aware vs hierarchical (hanya test, karena qrels
varian chunking lain hanya ada untuk test). Bagian pencarian saja ada di ablation/a2.py compare.

    python -m ablation.a1

Per varian (rata-rata 3 seed): macro-F1, groundedness, panjang konteks, dan selisih macro-F1 dari fixed
(selang 95% paired bootstrap dan p approximate randomization, seperti evaluation/compare_runs.py).
Groundedness = 1 - unsupported rate: jawaban SUPPORTED/REFUTED yang buktinya memuat minimal satu potongan
relevan menurut qrels varian itu (definisi sama dengan ablation/a3.py).
Hasil: runs/ablation/a1/test.json
"""

from __future__ import annotations

import json
from pathlib import Path
from statistics import mean

from ablation.a3 import GOLD, measure
from evaluation.compare_runs import bootstrap_difference, load_runs, randomization_test
from evaluation.eval_retrieval import load_qrels

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/ablation/a1"
VARIANTS = {"fixed": "b3", "heading": "b3_heading", "hierarchical": "b3_hierarchical"}


def main() -> None:
    path, key = GOLD["test"]
    gold = {r["claim_id"]: r[key] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r}
    runs = {variant: load_runs(stage, "test") for variant, stage in VARIANTS.items()}
    report = {"variants": {}, "vs_fixed": {}}
    for variant, by_seed in runs.items():
        qrels = load_qrels("test", ROOT / f"benchmark/qrels/{variant}_test.tsv")
        scores = [measure(run["rows"], gold, qrels, lambda r: r["label"]) for run in by_seed.values()]
        summary = {k: mean(s[k] for s in scores) for k in scores[0]}
        summary["groundedness"] = 1 - summary["unsupported_rate"]
        summary["prompt_tokens_per_claim"] = mean(
            sum(c["prompt_tokens"] for r in run["rows"] for c in r["calls"]) / len(run["rows"]) for run in by_seed.values())
        summary["latency_mean_s"] = mean(run["metrics"]["latency_mean_s"] for run in by_seed.values())
        summary["slices"] = {name: mean(run["metrics"]["slices"][name]["accuracy"] for run in by_seed.values())
                             for name in next(iter(by_seed.values()))["metrics"]["slices"]}
        report["variants"][variant] = summary
        if variant != "fixed":
            low, high = bootstrap_difference(runs["fixed"], by_seed)
            diff, p = randomization_test(runs["fixed"], by_seed)
            report["vs_fixed"][variant] = {"macro_f1": diff, "ci95": [low, high], "p": p}

    keys = ["macro_f1", "accuracy", "groundedness", "unsupported_rate", "false_confident_rate", "false_refusal_rate",
            "prompt_tokens_per_claim", "latency_mean_s"]
    print("test" + "".join(f"{v:>15}" for v in VARIANTS))
    for k in keys:
        print(f"{k:<24}" + "".join(f"{report['variants'][v][k]:>15.3f}" for v in VARIANTS))
    for name in report["variants"]["fixed"]["slices"]:
        print(f"{'akurasi ' + name:<24}" + "".join(f"{report['variants'][v]['slices'][name]:>15.3f}" for v in VARIANTS))
    for variant, d in report["vs_fixed"].items():
        print(f"\nSelisih macro-F1 {variant} - fixed: {d['macro_f1']:+.3f}, selang 95%: {d['ci95'][0]:+.3f} s.d. "
              f"{d['ci95'][1]:+.3f}, p = {d['p']:.4f} (belum dikoreksi)")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "test.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
