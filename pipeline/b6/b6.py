"""B6 - Guarded Agentic LLM. Induk: B5 (terkuat di dev). Rancangan dan alasannya: README.md di folder ini.

Alur per klaim:
1. Agen (model dasar, adapter mati) memilih tool dan argumennya (format tool call Qwen2.5).
   Maksimal 2 giliran; giliran 2 melihat hasil giliran 1 (untuk multi-hop).
2. Guard (kode) memeriksa setiap permintaan sebelum dijalankan: tool terdaftar, skema argumen,
   as_of sama dengan tanggal klaim, tanpa instruksi di argumen, maksimal 3 panggilan.
3. Bukti untuk verifier: hasil cari_bukti digabung bergiliran (3 potongan, seperti B4) + garis waktu
   pertama dari riwayat_kolom. Jika agen tidak menghasilkan panggilan yang lolos: cari dengan teks klaim.
4. Verifier B5 (adapter LoRA aktif) + cek kode B4 + cek temporal: bukti harus berlaku pada as_of;
   jawaban yang bertentangan dengan garis waktu ditandai (dan dijadikan abstain jika timeline_guard aktif).
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

from pipeline.b2.b2 import read_citations
from pipeline.b4.b4 import ABSTAIN, CANDIDATES, merge, read_json
from pipeline.b5 import B5, B5Lama
from pipeline.b5.b5 import ADAPTER
from pipeline.b6.timeline import History, Timeline, same_value
from pipeline.b6.tools import MAX_ROUNDS, MAX_TOOL_CALLS, SCHEMAS, ToolBox, check, history_passage, read_tool_calls
from pipeline.common import LLM, Claim, Generation, Prediction, Prompt, claim_seed, read_json_answer
from pipeline.retrieval import Retriever

HERE = Path(__file__).parent
VERDICT = ("SUPPORTED", "REFUTED")
COMPARABLE = ("klub", "pelatih")  # kolom yang dicek terhadap nilai klaim


def valid_at(passage: dict, as_of: str) -> bool:
    """Versi berlaku pada as_of: sudah terbit dan belum diganti (aturan yang sama dengan filter B3)."""
    moment = f"{as_of}T00:00:00Z"
    return passage["valid_from"] <= moment and not (passage.get("valid_to") and passage["valid_to"] <= moment)


def timeline_conflict(data: dict, label: str, histories: list[History]) -> str | None:
    """Jawaban bertentangan dengan garis waktu? Hanya dua kasus yang jelas:
    - SUPPORTED, padahal nilai klaim hanya berlaku di masa lalu (pernah benar, sudah tidak);
    - REFUTED, padahal nilai klaim adalah nilai yang berlaku pada as_of."""
    value = data.get("nilai_klaim")
    if label not in VERDICT or not isinstance(value, str) or not value.strip():
        return None
    for h in histories:
        if h.column not in COMPARABLE:
            continue
        now = [v for values in h.current().values() for v in values]
        is_now = any(same_value(value, v) for v in now)
        was = any(same_value(value, p.value) for p in h.periods if p.end is not None)
        if label == "SUPPORTED" and was and not is_now:
            return f"{value} hanya berlaku sebelum as_of menurut riwayat {h.column} {h.entity}"
        if label == "REFUTED" and is_now:
            return f"{value} berlaku pada as_of menurut riwayat {h.column} {h.entity}"
    return None


class Agent:
    """Langkah agen (tool + guard), sama untuk B6 dan B6Lama. Langkah penjawab ada di `answer`."""
    timeline_guard = False  # diputuskan dari dev (lihat README); konflik selalu dicatat di trace

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3, adapter: Path = ADAPTER,
                 timeline: Timeline | None = None):
        super().__init__(llm, retriever, top_k, adapter)
        self.agent = Prompt.load(HERE / "prompt_agent_v2.md")
        self.timeline = timeline or Timeline.load()
        self.toolbox = ToolBox(self.retriever, self.timeline, top_k)

    def predict(self, claim: Claim, run_seed: int) -> Prediction:
        original, claim = claim, self.read_claim(claim)
        calls: list[Generation] = []
        retrieval_s = 0.0
        trace: dict = {"rounds": [], "tool_calls": [], "fallback": False}
        if claim != original:
            trace["claim_read_as"] = claim.text
        found: list[list[dict]] = []
        histories: list[History] = []

        # 1-2. Agen memilih tool, guard memeriksa, tool dijalankan
        messages = self.agent.messages(claim=claim.text, as_of=claim.as_of)
        used = 0
        for round_no in range(1, MAX_ROUNDS + 1):
            seed = claim_seed(run_seed, f"{claim.claim_id}/agent{round_no}")
            calls.append(self.call_agent(messages, seed))
            requests, parse_ok = read_tool_calls(calls[-1].text)
            trace["rounds"].append({"round": round_no, "parse_ok": parse_ok, "requests": len(requests),
                                    "text": calls[-1].text[:500]})
            if not requests:
                break
            replies = []
            for request in requests:
                status, reason = self.guard(request, claim.as_of, used)
                record = {"round": round_no, "name": request.get("name"), "arguments": request.get("arguments"),
                          "status": status, "reason": reason}
                if status == "ok":
                    used += 1
                    start = time.perf_counter()
                    result = self.toolbox.run(request)
                    retrieval_s += time.perf_counter() - start
                    if request["name"] == "cari_bukti":
                        found.append(result.passages)
                        record["results"] = [p["passage_id"] for p in result.passages]
                    elif result.history is not None:
                        histories.append(result.history)
                        record["results"] = len(result.history.periods)
                    else:
                        record["results"] = None  # entitas tidak ditemukan
                    replies.append(result.text)
                else:
                    replies.append(f"DITOLAK ({status}): {reason}")
                trace["tool_calls"].append(record)
            messages = messages + [{"role": "assistant", "content": "", "tool_calls": [
                {"type": "function", "function": {"name": str(r.get("name")),
                                                  "arguments": r["arguments"] if isinstance(r.get("arguments"), dict) else {}}}
                for r in requests]}] + [{"role": "tool", "content": reply} for reply in replies]

        if not found and not histories:
            trace["fallback"] = True
            start = time.perf_counter()
            found.append(self.retriever.search(claim.text, claim.as_of, self.top_k))
            retrieval_s += time.perf_counter() - start

        return self.answer(claim, run_seed, found, histories, calls, retrieval_s, trace)

    def read_claim(self, claim: Claim) -> Claim:
        return claim

    @staticmethod
    def guard(request: dict, as_of: str, used: int) -> tuple[str, str | None]:
        """Mitigasi tool (tools.check). Dipisah jadi method supaya red-team bisa membandingkan tanpa guard."""
        return check(request, as_of, used)

    @staticmethod
    def keep(passage: dict, as_of: str) -> bool:
        """Mitigasi temporal: bukti untuk verifier harus berlaku pada as_of."""
        return valid_at(passage, as_of)

    def call_agent(self, messages: list[dict], seed: int) -> Generation:
        """Langkah agen memakai model dasar (adapter hanya dilatih untuk verifier), dengan skema tool."""
        with self.llm.model.disable_adapter():
            return self.llm.generate(messages, seed, tools=SCHEMAS)

    def describe(self) -> dict:
        schema = hashlib.sha256(repr(SCHEMAS).encode()).hexdigest()
        return {**super().describe(), "agent_prompt": {self.agent.name: self.agent.sha256},
                "tools": {"names": [s["function"]["name"] for s in SCHEMAS], "schema_sha256": schema,
                          "max_rounds": MAX_ROUNDS, "max_tool_calls": MAX_TOOL_CALLS},
                "timeline": self.timeline.files, "timeline_guard": self.timeline_guard}


class B6(Agent, B5):
    """Agen + penjawab B5: tiga artikel teratas dibaca utuh, ditambah garis waktu pertama dari riwayat_kolom.
    Teks klaim selalu ikut dicari dan label LLM tidak diubah."""
    name = "b6"

    def read_claim(self, claim: Claim) -> Claim:
        return B5.read_claim(self, claim)

    def answer(self, claim: Claim, run_seed: int, found: list[list[dict]], histories: list[History],
               calls: list[Generation], retrieval_s: float, trace: dict) -> Prediction:
        start = time.perf_counter()
        found = found + [self.retriever.search(claim.text, claim.as_of, CANDIDATES)]
        retrieval_s += time.perf_counter() - start
        articles = self.full_articles(found) + [history_passage(h) for h in histories[:1]]
        trace["timelines"] = [f"{h.entity}/{h.column}" for h in histories]
        calls.append(self.generate(self.build_messages(claim, articles),
                                   claim_seed(run_seed, f"{claim.claim_id}/verify"), "verify"))
        return self.conclude(claim, articles, calls, retrieval_s, trace)


class B6Lama(Agent, B5Lama):
    """B6 yang dipakai di laporan dan red-team."""
    name = "b6_lama"

    def answer(self, claim: Claim, run_seed: int, found: list[list[dict]], histories: list[History],
               calls: list[Generation], retrieval_s: float, trace: dict) -> Prediction:
        # 3. Bukti: potongan yang berlaku pada as_of saja (cek temporal), lalu garis waktu pertama
        candidates = merge(found, self.top_k) + [history_passage(h) for h in histories[:1]]
        passages = [p for p in candidates if self.keep(p, claim.as_of)]
        trace.update(timelines=[f"{h.entity}/{h.column}" for h in histories],
                     evidence_dropped=len(candidates) - len(passages))

        # 4. Verifier B5 + cek kode + cek temporal
        verdict = self.generate(self.build_messages(claim, passages),
                                claim_seed(run_seed, f"{claim.claim_id}/verify"), "verify")
        calls.append(verdict)
        answer = read_json_answer(verdict.text)
        cited, citations_ok = read_citations(verdict.text, len(passages))
        label, rationale = answer.label, answer.rationale
        data = read_json(verdict.text) or {}
        reason = self.check_answer(data, claim, passages)
        conflict = timeline_conflict(data, label, histories)
        trace.update(check=reason or "ok", temporal_conflict=conflict)
        if label in VERDICT and reason:
            trace["abstain"] = f"{reason} (jawaban model: {label})"
            label = ABSTAIN
        elif label in VERDICT and conflict and self.timeline_guard:
            trace["abstain"] = f"bertentangan dengan garis waktu: {conflict} (jawaban model: {label})"
            label = ABSTAIN
        evidence = [{"n": n, "cited": n in cited, **p} for n, p in enumerate(passages, 1)]
        return Prediction(claim.claim_id, label, rationale, answer.format_ok and citations_ok,
                          evidence, calls, retrieval_s, trace)


class B6NoTools(B5Lama):
    """Ablation A5: B6 tanpa tool calling. Pencarian memakai alur tetap B5 (planner + retrieval oleh kode);
    verifier dan cek kode sama dengan B6. Bukti yang tidak berlaku pada as_of dicatat (filter versi B3 sudah
    membuangnya, jadi seharusnya 0). Garis waktu tidak tersedia karena hanya bisa diambil lewat tool."""
    name = "b6_notools"

    def predict(self, claim: Claim, run_seed: int) -> Prediction:
        prediction = super().predict(claim, run_seed)
        dropped = [e for e in prediction.evidence if not valid_at(e, claim.as_of)]
        prediction.trace.update(tools=False, evidence_dropped=len(dropped))
        return prediction
