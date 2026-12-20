"""B2 - Naive RAG: B1 + bukti dari pencarian vektor (chunk fixed, top-k)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from pipeline.b1 import B1
from pipeline.common import LLM, Claim, Prediction, claim_seed, read_json_answer
from pipeline.retrieval import QdrantRetriever, Retriever

SOURCES = {"wikipedia": "Wikipedia", "wikidata": "Wikidata", "riwayat": "Riwayat (Wikipedia + Wikidata, B6)"}


def format_evidence(passages: list[dict]) -> str:
    if not passages:
        return "(tidak ada bukti yang ditemukan)"
    return "\n\n".join(f"[{n}] {SOURCES[p['source']]}, terbit {p['valid_from'][:10]}\n{p['text']}"
                       for n, p in enumerate(passages, 1))


def read_citations(text: str, n_evidence: int) -> tuple[list[int], bool]:
    """Nomor bukti yang dikutip, dan apakah isinya sesuai format (daftar nomor yang ada)."""
    start, end = text.find("{"), text.rfind("}")
    try:
        cited = json.loads(text[start:end + 1])["bukti"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return [], False
    if not isinstance(cited, list):
        return [], False
    valid = [n for n in cited if type(n) is int and 1 <= n <= n_evidence]
    return sorted(set(valid)), len(valid) == len(cited)


class B2(B1):
    name = "b2"
    prompt_path = Path(__file__).with_name("prompt_v1.md")
    fewshot_path = Path(__file__).with_name("fewshot_v1.jsonl")

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3):
        super().__init__(llm)
        self.retriever = retriever or QdrantRetriever()
        self.top_k = top_k

    def predict(self, claim: Claim, run_seed: int) -> Prediction:
        start = time.perf_counter()
        passages = self.retriever.search(claim.text, claim.as_of, self.top_k)
        retrieval_s = time.perf_counter() - start

        generation = self.llm.generate(self.build_messages(claim, passages), claim_seed(run_seed, claim.claim_id))
        answer = read_json_answer(generation.text)
        cited, citations_ok = read_citations(generation.text, len(passages))
        evidence = [{"n": n, "cited": n in cited, **p} for n, p in enumerate(passages, 1)]
        return Prediction(claim.claim_id, answer.label, answer.rationale, answer.format_ok and citations_ok,
                          evidence, [generation], retrieval_s)

    def build_messages(self, claim: Claim, passages: list[dict]) -> list[dict[str, str]]:
        """Contoh memakai format bukti yang sama dengan klaim yang dinilai."""
        system, question = self.prompt.messages(claim=claim.text, as_of=claim.as_of,
                                                evidence=format_evidence(passages))
        examples = []
        for ex in self.fewshot.examples:
            _, user = self.prompt.messages(claim=ex["claim"], as_of=ex["as_of"],
                                           evidence=format_evidence(ex["evidence"]))
            reply = json.dumps({key: ex[key] for key in ("label", "alasan", "bukti")}, ensure_ascii=False)
            examples += [user, {"role": "assistant", "content": reply}]
        return [system, *examples, question]

    def describe(self) -> dict:
        return {**super().describe(), "retrieval": {**self.retriever.describe(), "top_k": self.top_k}}
