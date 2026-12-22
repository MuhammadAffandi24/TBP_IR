"""B5 - B4 (tiga artikel utuh) + LoRA: model dasar yang sama dipasangi adapter LoRA hasil pipeline/b5/train_lora.py.

Adapter dilatih hanya untuk langkah verifier, jadi hanya aktif di langkah itu. Planner dan pembaca
jawaban antara memakai model dasar tanpa adapter, sama persis dengan B4, supaya selisih B5 - B4
hanya berasal dari adapter (ablation A4).
"""

from __future__ import annotations

from pathlib import Path

from pipeline.b4 import B4, B4Lama
from pipeline.common import LLM, Generation
from pipeline.retrieval import Retriever

ADAPTER = Path(__file__).resolve().parents[2] / "runs/lora/b5_v1/adapter"


class WithAdapter:
    """Memasang adapter LoRA dan mengaktifkannya hanya di langkah LLM penjawab."""

    def __init__(self, llm: LLM, retriever: Retriever | None = None, top_k: int = 3, adapter: Path = ADAPTER,
                 **options):
        super().__init__(llm, retriever, top_k, **options)
        self.adapter = Path(adapter)
        self.attach_adapter()

    def attach_adapter(self) -> None:
        from peft import PeftModel

        if not (self.adapter / "adapter_config.json").exists():
            raise FileNotFoundError(f"Adapter belum ada: {self.adapter}. Jalankan pipeline/b5/train_lora.py dulu.")
        if isinstance(self.llm.model, PeftModel):  # model dipakai bersama (API): B6 memakai adapter yang dipasang B5
            return
        self.llm.model = PeftModel.from_pretrained(self.llm.model, str(self.adapter)).eval()

    def generate(self, messages: list[dict[str, str]], seed: int, step: str) -> Generation:
        if step == "verify":
            return self.llm.generate(messages, seed)
        with self.llm.model.disable_adapter():
            return self.llm.generate(messages, seed)

    def describe(self) -> dict:
        import hashlib

        weights = self.adapter / "adapter_model.safetensors"
        digest = hashlib.sha256(weights.read_bytes()).hexdigest() if weights.exists() else None
        return {**super().describe(), "adapter": {"path": self.adapter.as_posix(), "sha256": digest,
                                                   "active_in": ["verify"]}}


class B5(WithAdapter, B4):
    name = "b5"


class B5Lama(WithAdapter, B4Lama):
    """B5 yang dipakai di laporan: alur B4Lama. Dasar B6Lama dan ablation."""
    name = "b5_lama"
