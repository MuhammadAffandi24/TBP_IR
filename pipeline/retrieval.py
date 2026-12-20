"""Pencarian bukti di Qdrant. Dipakai mulai B2."""

from __future__ import annotations

from typing import Protocol

EMBED_MODEL = "intfloat/multilingual-e5-base"  # sama dengan yang membuat index
EMBED_REVISION = "d128750597153bb5987e10b1c3493a34e5a4502a"
QDRANT_URL = "http://127.0.0.1:6333"
TIE_MARGIN = 50  # kandidat tambahan, supaya potongan dengan skor seri tidak terpotong sembarangan


class Retriever(Protocol):
    """Antarmuka pencari bukti. Test memakai pencari tiruan dengan antarmuka yang sama."""

    def search(self, query: str, as_of: str, k: int) -> list[dict]: ...

    def describe(self) -> dict: ...


class Embedder:
    """E5 lewat transformers: rata-rata token, lalu dinormalisasi."""

    def __init__(self, device: str = "cuda"):
        import torch
        from transformers import AutoModel, AutoTokenizer

        self._torch = torch
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(EMBED_MODEL, revision=EMBED_REVISION)
        self.model = AutoModel.from_pretrained(
            EMBED_MODEL, revision=EMBED_REVISION, dtype=torch.float32).to(device).eval()

    def encode(self, texts: list[str], prefix: str = "query: ") -> list[list[float]]:
        torch = self._torch
        batch = self.tokenizer([prefix + t for t in texts], padding=True, truncation=True, max_length=512,
                               return_tensors="pt").to(self.device)
        with torch.inference_mode():
            hidden = self.model(**batch).last_hidden_state
        mask = batch["attention_mask"].unsqueeze(-1)
        mean = (hidden * mask).sum(1) / mask.sum(1)
        return torch.nn.functional.normalize(mean, dim=1).cpu().tolist()


def rank(passages: list[dict], k: int) -> list[dict]:
    """Urutkan dari skor tertinggi. Skor seri (teks sama di beberapa revisi): revisi terbaru dulu."""
    ordered = sorted(passages, key=lambda p: p["passage_id"])
    ordered.sort(key=lambda p: p["valid_from"], reverse=True)
    ordered.sort(key=lambda p: round(p["score"], 5), reverse=True)
    return ordered[:k]


class QdrantRetriever:
    """Pencarian vektor eksak. Hanya potongan yang sudah terbit pada `as_of` yang boleh diambil."""

    def __init__(self, collection: str = "bolacek_fixed", client=None, embedder=None):
        if client is None:
            from qdrant_client import QdrantClient
            client = QdrantClient(url=QDRANT_URL, timeout=30)
        self.client = client
        self.collection = collection
        self.info = client.get_collection(collection)  # gagal lebih awal jika Qdrant belum siap
        self.embedder = embedder or Embedder()

    def search(self, query: str, as_of: str, k: int) -> list[dict]:
        return self.search_vector(self.embedder.encode([query])[0], as_of, k)

    def search_vector(self, vector: list[float], as_of: str, k: int) -> list[dict]:
        from qdrant_client import models

        published = models.FieldCondition(key="valid_from", range=models.DatetimeRange(lte=f"{as_of}T00:00:00Z"))
        points = self.client.query_points(
            self.collection, query=vector, limit=k + TIE_MARGIN, with_payload=True,
            query_filter=models.Filter(must=[published]), search_params=models.SearchParams(exact=True),
        ).points
        return rank([{**point.payload, "score": point.score} for point in points], k)

    def describe(self) -> dict:
        return {"backend": "qdrant", "collection": self.collection, "points": self.info.points_count,
                "exact": True, "filter": "valid_from <= as_of", "index": self.info.config.metadata,
                "embedding": {"model": EMBED_MODEL, "revision": EMBED_REVISION}}
