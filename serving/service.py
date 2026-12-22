"""Menjalankan B untuk API: antrean GPU, catatan trace, dan jawaban cadangan."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from pipeline.common import LLM, Claim
from pipeline.registry import STAGES

logger = logging.getLogger("bolacek.api")


class ServiceUnavailable(Exception):
    """Model tidak bisa menjawab dan tidak ada jawaban tersimpan."""


class CheckService:
    """`load_model` dipanggil sekali; semua B memakai model yang sama."""

    def __init__(self, load_model: Callable[[], LLM], trace_file: Path, queue_timeout_s: float = 120):
        self.load_model = load_model
        self.trace_file = trace_file
        self.queue_timeout_s = queue_timeout_s
        self.pipelines: dict = {}
        self.traces: dict[str, dict] = {}
        self.answers: dict[tuple, dict] = {}  # jawaban terakhir per permintaan yang persis sama
        self._gpu = threading.Lock()  # satu klaim pada satu waktu
        self._file = threading.Lock()
        self._read_traces()

    @property
    def ready(self) -> bool:
        return bool(self.pipelines)

    def start(self) -> None:
        """Muat model. Jika gagal, API tetap hidup dan hanya melayani jawaban tersimpan."""
        try:
            llm = self.load_model()
        except Exception:
            logger.exception("Model gagal dimuat")
            return
        from pipeline.b3 import B3

        hybrid = None  # satu retriever hybrid (e5 + BM25 + reranker) untuk B3-B6; satu per stage tidak muat di 16 GB
        for name, cls in STAGES.items():
            try:  # misalnya Qdrant mati: B0 dan B1 tetap bisa dipakai
                if issubclass(cls, B3):
                    if hybrid is None:
                        from pipeline.b3.hybrid import HybridRetriever
                        hybrid = HybridRetriever()
                    self.pipelines[name] = cls(llm, retriever=hybrid)
                else:
                    self.pipelines[name] = cls(llm)
            except Exception:
                logger.exception("%s gagal disiapkan", name)

    def check(self, text: str, as_of: str, stage: str, seed: int) -> dict:
        key = self._key(text, as_of, stage, seed)
        try:
            trace = self._run(text, as_of, stage, seed)
        except Exception as error:
            logger.exception("Gagal menjalankan %s", stage)
            saved = self.answers.get(key)
            if saved is None:
                raise ServiceUnavailable("Model sedang tidak bisa menjawab dan klaim ini belum punya "
                                         "jawaban tersimpan. Coba lagi nanti.") from error
            trace = {**saved, "request_id": uuid.uuid4().hex, "created_at": self._now(), "from_cache": True,
                     "cached_request_id": saved["request_id"], "error": type(error).__name__}
        self._save(trace)
        return trace

    def _run(self, text: str, as_of: str, stage: str, seed: int) -> dict:
        if stage not in self.pipelines:
            raise RuntimeError(f"{stage} belum siap")
        pipeline = self.pipelines[stage]
        claim = Claim("api-" + hashlib.sha256(f"{as_of}\n{text}".encode()).hexdigest()[:12], text, as_of)

        waiting = time.perf_counter()
        if not self._gpu.acquire(timeout=self.queue_timeout_s):
            raise TimeoutError("Antrean GPU penuh")
        try:
            queue_s = time.perf_counter() - waiting
            with self._adapter_off(pipeline):
                prediction = pipeline.predict(claim, seed)
        finally:
            self._gpu.release()

        calls = [asdict(call) for call in prediction.calls]
        return {
            "request_id": uuid.uuid4().hex,
            "created_at": self._now(),
            "claim": text,
            "as_of": as_of,
            "stage": stage,
            "seed": seed,
            "label": prediction.label,
            "rationale": prediction.rationale,
            "format_ok": prediction.format_ok,
            "evidence": prediction.evidence,
            "steps": prediction.trace,
            "usage": {
                "latency_s": prediction.retrieval_s + sum(c["latency_s"] for c in calls),
                "retrieval_s": prediction.retrieval_s,
                "queue_s": queue_s,
                "prompt_tokens": sum(c["prompt_tokens"] for c in calls),
                "output_tokens": sum(c["output_tokens"] for c in calls),
            },
            "prompt": pipeline.describe(),
            "calls": calls,
            "from_cache": False,
        }

    @staticmethod
    def _adapter_off(pipeline):
        """Model dipakai bersama semua stage. Setelah B5/B6 dimuat, model berisi adapter LoRA; B0-B4 harus
        berjalan tanpa adapter supaya jawabannya sama dengan run eksperimen. B5/B6 mengatur adapternya sendiri."""
        from pipeline.b5 import WithAdapter

        model = getattr(getattr(pipeline, "llm", None), "model", None)
        if isinstance(pipeline, WithAdapter) or not hasattr(model, "disable_adapter"):
            return nullcontext()
        return model.disable_adapter()

    # ------------------------------------------------------------ trace

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _key(text: str, as_of: str, stage: str, seed: int) -> tuple:
        return text, as_of, stage, seed

    def _remember(self, trace: dict) -> None:
        self.traces[trace["request_id"]] = trace
        if not trace["from_cache"]:
            self.answers[self._key(trace["claim"], trace["as_of"], trace["stage"], trace["seed"])] = trace

    def _save(self, trace: dict) -> None:
        with self._file:
            self._remember(trace)
            self.trace_file.parent.mkdir(parents=True, exist_ok=True)
            with self.trace_file.open("a", encoding="utf-8") as out:
                out.write(json.dumps(trace, ensure_ascii=False) + "\n")

    def _read_traces(self) -> None:
        if not self.trace_file.exists():
            return
        for line in self.trace_file.read_text(encoding="utf-8").splitlines():
            try:
                self._remember(json.loads(line))
            except (json.JSONDecodeError, KeyError):
                logger.warning("Satu baris trace rusak dan dilewati")


def read_results(runs: Path, split: str) -> list[dict]:
    """Ringkasan run terbaru per seed dari `runs/`, untuk halaman hasil eksperimen."""
    results = []
    for stage_dir in sorted(runs.glob("b[0-6]")):
        latest = {}
        for path in sorted((stage_dir / split).glob("*_seed*/metrics.json")):
            latest[int(path.parent.name.rsplit("_seed", 1)[1])] = {
                "run": path.parent.name, "metrics": json.loads(path.read_text(encoding="utf-8")),
            }
        if latest:
            scores = [run["metrics"]["macro_f1"] for run in latest.values()]
            results.append({"stage": stage_dir.name, "macro_f1_mean": sum(scores) / len(scores),
                            "runs": [{"seed": seed, **run} for seed, run in sorted(latest.items())]})
    return results
