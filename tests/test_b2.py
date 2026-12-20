"""Test B2 tanpa GPU dan tanpa server Qdrant."""

import json
import unittest

from pipeline.b2 import B2
from pipeline.b2.b2 import read_citations
from pipeline.common import Claim
from pipeline.metrics import evaluate
from pipeline.retrieval import QdrantRetriever, rank
from tests.test_b0 import FakeLLM
from tests.test_b1 import CLAIMS

try:
    import qdrant_client
except ImportError:
    qdrant_client = None


def passage(passage_id, valid_from, text="Isi bukti.", **extra):
    return {"passage_id": passage_id, "source": "wikipedia", "valid_from": valid_from, "text": text, **extra}


class FakeRetriever:
    def __init__(self, passages=()):
        self.passages = list(passages)

    def search(self, query, as_of, k):
        return self.passages[:k]

    def describe(self):
        return {"backend": "fake"}


class CitationTest(unittest.TestCase):
    def test_citations(self):
        for text, expected in (
            ('{"bukti": [2, 1, 2]}', ([1, 2], True)),
            ('{"bukti": []}', ([], True)),
            ('{"bukti": [1, 9]}', ([1], False)),
            ('{"bukti": ["1"]}', ([], False)),
            ('{"bukti": 1}', ([], False)),
            ('{"label": "REFUTED"}', ([], False)),
            ("bukan JSON", ([], False)),
        ):
            with self.subTest(text=text):
                self.assertEqual(read_citations(text, 3), expected)


class B2Test(unittest.TestCase):
    claim = Claim("X-1", "Persib menjadi juara.", "2024-07-01")
    passages = [passage("a", "2024-01-01T00:00:00Z", "Harga $5 dan {kurung}."), passage("b", "2023-01-01T00:00:00Z")]

    def predict(self, answer, passages=None):
        llm = FakeLLM(answer)
        result = B2(llm, FakeRetriever(self.passages if passages is None else passages)).predict(self.claim, 1)
        return result, llm.seen[0][0][-1]["content"]

    def test_evidence_in_prompt_and_prediction(self):
        result, question = self.predict('{"label": "SUPPORTED", "alasan": "Juara.", "bukti": [2]}')
        self.assertIn("[1] Wikipedia, terbit 2024-01-01\nHarga $5 dan {kurung}.", question)
        self.assertEqual((result.label, result.format_ok), ("SUPPORTED", True))
        self.assertEqual([e["cited"] for e in result.evidence], [False, True])
        metrics = evaluate([{"claim_id": "X-1", "label": "SUPPORTED", "slice": [], "as_of": "2024-07-01"}], [result])
        self.assertEqual((metrics["uncited_verdict_rate"], metrics["as_of_violations"]), (0, 0))

    def test_no_evidence_found(self):
        result, question = self.predict('{"label": "NOT_ENOUGH_EVIDENCE", "alasan": "-", "bukti": []}', [])
        self.assertIn("tidak ada bukti yang ditemukan", question)
        self.assertTrue(result.format_ok)

    def test_fewshot(self):
        fewshot = B2(FakeLLM(""), FakeRetriever()).fewshot.examples
        for ex in fewshot:
            with self.subTest(claim=ex["claim"]):
                self.assertEqual(bool(ex["bukti"]), ex["label"] != "NOT_ENOUGH_EVIDENCE")
                self.assertTrue(all(e["valid_from"][:10] <= ex["as_of"] for e in ex["evidence"]))
                self.assertTrue(all(1 <= n <= len(ex["evidence"]) for n in ex["bukti"]))
        for path in CLAIMS.glob("*_claims.jsonl"):
            subjects = {json.loads(line)["subject"] for line in path.read_text(encoding="utf-8").splitlines()}
            self.assertFalse(subjects & {ex["subject"] for ex in fewshot}, path.name)


class RetrievalTest(unittest.TestCase):
    def test_rank_ties(self):
        rows = [passage("lama", "2021-01-01T00:00:00Z", score=0.9000001), passage("baru", "2023-01-01T00:00:00Z", score=0.9),
                passage("atas", "2020-01-01T00:00:00Z", score=0.95)]
        self.assertEqual([p["passage_id"] for p in rank(rows, 3)], ["atas", "baru", "lama"])

    @unittest.skipIf(qdrant_client is None, "qdrant-client belum terpasang")
    def test_future_passages_are_excluded(self):
        from qdrant_client import models

        client = qdrant_client.QdrantClient(":memory:")
        client.create_collection("uji", vectors_config=models.VectorParams(size=2, distance=models.Distance.DOT))
        rows = [passage("tepat", "2024-01-01T00:00:00Z"), passage("lama", "2020-05-01T10:00:00Z"),
                passage("depan", "2024-01-01T00:00:01Z")]
        client.upload_collection("uji", vectors=[[0.5, 0.0], [0.4, 0.0], [1.0, 0.0]], payload=rows, ids=range(3))
        retriever = QdrantRetriever("uji", client, embedder=object())
        found = retriever.search_vector([1.0, 0.0], "2024-01-01", 5)
        self.assertEqual([p["passage_id"] for p in found], ["tepat", "lama"])


if __name__ == "__main__":
    unittest.main()
