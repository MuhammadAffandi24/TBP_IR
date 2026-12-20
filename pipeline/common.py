"""Bagian yang dipakai bersama oleh B0-B6: tipe data, prompt, model, dan pembacaan label."""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from string import Template
from typing import Protocol

LABELS = ("SUPPORTED", "REFUTED", "NOT_ENOUGH_EVIDENCE")

# Dikunci supaya B0-B6 memakai bobot yang persis sama.
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
MODEL_REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"


# ---------------------------------------------------------------- tipe data

@dataclass(frozen=True)
class Claim:
    """Input pipeline. Sengaja tanpa label gold, supaya jawaban tidak bisa bocor ke prompt."""

    claim_id: str
    text: str
    as_of: str  # YYYY-MM-DD


@dataclass(frozen=True)
class GenConfig:
    """Setelan generate, sama untuk semua B. Sampling dipakai agar 3 run benar-benar berbeda."""

    max_new_tokens: int = 256
    temperature: float = 0.3  # 0 = greedy
    top_p: float = 0.9


@dataclass(frozen=True)
class Generation:
    """Satu kali pemanggilan LLM."""

    text: str
    prompt_tokens: int
    output_tokens: int
    latency_s: float


@dataclass
class Prediction:
    """Output pipeline untuk satu klaim. `label` None berarti jawaban model tidak terbaca."""

    claim_id: str
    label: str | None
    rationale: str
    format_ok: bool = True  # False jika jawaban tidak mengikuti format yang diminta prompt
    evidence: list[dict] = field(default_factory=list)  # kosong di B0 dan B1
    calls: list[Generation] = field(default_factory=list)
    retrieval_s: float = 0.0  # waktu mencari bukti, di luar waktu LLM
    trace: dict = field(default_factory=dict)  # langkah antara (B4 ke atas), untuk mencari sebab salah


# ---------------------------------------------------------------- prompt

@dataclass(frozen=True)
class Prompt:
    """Prompt berversi. Filenya ada di folder B yang memakainya, misalnya b0/prompt_v1.md."""

    name: str
    system: str
    user: str
    sha256: str

    @classmethod
    def load(cls, path: Path) -> Prompt:
        text = path.read_text(encoding="utf-8")
        match = re.fullmatch(r"\[system\]\n(.*?)\n\[user\]\n(.*)", text, re.DOTALL)
        if match is None:
            raise ValueError(f"{path} harus berisi bagian [system] lalu [user]")
        return cls(f"{path.parent.name}/{path.stem}", match[1].strip(), match[2].strip(),
                   hashlib.sha256(text.encode("utf-8")).hexdigest())

    def messages(self, **values: str) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": self.system},
            {"role": "user", "content": Template(self.user).substitute(values)},
        ]


@dataclass(frozen=True)
class FewShot:
    """Contoh soal dan jawaban. Subjeknya tidak boleh muncul di test, latihan, atau dev."""

    name: str
    examples: tuple[dict, ...]
    sha256: str

    @classmethod
    def load(cls, path: Path) -> FewShot:
        text = path.read_text(encoding="utf-8")
        examples = tuple(json.loads(line) for line in text.splitlines() if line.strip())
        return cls(f"{path.parent.name}/{path.stem}", examples, hashlib.sha256(text.encode("utf-8")).hexdigest())


# ---------------------------------------------------------------- pembacaan jawaban

@dataclass(frozen=True)
class Answer:
    """Jawaban model yang sudah dibaca."""

    label: str | None
    rationale: str
    format_ok: bool


_LABEL = re.compile(r"(?<![A-Z])(NOT[ _-]ENOUGH[ _-]EVIDENCE|SUPPORTED|REFUTED)(?![A-Z])")
_NEGATED = re.compile(r"\b(?:NOT|TIDAK|BUKAN)[ _]+(?:SUPPORTED|REFUTED)")
_LABEL_LINE = re.compile(r"^\W*LABEL\W*:(.*)$", re.MULTILINE)
_RATIONALE = re.compile(r"^\W*alasan\W*:\W*(.+)", re.MULTILINE | re.IGNORECASE | re.DOTALL)


def parse_label(text: str) -> str | None:
    """Ambil label dari jawaban model.

    Urutan: baris "Label:", lalu baris pertama yang memuat label. Baris yang memuat dua
    label berbeda atau bentuk negasi dianggap tidak terbaca, bukan ditebak.
    """
    upper = text.upper()
    label_line = _LABEL_LINE.search(upper)
    lines = [label_line[1]] if label_line and label_line[1].strip() else upper.splitlines()
    for line in lines:
        found = {re.sub(r"[ -]", "_", m) for m in _LABEL.findall(line)}
        if found:
            return found.pop() if len(found) == 1 and not _NEGATED.search(line) else None
    return None


def parse_rationale(text: str) -> str:
    """Ambil isi setelah "Alasan:"; jika tidak ada, kembalikan seluruh jawaban."""
    match = _RATIONALE.search(text)
    return (match[1] if match else text).strip()


def read_text_answer(text: str) -> Answer:
    """Format B0: baris "Label:" lalu baris "Alasan:"."""
    label = parse_label(text)
    return Answer(label, parse_rationale(text), format_ok=label is not None)


def read_json_answer(text: str) -> Answer:
    """Format B1 ke atas: {"label": ..., "alasan": ...}.

    Jika JSON-nya rusak, labelnya tetap dicoba dibaca sebagai teks dan dicatat sebagai format salah.
    """
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        data = json.loads(match[0]) if match else None
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict) and data.get("label") in LABELS and isinstance(data.get("alasan"), str):
        return Answer(data["label"], data["alasan"].strip(), format_ok=True)
    return Answer(parse_label(text), parse_rationale(text), format_ok=False)


# ---------------------------------------------------------------- model

class LLM(Protocol):
    """Antarmuka model. Test memakai model tiruan dengan antarmuka yang sama."""

    def generate(self, messages: list[dict], seed: int, tools: list[dict] | None = None) -> Generation: ...


class HFModel:
    """Model Hugging Face lokal, bf16 tanpa kuantisasi."""

    def __init__(self, config: GenConfig, model_id: str = MODEL_ID, revision: str | None = MODEL_REVISION):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._torch = torch
        self.config = config
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id, revision=revision, dtype=torch.bfloat16,
        ).to("cuda").eval()

    def generate(self, messages: list[dict], seed: int, tools: list[dict] | None = None) -> Generation:
        """`tools`: skema tool (B6); dimasukkan ke prompt oleh chat template model."""
        torch = self._torch
        inputs = self.tokenizer.apply_chat_template(
            messages, tools=tools, add_generation_prompt=True, return_tensors="pt", return_dict=True,
        ).to(self.model.device)
        prompt_tokens = inputs["input_ids"].shape[1]

        torch.manual_seed(seed)
        start = time.perf_counter()
        with torch.inference_mode():
            output = self.model.generate(**inputs, **self._sampling())
        new_tokens = output[0, prompt_tokens:]
        text = self.tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
        return Generation(text, prompt_tokens, len(new_tokens), time.perf_counter() - start)

    def _sampling(self) -> dict:
        """Setelan eksplisit, supaya nilai bawaan generation_config model tidak ikut terpakai."""
        cfg = self.config
        common = {"max_new_tokens": cfg.max_new_tokens, "repetition_penalty": 1.0}
        if cfg.temperature == 0:
            return {**common, "do_sample": False, "temperature": None, "top_p": None, "top_k": None}
        return {**common, "do_sample": True, "temperature": cfg.temperature, "top_p": cfg.top_p, "top_k": 0}


def claim_seed(run_seed: int, claim_id: str) -> int:
    """Seed per klaim, supaya hasil tidak bergantung pada urutan atau jumlah klaim."""
    digest = hashlib.sha256(f"{run_seed}:{claim_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big")
