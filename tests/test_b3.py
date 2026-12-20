"""Test B3 tanpa GPU dan tanpa server Qdrant."""

import unittest

from pipeline.b2 import B2
from pipeline.b3 import B3
from pipeline.b3.fields import with_indonesian_fields
from pipeline.b3.hybrid import HybridRetriever, rrf, sparse_document, sparse_query
from pipeline.common import Claim
from tests.test_b0 import FakeLLM
from tests.test_b2 import FakeRetriever, passage, qdrant_client


class FakeEmbedder:
    def encode(self, texts, prefix="query: "):
        return [[1.0, 0.0] for _ in texts]


class FakeReranker:
    def score(self, query, texts):
        return [float("juara" in text) for text in texts]


class RankingTest(unittest.TestCase):
    def test_rrf(self):
        a, b, c = (passage(name, "2024-01-01T00:00:00Z") for name in "abc")
        fused = rrf([[a, b], [b, c]], 3)
        self.assertEqual([p["passage_id"] for p in fused], ["b", "a", "c"])
        self.assertAlmostEqual(fused[0]["score"], 1 / 62 + 1 / 61)

    def test_sparse_weights(self):
        document = sparse_document("Persib Persib Bandung", average_length=3)
        query = sparse_query("PERSIB")
        self.assertEqual(len(document), 2)
        self.assertGreater(document[next(iter(query))], 1)  # kata yang diulang lebih berbobot

    def test_fields(self):
        text = "Data ringkas X (infobox). Coach: Shin Tae-yong; clubs2: Persib; body: teks"
        self.assertEqual(with_indonesian_fields(text), "Data ringkas X (infobox). Coach (pelatih kepala): Shin Tae-yong; "
                         "clubs2 (pernah bermain untuk): Persib; body: teks")
        self.assertEqual(with_indonesian_fields("Coach: tanpa infobox"), "Coach: tanpa infobox")


class B3Test(unittest.TestCase):
    def test_prompt_is_identical_to_b2(self):
        """Yang boleh berbeda dari B2 hanya pencariannya."""
        claim, found = Claim("X-1", "Persib juara.", "2024-07-01"), [passage("a", "2024-01-01T00:00:00Z")]
        seen = []
        for stage in (B2, B3):
            llm = FakeLLM("{}")
            stage(llm, FakeRetriever(found)).predict(claim, 1)
            seen.append(llm.seen)
        self.assertEqual(*seen)


@unittest.skipIf(qdrant_client is None, "qdrant-client belum terpasang")
class HybridTest(unittest.TestCase):
    def retriever(self, **options):
        from qdrant_client import models

        rows = [
            passage("lama", "2021-01-01T00:00:00Z", "Persib juara", valid_to="2024-01-01T00:00:00Z"),
            passage("berlaku", "2024-01-01T00:00:00Z", "Persib juara liga", valid_to=None),
            passage("lain", "2022-01-01T00:00:00Z", "Stadion Bandung", valid_to="2025-01-01T00:00:00Z"),
            passage("depan", "2024-06-01T00:00:00Z", "Persib juara", valid_to=None),
        ]
        client = qdrant_client.QdrantClient(":memory:")
        client.create_collection(
            "uji", vectors_config=models.VectorParams(size=2, distance=models.Distance.DOT),
            sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)})
        for i, (row, score) in enumerate(zip(rows, (0.9, 0.5, 0.8, 1.0))):
            sparse = sparse_document(row["text"], 3)
            client.upsert("uji", [models.PointStruct(id=i, payload={**row, "search_text": row["text"]}, vector={
                "": [score, 0.0], "bm25": models.SparseVector(indices=list(sparse), values=list(sparse.values()))})])
        return HybridRetriever("uji", client, FakeEmbedder(), FakeReranker(), **options)

    def search(self, **options):
        return [p["passage_id"] for p in self.retriever(**options).search("Persib juara", "2024-01-01", 3)]

    def test_only_active_version(self):
        """Pada hari versi baru terbit, versi lama tidak lagi berlaku dan versi masa depan tidak ikut."""
        self.assertEqual(self.search(mode="dense", rerank=False), ["lain", "berlaku"])
        self.assertEqual(self.search(mode="bm25", rerank=False), ["berlaku"])

    def test_hybrid_and_reranker(self):
        self.assertEqual(self.search(rerank=False), ["berlaku", "lain"])
        self.assertEqual(self.search(), ["berlaku", "lain"])
        self.assertEqual(self.search(pool=1), ["berlaku"])


if __name__ == "__main__":
    unittest.main()
