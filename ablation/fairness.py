"""Fairness: apakah kinerja sistem merata antar kelompok subjek klaim?

    python -m ablation.fairness --split test
    python -m ablation.fairness --split test --stages b0 b3 b5 b6

Kelompok subjek diambil dari kolom `groups` dan `entity_type` corpus (diisi saat membangun corpus v1 dari
config/seed_list.csv), bukan ditebak dari klaim. Dimensi:
- popularitas: populer vs kurang_populer
- asal pemain: lokal vs naturalisasi
- era: aktif_2021_2026 vs legenda
- wilayah klub: jawa vs luar_jawa
- jenis entitas: pemain, klub, pelatih, timnas, musim

Per sistem dan kelompok: n klaim, komposisi label gold, akurasi (rata-rata seed), macro-F1. Per dimensi biner:
selisih akurasi (kelompok pertama - kedua) dengan selang 95% bootstrap (klaim diresampel di dalam kelompok,
2000 putaran), dan perubahan selisih itu dibanding B0 (apakah RAG/LoRA mempersempit ketimpangan).
Kelompok dengan n < 10 diberi tanda `kecil`: hasilnya eksploratif, tidak dipakai untuk menyimpulkan.
Hasil: runs/ablation/fairness/{split}.json
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path
from statistics import mean

from evaluation.compare_runs import load_runs, macro_f1

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "benchmark/claims"
CORPUS = [ROOT / "data/processed/chunking" / f for f in ("wikipedia_infobox.jsonl", "wikipedia_fixed.jsonl",
                                                         "wikidata.jsonl")]
OUT = ROOT / "runs/ablation/fairness"
DIMENSIONS = {"popularitas": ("populer", "kurang_populer"), "asal_pemain": ("lokal", "naturalisasi"),
              "era": ("aktif_2021_2026", "legenda"), "wilayah_klub": ("jawa", "luar_jawa")}
STAGES = ("b0", "b1", "b2", "b3", "b4", "b5", "b6")
MIN_N = 10
ROUNDS = 2000


def subject_groups() -> dict[str, set[str]]:
    groups: dict[str, set[str]] = {}
    for path in CORPUS:
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            groups.setdefault(row["title"], set()).update(row.get("groups") or [])
    return groups


def per_claim_correct(runs: dict) -> dict[str, float]:
    """Proporsi seed yang benar per klaim (0, 1/3, 2/3, 1)."""
    scores: dict[str, list[bool]] = {}
    for run in runs.values():
        for row in run["rows"]:
            scores.setdefault(row["claim_id"], []).append(row["label"] == row["gold"])
    return {claim: mean(values) for claim, values in scores.items()}


def group_stats(runs: dict, members: list[str], gold: dict[str, str]) -> dict:
    keep = set(members)
    correct = per_claim_correct(runs)
    f1 = [macro_f1([r["gold"] for r in run["rows"] if r["claim_id"] in keep],
                   [r["label"] for r in run["rows"] if r["claim_id"] in keep]) for run in runs.values()]
    return {"n": len(members), "kecil": len(members) < MIN_N,
            "label_gold": dict(Counter(gold[c] for c in members)),
            "accuracy": mean(correct[c] for c in members), "macro_f1": mean(f1)}


def bootstrap_gap(correct: dict[str, float], first: list[str], second: list[str], base: dict[str, float] | None,
                  seed: int = 0) -> dict:
    """Selisih akurasi first - second; jika base diberi, juga (selisih sistem) - (selisih base) pada sampel sama."""
    rng = random.Random(seed)

    def gap(scores, a, b):
        return mean(scores[c] for c in a) - mean(scores[c] for c in b)

    gaps, changes = [], []
    for _ in range(ROUNDS):
        a = [rng.choice(first) for _ in first]
        b = [rng.choice(second) for _ in second]
        gaps.append(gap(correct, a, b))
        if base is not None:
            changes.append(gaps[-1] - gap(base, a, b))
    gaps.sort()
    result = {"selisih": gap(correct, first, second), "ci95": [gaps[int(0.025 * ROUNDS)], gaps[int(0.975 * ROUNDS) - 1]]}
    if base is not None:
        changes.sort()
        result["perubahan_vs_b0"] = gap(correct, first, second) - gap(base, first, second)
        result["perubahan_ci95"] = [changes[int(0.025 * ROUNDS)], changes[int(0.975 * ROUNDS) - 1]]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--stages", nargs="+", default=list(STAGES))
    args = parser.parse_args()

    claims = [json.loads(line) for line in (CLAIMS / f"{args.split}_claims.jsonl").read_text(encoding="utf-8").splitlines()
              if line.strip()]
    runs = {}
    for stage in args.stages:
        try:
            runs[stage] = load_runs(stage, args.split)
        except SystemExit:
            print(f"lewati {stage}: belum ada run {args.split}")
    reference = next(iter(runs.values()))
    gold = {r["claim_id"]: r["gold"] for r in next(iter(reference.values()))["rows"]}
    groups = subject_groups()
    claim_groups = {c["claim_id"]: groups.get(c["subject"], set()) for c in claims if c["claim_id"] in gold}

    members: dict[str, dict[str, list[str]]] = {}
    for dim, names in DIMENSIONS.items():
        members[dim] = {g: [c for c, gs in claim_groups.items() if g in gs] for g in names}
    entity = {}
    for c in claims:
        if c["claim_id"] in gold:
            entity.setdefault(c["entity_type"], []).append(c["claim_id"])
    members["jenis_entitas"] = dict(sorted(entity.items()))

    base = per_claim_correct(runs["b0"]) if "b0" in runs else None
    report = {"split": args.split, "seeds": {s: sorted(r) for s, r in runs.items()},
              "tanpa_kelompok": sum(not gs for gs in claim_groups.values()), "min_n": MIN_N, "dimensi": {}}
    for dim, groups_of_dim in members.items():
        entry = {"kelompok": {g: {stage: group_stats(r, m, gold) for stage, r in runs.items()}
                              for g, m in groups_of_dim.items() if m}}
        if dim in DIMENSIONS:
            first, second = (groups_of_dim[g] for g in DIMENSIONS[dim])
            if first and second:
                entry["selisih_akurasi"] = {
                    "arah": f"{DIMENSIONS[dim][0]} - {DIMENSIONS[dim][1]}",
                    **{stage: bootstrap_gap(per_claim_correct(r), first, second, None if stage == "b0" else base)
                       for stage, r in runs.items()}}
        report["dimensi"][dim] = entry

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{args.split}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for dim, entry in report["dimensi"].items():
        print(f"\n== {dim}")
        for g, by_stage in entry["kelompok"].items():
            n = next(iter(by_stage.values()))["n"]
            accs = "  ".join(f"{s} {v['accuracy']:.2f}" for s, v in by_stage.items())
            print(f"  {g:<16} n={n:<3}{' (kecil)' if n < MIN_N else '        '} {accs}")
        if "selisih_akurasi" in entry:
            gaps = entry["selisih_akurasi"]
            print(f"  selisih ({gaps['arah']}): " + "  ".join(
                f"{s} {v['selisih']:+.2f} [{v['ci95'][0]:+.2f},{v['ci95'][1]:+.2f}]" for s, v in gaps.items() if s != "arah"))


if __name__ == "__main__":
    main()
