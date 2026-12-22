"""B4: tiga artikel teratas langsung dibaca utuh oleh LLM, lalu ditanya "Pada tanggal X, apakah benar klaim ini?".

Beda dengan B4Lama (alur di laporan):
- Tiga hasil teratas dari artikel yang berbeda langsung masuk ke LLM, tanpa ambang skor dan tanpa cari ulang.
- Tiap hasil diganti isi artikel utuh pada revisi itu (infobox + seluruh teks), bukan satu potongan.
- Tanggal menyaring versi artikel (seperti B3) dan juga menjadi bagian pertanyaan.
- Teks klaim selalu ikut dicari, karena query planner sering tidak memuat nama yang diklaim.
- Ejaan nama di klaim disamakan dengan judul artikel ("shintayong" -> "Shin Tae-yong") sebelum mencari.
- Label LLM dipakai apa adanya; kutipan yang tidak ada di bukti hanya dicatat di trace (`check`).
"""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path

from pipeline.b2.b2 import format_evidence, read_citations
from pipeline.b4.b4 import CANDIDATES, HERE, REF, B4Lama, normalize, read_json, read_plan, written_in
from pipeline.common import LLM, Claim, Generation, Prediction, claim_seed, read_json_answer
from pipeline.dates import BULAN
from pipeline.retrieval import Retriever

CHUNKS = Path(__file__).resolve().parents[2] / "data/processed/chunking"
SIMILAR = 0.88  # kemiripan minimum ejaan nama dengan judul artikel
KEYS = ("kutipan", "bukti", "keadaan", "label", "alasan")


@cache
def load_articles() -> dict[str, str]:
    """Teks utuh per revisi: infobox dulu, lalu semua potongan berurutan (potongan tidak saling tumpang tindih)."""
    parts: dict[str, list[str]] = defaultdict(list)
    for name in ("wikipedia_infobox", "wikipedia_fixed", "wikidata"):
        with (CHUNKS / f"{name}.jsonl").open(encoding="utf-8") as lines:
            for line in lines:
                row = json.loads(line)
                text = row["text"]
                if name == "wikipedia_fixed" and row["chunk_index"] > 0:
                    text = text.removeprefix(f"{row['title']}\n")
                parts[row["doc_id"]].append(text)
    return {doc_id: "\n".join(texts) for doc_id, texts in parts.items()}


def fix_names(claim: str, titles: list[str]) -> str:
    """"shintayong pelatih timnas indonesia" -> "Shin Tae-yong pelatih tim nasional sepak bola indonesia"."""
    text = re.sub(r"\btimnas\b", "tim nasional sepak bola", claim, flags=re.I)
    names = {}
    for title in titles:
        key = normalize(re.sub(r"\s*\(.*?\)", "", title)).replace(" ", "")
        if len(key) >= 8 and not re.search(r"\d|timnasional", key):
            names.setdefault(key, re.sub(r"\s*\(.*?\)", "", title))
    words = list(re.finditer(r"[^\s.,;:!?\"()]+", text))
    found = []
    for i in range(len(words)):
        for j in range(i, min(i + 4, len(words))):
            key = normalize(text[words[i].start():words[j].end()]).replace(" ", "")
            for name, title in names.items():
                if abs(len(name) - len(key)) <= 3:
                    score = SequenceMatcher(None, key, name).ratio()
                    if score >= SIMILAR:
                        found.append((score, words[i].start(), words[j].end(), title))
    taken: list[tuple[int, int, str]] = []
    for _, start, end, title in sorted(found, key=lambda f: (-f[0], f[1])):
        if all(end <= a or start >= b for a, b, _ in taken):
            taken.append((start, end, title))
    for start, end, title in sorted(taken, reverse=True):
        text = text[:start] + title + text[end:]
    return text


def top_articles(lists: list[list[dict]], k: int) -> list[dict]:
    """Bergiliran satu hasil per query, satu kali per artikel, sampai k artikel."""
    chosen, seen = [], set()
    queues = [list(found) for found in lists]
    while len(chosen) < k and any(queues):
        for queue in queues:
            while queue and len(chosen) < k:
                passage = queue.pop(0)
                if passage["doc_id"] not in seen:
                    seen.add(passage["doc_id"])
                    chosen.append(passage)
                    break
    return chosen


def long_date(iso: str) -> str:
    """2026-07-01 -> 1 Juli 2026, sama dengan penulisan tanggal di bukti."""
    year, month, day = iso.split("-")
    return f"{int(day)} {list(BULAN)[int(month) - 1].capitalize()} {year}"


class B4(B4Lama):
    name = "b4"
    prompt_path = HERE / "prompt_verifier_v3.md"
    fewshot_path = HERE / "fewshot_verifier_v2.jsonl"

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3,
                 articles: dict[str, str] | None = None):
        super().__init__(llm, retriever, top_k)
        self.articles = load_articles() if articles is None else articles
        self.titles = sorted({doc_id.split("@")[0].replace("_", " ") for doc_id in self.articles
                              if not re.match(r"Q\d+@", doc_id)})

    def predict(self, claim: Claim, run_seed: int) -> Prediction:
        original, claim = claim, self.read_claim(claim)
        calls: list[Generation] = []
        retrieval_s = 0.0

        def ask(messages: list[dict[str, str]], step: str) -> str:
            calls.append(self.generate(messages, claim_seed(run_seed, f"{claim.claim_id}/{step}"), step))
            return calls[-1].text

        def search(query: str) -> list[dict]:
            nonlocal retrieval_s
            start = time.perf_counter()
            found = self.retriever.search(query, claim.as_of, max(CANDIDATES, self.top_k))
            retrieval_s += time.perf_counter() - start
            return found

        # 1. Query dari planner; [Qn] diisi jawaban query sebelumnya
        plan, plan_ok = read_plan(ask(self.plan_messages(claim), "plan"), claim.text)
        trace: dict = {"plan": list(plan), "plan_ok": plan_ok, "bridge": []}
        if claim != original:
            trace["claim_read_as"] = claim.text
        results: list[list[dict]] = []
        answers: dict[int, str] = {}
        for i, query in enumerate(plan):
            for n in sorted({int(n) for n in REF.findall(query)}):
                if n not in answers:
                    top = results[n - 1][:self.top_k]
                    answers[n] = self.read_bridge(ask(self.bridge.messages(
                        as_of=claim.as_of, question=plan[n - 1], evidence=format_evidence(top)), f"bridge{n}"), top)
                    trace["bridge"].append({"query": n, "answer": answers[n]})
            if REF.search(query):
                complete = all(answers[int(n)] for n in REF.findall(query))
                plan[i] = REF.sub(lambda m: answers[int(m[1])], query) if complete else claim.text
            results.append(search(plan[i]))
        if claim.text not in plan:
            results.append(search(claim.text))
        trace["queries"] = plan

        # 2. Tiga artikel teratas, dibaca utuh
        articles = self.full_articles(results)

        # 3. LLM menjawab; labelnya tidak diubah
        ask(self.build_messages(claim, articles), "verify")
        return self.conclude(claim, articles, calls, retrieval_s, trace)

    def read_claim(self, claim: Claim) -> Claim:
        return Claim(claim.claim_id, fix_names(claim.text, self.titles), claim.as_of)

    def full_articles(self, results: list[list[dict]]) -> list[dict]:
        return [{**p, "text": self.articles.get(p["doc_id"], p["text"])} for p in top_articles(results, self.top_k)]

    @staticmethod
    def conclude(claim: Claim, articles: list[dict], calls: list[Generation], retrieval_s: float,
                 trace: dict) -> Prediction:
        """Prediksi dari panggilan LLM terakhir."""
        text = calls[-1].text
        answer = read_json_answer(text)
        cited, citations_ok = read_citations(text, len(articles))
        quote = (read_json(text) or {}).get("kutipan")
        found = isinstance(quote, str) and written_in(quote, [p["text"] for p in articles])
        trace["check"] = "ok" if found else "kutipan tidak ada di bukti"
        evidence = [{"n": n, "cited": n in cited, **p} for n, p in enumerate(articles, 1)]
        return Prediction(claim.claim_id, answer.label, answer.rationale, answer.format_ok and citations_ok,
                          evidence, calls, retrieval_s, trace)

    def build_messages(self, claim: Claim, passages: list[dict]) -> list[dict[str, str]]:
        def question(text: str, as_of: str, evidence: list[dict]) -> list[dict[str, str]]:
            return self.prompt.messages(claim=text, tanggal=long_date(as_of), evidence=format_evidence(evidence))

        system, last = question(claim.text, claim.as_of, passages)
        examples = []
        for ex in self.fewshot.examples:
            reply = json.dumps({key: ex[key] for key in KEYS}, ensure_ascii=False)
            examples += [question(ex["claim"], ex["as_of"], ex["evidence"])[1], {"role": "assistant", "content": reply}]
        return [system, *examples, last]

    def describe(self) -> dict:
        return {**super().describe(), "min_score": None, "retry": False, "full_article": True}
