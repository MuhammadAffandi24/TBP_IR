"""Ablation A4: B4 tanpa adapter vs B5 (B4 + LoRA di langkah verifier). Planner, pencarian, prompt, dan
cek kode sama; B5 - B4 hanya efek adapter.

    python -m ablation.a4 --split dev
    python -m ablation.a4 --split test

Yang dilaporkan:
- gain: macro-F1, selang 95% (paired bootstrap) dan p (approximate randomization), seperti evaluation/compare_runs.py
- OOD: akurasi pada jenis klaim yang ada vs tidak ada di data latih LoRA (data_train/lora_v1_stats.json)
- format: berapa jawaban S/R yang ditolak cek kode, per alasan (masalah utama B4 di test: nilai_klaim)
- overfit dan resource: kurva loss train/val dan VRAM dari runs/lora/b5_v1
Hasil: runs/ablation/a4/{split}.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean

from evaluation.compare_runs import bootstrap_difference, load_runs, randomization_test

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "benchmark/claims"
LORA = ROOT / "runs/lora/b5_v1"
OUT = ROOT / "runs/ablation/a4"
# Jenis dengan kurang dari 10 contoh latih dihitung tidak ada di data latih.
MIN_TRAIN = 10


def train_kinds() -> set[str]:
    stats = json.loads((ROOT / "data_train/lora_v1_stats.json").read_text(encoding="utf-8"))
    counts = Counter()
    for key, n in stats["kind_label"].items():
        counts[key.split("/")[0]] += n
    return {kind for kind, n in counts.items() if n >= MIN_TRAIN}


def by_group(runs: dict, kinds: dict[str, str], seen: set[str]) -> dict:
    """Akurasi rata-rata seed untuk klaim yang jenisnya ada (in) dan tidak ada (ood) di data latih."""
    result = {}
    for group, inside in (("ada_di_latih", True), ("tidak_ada_di_latih", False)):
        scores = []
        for run in runs.values():
            rows = [r for r in run["rows"] if (kinds[r["claim_id"]] in seen) == inside]
            scores.append(mean(r["label"] == r["gold"] for r in rows))
        result[group] = {"n": len(rows), "accuracy": mean(scores)}
    return result


def rejections(runs: dict) -> dict[str, float]:
    """Rata-rata jumlah jawaban S/R yang diubah cek kode per run, per alasan."""
    counts = Counter()
    for run in runs.values():
        for row in run["rows"]:
            if row.get("trace", {}).get("abstain"):
                counts[row["trace"]["check"]] += 1
    return {reason: n / len(runs) for reason, n in counts.most_common()}


def training() -> dict:
    manifest = json.loads((LORA / "manifest.json").read_text(encoding="utf-8"))
    log = [json.loads(line) for line in (LORA / "train_log.jsonl").read_text(encoding="utf-8").splitlines()]
    window = max(1, len(log) // 10)
    started = manifest["started_at"]
    return {
        "updates": len(log),
        "train_loss_awal": mean(e["train_loss"] for e in log[:window]),
        "train_loss_akhir": mean(e["train_loss"] for e in log[-window:]),
        "val_history": manifest["val_history"],
        "best_val_loss": manifest["best_val_loss"],
        "vram_puncak_gib": max(e["peak_gib"] for e in log),
        "detik_per_contoh": mean(e["s_per_example"] for e in log),
        "mulai": started, "selesai": manifest["finished_at"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    args = parser.parse_args()

    kinds = {r["claim_id"]: r["kind"] for r in map(json.loads, (CLAIMS / f"{args.split}_claims.jsonl")
                                                   .read_text(encoding="utf-8").splitlines()) if r}
    seen = train_kinds()
    base, lora = load_runs("b4", args.split), load_runs("b5", args.split)
    low, high = bootstrap_difference(base, lora)
    diff, p = randomization_test(base, lora)
    report = {
        "split": args.split,
        "seeds": {"b4": sorted(base), "b5": sorted(lora)},
        "macro_f1": {"b4": mean(r["metrics"]["macro_f1"] for r in base.values()),
                     "b5": mean(r["metrics"]["macro_f1"] for r in lora.values())},
        "selisih_b5_b4": {"macro_f1": diff, "ci95": [low, high], "p": p},
        "jenis_di_latih": sorted(seen),
        "ood": {"b4": by_group(base, kinds, seen), "b5": by_group(lora, kinds, seen)},
        "ditolak_cek_per_run": {"b4": rejections(base), "b5": rejections(lora)},
        "latency_mean_s": {"b4": mean(r["metrics"]["latency_mean_s"] for r in base.values()),
                           "b5": mean(r["metrics"]["latency_mean_s"] for r in lora.values())},
    }
    if (LORA / "manifest.json").exists():
        report["latihan"] = training()

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{args.split}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
