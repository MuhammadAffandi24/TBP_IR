"""Pencarian B3: filter versi berlaku, vektor + BM25, RRF, lalu reranker."""

from __future__ import annotations

import math
import re
import zlib
from collections import Counter

from pipeline.retrieval import QdrantRetriever, rank

RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
RERANK_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
RERANK_MAX_TOKENS = 1024

RRF_K = 60  # nilai di paper RRF (Cormack dkk. 2009)
BM25_K1, BM25_B = 1.5, 0.75
DEPTH = 50  # kandidat dari tiap pencarian sebelum digabung

MODES = ("dense", "bm25", "hybrid")


# ---------------------------------------------------------------- BM25 sebagai vektor sparse

def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def _token_id(token: str) -> int:
    return zlib.crc32(token.encode("utf-8"))


def sparse_document(text: str, average_length: float) -> dict[int, float]:
    """Bobot frekuensi kata BM25. Bagian IDF dihitung Qdrant saat mencari."""
    tokens = tokenize(text)
    norm = BM25_K1 * (1 - BM25_B + BM25_B * len(tokens) / average_length)
    weights: dict[int, float] = {}
    for token, count in Counter(tokens).items():
        key = _token_id(token)
        weights[key] = weights.get(key, 0.0) + count * (BM25_K1 + 1) / (count + norm)
    return weights


def sparse_query(text: str) -> dict[int, float]:
    weights: dict[int, float] = {}
    for token, count in Counter(tokenize(text)).items():
        weights[_token_id(token)] = weights.get(_token_id(token), 0.0) + float(count)
    return weights


# ---------------------------------------------------------------- penggabungan dan reranker

def rrf(rankings: list[list[dict]], k: int) -> list[dict]:
    """Reciprocal Rank Fusion: jumlah 1 / (60 + peringkat) dari tiap daftar."""
    scores: Counter = Counter()
    passages = {}
    for ranking in rankings:
        for position, passage in enumerate(ranking, 1):
            scores[passage["passage_id"]] += 1 / (RRF_K + position)
            passages[passage["passage_id"]] = passage
    order = sorted(scores, key=lambda pid: (-scores[pid], pid))[:k]
    return [{**passages[pid], "score": scores[pid]} for pid in order]


class Reranker:
    """Cross-encoder: membaca klaim dan potongan bersamaan, lalu memberi skor kecocokan."""

    def __init__(self, device: str = "cuda"):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._torch = torch
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(RERANK_MODEL, revision=RERANK_REVISION)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            RERANK_MODEL, revision=RERANK_REVISION, dtype=torch.float16).to(device).eval()

    def score(self, query: str, texts: list[str], batch_size: int = 16) -> list[float]:
        scores: list[float] = []
        for start in range(0, len(texts), batch_size):
            part = texts[start:start + batch_size]
            batch = self.tokenizer([query] * len(part), part, padding=True, truncation="only_second",
                                   max_length=RERANK_MAX_TOKENS, return_tensors="pt").to(self.device)
            with self._torch.inference_mode():
                scores += self.model(**batch).logits[:, 0].float().cpu().tolist()
        return scores


class HybridRetriever(QdrantRetriever):
    """Koleksi berisi vektor e5 dan vektor sparse BM25 dalam satu tempat.

    `search_text` adalah teks untuk pencarian dan reranker; `text` yang dibaca LLM sama dengan B2.
    """

    def __init__(self, collection: str = "bolacek_fixed_hybrid_fields", client=None, embedder=None, reranker=None,
                 mode: str = "hybrid", pool: int = 20, rerank: bool = True):
        if mode not in MODES:
            raise ValueError(f"mode harus salah satu dari {MODES}")
        super().__init__(collection, client, embedder)
        self.mode = mode
        self.pool = pool
        self.reranker = (reranker or Reranker()) if rerank else None

    def search(self, query: str, as_of: str, k: int) -> list[dict]:
        candidates = self.candidates(query, as_of)
        if self.reranker is None:
            return candidates[:k]
        return self.rerank(query, candidates[:self.pool])[:k]

    def candidates(self, query: str, as_of: str) -> list[dict]:
        rankings = []
        if self.mode != "bm25":
            rankings.append(self._query(self.embedder.encode([query])[0], None, as_of))
        if self.mode != "dense":
            from qdrant_client import models
            weights = sparse_query(query)
            vector = models.SparseVector(indices=list(weights), values=list(weights.values()))
            rankings.append(self._query(vector, "bm25", as_of))
        return rrf(rankings, DEPTH) if len(rankings) > 1 else rankings[0]

    def rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        if not candidates:
            return []
        scores = self.reranker.score(query, [p["search_text"] for p in candidates])
        return rank([{**p, "score": s} for p, s in zip(candidates, scores)], len(candidates))

    def _query(self, vector, using: str | None, as_of: str) -> list[dict]:
        from qdrant_client import models

        points = self.client.query_points(
            self.collection, query=vector, using=using, limit=DEPTH, with_payload=True,
            query_filter=active_filter(as_of),
            search_params=models.SearchParams(exact=True) if using is None else None,
        ).points
        return rank([{**point.payload, "score": point.score} for point in points], DEPTH)

    def describe(self) -> dict:
        info = {**super().describe(), "filter": "valid_from <= as_of < valid_to", "mode": self.mode, "depth": DEPTH}
        if self.mode != "dense":
            info["bm25"] = {"k1": BM25_K1, "b": BM25_B, "tokenizer": r"\w+ lowercase"}
        if self.mode == "hybrid":
            info["fusion"] = {"method": "rrf", "k": RRF_K}
        if self.reranker is not None:
            info["reranker"] = {"model": RERANK_MODEL, "revision": RERANK_REVISION, "pool": self.pool,
                                "max_tokens": RERANK_MAX_TOKENS}
        return info


def active_filter(as_of: str):
    """Versi yang berlaku: sudah terbit, dan versi tersimpan berikutnya belum terbit pada `as_of`."""
    from qdrant_client import models

    moment = f"{as_of}T00:00:00Z"
    return models.Filter(
        must=[models.FieldCondition(key="valid_from", range=models.DatetimeRange(lte=moment))],
        must_not=[models.FieldCondition(key="valid_to", range=models.DatetimeRange(lte=moment))],
    )
