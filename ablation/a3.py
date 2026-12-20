"""Ablation A3: B4 tanpa vs dengan cek verifier, dihitung dari trace run B4 (tanpa GPU, tanpa run baru).

    python -m ablation.a3 --split dev

Trace B4 menyimpan label dari model sebelum cek kode. "Tanpa cek" = label model itu; "dengan cek" = label akhir B4.
Hanya cek verifier yang berbeda; planner, pencarian, bukti, dan jawaban model sama persis.

Ukuran:
- unsupported: jawaban SUPPORTED/REFUTED yang tidak satu pun dari 3 buktinya relevan menurut qrels
  (klaim yang kuncinya NEE dihitung unsupported bila dijawab SUPPORTED/REFUTED)
- false refusal: kunci SUPPORTED/REFUTED tetapi dijawab NOT_ENOUGH_EVIDENCE
- salah tapi yakin: jawaban SUPPORTED/REFUTED yang salah

Batasan: "bounded repair" di B4 adalah cari ulang sebelum verifier; tidak bisa dimatikan dari trace,
jadi tidak diukur di sini.
"""

from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path
from statistics import mean

from evaluation.compare_embedders import bootstrap
from evaluation.eval_retrieval import load_qrels
from pipeline.common import LABELS
from pipeline.metrics import _f1

ROOT = Path(__file__).resolve().parents[1]
GOLD = {"dev": (ROOT / "benchmark/claims/dev_claims.jsonl", "draft_label"), "test": (ROOT / "benchmark/test.jsonl", "label")}
VERDICT = LABELS[:2]


def model_label(row: dict) -> str | None:
    """Label dari model sebelum cek kode."""
    abstain = row["trace"].get("abstain", "")
    match = re.search(r"jawaban model: (\w+)\)", abstain)
    return match[1] if match else row["label"]


def measure(rows: list[dict], gold: dict[str, str], qrels: dict[str, set[str]], pick) -> dict:
    labels = {r["claim_id"]: pick(r) for r in rows}
    golds = [gold[c] for c in labels]
    preds = [labels[c] or "INVALID" for c in labels]
    verdicts = [r for r in rows if labels[r["claim_id"]] in VERDICT]

    def supported(r):
        return any(p["passage_id"] in qrels.get(r["claim_id"], set()) for p in r["evidence"])

    answerable = [c for c in labels if gold[c] in VERDICT]
    return {
        "macro_f1": mean(_f1(golds, preds, label) for label in LABELS),
        "accuracy": mean(g == p for g, p in zip(golds, preds)),
        "unsupported_rate": mean(not supported(r) for r in verdicts) if verdicts else 0.0,
        "verdict_rate": len(verdicts) / len(rows),
        "false_refusal_rate": mean(labels[c] == LABELS[2] for c in answerable),
        "false_confident_rate": mean(p in VERDICT and p != g for g, p in zip(golds, preds)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=GOLD, required=True)
    parser.add_argument("--stage", default="b4")
    args = parser.parse_args()

    path, field = GOLD[args.split]
    gold = {r["claim_id"]: r[field] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    qrels = load_qrels(args.split)
    runs = [[json.loads(line) for line in Path(f, "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
            for f in sorted(glob.glob(str(ROOT / "runs" / args.stage / args.split / "*_seed*")))[-3:]]
    variants = {"tanpa cek": model_label, "dengan cek": lambda r: r["label"]}
    summary = {}
    for name, pick in variants.items():
        per_run = [measure(rows, gold, qrels, pick) for rows in runs]
        summary[name] = {k: mean(m[k] for m in per_run) for k in per_run[0]}
    # Selisih akurasi per klaim (rata-rata seed), selang 95% bootstrap berpasangan.
    claims = [r["claim_id"] for r in runs[0]]
    diff = [mean((r["label"] == gold[c]) - (model_label(r) == gold[c]) for rows in runs for r in rows
                 if r["claim_id"] == c) for c in claims]
    low, high = bootstrap(diff)
    summary["selisih_akurasi_dengan_minus_tanpa"] = {"mean": mean(diff), "ci95": [low, high]}
    changed = sum(model_label(r) != r["label"] for rows in runs for r in rows)
    summary["jawaban_diubah_cek"] = changed / len(runs)

    print(f"{args.split}, {len(runs)} run, {len(claims)} klaim")
    print(f"{'':<22}{'tanpa cek':>12}{'dengan cek':>12}")
    for key in summary["tanpa cek"]:
        print(f"{key:<22}{summary['tanpa cek'][key]:>12.3f}{summary['dengan cek'][key]:>12.3f}")
    print(f"selisih akurasi (dengan - tanpa): {mean(diff):+.3f} ({low:+.3f} s.d. {high:+.3f}); "
          f"jawaban diubah cek per run: {changed / len(runs):.1f}")
    out = ROOT / "runs/ablation/a3"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.split}.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
