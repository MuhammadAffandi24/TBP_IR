"""B0 - Direct LLM: zero-shot, tanpa retrieval, tanpa tool, tanpa verifikasi bukti."""

from __future__ import annotations

from pathlib import Path

from pipeline.common import LLM, Answer, Claim, Prediction, Prompt, claim_seed, read_text_answer


class B0:
    name = "b0"
    prompt_path = Path(__file__).with_name("prompt_v1.md")

    def __init__(self, llm: LLM):
        self.llm = llm
        self.prompt = Prompt.load(self.prompt_path)

    def predict(self, claim: Claim, run_seed: int) -> Prediction:
        generation = self.llm.generate(self.build_messages(claim), claim_seed(run_seed, claim.claim_id))
        answer = self.read_answer(generation.text)
        return Prediction(claim.claim_id, answer.label, answer.rationale, answer.format_ok, calls=[generation])

    def build_messages(self, claim: Claim) -> list[dict[str, str]]:
        return self.prompt.messages(claim=claim.text, as_of=claim.as_of)

    def read_answer(self, text: str) -> Answer:
        return read_text_answer(text)

    def describe(self) -> dict:
        """Versi prompt untuk manifest."""
        return {"name": self.prompt.name, "sha256": self.prompt.sha256}
