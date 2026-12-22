"""B4 - Self-corrective RAG: planner, pencarian per query, cek skor bukti, verifier yang mengutip, abstain.

Model, index, dan pencarian sama dengan B3. Alur dan alasan setiap angka: README.md di folder ini.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

from pipeline.b2.b2 import format_evidence, read_citations
from pipeline.b3 import B3
from pipeline.common import LLM, Claim, FewShot, Generation, Prediction, Prompt, claim_seed, read_json_answer
from pipeline.dates import DATE, to_date
from pipeline.retrieval import Retriever

HERE = Path(__file__).parent
MAX_QUERIES = 3
CANDIDATES = 10  # hasil per query yang disiapkan untuk merge(), sebagai pengganti potongan yang dilewati
# Skor reranker teratas di bawah ini dianggap "query tidak menemukan apa-apa". Dipilih di dev dari run B3:
# semua 31 klaim NEE di bawah 4,0. Skor tidak membedakan bukti lengkap dari sebagian (AUC 0,54),
# jadi dipakai hanya untuk memicu cari ulang, tidak untuk langsung abstain.
MIN_SCORE = 4.0
REF = re.compile(r"\[Q([1-9])\]")
ABSTAIN = "NOT_ENOUGH_EVIDENCE"
UNTIL = re.compile(rf"\bhingga ({DATE})(?![\d–-])")  # bukan "1990-an" atau "2007–08"
ENDED = "fakta sudah berakhir sebelum as_of"


def read_json(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        data = json.loads(match[0]) if match else None
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def read_plan(text: str, claim: str) -> tuple[list[str], bool]:
    """Daftar query; klaim asli jika JSON rusak. [Qn] hanya boleh menunjuk query sebelumnya."""
    data = read_json(text)
    queries = data.get("query") if data else None
    if not isinstance(queries, list):
        return [claim], False
    plan = []
    for query in queries[:MAX_QUERIES]:
        if not isinstance(query, str) or not query.strip():
            continue
        if any(int(n) > len(plan) for n in REF.findall(query)):  # menunjuk ke depan atau ke dirinya sendiri
            query = REF.sub("", query)
        plan.append(query.strip())
    return (plan, True) if plan else ([claim], False)


def normalize(text: str) -> str:
    """Huruf kecil, tanpa tanda baca dan aksen (Fábio = Fabio)."""
    plain = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    return " ".join(re.findall(r"\w+", plain.lower()))


def quote_found(quote: str, passages: list[dict]) -> bool:
    """Setiap bagian kutipan (dipisah " ... ") harus tertulis di salah satu bukti."""
    return written_in(quote, [p["text"] for p in passages])


def written_in(quote: str, sources: list[str]) -> bool:
    texts = [normalize(text) for text in sources]
    parts = [normalize(part) for part in quote.split("...")]
    parts = [part for part in parts if part]
    return bool(parts) and all(any(part in text for text in texts) for part in parts)


def sentences(passage: dict) -> list[str]:
    """Kalimat satu bukti. Setiap pernyataan Wikidata diawali judulnya, jadi "... Port F.C. <judul> ..." juga
    terpisah; di tempat lain titik setelah satu huruf besar ("F.C. Kopenhagen") bukan akhir kalimat."""
    title = passage.get("title")
    start = rf"(?<=\.)\s+(?={re.escape(title)})|" if title else ""
    split = re.compile(start + r"(?<=\.)(?<!\b[A-Z]\.)\s+(?=[A-Z])")
    return [s for line in passage["text"].split("\n") for s in split.split(line) if s.strip()]


def fact_ended(quote: str, value: str, as_of: str, passages: list[dict]) -> bool:
    """Fakta yang dikutip sudah berakhir ("hingga <tanggal>", tanggal <= as_of)?

    Yang dibaca hanya kalimat yang memuat kutipan (per bagian, dipisah " ... "). `value` dipakai hanya jika
    kutipan tidak ada di bukti, karena nama yang sama sering muncul di kalimat riwayat lain. Satu kalimat
    tanpa tanggal akhir sudah cukup untuk menganggap fakta masih berlaku."""
    texts = [(s, f" {normalize(s)} ") for p in passages for s in sentences(p)]

    def ended(part: str) -> bool:
        found = [s for s, plain in texts if f" {part} " in plain]
        if not found:  # kutipan memuat beberapa kalimat sekaligus; baris judul (tanpa titik) bukan kalimat
            found = [s for s, plain in texts if s.rstrip().endswith(".") and plain in f" {part} "]
        ends = [UNTIL.findall(s) for s in found]
        return bool(ends) and all(e and max(to_date(d, end=True) for d in e) <= as_of for e in ends)

    source = quote if written_in(quote, [p["text"] for p in passages]) else value
    return any(ended(part) for part in map(normalize, source.split("...")) if part)


def merge(lists: list[list[dict]], k: int) -> list[dict]:
    """Bergiliran: satu potongan per query per putaran. Potongan atau teks yang sudah diambil
    diganti urutan berikutnya dari query yang sama, supaya tiap query tetap mendapat jatah.

    Satu daftar Wikidata (mis. semua klub seorang pemain) bisa terpecah menjadi beberapa potongan.
    Hanya satu yang diambil, supaya tidak menggeser bukti lain seperti infobox. Potongan sisanya
    baru dipakai jika kandidat lain habis."""
    chosen, seen, skipped = [], set(), []
    queues = [list(found) for found in lists]
    while len(chosen) < k and any(queues):
        for queue in queues:
            while queue and len(chosen) < k:
                passage = queue.pop(0)
                keys = {passage["passage_id"], normalize(passage["text"])}
                if keys & seen:
                    continue
                seen |= keys
                if passage["source"] == "wikidata":
                    part_of = (passage["doc_id"], passage["section"])
                    if part_of in seen:
                        skipped.append(passage)
                        continue
                    seen.add(part_of)
                chosen.append(passage)
                break
    return chosen + skipped[:k - len(chosen)]


class B4Lama(B3):
    """Alur B4 yang dipakai di laporan. Tetap menjadi dasar B5Lama, B6Lama, dan ablation supaya angkanya bisa diulang."""
    name = "b4_lama"
    prompt_path = HERE / "prompt_verifier_v2.md"
    fewshot_path = HERE / "fewshot_verifier_v1.jsonl"
    adaptive = True  # planner + bridge + retry; False untuk ablation A6

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3, min_score: float = MIN_SCORE):
        super().__init__(llm, retriever, top_k)
        self.planner = Prompt.load(HERE / "prompt_planner_v1.md")
        self.bridge = Prompt.load(HERE / "prompt_bridge_v1.md")
        self.plan_examples = FewShot.load(HERE / "fewshot_planner_v1.jsonl")
        self.min_score = min_score

    def predict(self, claim: Claim, run_seed: int) -> Prediction:
        calls: list[Generation] = []
        retrieval_s = 0.0

        def ask(prompt_messages, step: str) -> str:
            calls.append(self.generate(prompt_messages, claim_seed(run_seed, f"{claim.claim_id}/{step}"), step))
            return calls[-1].text

        def search(query: str) -> list[dict]:
            nonlocal retrieval_s
            start = time.perf_counter()
            found = self.retriever.search(query, claim.as_of, max(CANDIDATES, self.top_k))
            retrieval_s += time.perf_counter() - start
            return found

        # 1. Rencana (A6: tanpa planner, satu query = klaim; retry otomatis tidak terjadi karena
        #    query klaim asli tidak pernah diganti)
        if self.adaptive:
            plan, plan_ok = read_plan(ask(self.plan_messages(claim), "plan"), claim.text)
        else:
            plan, plan_ok = [claim.text], True
        trace: dict = {"plan": list(plan), "plan_ok": plan_ok, "bridge": []}

        # 2. Query mandiri dulu (tidak saling bergantung), lalu yang menunggu jawaban query lain.
        results: list[list[dict] | None] = [None] * len(plan)
        answers: dict[int, str] = {}
        for i, query in enumerate(plan):
            if not REF.search(query):
                results[i] = search(query)
        for i, query in enumerate(plan):
            if results[i] is not None:
                continue
            for n in sorted({int(n) for n in REF.findall(query)}):
                if n not in answers:
                    top = results[n - 1][:self.top_k]
                    answers[n] = self.read_bridge(ask(self.bridge.messages(
                        as_of=claim.as_of, question=plan[n - 1], evidence=format_evidence(top)),
                        f"bridge{n}"), top)
                    trace["bridge"].append({"query": n, "answer": answers[n]})
            filled = REF.sub(lambda m: answers[int(m[1])], query)
            plan[i] = filled if all(answers[int(n)] for n in REF.findall(query)) else claim.text
            results[i] = search(plan[i])
        trace["queries"] = plan

        # 3. Cek skor bukti per query; yang tidak menemukan apa-apa diganti hasil pencarian klaim asli (1x).
        best = [max((p["score"] for p in found), default=float("-inf")) for found in results]
        weak = [i for i, score in enumerate(best) if score < self.min_score and plan[i] != claim.text]
        trace.update(best_scores=best, retry=bool(weak))
        if weak:
            retry = search(claim.text)
            for i in weak:
                results[i] = retry
        passages = merge(results, self.top_k)

        # 4. Verifier
        text = ask(self.build_messages(claim, passages), "verify")
        answer = read_json_answer(text)
        cited, citations_ok = read_citations(text, len(passages))
        label, rationale = answer.label, answer.rationale
        # Semua bukti, bukan hanya yang dikutip: model kadang salah menyebut nomor bukti.
        reason = self.check_answer(read_json(text) or {}, claim, passages)
        trace["check"] = reason or "ok"
        if label in ("SUPPORTED", "REFUTED") and reason:
            trace["abstain"] = f"{reason} (jawaban model: {label})"
            label = ABSTAIN
        evidence = [{"n": n, "cited": n in cited, **p} for n, p in enumerate(passages, 1)]
        return Prediction(claim.claim_id, label, rationale, answer.format_ok and citations_ok,
                          evidence, calls, retrieval_s, trace)

    def generate(self, messages: list[dict[str, str]], seed: int, step: str) -> Generation:
        """Satu panggilan LLM. `step`: plan, bridgeN, atau verify (B5 memakai adapter hanya di verify)."""
        return self.llm.generate(messages, seed)

    @staticmethod
    def check_answer(data: dict, claim: Claim, passages: list[dict], date_rule: bool = False) -> str | None:
        """Cek tanpa LLM: nilai dari bukti harus tertulis di bukti, nilai dari klaim harus tertulis di klaim.
        Masa berlaku fakta dinilai LLM dari isi bukti. `date_rule` (hanya untuk evaluation/rescore_check.py)
        menambah cek lama: SUPPORTED ditolak jika fakta yang dikutip sudah berakhir pada as_of, kecuali klaim
        "pernah ..."."""
        fields = {key: data.get(key) if isinstance(data.get(key), str) else "" for key in
                  ("kutipan", "nilai_bukti", "nilai_klaim")}
        texts = [p["text"] for p in passages]
        if not (written_in(fields["kutipan"], texts) or written_in(fields["nilai_bukti"], texts)):
            return "kutipan dan nilai_bukti tidak ada di bukti"
        if not set(normalize(fields["nilai_klaim"]).split()) <= set(normalize(claim.text).split()) \
                or not normalize(fields["nilai_klaim"]):
            return "nilai_klaim tidak ada di klaim"
        if date_rule and data.get("label") == "SUPPORTED" and "pernah" not in normalize(claim.text).split() \
                and fact_ended(fields["kutipan"], fields["nilai_bukti"], claim.as_of, passages):
            return ENDED
        return None

    def plan_messages(self, claim: Claim) -> list[dict[str, str]]:
        system, question = self.planner.messages(claim=claim.text)
        examples = []
        for ex in self.plan_examples.examples:
            _, user = self.planner.messages(claim=ex["claim"])
            examples += [user, {"role": "assistant", "content": json.dumps({"query": ex["query"]}, ensure_ascii=False)}]
        return [system, *examples, question]

    @staticmethod
    def read_bridge(text: str, passages: list[dict]) -> str:
        """Jawaban antara dipakai hanya jika tertulis di bukti; kalau tidak, dianggap kosong."""
        answer = (read_json(text) or {}).get("jawaban")
        if not isinstance(answer, str) or not normalize(answer):
            return ""
        return answer.strip() if quote_found(answer, passages) else ""

    def build_messages(self, claim: Claim, passages: list[dict]) -> list[dict[str, str]]:
        system, question = self.prompt.messages(claim=claim.text, as_of=claim.as_of,
                                                evidence=format_evidence(passages))
        examples = []
        for ex in self.fewshot.examples:
            _, user = self.prompt.messages(claim=ex["claim"], as_of=ex["as_of"],
                                           evidence=format_evidence(ex["evidence"]))
            keys = ("kutipan", "bukti", "nilai_bukti", "nilai_klaim", "label", "alasan")
            examples += [user, {"role": "assistant", "content": json.dumps({k: ex[k] for k in keys}, ensure_ascii=False)}]
        return [system, *examples, question]

    def describe(self) -> dict:
        prompts = {p.name: p.sha256 for p in (self.planner, self.bridge, self.plan_examples)}
        return {**super().describe(), "prompts": prompts, "max_queries": MAX_QUERIES, "candidates": CANDIDATES,
                "min_score": self.min_score, "adaptive": self.adaptive}


class B4Fixed(B4Lama):
    """Ablation A6: B4 dengan pencarian tetap (satu kali, pakai teks klaim seperti B3).
    Verifier, prompt, few-shot, dan cek kode sama dengan B4, jadi B4 - B4Fixed = efek pencarian adaptif."""
    name = "b4_fixed"
    adaptive = False


class B4NoRetry(B4Lama):
    """Ablation A3: B4 tanpa verifier bukti. Skor reranker tetap dicatat, tetapi hasil query yang lemah
    tidak pernah diganti pencarian ulang. Planner, prompt, few-shot, dan cek kode sama dengan B4,
    jadi B4 - B4NoRetry = efek verifier bukti (reranker) + cari ulang terbatas."""
    name = "b4_noretry"

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3):
        super().__init__(llm, retriever, top_k, min_score=float("-inf"))

    def describe(self) -> dict:
        return {**super().describe(), "min_score": None, "retry": False}
