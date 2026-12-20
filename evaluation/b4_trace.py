"""Analisis trace B4 (tanpa GPU): seberapa sering verifier bukti memicu cari ulang, dan di mana B4 gagal.

    python -m evaluation.b4_trace --split test
    python -m evaluation.b4_trace --split dev

Dari predictions.jsonl run B4 (3 seed) dan label emas:
- cari ulang: klaim yang punya query dengan skor reranker < 4,0 sehingga hasilnya diganti pencarian klaim asli;
  akurasi klaim yang dicari ulang dan yang tidak (deskriptif, bukan efek sebab-akibat; lihat ablasi A3).
- kegagalan: alasan cek kode, planner gagal, format salah, dan jawaban benar yang dibatalkan cek kode
  (label LLM penjawab sebelum cek tersimpan di trace.abstain).
Hasil: runs/stats/b4_trace_<split>.json
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
GOLD = {"dev": (ROOT / "benchmark/claims/dev_claims.jsonl", "draft_label"),
        "test": (ROOT / "benchmark/test.jsonl", "label")}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(split: str, stage: str = "b4") -> dict:
    path, field = GOLD[split]
    gold = {r["claim_id"]: r[field] for r in read_jsonl(path)}
    runs = sorted((ROOT / f"runs/{stage}/{split}").glob("*_seed[123]"))
    per_run = []
    for run in runs:
        rows = read_jsonl(run / "predictions.jsonl")
        retried = [r for r in rows if r["trace"].get("retry")]
        kept = [r for r in rows if not r["trace"].get("retry")]
        before = []  # (label LLM penjawab sebelum cek, label emas)
        for r in rows:
            m = re.search(r"jawaban model: (\w+)\)", r["trace"].get("abstain", ""))
            if m:
                before.append((m[1], gold[r["claim_id"]], r["trace"]["check"]))
        acc = lambda rs: mean(r["label"] == gold[r["claim_id"]] for r in rs) if rs else None  # noqa: E731
        per_run.append({
            "run": run.name,
            "klaim": len(rows),
            "cari_ulang": len(retried),
            "query_lemah": sum(sum(s < 4.0 for s in r["trace"]["best_scores"]) for r in rows),
            "akurasi_dicari_ulang": acc(retried),
            "akurasi_tidak_dicari_ulang": acc(kept),
            "panggilan_llm": mean(len(r["calls"]) for r in rows),
            "planner_gagal": sum(not r["trace"].get("plan_ok", True) for r in rows),
            "format_salah": sum(not r["format_ok"] for r in rows),
            "dibatalkan_cek": len(before),
            "dibatalkan_padahal_benar": sum(label == g for label, g, _ in before),
            "alasan_cek": dict(Counter(r["trace"]["check"] for r in rows)),
            "alasan_dibatalkan_padahal_benar": dict(Counter(c for label, g, c in before if label == g)),
        })
    keys = [k for k, v in per_run[0].items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    avg = {k: mean(r[k] for r in per_run if r[k] is not None) for k in keys}
    return {"split": split, "stage": stage, "ambang": 4.0, "rata_rata_per_seed": avg,
            "total_3_seed": {k: sum(r[k] for r in per_run) for k in ("cari_ulang", "dibatalkan_cek",
                                                                      "dibatalkan_padahal_benar")},
            "per_run": per_run}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=GOLD, required=True)
    parser.add_argument("--stage", default="b4")
    args = parser.parse_args()
    result = summarize(args.split, args.stage)
    out = ROOT / f"runs/stats/{args.stage}_trace_{args.split}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in result["rata_rata_per_seed"].items():
        print(f"{k:32} {v:.3f}" if isinstance(v, float) else f"{k:32} {v}")
    print("total 3 seed:", result["total_3_seed"])
    print("alasan dibatalkan padahal benar (per seed):", [r["alasan_dibatalkan_padahal_benar"] for r in result["per_run"]])
    print(f"-> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
