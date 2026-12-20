"""API BolaCek. Jalankan dari folder proyek: python -m serving.api

UI: http://127.0.0.1:8000/   Dokumentasi interaktif: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import argparse
import sys
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from pipeline.common import MODEL_ID, MODEL_REVISION, GenConfig, HFModel
from pipeline.registry import STAGES
from serving.service import CheckService, ServiceUnavailable, read_results

ROOT = Path(__file__).resolve().parent.parent
UI = Path(__file__).resolve().parent / "static" / "index.html"
FIRST_SNAPSHOT = date(2021, 1, 1)  # corpus tidak punya data sebelum tanggal ini


def _known_stage(stage: str) -> str:
    if stage not in STAGES:
        raise ValueError(f"'{stage}' belum tersedia. Pilihan: {', '.join(STAGES)}")
    return stage


ClaimText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]
Stage = Annotated[str, AfterValidator(_known_stage)]


class ClaimInput(BaseModel):
    claim: ClaimText = Field(examples=["Shin Tae-yong adalah pelatih tim nasional Indonesia."])
    as_of: date = Field(ge=FIRST_SNAPSHOT, description="Klaim dinilai menurut keadaan pada tanggal ini.",
                        examples=["2024-01-01"])
    seed: int = Field(default=1, ge=0)


class CheckRequest(ClaimInput):
    stage: Stage = Field(default="b1", examples=["b1"])


class CompareRequest(ClaimInput):
    stages: list[Stage] = Field(min_length=2, max_length=7, examples=[["b0", "b1"]])


class Usage(BaseModel):
    latency_s: float
    retrieval_s: float = 0.0
    queue_s: float
    prompt_tokens: int
    output_tokens: int


class CheckResponse(BaseModel):
    request_id: str
    claim: str
    as_of: date
    stage: str
    seed: int
    label: str | None = Field(description="null jika jawaban model tidak terbaca")
    rationale: str
    format_ok: bool
    evidence: list[dict] = Field(description="Kosong di B0 dan B1 karena keduanya tidak mencari bukti.")
    usage: Usage
    from_cache: bool = Field(description="true jika model gagal dan ini jawaban tersimpan")


class CompareResponse(BaseModel):
    same_label: bool
    results: list[CheckResponse]


def create_app(service: CheckService, runs: Path = ROOT / "runs") -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        service.start()
        yield

    app = FastAPI(title="BolaCek API", version="1.0", lifespan=lifespan,
                  description="Cek fakta sepak bola Indonesia menurut keadaan pada tanggal tertentu.")

    def run(body: ClaimInput, stage: str) -> dict:
        try:
            return service.check(body.claim, body.as_of.isoformat(), stage, body.seed)
        except ServiceUnavailable as error:
            raise HTTPException(503, str(error)) from error

    @app.get("/", include_in_schema=False)
    def ui() -> FileResponse:
        """Halaman UI: Cek Klaim, Bandingkan, Hasil Eksperimen."""
        return FileResponse(UI)

    @app.get("/health")
    def health() -> dict:
        """Status API dan model."""
        return {"status": "ok" if len(service.pipelines) == len(STAGES) else "degraded",
                "model_loaded": service.ready, "ready_stages": list(service.pipelines),
                "model": {"id": MODEL_ID, "revision": MODEL_REVISION}}

    @app.get("/stages")
    def stages() -> list[dict]:
        """B yang bisa dipakai."""
        return [{"name": name, "description": sys.modules[cls.__module__].__doc__} for name, cls in STAGES.items()]

    @app.post("/check")
    def check(body: CheckRequest) -> CheckResponse:
        """Cek satu klaim dengan satu B."""
        return run(body, body.stage)

    @app.post("/compare")
    def compare(body: CompareRequest) -> CompareResponse:
        """Cek klaim yang sama dengan beberapa B."""
        if len(set(body.stages)) != len(body.stages):
            raise HTTPException(422, "Setiap B hanya boleh disebut sekali")
        results = [run(body, stage) for stage in body.stages]
        return {"same_label": len({r["label"] for r in results}) == 1, "results": results}

    @app.get("/traces/{request_id}")
    def trace(request_id: str) -> dict:
        """Catatan lengkap satu permintaan: versi prompt dan output mentah tiap panggilan model."""
        if request_id not in service.traces:
            raise HTTPException(404, "Trace tidak ditemukan")
        return service.traces[request_id]

    @app.get("/results/{split}")
    def results(split: Literal["dev", "test"]) -> dict:
        """Hasil eksperimen dari runs/ (tidak menjalankan model)."""
        note = "Label dev masih draf dari script." if split == "dev" else "Label dari benchmark test-v1.0."
        return {"split": split, "note": note, "stages": read_results(runs, split)}

    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1", help="API tidak punya login; jangan dibuka ke internet")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    service = CheckService(lambda: HFModel(GenConfig()), ROOT / "logs/api_traces.jsonl")
    uvicorn.run(create_app(service), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
