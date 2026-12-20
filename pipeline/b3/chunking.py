"""Ablation A1: B3 dengan index chunking lain. Prompt, model, pencarian, dan jumlah bukti sama dengan B3;
yang berubah hanya cara artikel Wikipedia dipotong (infobox dan Wikidata sama di semua varian).

- heading: potongan mengikuti judul bagian (maks 300 kata).
- hierarchical: pencarian memakai potongan anak (maks 100 kata), lalu LLM membaca teks induknya
  (maks 600 kata). Satu induk hanya dipakai sekali; bukti berikutnya diambil dari urutan pencarian.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pipeline.b3.b3 import B3
from pipeline.b3.hybrid import HybridRetriever
from pipeline.common import LLM
from pipeline.retrieval import Retriever

CHUNKS = Path(__file__).resolve().parents[2] / "data/processed/chunking"
CHILDREN = CHUNKS / "wikipedia_hierarchical.jsonl"
PARENTS = CHUNKS / "wikipedia_hierarchical_parents.jsonl"


class ParentText:
    """Bungkus retriever: potongan anak diganti teks induknya. `passage_id` tetap id anak, supaya qrels
    (dibuat per potongan yang di-index) tetap bisa dipakai; id induk disimpan di `parent_id`."""

    def __init__(self, retriever: Retriever, children: Path = CHILDREN, parents: Path = PARENTS):
        self.retriever = retriever
        self.files = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (children, parents)}
        self.parent_of = {r["passage_id"]: r["parent_id"] for r in read_jsonl(children)}
        self.parents = {r["passage_id"]: r["text"] for r in read_jsonl(parents)}

    def search(self, query: str, as_of: str, k: int) -> list[dict]:
        # Ambil sebanyak kolam reranker, karena beberapa anak bisa berbagi induk yang sama.
        found = self.retriever.search(query, as_of, max(k, getattr(self.retriever, "pool", k)))
        chosen, seen = [], set()
        for passage in found:
            parent_id = self.parent_of.get(passage["passage_id"])
            if parent_id is None:  # infobox dan Wikidata tidak punya induk
                chosen.append(passage)
            elif parent_id not in seen:
                seen.add(parent_id)
                chosen.append({**passage, "parent_id": parent_id, "text": self.parents[parent_id]})
            if len(chosen) == k:
                break
        return chosen

    def describe(self) -> dict:
        return {**self.retriever.describe(), "parent_text": True, "parent_files": self.files}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class B3Heading(B3):
    name = "b3_heading"

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3):
        super().__init__(llm, retriever or HybridRetriever("bolacek_heading_hybrid_fields"), top_k)


class B3Hierarchical(B3):
    name = "b3_hierarchical"

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3):
        super().__init__(llm, retriever or ParentText(HybridRetriever("bolacek_hierarchical_hybrid_fields")), top_k)
