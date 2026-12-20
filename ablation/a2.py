"""Ablation A2: vektor vs BM25 vs hybrid vs hybrid + reranker, tanpa LLM.

    python -m ablation.a2 run --split dev      cari dan simpan peringkat (butuh GPU, tidak butuh server Qdrant)
    python -m ablation.a2 score --split dev    hitung metrik dan selang 95%
    python -m ablation.a2 compare --split test A1: bandingkan varian chunking (setelan final B3)

Ablation A1 memakai script yang sama dengan --variant heading|hierarchical (hanya split test,
karena qrels per varian chunking hanya ada untuk test). Panjang konteks = rata-rata kata 3 bukti teratas.

Semua cara memakai potongan, filter versi berlaku, dan qrels yang sama.
Aturan pemilihan (ditetapkan sebelum uji, hanya di dev): Recall@3 tertinggi, karena 3 bukti yang dibaca LLM.
Jika bedanya di bawah 0,01, pilih yang lebih sederhana (tanpa nama kolom Indonesia, kandidat lebih sedikit).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from evaluation.compare_embedders import bootstrap
from evaluation.eval_retrieval import CLAIMS, load_qrels, measure, read_jsonl
from pipeline.b3.hybrid import DEPTH, HybridRetriever, Reranker
from pipeline.retrieval import Embedder

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/retrieval/a2"
POOLS = (10, 20, 30, 50)


def output(split: str, variant: str, kind: str) -> Path:
    return OUT / (f"{split}_{kind}.json" if variant == "fixed" else f"{split}_{variant}_{kind}.json")


def qrels_for(split: str, variant: str) -> dict[str, set[str]]:
    if variant != "fixed" and split != "test":
        raise SystemExit("Qrels varian chunking lain hanya ada untuk test")
    return load_qrels(split, ROOT / f"benchmark/qrels/{variant}_test.tsv") if split == "test" else load_qrels(split)


def run(split: str, variant: str) -> None:
    from qdrant_client import QdrantClient

    from data_prep.bolacek_qdrant import load_hybrid

    embedder, reranker = Embedder(), Reranker()
    claims = read_jsonl(CLAIMS[split])
    ranked: dict[str, dict[str, list[str]]] = {}
    words: dict[str, list[int]] = {}
    for fields in (False, True):
        client = QdrantClient(":memory:")
        name = load_hybrid(client, variant, fields, embedder)
        suffix = "+kolom" if fields else ""
        retrievers = {mode: HybridRetriever(name, client, embedder, mode=mode, rerank=False)
                      for mode in ("dense", "bm25", "hybrid")}
        rerank = HybridRetriever(name, client, embedder, reranker, pool=DEPTH).rerank
        for claim in claims:
            found = {mode: r.candidates(claim["claim"], claim["as_of"]) for mode, r in retrievers.items()}
            for mode, passages in found.items():
                ranked.setdefault(mode + suffix, {})[claim["claim_id"]] = [p["passage_id"] for p in passages]
            # Skor reranker tidak bergantung pada kandidat lain, jadi cukup dihitung sekali untuk 50 kandidat.
            reranked = rerank(claim["claim"], found["hybrid"])
            order = [p["passage_id"] for p in reranked]
            final = [p for p in reranked if p["passage_id"] in {q["passage_id"] for q in found["hybrid"][:20]}][:3]
            words.setdefault(f"rerank20{suffix}", []).append(sum(len(p["text"].split()) for p in final))
            words.setdefault(f"dense{suffix}", []).append(sum(len(p["text"].split()) for p in found["dense"][:3]))
            for pool in POOLS:
                allowed = {p["passage_id"] for p in found["hybrid"][:pool]}
                ranked.setdefault(f"rerank{pool}{suffix}", {})[claim["claim_id"]] = [p for p in order if p in allowed]
    OUT.mkdir(parents=True, exist_ok=True)
    output(split, variant, "ranked").write_text(json.dumps(ranked, ensure_ascii=False), encoding="utf-8")
    output(split, variant, "context").write_text(
        json.dumps({k: mean(v) for k, v in words.items()}, indent=2) + "\n", encoding="utf-8")


def score(split: str, variant: str) -> None:
    ranked = json.loads(output(split, variant, "ranked").read_text(encoding="utf-8"))
    qrels = qrels_for(split, variant)
    rows = {name: [measure(by_claim[c][:10], relevant) for c, relevant in qrels.items()]
            for name, by_claim in ranked.items()}
    summary = {}
    print(f"{split}, chunking {variant}, {len(qrels)} klaim berbukti\n{'':<18}" + "".join(f"{m:>11}" for m in rows["dense"][0])
          + "   selisih recall@3 dari dense, selang 95%")
    for name, values in rows.items():
        summary[name] = {m: mean(v[m] for v in values) for m in values[0]}
        differences = [v["recall@3"] - d["recall@3"] for v, d in zip(values, rows["dense"])]
        low, high = bootstrap(differences)
        summary[name]["recall@3_vs_dense"] = {"mean": mean(differences), "ci95": [low, high]}
        print(f"{name:<18}" + "".join(f"{summary[name][m]:>11.3f}" for m in values[0])
              + f"   {mean(differences):+.3f} ({low:+.3f} s.d. {high:+.3f})")
    output(split, variant, "metrics").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def compare(split: str, method: str = "rerank20+kolom") -> None:
    """A1: selisih berpasangan per klaim antar varian chunking, untuk satu cara pencarian.
    Tiap varian dinilai dengan qrels-nya sendiri; klaim yang dibandingkan sama (berbukti di semua varian)."""
    variants = ("fixed", "heading", "hierarchical")
    scores = {}
    for variant in variants:
        ranked = json.loads(output(split, variant, "ranked").read_text(encoding="utf-8"))[method]
        scores[variant] = {c: measure(ranked[c][:10], relevant) for c, relevant in qrels_for(split, variant).items()}
    claims = sorted(set.intersection(*(set(s) for s in scores.values())))
    summary = {"method": method, "n_claims": len(claims), "variants": {}, "vs_fixed": {}}
    print(f"{split}, {method}, {len(claims)} klaim berbukti di semua varian")
    for variant in variants:
        summary["variants"][variant] = {m: mean(scores[variant][c][m] for c in claims) for m in ("recall@3", "recall@5", "ndcg@10")}
        context = json.loads(output(split, variant, "context").read_text(encoding="utf-8"))
        summary["variants"][variant]["context_words_top3"] = context.get(method)
        line = f"{variant:<14}" + "".join(f" {m} {v:.3f}" for m, v in summary["variants"][variant].items() if m != "context_words_top3")
        if variant != "fixed":
            for m in ("recall@3", "recall@5"):
                differences = [scores[variant][c][m] - scores["fixed"][c][m] for c in claims]
                low, high = bootstrap(differences)
                summary["vs_fixed"][f"{variant} {m}"] = {"mean": mean(differences), "ci95": [low, high]}
                line += f" | {m} - fixed {mean(differences):+.3f} ({low:+.3f} s.d. {high:+.3f})"
        print(line + f" | kata konteks {summary['variants'][variant]['context_words_top3']}")
    (OUT / f"{split}_a1_compare.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "score", "compare"))
    parser.add_argument("--split", choices=CLAIMS, required=True)
    parser.add_argument("--variant", choices=("fixed", "heading", "hierarchical"), default="fixed")
    args = parser.parse_args()
    if args.command == "compare":
        compare(args.split)
    else:
        {"run": run, "score": score}[args.command](args.split, args.variant)
