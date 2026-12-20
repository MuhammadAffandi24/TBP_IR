"""Ablation A3 dan analisis cek kode B4.

A3 (verifier bukti): B4 tanpa vs dengan verifier. Verifier B4 adalah reranker: query yang skor teratasnya < 4,0
dianggap buktinya belum cukup dan dicari ulang sekali dengan teks klaim (bounded repair). Pembandingnya run
b4_noretry (pipeline.b4.B4NoRetry), yang sama persis dengan B4 kecuali cari ulang itu. Kedua stage harus di-run
di mesin dan commit yang sama; --sejak memilih run yang dibuat pada atau setelah stempel waktu itu.

    python -m ablation.a3 --split test --stage b4_a3 --banding b4_noretry

Run B4 untuk A3 disimpan di runs/b4_a3/ (bukan runs/b4/) supaya skrip lain yang membaca 3 run B4 terakhir
tetap memakai run B4 resmi.

Cek kode (dipakai di Subbab B4 sebagai kegagalan): dihitung dari trace run B4 tanpa run baru. Trace B4 menyimpan
label dari LLM penjawab sebelum cek kode. "Tanpa cek" = label itu; "dengan cek" = label akhir B4.

    python -m ablation.a3 --split dev

Ukuran:
- unsupported: jawaban SUPPORTED/REFUTED yang tidak satu pun dari 3 buktinya relevan menurut qrels
  (klaim yang kuncinya NEE dihitung unsupported bila dijawab SUPPORTED/REFUTED)
- false refusal: kunci SUPPORTED/REFUTED tetapi dijawab NOT_ENOUGH_EVIDENCE
- salah tapi yakin: jawaban SUPPORTED/REFUTED yang salah

- cari ulang: klaim yang minimal satu query-nya diganti pencarian teks klaim (trace.retry)
"""

from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path
from statistics import mean

from evaluation.compare_embedders import bootstrap
from evaluation.compare_runs import bootstrap_difference, randomization_test
from evaluation.compare_runs import load_runs as load_scored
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
    parser.add_argument("--banding", help="stage pembanding A3, mis. b4_noretry; tanpa ini = analisis cek kode")
    parser.add_argument("--sejak", default="", help="hanya run dengan nama folder >= nilai ini, mis. 20261221")
    args = parser.parse_args()
    if args.banding:
        return compare_stages(args)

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


def load_runs(stage: str, split: str, since: str = "") -> list[list[dict]]:
    dirs = [d for d in sorted(glob.glob(str(ROOT / "runs" / stage / split / "*_seed*"))) if Path(d).name >= since]
    dirs = dirs[-3:]
    if len(dirs) < 3:
        raise SystemExit(f"{stage}/{split}: butuh 3 run sejak {since!r}, ada {len(dirs)}")
    print(f"{stage}: " + ", ".join(Path(d).name for d in dirs))
    return [[json.loads(line) for line in Path(d, "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
            for d in dirs]


def compare_stages(args) -> None:
    """A3: label akhir B4 (dengan verifier) vs label akhir stage pembanding (tanpa verifier), seed dipasangkan."""
    path, field = GOLD[args.split]
    gold = {r["claim_id"]: r[field] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    qrels = load_qrels(args.split)
    runs = {"tanpa verifier": load_runs(args.banding, args.split, args.sejak),
            "dengan verifier": load_runs(args.stage, args.split, args.sejak)}
    final = lambda r: r["label"]
    summary = {}
    for name, rs in runs.items():
        per_run = [measure(rows, gold, qrels, final) for rows in rs]
        summary[name] = {k: mean(m[k] for m in per_run) for k in per_run[0]}
        summary[name]["cari_ulang_per_run"] = mean(sum(bool(r["trace"].get("retry")) for r in rows) for rows in rs)
    by_claim = lambda rs: [{r["claim_id"]: r for r in rows} for rows in rs]
    without, with_ = by_claim(runs["tanpa verifier"]), by_claim(runs["dengan verifier"])
    claims = sorted(with_[0])
    diff = [mean((w[c]["label"] == gold[c]) - (o[c]["label"] == gold[c]) for w, o in zip(with_, without))
            for c in claims]
    low, high = bootstrap(diff)
    f1_diff = summary["dengan verifier"]["macro_f1"] - summary["tanpa verifier"]["macro_f1"]
    # Uji macro-F1 sama seperti ablation lain: paired bootstrap 2000 dan approximate randomization 5000.
    base, other = load_scored(args.banding, args.split), load_scored(args.stage, args.split)
    f1_low, f1_high = bootstrap_difference(base, other)
    _, p_value = randomization_test(base, other)
    summary["selisih_dengan_minus_tanpa"] = {"macro_f1": f1_diff, "macro_f1_ci95": [f1_low, f1_high], "p": p_value,
                                             "akurasi": mean(diff), "akurasi_ci95": [low, high]}
    # Klaim yang dicari ulang saja: di sinilah kedua stage boleh berbeda.
    retried = [(c, w[c], o[c]) for w, o in zip(with_, without) for c in claims if w[c]["trace"].get("retry")]
    summary["klaim_dicari_ulang"] = {
        "n_per_run": len(retried) / len(with_),
        "label_berubah": mean(w["label"] != o["label"] for _, w, o in retried) if retried else 0.0,
        "akurasi_dengan": mean(w["label"] == gold[c] for c, w, _ in retried) if retried else 0.0,
        "akurasi_tanpa": mean(o["label"] == gold[c] for c, _, o in retried) if retried else 0.0,
    }
    print(f"{args.split}, 3 run per stage, {len(claims)} klaim")
    print(f"{'':<22}{'tanpa':>12}{'dengan':>12}")
    for key in summary["tanpa verifier"]:
        print(f"{key:<22}{summary['tanpa verifier'][key]:>12.3f}{summary['dengan verifier'][key]:>12.3f}")
    print(json.dumps({k: summary[k] for k in ("selisih_dengan_minus_tanpa", "klaim_dicari_ulang")}, indent=2))
    out = ROOT / "runs/ablation/a3"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.split}_verifier.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
