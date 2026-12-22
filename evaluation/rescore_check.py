"""Terapkan `check_answer` dengan aturan tanggal (`date_rule=True`, tidak dipakai pipeline) ke jawaban lama B4-B6, tanpa memanggil model.

    python -m evaluation.rescore_check apply --split dev
    python -m evaluation.rescore_check report --split dev

    python -m evaluation.rescore_check apply --split test
    python -m evaluation.score_test score --runs runs/fix_tanggal
    python -m evaluation.rescore_check report --split test
    python -m evaluation.stats_report --split test --runs runs/fix_tanggal

`apply` menulis salinan run ke runs/fix_tanggal/<stage>/<split>/ dan menolak menimpa hasil yang sudah ada.
Teks model dan bukti diambil dari run lama, jadi selisihnya hanya berasal dari cek kode. Run lama tidak diubah.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from evaluation.compare_runs import RUNS, load_runs
from evaluation.run_eval import load_split
from evaluation.score_test import read_jsonl, write_jsonl
from pipeline.b4 import B4Lama
from pipeline.b4.b4 import ABSTAIN, ENDED, read_json
from pipeline.common import Claim, Generation, Prediction, read_json_answer
from pipeline.metrics import evaluate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/fix_tanggal"
STAGES = ("b4", "b5", "b6")
CODE = ("pipeline/b4/b4.py", "pipeline/dates.py", "evaluation/rescore_check.py")


def rescore(row: dict) -> dict:
    """Baris prediksi dengan label dari cek kode baru. Berhenti jika ada selisih selain aturan tanggal."""
    text = row["calls"][-1]["text"]  # panggilan terakhir selalu LLM penjawab
    label = read_json_answer(text).label
    reason = B4Lama.check_answer(read_json(text) or {}, Claim(row["claim_id"], row["claim"], row["as_of"]), row["evidence"],
                             date_rule=True)
    if reason != ENDED and (reason or "ok") != row["trace"]["check"]:
        raise SystemExit(f"{row['claim_id']}: cek lama tidak terulang ({row['trace']['check']} -> {reason})")
    trace = {**row["trace"], "check": reason or "ok"}
    if label in ("SUPPORTED", "REFUTED") and reason:
        trace["abstain"] = f"{reason} (jawaban model: {label})"
        label = ABSTAIN
    if reason != ENDED and label != row["label"]:
        raise SystemExit(f"{row['claim_id']}: label lama tidak terulang ({row['label']} -> {label})")
    return {**row, "label": label, "trace": trace}


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def apply(split: str) -> None:
    _, golds = load_split(split, None)  # None untuk test: skornya dihitung score_test
    for stage in STAGES:
        for source in sorted((RUNS / stage / split).glob("*_seed*")):
            manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
            rows = [rescore(row) for row in read_jsonl(source / "predictions.jsonl")]
            target = OUT / stage / split / source.name
            target.mkdir(parents=True)  # gagal jika sudah ada
            write_jsonl(target / "predictions.jsonl", rows)
            if golds is not None:
                predictions = [Prediction(r["claim_id"], r["label"], r["rationale"], r["format_ok"], r["evidence"],
                                          [Generation(**c) for c in r["calls"]], r["retrieval_s"]) for r in rows]
                write_json(target / "metrics.json", evaluate(golds[:manifest["limit"]], predictions))
            manifest["rescored"] = {
                "from": source.relative_to(ROOT).as_posix(),
                "code_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in CODE}}
            write_json(target / "manifest.json", manifest)
            print(f"{target.relative_to(ROOT).as_posix()}: {sum(r['trace']['check'] == ENDED for r in rows)} dibatalkan")


def report(split: str) -> None:
    metrics = {"macro_f1": lambda m: m["macro_f1"], "fcr": lambda m: m["false_confident_rate"],
               "akurasi_temporal": lambda m: m["slices"]["temporal"]["accuracy"], "akurasi": lambda m: m["accuracy"]}
    summary = {}
    for stage in STAGES:
        old, new = load_runs(stage, split), load_runs(stage, split, OUT)
        if old.keys() != new.keys():
            raise SystemExit(f"Seed {stage} berbeda")
        changes = [{"seed": seed, "claim_id": a["claim_id"], "claim": a["claim"], "as_of": a["as_of"], "gold": a["gold"],
                    "sebelum": a["label"], "sesudah": b["label"], "jawaban": a["calls"][-1]["text"]}
                   for seed in old for a, b in zip(old[seed]["rows"], new[seed]["rows"]) if a["label"] != b["label"]]
        summary[stage] = {name: {"sebelum": mean(pick(r["metrics"]) for r in old.values()),
                                 "sesudah": mean(pick(r["metrics"]) for r in new.values())}
                          for name, pick in metrics.items()}
        summary[stage]["jawaban"] = sum(len(r["rows"]) for r in old.values())
        summary[stage]["berubah"] = changes
        print(f"\n{stage} {split} ({len(old)} seed)")
        for name in metrics:
            a, b = summary[stage][name].values()
            print(f"  {name:<18}{a:.4f} -> {b:.4f} ({b - a:+.4f})")
        print(f"  label berubah     {len(changes)} dari {summary[stage]['jawaban']}")
        for c in changes:
            print(f"    seed {c['seed']} {c['claim_id']} {c['as_of']} gold={c['gold']}: {c['sebelum']} -> {c['sesudah']}"
                  f" | {c['claim']}")
    write_json(OUT / f"ringkasan_{split}.json", summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("apply", "report"))
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    args = parser.parse_args()
    {"apply": apply, "report": report}[args.command](args.split)
