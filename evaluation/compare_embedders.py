"""Uji kecil: multilingual-e5-base vs bge-m3 di dev, tanpa LLM.

    python -m evaluation.compare_embedders

Potongan teks, filter tanggal, dan pencariannya (eksak) sama; yang berbeda hanya embedder.
Hasil: runs/retrieval/embedder/dev.json. Vektor bge-m3: data/index_chunking/fixed_bge-m3/.

Aturan yang ditetapkan sebelum uji: bge-m3 dipakai jika Recall@5 dan nDCG@10 (revisi diabaikan)
lebih tinggi dan selang 95% selisih nDCG@10 tidak memuat nol.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from statistics import mean

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

from evaluation.eval_retrieval import CLAIMS, DEPTH, load_qrels, measure, read_jsonl, without_version
from pipeline.retrieval import EMBED_MODEL, EMBED_REVISION, rank

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data/processed/chunking"
INDEX = ROOT / "data/index_chunking"
OUT = ROOT / "runs/retrieval/embedder/dev.json"
MODELS = {
    "e5-base": {"id": EMBED_MODEL, "revision": EMBED_REVISION, "max_length": 512,
                "pooling": "mean", "query": "query: ", "passage": "passage: "},
    "bge-m3": {"id": "BAAI/bge-m3", "revision": "5617a9f61b028005a4858fdac845db406aefb181", "max_length": 8192,
               "pooling": "cls", "query": "", "passage": ""},
}


def encode(cfg: dict, texts: list[str], batch_size: int = 8) -> np.ndarray:
    tokenizer = AutoTokenizer.from_pretrained(cfg["id"], revision=cfg["revision"])
    model = AutoModel.from_pretrained(cfg["id"], revision=cfg["revision"], dtype=torch.float32).to("cuda").eval()
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # panjang serupa dalam satu batch
    vectors: list = [None] * len(texts)
    for start in range(0, len(order), batch_size):
        idx = order[start:start + batch_size]
        batch = tokenizer([texts[i] for i in idx], padding=True, truncation=True, max_length=cfg["max_length"],
                          return_tensors="pt").to("cuda")
        with torch.inference_mode():
            hidden = model(**batch).last_hidden_state
        if cfg["pooling"] == "cls":
            pooled = hidden[:, 0]
        else:
            mask = batch["attention_mask"].unsqueeze(-1)
            pooled = (hidden * mask).sum(1) / mask.sum(1)
        for i, vector in zip(idx, torch.nn.functional.normalize(pooled, dim=1).cpu().numpy()):
            vectors[i] = vector
    del model
    torch.cuda.empty_cache()
    return np.stack(vectors)


def passage_vectors(name: str, passages: list[dict]) -> np.ndarray:
    folder = INDEX / ("fixed" if name == "e5-base" else f"fixed_{name}")
    ids = [p["passage_id"] for p in passages]
    if not (folder / "embeddings.npy").exists():
        vectors = encode(MODELS[name], [MODELS[name]["passage"] + p["text"] for p in passages])
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "embeddings.npy", vectors)
        (folder / "passage_ids.json").write_text(json.dumps(ids, ensure_ascii=False), encoding="utf-8")
    if json.loads((folder / "passage_ids.json").read_text(encoding="utf-8")) != ids:
        raise SystemExit(f"Urutan potongan {folder.name} berbeda")
    return np.load(folder / "embeddings.npy")


def bootstrap(differences: list[float], rounds: int = 10000) -> list[float]:
    """Selang 95% rata-rata selisih, klaim disampel ulang."""
    rng = random.Random(0)
    means = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(rounds))
    return [means[int(0.025 * rounds)], means[int(0.975 * rounds)]]


def main() -> None:
    passages = [p for name in ("wikipedia_fixed", "wikipedia_infobox", "wikidata")
                for p in read_jsonl(CHUNKS / f"{name}.jsonl")]
    claims = read_jsonl(CLAIMS["dev"])
    qrels = load_qrels("dev")
    modes = {"revisi_diabaikan": without_version, "revisi_tepat": str}
    report = {"split": "dev", "n_claims": len(qrels), "n_passages": len(passages), "models": {}}
    per_claim: dict = {}

    for name, cfg in MODELS.items():
        vectors = passage_vectors(name, passages)
        queries = encode(cfg, [cfg["query"] + c["claim"] for c in claims])
        ranked = {}
        for claim, query in zip(claims, queries):
            allowed = [i for i, p in enumerate(passages) if p["valid_from"] <= f"{claim['as_of']}T00:00:00Z"]
            scores = vectors[allowed] @ query
            found = rank([{**passages[i], "score": float(s)} for i, s in zip(allowed, scores)], DEPTH)
            ranked[claim["claim_id"]] = [p["passage_id"] for p in found]
        per_claim[name] = {mode: [measure([key(p) for p in ranked[c]], {key(p) for p in relevant})
                                  for c, relevant in qrels.items()] for mode, key in modes.items()}
        report["models"][name] = {**cfg, "dim": int(vectors.shape[1]), "ranked": ranked, **{
            mode: {m: mean(row[m] for row in rows) for m in rows[0]} for mode, rows in per_claim[name].items()}}

    report["selisih_bge_minus_e5"] = {}
    for mode in modes:
        pairs = list(zip(per_claim["e5-base"][mode], per_claim["bge-m3"][mode]))
        report["selisih_bge_minus_e5"][mode] = {
            m: {"mean": mean(b[m] - a[m] for a, b in pairs), "ci95": bootstrap([b[m] - a[m] for a, b in pairs])}
            for m in pairs[0][0]}
    main_diff = report["selisih_bge_minus_e5"]["revisi_diabaikan"]
    wins = main_diff["recall@5"]["mean"] > 0 and main_diff["ndcg@10"]["ci95"][0] > 0
    report["keputusan"] = "bge-m3" if wins else "e5-base"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for mode in modes:
        print(f"\n{mode:<18}{'e5-base':>9}{'bge-m3':>9}{'selisih':>9}   selang 95%")
        for m, diff in report["selisih_bge_minus_e5"][mode].items():
            a, b = (report["models"][n][mode][m] for n in MODELS)
            print(f"{m:<18}{a:>9.3f}{b:>9.3f}{diff['mean']:>+9.3f}   {diff['ci95'][0]:+.3f} s.d. {diff['ci95'][1]:+.3f}")
    print(f"\nKeputusan menurut aturan: {report['keputusan']}")


if __name__ == "__main__":
    main()
