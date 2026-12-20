"""Test B1 tanpa GPU."""

import json
import unittest
from collections import Counter
from pathlib import Path

from pipeline.b1 import B1
from pipeline.common import LABELS, Claim, read_json_answer
from tests.test_b0 import FakeLLM

CLAIMS = Path(__file__).resolve().parent.parent / "benchmark" / "claims"


class ReadJsonAnswerTest(unittest.TestCase):
    def check(self, text, label, format_ok):
        with self.subTest(text=text):
            answer = read_json_answer(text)
            self.assertEqual((answer.label, answer.format_ok), (label, format_ok))

    def test_formats(self):
        self.check('{"label": "REFUTED", "alasan": "Salah."}', "REFUTED", True)
        self.check('```json\n{"label": "SUPPORTED", "alasan": "Benar."}\n```', "SUPPORTED", True)
        self.check('{"label": "BENAR", "alasan": "x"}', None, False)
        self.check('{"label": "REFUTED", "alasan": "terpotong', "REFUTED", False)
        self.check("SUPPORTED", "SUPPORTED", False)
        self.check("", None, False)


class B1Test(unittest.TestCase):
    claim = Claim("X-1", "Persib menjadi juara.", "2024-07-01")

    def test_messages(self):
        llm = FakeLLM('{"label": "SUPPORTED", "alasan": "Juara."}')
        b1 = B1(llm)
        result = b1.predict(self.claim, run_seed=1)
        self.assertEqual((result.label, result.rationale, result.format_ok), ("SUPPORTED", "Juara.", True))
        messages = llm.seen[0][0]
        self.assertEqual([m["role"] for m in messages],
                         ["system", *["user", "assistant"] * len(b1.fewshot.examples), "user"])
        self.assertIn(self.claim.text, messages[-1]["content"])
        for message in messages[2:-1:2]:
            self.assertTrue(read_json_answer(message["content"]).format_ok)

    def test_fewshot_balanced(self):
        counts = Counter(ex["label"] for ex in B1(FakeLLM("")).fewshot.examples)
        self.assertEqual(set(counts), set(LABELS))
        self.assertEqual(len(set(counts.values())), 1)

    def test_fewshot_not_in_benchmark(self):
        """Subjek contoh tidak boleh ada di split mana pun yang tersedia di mesin ini."""
        fewshot = {ex["subject"] for ex in B1(FakeLLM("")).fewshot.examples}
        for path in CLAIMS.glob("*_claims.jsonl"):
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertFalse(fewshot & {row["subject"] for row in rows}, path.name)


if __name__ == "__main__":
    unittest.main()
