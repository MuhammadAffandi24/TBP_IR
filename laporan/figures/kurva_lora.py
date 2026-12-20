"""Gambar kurva loss latihan adapter LoRA B5 dari runs/lora/b5_v1/train_log.jsonl.

    python laporan/figures/kurva_lora.py      -> laporan/figures/gambar_kurva_lora.png

Loss latih per pembaruan (8 contoh) berisik, jadi ditampilkan bersama rata-rata bergerak 10 pembaruan.
Val loss awal (pembaruan 0) diambil dari ringkasan latihan di runs/ablation/a4/test.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "runs/lora/b5_v1/train_log.jsonl"
SUMMARY = ROOT / "runs/ablation/a4/test.json"
OUT = Path(__file__).resolve().parent / "gambar_kurva_lora.png"
WINDOW = 10
INK, GREY, ACCENT = "#1F2328", "#B8BDC4", "#2F6FEB"


def comma(value: float, _pos=None) -> str:
    text = f"{value:g}"
    return text.replace(".", ",")


def main() -> None:
    rows = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    steps = [r["update"] for r in rows]
    train = [r["train_loss"] for r in rows]
    smooth = [sum(train[max(0, i - WINDOW + 1):i + 1]) / len(train[max(0, i - WINDOW + 1):i + 1])
              for i in range(len(train))]
    val = json.loads(SUMMARY.read_text(encoding="utf-8"))["latihan"]["val_history"]
    best = min(val, key=lambda v: v["val_loss"])

    plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11})
    fig, ax = plt.subplots(figsize=(14 / 2.54, 7.2 / 2.54), dpi=300)
    ax.plot(steps, train, color=GREY, linewidth=0.8, label="Loss latih per pembaruan")
    ax.plot(steps, smooth, color=INK, linewidth=1.6, label=f"Loss latih, rata-rata {WINDOW} pembaruan")
    ax.plot([v["update"] for v in val], [v["val_loss"] for v in val], color=ACCENT, linewidth=1.2,
            marker="o", markersize=4.5, label="Val loss")
    ax.annotate(f"adapter dipakai\n(pembaruan {best['update']})", xy=(best["update"], best["val_loss"]),
                xytext=(118, 0.03), fontsize=10, color=INK,
                arrowprops={"arrowstyle": "-", "color": INK, "linewidth": 0.8})
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator([0.001, 0.01, 0.1, 0.5]))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(FuncFormatter(comma))
    ax.set_xlim(0, max(steps) + 2)
    ax.set_xlabel("Pembaruan (8 contoh per pembaruan)")
    ax.set_ylabel("Loss (skala log)")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#E3E6EA", linewidth=0.6)
    ax.legend(frameon=False, fontsize=10, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT, dpi=300, facecolor="white")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
