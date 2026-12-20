"""Pindahkan index vektor ke Qdrant (tanpa menghitung embedding ulang).

Jalankan dari folder proyek di mesin yang menjalankan Qdrant:
    python -m data_prep.bolacek_qdrant load      isi koleksi dari data/index_chunking/fixed
    python -m data_prep.bolacek_qdrant verify    cocokkan hasil Qdrant dengan perhitungan langsung
    python -m data_prep.bolacek_qdrant hybrid    koleksi untuk B3: vektor + BM25 (--fields: nama kolom Indonesia)
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from qdrant_client import QdrantClient, models

from pipeline.b3.fields import with_indonesian_fields
from pipeline.b3.hybrid import sparse_document, tokenize
from pipeline.retrieval import QDRANT_URL, Embedder, QdrantRetriever, rank

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = ROOT / "data/processed/chunking"
FIELDS = ("passage_id", "doc_id", "title", "section", "entity_type", "source", "source_url", "license",
          "valid_from", "valid_to", "exact_valid_to", "text")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_index(variant: str) -> tuple[list[dict], np.ndarray, dict]:
    """Potongan, vektor, dan manifest. Berhenti jika file tidak sama dengan yang dicatat manifest."""
    folder = ROOT / "data/index_chunking" / variant
    manifest = json.loads((folder / "index_manifest.json").read_text(encoding="utf-8"))
    expected = {folder / name: manifest["files"][name] for name in ("embeddings.npy", "passage_ids.json")}
    expected |= {CHUNKS / name: sha for name, sha in manifest["input_files"].items()}
    for path, sha in expected.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise SystemExit(f"Hash {path.name} berbeda dari manifest")

    rows = {r["passage_id"]: r for name in manifest["input_files"] for r in read_jsonl(CHUNKS / name)}
    ids = json.loads((folder / "passage_ids.json").read_text(encoding="utf-8"))
    vectors = np.load(folder / "embeddings.npy")
    assert len(ids) == len(rows) == len(vectors)
    return [{key: rows[i].get(key) for key in FIELDS} for i in ids], vectors, manifest


def load(client: QdrantClient, variant: str) -> None:
    passages, vectors, manifest = load_index(variant)
    name = f"bolacek_{variant}"
    if client.collection_exists(name):
        client.delete_collection(name)
    client.create_collection(
        name,
        vectors_config=models.VectorParams(size=vectors.shape[1], distance=models.Distance.DOT),
        hnsw_config=models.HnswConfigDiff(m=0),  # pencarian selalu eksak, jadi graf HNSW tidak perlu dibuat
        metadata={"variant": variant, "embeddings_sha256": manifest["files"]["embeddings.npy"]},
    )
    client.create_payload_index(name, "valid_from", models.PayloadSchemaType.DATETIME, wait=True)
    client.upload_collection(name, vectors=vectors, payload=passages, ids=range(len(passages)), wait=True)
    print(f"[OK] {name}: {client.count(name, exact=True).count} potongan")


def load_hybrid(client: QdrantClient, variant: str, fields: bool, embedder: Embedder | None = None) -> str:
    """Koleksi vektor + BM25. Hanya infobox yang teks pencariannya berubah dan perlu di-embed ulang."""
    passages, vectors, manifest = load_index(variant)
    vectors = vectors.copy()
    for passage in passages:
        passage["valid_to"] = passage["valid_to"] or None
        passage["search_text"] = with_indonesian_fields(passage["text"]) if fields else passage["text"]
    changed = [i for i, p in enumerate(passages) if p["search_text"] != p["text"]]
    if changed:
        embedder = embedder or Embedder()
        for start in range(0, len(changed), 16):
            idx = changed[start:start + 16]
            vectors[idx] = embedder.encode([passages[i]["search_text"] for i in idx], prefix="passage: ")
    average = sum(len(tokenize(p["search_text"])) for p in passages) / len(passages)

    name = f"bolacek_{variant}_hybrid" + ("_fields" if fields else "")
    if client.collection_exists(name):
        client.delete_collection(name)
    client.create_collection(
        name,
        vectors_config=models.VectorParams(size=vectors.shape[1], distance=models.Distance.DOT),
        sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
        hnsw_config=models.HnswConfigDiff(m=0),
        metadata={"variant": variant, "fields": fields, "embeddings_sha256": manifest["files"]["embeddings.npy"],
                  "reembedded": len(changed)},
    )
    for key in ("valid_from", "valid_to"):
        client.create_payload_index(name, key, models.PayloadSchemaType.DATETIME, wait=True)
    points = []
    for i, passage in enumerate(passages):
        sparse = sparse_document(passage["search_text"], average)
        points.append(models.PointStruct(id=i, payload=passage, vector={
            "": vectors[i].tolist(), "bm25": models.SparseVector(indices=list(sparse), values=list(sparse.values()))}))
    for start in range(0, len(points), 256):
        client.upsert(name, points[start:start + 256], wait=True)
    print(f"[OK] {name}: {client.count(name, exact=True).count} potongan, {len(changed)} di-embed ulang")
    return name


def verify(client: QdrantClient, variant: str, k: int = 10) -> None:
    passages, vectors, _ = load_index(variant)
    retriever = QdrantRetriever(f"bolacek_{variant}", client)
    if client.count(f"bolacek_{variant}", exact=True).count != len(passages):
        raise SystemExit("Jumlah potongan di Qdrant berbeda")

    sample = np.random.default_rng(0).choice(len(passages), 64, replace=False)
    again = np.array([retriever.embedder.encode([passages[i]["text"]], prefix="passage: ")[0] for i in sample])
    similarity = (again * vectors[sample]).sum(1).min()
    print(f"Embedding ulang vs index: cosine terendah {similarity:.6f}")

    claims = [c for name in ("dev_claims", "latihan_claims") for c in read_jsonl(ROOT / f"benchmark/claims/{name}.jsonl")]
    different = 0
    for claim in claims:
        vector = np.array(retriever.embedder.encode([claim["claim"]])[0], dtype="float32")
        allowed = [i for i, p in enumerate(passages) if p["valid_from"] <= f"{claim['as_of']}T00:00:00Z"]
        scores = vectors[allowed] @ vector
        direct = rank([{**passages[i], "score": float(s)} for i, s in zip(allowed, scores)], k)
        found = retriever.search_vector(vector.tolist(), claim["as_of"], k)
        if [p["passage_id"] for p in direct] != [p["passage_id"] for p in found]:
            different += 1
            print("BEDA", claim["claim_id"], [(a["passage_id"], a["score"], b["passage_id"], b["score"])
                                              for a, b in zip(direct, found) if a["passage_id"] != b["passage_id"]][:2])
    print(f"Top-{k} Qdrant vs perhitungan langsung: {len(claims) - different}/{len(claims)} klaim sama")
    if different or similarity < 0.999:
        raise SystemExit("Verifikasi gagal")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("load", "verify", "hybrid"))
    parser.add_argument("--fields", action="store_true", help="tambahkan nama kolom Indonesia ke teks pencarian")
    parser.add_argument("--variant", default="fixed")
    args = parser.parse_args()
    qdrant = QdrantClient(url=QDRANT_URL, timeout=120)
    if args.command == "hybrid":
        load_hybrid(qdrant, args.variant, args.fields)
    else:
        {"load": load, "verify": verify}[args.command](qdrant, args.variant)
