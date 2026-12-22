"""Uji statistik untuk perbandingan utama B0-B5 di satu split, dengan koreksi Holm.

    python -m evaluation.stats_report --split test

Keluarga perbandingan ditetapkan sebelum melihat hasil: tiap B dibanding induknya
(B1-B0, B2-B1, B3-B2, B4-B3, B5-B4), plus B5-B0 sebagai efek keseluruhan.
Koreksi Holm (1979): urutkan p dari kecil ke besar; p ke-i (dari m) dikalikan (m - i + 1),
lalu dibuat tidak turun. Perbandingan "signifikan" jika p terkoreksi < 0,05.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluation.compare_runs import RUNS, bootstrap_difference, load_runs, randomization_test

FAMILY = [("b0", "b1"), ("b1", "b2"), ("b2", "b3"), ("b3", "b4"), ("b4", "b5"), ("b5", "b6"), ("b0", "b5")]


def holm(p_values: list[float]) -> list[float]:
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted, running = [0.0] * len(p_values), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", default="test")
    parser.add_argument("--runs", type=Path, default=RUNS,
                        help="folder run pengganti, mis. runs/fix_tanggal; stage yang tidak ada di sana diambil dari runs/")
    args = parser.parse_args()

    def folder(stage: str) -> Path:
        return args.runs if (args.runs / stage / args.split).exists() else RUNS

    available = {stage for pair in FAMILY for stage in pair if (folder(stage) / stage / args.split).exists()}
    groups = {stage: load_runs(stage, args.split, folder(stage)) for stage in sorted(available)}
    family = [pair for pair in FAMILY if set(pair) <= available]
    rows = []
    for base, other in family:
        observed, p_value = randomization_test(groups[base], groups[other])
        low, high = bootstrap_difference(groups[base], groups[other])
        rows.append({"comparison": f"{other} - {base}", "difference": observed, "ci95": [low, high], "p": p_value})
    for row, adjusted in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = adjusted
        row["significant"] = adjusted < 0.05

    print(f"{args.split}: macro-F1, {len(rows)} perbandingan, koreksi Holm")
    print(f"{'':<10}{'selisih':>9}{'selang 95%':>22}{'p':>9}{'p Holm':>9}")
    for r in rows:
        low, high = r["ci95"]
        mark = " *" if r["significant"] else ""
        print(f"{r['comparison']:<10}{r['difference']:>+9.3f}{f'{low:+.3f} s.d. {high:+.3f}':>22}"
              f"{r['p']:>9.4f}{r['p_holm']:>9.4f}{mark}")
    out = args.runs / "stats"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.split}.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
