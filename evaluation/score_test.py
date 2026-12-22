"""Pisahkan label test dari mesin yang menjalankan model.

    python -m evaluation.score_test blind   buat benchmark/test_blind.jsonl (tanpa label) untuk mesin GPU
    python -m evaluation.score_test score   hitung metrik semua run test yang belum punya skor
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from pipeline.common import Generation, Prediction
from pipeline.metrics import evaluate

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "benchmark/test.jsonl"
BLIND = ROOT / "benchmark/test_blind.jsonl"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


def blind() -> None:
    rows = [{key: r[key] for key in ("claim_id", "claim", "as_of")} for r in read_jsonl(GOLD)]
    write_jsonl(BLIND, rows)
    print(f"{len(rows)} klaim tanpa label -> {BLIND.relative_to(ROOT).as_posix()}")


def score(runs: Path = ROOT / "runs") -> None:
    golds = read_jsonl(GOLD)
    for run_dir in sorted(runs.glob("*/test/*")):
        # manifest ditulis terakhir, jadi run tanpa manifest berarti belum selesai
        if (run_dir / "metrics.json").exists() or not (run_dir / "manifest.json").exists():
            continue
        rows = read_jsonl(run_dir / "predictions.jsonl")
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        predictions = [Prediction(r["claim_id"], r["label"], r["rationale"], r["format_ok"], r["evidence"],
                                  [Generation(**call) for call in r["calls"]], r.get("retrieval_s", 0.0)) for r in rows]
        metrics = evaluate(golds[:manifest["limit"]], predictions)
        for row, gold in zip(rows, golds):
            if (row["claim"], row["as_of"]) != (gold["claim"], gold["as_of"]):
                raise SystemExit(f"Klaim berbeda dari test set: {row['claim_id']}")
            row["gold"] = gold["label"]
        write_jsonl(run_dir / "predictions.jsonl", rows)
        metrics["gold_sha256"] = hashlib.sha256(GOLD.read_bytes()).hexdigest()
        (run_dir / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{run_dir.relative_to(ROOT).as_posix()}: macro-F1 {metrics['macro_f1']:.3f}, akurasi {metrics['accuracy']:.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("blind", "score"))
    parser.add_argument("--runs", type=Path, default=ROOT / "runs", help="folder run lain, mis. runs/fix_tanggal")
    args = parser.parse_args()
    blind() if args.command == "blind" else score(args.runs.resolve())
