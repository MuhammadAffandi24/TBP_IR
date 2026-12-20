"""B1 - Structured Prompted LLM: B0 + aturan abstain, contoh few-shot, dan output JSON."""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.b0 import B0
from pipeline.common import LLM, Answer, Claim, FewShot, read_json_answer


class B1(B0):
    name = "b1"
    prompt_path = Path(__file__).with_name("prompt_v1.md")
    fewshot_path = Path(__file__).with_name("fewshot_v1.jsonl")

    def __init__(self, llm: LLM):
        super().__init__(llm)
        self.fewshot = FewShot.load(self.fewshot_path)

    def build_messages(self, claim: Claim) -> list[dict[str, str]]:
        """Contoh disisipkan sebagai percakapan sebelumnya, di antara system dan klaim."""
        system, question = super().build_messages(claim)
        examples = []
        for ex in self.fewshot.examples:
            _, user = self.prompt.messages(claim=ex["claim"], as_of=ex["as_of"])
            reply = json.dumps({"label": ex["label"], "alasan": ex["alasan"]}, ensure_ascii=False)
            examples += [user, {"role": "assistant", "content": reply}]
        return [system, *examples, question]

    def read_answer(self, text: str) -> Answer:
        return read_json_answer(text)

    def describe(self) -> dict:
        fewshot = {"name": self.fewshot.name, "sha256": self.fewshot.sha256, "n": len(self.fewshot.examples)}
        return {**super().describe(), "fewshot": fewshot}
