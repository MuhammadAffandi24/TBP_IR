"""Test API dengan model tiruan. Dilewati jika fastapi belum terpasang."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
except ImportError:
    raise unittest.SkipTest("fastapi belum terpasang (pip install -r serving/requirements.txt)")

from pipeline.b2 import B2
from pipeline.registry import STAGES
from serving.api import create_app
from serving.service import CheckService
from tests.test_b0 import FakeLLM
from tests.test_b2 import FakeRetriever, passage

ANSWER = '{"label": "REFUTED", "alasan": "Salah tahun."}'
BODY = {"claim": "Witan Sulaeman lahir pada 1999.", "as_of": "2024-01-01"}


class LocalB2(B2):
    """B2 dengan pencari tiruan."""

    def __init__(self, llm):
        super().__init__(llm, FakeRetriever([passage("a", "2023-01-01T00:00:00Z")]))


class NoQdrant(B2):
    def __init__(self, llm):
        raise ConnectionError("Qdrant mati")


class BrokenLLM:
    def generate(self, messages, seed):
        raise RuntimeError("GPU kehabisan memori")


def no_model():
    raise OSError("model tidak ada")


class ApiTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        stages = patch.dict(STAGES, {"b2": LocalB2, "b3": LocalB2, "b4": LocalB2, "b5": LocalB2, "b6": LocalB2})
        stages.start()
        self.addCleanup(stages.stop)

    def client(self, load_model=lambda: FakeLLM(ANSWER)):
        service = CheckService(load_model, self.root / "traces.jsonl")
        client = TestClient(create_app(service, self.root / "runs"))
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        return client

    def test_check_and_trace(self):
        client = self.client()
        answer = client.post("/check", json={**BODY, "stage": "b1"}).json()
        self.assertEqual((answer["label"], answer["rationale"]), ("REFUTED", "Salah tahun."))
        self.assertFalse(answer["from_cache"])
        trace = client.get(f"/traces/{answer['request_id']}").json()
        self.assertEqual(trace["calls"][0]["text"], ANSWER)
        self.assertEqual(client.get("/traces/tidak-ada").status_code, 404)

    def test_ui_page(self):
        page = self.client().get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Cek Klaim", page.text)

    def test_compare(self):
        answer = self.client().post("/compare", json={**BODY, "stages": ["b0", "b1"]}).json()
        self.assertEqual([r["stage"] for r in answer["results"]], ["b0", "b1"])
        self.assertTrue(answer["same_label"])

    def test_invalid_input(self):
        client = self.client()
        for change in ({"claim": "   "}, {"claim": "x" * 501}, {"as_of": "2020-12-31"}, {"as_of": "kemarin"},
                       {"stage": "b9"}):
            with self.subTest(change=change):
                self.assertEqual(client.post("/check", json={**BODY, **change}).status_code, 422)
        self.assertEqual(client.post("/compare", json={**BODY, "stages": ["b0", "b0"]}).status_code, 422)

    def test_fallback_to_saved_answer(self):
        first = self.client().post("/check", json=BODY).json()
        for load_model in (BrokenLLM, no_model):
            with self.subTest(load_model=load_model), self.assertLogs("bolacek.api", "ERROR"):
                client = self.client(load_model)
                saved = client.post("/check", json=BODY).json()
                self.assertTrue(saved["from_cache"])
                self.assertEqual(saved["label"], first["label"])
                other = client.post("/check", json={**BODY, "claim": "Klaim yang belum pernah dicek."})
                self.assertEqual(other.status_code, 503)

    def test_health_and_stages(self):
        client = self.client()
        self.assertEqual(client.get("/health").json()["status"], "ok")
        self.assertEqual([s["name"] for s in client.get("/stages").json()], ["b0", "b1", "b2", "b3", "b4", "b5", "b6"])
        with self.assertLogs("bolacek.api", "ERROR"):
            self.assertEqual(self.client(no_model).get("/health").json()["status"], "degraded")

    def test_b2_evidence(self):
        answer = self.client().post("/check", json={**BODY, "stage": "b2"}).json()
        self.assertEqual(answer["evidence"][0]["passage_id"], "a")

    def test_other_stages_survive_without_qdrant(self):
        with patch.dict(STAGES, {"b2": NoQdrant}), self.assertLogs("bolacek.api", "ERROR"):
            client = self.client()
            self.assertEqual(client.get("/health").json()["ready_stages"], ["b0", "b1", "b3", "b4", "b5", "b6"])
            self.assertEqual(client.post("/check", json=BODY).status_code, 200)
            self.assertEqual(client.post("/check", json={**BODY, "stage": "b2"}).status_code, 503)

    def test_results_use_latest_run_per_seed(self):
        for run, score in (("20260101T000000Z_seed1", 0.1), ("20260102T000000Z_seed1", 0.5)):
            folder = self.root / "runs/b0/dev" / run
            folder.mkdir(parents=True)
            (folder / "metrics.json").write_text(json.dumps({"macro_f1": score}), encoding="utf-8")
        data = self.client().get("/results/dev").json()
        self.assertEqual([(s["stage"], s["macro_f1_mean"]) for s in data["stages"]], [("b0", 0.5)])


if __name__ == "__main__":
    unittest.main()
