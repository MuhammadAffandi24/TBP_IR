"""Test tanpa GPU. Jalankan: python -m unittest discover -s tests -t ."""

import unittest

from pipeline.b0 import B0
from pipeline.common import Claim, Generation, Prediction, claim_seed, parse_label, parse_rationale
from pipeline.metrics import evaluate


class FakeLLM:
    def __init__(self, answer):
        self.answer = answer
        self.seen = []

    def generate(self, messages, seed):
        self.seen.append((messages, seed))
        return Generation(self.answer, 10, 5, 0.1)


class ParseLabelTest(unittest.TestCase):
    def check(self, text, expected):
        with self.subTest(text=text):
            self.assertEqual(parse_label(text), expected)

    def test_readable(self):
        self.check("Label: REFUTED\nAlasan: bukan SUPPORTED.", "REFUTED")
        self.check("**Label:** supported", "SUPPORTED")
        self.check("Label: <NOT_ENOUGH_EVIDENCE>", "NOT_ENOUGH_EVIDENCE")
        self.check("Not enough evidence\n\nKarena ...", "NOT_ENOUGH_EVIDENCE")
        self.check("Label:\nREFUTED", "REFUTED")

    def test_unreadable(self):
        self.check("", None)
        self.check("Klaim ini benar.", None)
        self.check("Label: SUPPORTED atau REFUTED", None)
        self.check("Label: NOT SUPPORTED", None)
        self.check("UNSUPPORTED", None)

    def test_rationale(self):
        self.assertEqual(parse_rationale("Label: REFUTED\nAlasan: Salah tahun."), "Salah tahun.")
        self.assertEqual(parse_rationale("REFUTED"), "REFUTED")


class B0Test(unittest.TestCase):
    claim = Claim("X-1", "Persib menjadi juara.", "2024-07-01")

    def test_predict(self):
        llm = FakeLLM("Label: SUPPORTED\nAlasan: Juara.")
        result = B0(llm).predict(self.claim, run_seed=1)
        self.assertEqual((result.label, result.rationale, result.evidence), ("SUPPORTED", "Juara.", []))
        user = llm.seen[0][0][1]["content"]
        self.assertIn(self.claim.text, user)
        self.assertIn(self.claim.as_of, user)
        self.assertNotIn("$", user)

    def test_seed(self):
        self.assertEqual(claim_seed(1, "X-1"), claim_seed(1, "X-1"))
        self.assertNotEqual(claim_seed(1, "X-1"), claim_seed(2, "X-1"))


class MetricsTest(unittest.TestCase):
    def test_evaluate(self):
        labels = [("SUPPORTED", "SUPPORTED"), ("REFUTED", "SUPPORTED"),
                  ("NOT_ENOUGH_EVIDENCE", "NOT_ENOUGH_EVIDENCE"), ("REFUTED", None)]
        golds = [{"claim_id": str(i), "label": g, "slice": ["easy"]} for i, (g, _) in enumerate(labels)]
        preds = [Prediction(str(i), p, "", calls=[Generation("", 10, 5, 1.0)]) for i, (_, p) in enumerate(labels)]
        result = evaluate(golds, preds)
        self.assertAlmostEqual(result["macro_f1"], (2 / 3 + 0 + 1) / 3)
        self.assertEqual(result["accuracy"], 0.5)
        self.assertEqual(result["false_confident_rate"], 0.25)
        self.assertEqual(result["invalid_rate"], 0.25)
        self.assertEqual(result["prompt_tokens"], 40)

    def test_order_mismatch(self):
        with self.assertRaises(ValueError):
            evaluate([{"claim_id": "a", "label": "REFUTED", "slice": []}], [Prediction("b", None, "")])


if __name__ == "__main__":
    unittest.main()
