"""Nilai pencarian bukti saja, tanpa LLM.

    python -m evaluation.eval_retrieval search --split dev    di mesin GPU: simpan 10 bukti teratas per klaim
    python -m evaluation.eval_retrieval score  --split dev    di laptop ini: hitung Recall, MRR, nDCG

Kunci dev = potongan asal klaim (draf). Kunci test = qrels dari kutipan annotator.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = {"dev": ROOT / "benchmark/claims/dev_claims.jsonl", "test": ROOT / "benchmark/test_blind.jsonl"}
QRELS = ROOT / "benchmark/qrels/fixed_test.tsv"
DEPTH = 10


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def result_path(split: str) -> Path:
    return ROOT / f"runs/retrieval/b2/{split}.jsonl"


def search(split: str) -> None:
    from pipeline.retrieval import QdrantRetriever

    retriever = QdrantRetriever()
    path = result_path(split)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as out:
        for claim in read_jsonl(CLAIMS[split]):
            found = retriever.search(claim["claim"], claim["as_of"], DEPTH)
            row = {"claim_id": claim["claim_id"], "ranked": [p["passage_id"] for p in found],
                   "scores": [p["score"] for p in found]}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(path.relative_to(ROOT).as_posix())


def load_qrels(split: str, path: Path = QRELS) -> dict[str, set[str]]:
    """Potongan relevan per klaim. Klaim tanpa bukti (NEE) tidak ikut dihitung."""
    if split == "dev":
        return {r["claim_id"]: set(r["origin_passages"]) for r in read_jsonl(CLAIMS["dev"])
                if r["draft_label"] != "NOT_ENOUGH_EVIDENCE" and r["origin_passages"]}
    qrels: dict[str, set[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        claim_id, _, passage_id, relevance = line.split("\t")
        if int(relevance) == 2:
            qrels.setdefault(claim_id, set()).add(passage_id)
    return qrels


def without_version(passage_id: str) -> str:
    """Asnawi@123#infobox -> Asnawi#infobox, supaya revisi lain dari bagian yang sama dianggap cocok."""
    return re.sub(r"@\d+", "", passage_id)


def measure(ranked: list[str], relevant: set[str]) -> dict[str, float]:
    # Beberapa revisi bisa menjadi kunci yang sama; hanya kemunculan pertama yang dihitung.
    hits = [p in relevant and p not in ranked[:i] for i, p in enumerate(ranked)]
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(relevant), DEPTH)))
    return {
        "recall@3": sum(hits[:3]) / len(relevant),
        "recall@5": sum(hits[:5]) / len(relevant),
        "recall@10": sum(hits[:10]) / len(relevant),
        "mrr@10": next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0.0),
        "ndcg@10": sum(hit / math.log2(i + 2) for i, hit in enumerate(hits)) / ideal,
    }


def score(split: str) -> None:
    ranked = {r["claim_id"]: r["ranked"] for r in read_jsonl(result_path(split))}
    qrels = load_qrels(split)
    exact = [measure(ranked[c], rel) for c, rel in qrels.items()]
    loose = [measure([without_version(p) for p in ranked[c]], {without_version(p) for p in rel})
             for c, rel in qrels.items()]
    summary = {"split": split, "n": len(qrels),
               "revisi_tepat": {m: mean(r[m] for r in exact) for m in exact[0]},
               "revisi_diabaikan": {m: mean(r[m] for r in loose) for m in loose[0]},
               "rata2_bagian_unik_di_top5": mean(len({without_version(p) for p in r[:5]}) for r in ranked.values())}
    result_path(split).with_suffix(".metrics.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("search", "score"))
    parser.add_argument("--split", choices=CLAIMS, required=True)
    args = parser.parse_args()
    {"search": search, "score": score}[args.command](args.split)
