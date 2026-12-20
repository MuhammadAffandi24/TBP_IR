"""B3 - Hybrid RAG: B2 dengan pencarian yang lebih baik. Prompt, jumlah bukti, dan model sama dengan B2."""

from __future__ import annotations

from pipeline.b2 import B2
from pipeline.b3.hybrid import HybridRetriever
from pipeline.common import LLM
from pipeline.retrieval import Retriever


class B3(B2):
    name = "b3"

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3):
        super().__init__(llm, retriever or HybridRetriever(), top_k)
