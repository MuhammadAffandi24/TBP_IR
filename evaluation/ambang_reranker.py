"""Sensitivitas ambang skor reranker untuk cari ulang di B4 (hanya data dev).

    python -m evaluation.ambang_reranker

Skor = logit bge-reranker-v2-m3 tertinggi di antara 3 bukti B3 (dev, seed 1). Klaim dengan skor di bawah ambang
memicu cari ulang. Dihitung: berapa klaim NEE dan klaim berbukti yang memicu cari ulang, AUC, dan indeks Youden
J = (NEE tertangkap / NEE) - (berbukti ikut / berbukti). Ambang 4,0 dipilih sebelum test dengan aturan "semua klaim
NEE di bawah ambang"; Youden dihitung sesudahnya sebagai pembanding aturan itu.
Hasil: runs/stats/ambang_reranker_dev.json
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/b3/dev"
OUT = ROOT / "runs/stats/ambang_reranker_dev.json"
GRID = [x / 2 for x in range(0, 17)]  # 0,0 sampai 8,0


def top_scores() -> tuple[Path, list[float], list[float]]:
    folder = sorted(RUN.glob("*_seed1"))[0]
    nee, berbukti = [], []
    for line in (folder / "predictions.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        score = max(e["score"] for e in row["evidence"])
        (nee if row["gold"] == "NOT_ENOUGH_EVIDENCE" else berbukti).append(score)
    return folder, nee, berbukti


def at(threshold: float, nee: list[float], berbukti: list[float]) -> dict:
    caught = sum(s < threshold for s in nee)
    extra = sum(s < threshold for s in berbukti)
    return {"ambang": threshold, "nee_tertangkap": caught, "berbukti_ikut": extra,
            "youden_j": caught / len(nee) - extra / len(berbukti)}


def main() -> None:
    folder, nee, berbukti = top_scores()
    auc = sum((a < b) + 0.5 * (a == b) for a in nee for b in berbukti) / (len(nee) * len(berbukti))
    cuts = sorted(set(nee + berbukti))
    cuts = [(a + b) / 2 for a, b in zip(cuts, cuts[1:])]
    best = max((at(t, nee, berbukti) for t in cuts), key=lambda r: r["youden_j"])
    result = {"sumber": str(folder.relative_to(ROOT)).replace("\\", "/"), "n_nee": len(nee), "n_berbukti": len(berbukti),
              "auc": auc, "skor_nee_tertinggi": max(nee), "youden_terbaik": best, "dipakai": at(4.0, nee, berbukti),
              "grid": [at(t, nee, berbukti) for t in GRID]}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"AUC {auc:.3f}, skor NEE tertinggi {max(nee):.2f}, Youden terbaik J {best['youden_j']:.3f} "
          f"di {best['ambang']:.2f}")
    for r in result["grid"]:
        print(f"  {r['ambang']:>4}: NEE {r['nee_tertangkap']}/{len(nee)}, berbukti {r['berbukti_ikut']}/{len(berbukti)}, "
              f"J {r['youden_j']:.3f}")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
