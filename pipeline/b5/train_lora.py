"""Latih adapter LoRA untuk verifier B4 (menjadi B5).

    python -m pipeline.b5.train_lora --max-steps 20      uji memori dan kecepatan, tidak menyimpan adapter
    python -m pipeline.b5.train_lora                     latihan penuh -> runs/lora/b5_v1/

Input latihan = pesan verifier B4 apa adanya (prompt, 6 contoh, 3 bukti), dibuat oleh kode B4 sendiri,
supaya prompt saat latihan dan saat dipakai identik. Loss hanya dihitung di token jawaban.
Model dasar: Qwen2.5-3B-Instruct revisi terkunci, bf16 (bukan QLoRA). Data: data_train/lora_v1.jsonl.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from pipeline.b4 import B4Lama  # noqa: E402
from pipeline.common import MODEL_ID, MODEL_REVISION, Claim  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data_train/lora_v1.jsonl"
OUT = ROOT / "runs/lora/b5_v1"
LORA = {"r": 16, "lora_alpha": 32, "lora_dropout": 0.05, "target_modules": "all-linear"}
TARGET_KEYS = ("kutipan", "bukti", "nilai_bukti", "nilai_klaim", "label", "alasan")


class NoSearch:
    """B4 hanya dipakai untuk menyusun pesan; pencarian tidak dijalankan."""

    def describe(self):
        return {}


def encode(tokenizer, verifier: B4Lama, row: dict) -> dict:
    """Token prompt (tanpa loss) dan token jawaban (dengan loss)."""
    claim = Claim(row["claim_id"], row["claim"], row["as_of"])
    messages = verifier.build_messages(claim, row["evidence"])
    prompt = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
    answer = json.dumps({k: row["target"][k] for k in TARGET_KEYS}, ensure_ascii=False) + tokenizer.eos_token
    prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    answer_ids = tokenizer(answer, add_special_tokens=False)["input_ids"]
    return {"claim_id": row["claim_id"], "prompt": prompt_ids, "answer": answer_ids}


def answer_loss(model, example: dict, torch):
    """Cross-entropy hanya di token jawaban. logits_to_keep menghindari logits 151 ribu kata untuk seluruh prompt."""
    ids = torch.tensor([example["prompt"] + example["answer"]], device="cuda")
    n = len(example["answer"])
    logits = model(input_ids=ids, attention_mask=torch.ones_like(ids), logits_to_keep=n + 1).logits
    predicted = logits[0, :-1].float()  # posisi sebelum tiap token jawaban
    return torch.nn.functional.cross_entropy(predicted, ids[0, -n:])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--accum", type=int, default=8, help="contoh per pembaruan bobot")
    parser.add_argument("--eval-every", type=int, default=40, help="pembaruan bobot antar-evaluasi val")
    parser.add_argument("--max-steps", type=int, help="hanya N contoh, tanpa menyimpan (uji memori)")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    verifier = B4Lama(None, NoSearch())
    rows = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]
    train = [encode(tokenizer, verifier, r) for r in rows if r["split"] == "train"]
    val = [encode(tokenizer, verifier, r) for r in rows if r["split"] == "val"]
    lengths = [len(e["prompt"]) + len(e["answer"]) for e in train + val]
    print(f"train {len(train)}, val {len(val)}; token per contoh: rata-rata {sum(lengths) / len(lengths):.0f}, "
          f"maks {max(lengths)}")

    # use_kernels=False: transformers 5 memasang kernel hub secara default, dan model.train() meminta
    # kernel versi training yang harus diunduh, padahal mesin GPU berjalan offline. Bobotnya sama;
    # hanya implementasi beberapa lapisan (mis. rotary) yang memakai versi bawaan PyTorch.
    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, revision=MODEL_REVISION, dtype=torch.bfloat16,
                                                 use_kernels=False).to("cuda")
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(task_type="CAUSAL_LM", **LORA))
    params = [p for p in model.parameters() if p.requires_grad]
    print(f"parameter dilatih: {sum(p.numel() for p in params):,}")

    order = []
    for epoch in range(math.ceil(args.epochs)):
        shuffled = random.sample(train, len(train))
        order += shuffled[:round(len(train) * min(1.0, args.epochs - epoch))]
    if args.max_steps:
        order = order[:args.max_steps]
    updates = math.ceil(len(order) / args.accum)
    optimizer = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.0)
    schedule = get_cosine_schedule_with_warmup(optimizer, max(1, round(updates * 0.03)), updates)

    def evaluate() -> float:
        model.eval()
        with torch.inference_mode():
            losses = [answer_loss(model, e, torch).item() for e in val]
        model.train()
        return sum(losses) / len(losses)

    started = datetime.now(timezone.utc)
    OUT.mkdir(parents=True, exist_ok=True)
    log = (OUT / "train_log.jsonl").open("w", encoding="utf-8") if not args.max_steps else None
    history, best = [], math.inf
    if not args.max_steps:
        history.append({"update": 0, "val_loss": evaluate()})
        print(f"val loss awal {history[-1]['val_loss']:.4f}")
    torch.cuda.reset_peak_memory_stats()
    model.train()
    running, tick = 0.0, time.perf_counter()
    for i, example in enumerate(order, 1):
        with torch.autocast("cuda", dtype=torch.bfloat16):
            loss = answer_loss(model, example, torch) / args.accum
        loss.backward()
        running += loss.item()
        if i % args.accum and i != len(order):
            continue
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        optimizer.step()
        schedule.step()
        optimizer.zero_grad(set_to_none=True)
        update = math.ceil(i / args.accum)
        entry = {"update": update, "examples": i, "train_loss": running, "lr": schedule.get_last_lr()[0],
                 "s_per_example": (time.perf_counter() - tick) / args.accum,
                 "peak_gib": torch.cuda.max_memory_allocated() / 2 ** 30}
        running, tick = 0.0, time.perf_counter()
        if not args.max_steps and (update % args.eval_every == 0 or update == updates):
            entry["val_loss"] = evaluate()
            history.append({"update": update, "val_loss": entry["val_loss"]})
            if entry["val_loss"] < best:  # simpan adapter dengan val loss terendah
                best = entry["val_loss"]
                model.save_pretrained(OUT / "adapter")
                entry["saved"] = True
        print(json.dumps(entry), flush=True)
        if log:
            log.write(json.dumps(entry) + "\n")
            log.flush()

    print(f"VRAM puncak {torch.cuda.max_memory_allocated() / 2 ** 30:.2f} GiB")
    if args.max_steps:
        print("Uji selesai, adapter tidak disimpan.")
        return
    manifest = {
        "started_at": started.isoformat(), "finished_at": datetime.now(timezone.utc).isoformat(),
        "model": {"id": MODEL_ID, "revision": MODEL_REVISION, "dtype": "bfloat16"},
        "lora": LORA, "args": vars(args), "updates": updates,
        "data": {"file": DATA.relative_to(ROOT).as_posix(),
                 "sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(), "train": len(train), "val": len(val)},
        "prompt": verifier.describe(), "val_history": history, "best_val_loss": best,
        "peak_gib": torch.cuda.max_memory_allocated() / 2 ** 30,
        "environment": {p: __import__("importlib.metadata").metadata.version(p)
                        for p in ("torch", "transformers", "peft")},
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] adapter terbaik (val loss {best:.4f}) -> {OUT / 'adapter'}")


if __name__ == "__main__":
    main()
