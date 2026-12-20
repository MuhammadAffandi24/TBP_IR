"""Jalankan satu konfigurasi B pada satu split, lalu simpan hasil dan metriknya.

Contoh:
    python -m evaluation.run_eval --stage b0 --split latihan --seed 1

Hasil: runs/<stage>/<split>/<waktu>_seed<seed>/
    predictions.jsonl  output mentah, label, token, dan latensi per klaim
    metrics.json       ringkasan metrik (split test: dibuat oleh evaluation/score_test.py)
    manifest.json      versi model, prompt, data, kode, dan setelan
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from pipeline.common import LABELS, MODEL_ID, MODEL_REVISION, Claim, GenConfig, HFModel
from pipeline.metrics import evaluate
from pipeline.registry import ABLATIONS, STAGES

ROOT = Path(__file__).resolve().parents[1]

# split -> (file, field label). Label latihan dan dev masih draf dari script, belum dari annotator.
# Split test dijalankan tanpa label; lihat evaluation/score_test.py.
SPLITS = {
    "latihan": (ROOT / "benchmark/claims/latihan_claims.jsonl", "draft_label"),
    "dev": (ROOT / "benchmark/claims/dev_claims.jsonl", "draft_label"),
    "test": (ROOT / "benchmark/test_blind.jsonl", None),
}


def load_split(split: str, limit: int | None) -> tuple[list[Claim], list[dict] | None]:
    """Kembalikan klaim (untuk pipeline) dan gold (untuk metrik) secara terpisah."""
    path, label_field = SPLITS[split]
    if not path.exists():
        sys.exit(f"Split '{split}' belum ada: {path}")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = rows[:limit]
    claims = [Claim(r["claim_id"], r["claim"], r["as_of"]) for r in rows]
    if label_field is None:
        return claims, None
    golds = [{"claim_id": r["claim_id"], "label": r[label_field], "slice": r["slice"], "as_of": r["as_of"]} for r in rows]
    unknown = {g["label"] for g in golds} - set(LABELS)
    if not rows or unknown:
        sys.exit(f"Split '{split}' kosong atau berisi label tidak dikenal: {unknown}")
    return claims, golds


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_commit() -> str | None:
    """None di mesin GPU, karena di sana kode disalin tanpa folder .git."""
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def build_manifest(args: argparse.Namespace, pipeline, config: GenConfig, started: datetime) -> dict:
    data_path, label_field = SPLITS[args.split]
    code = [Path(__file__), *sorted((ROOT / "pipeline").rglob("*.py"))]
    return {
        "stage": args.stage,
        "split": args.split,
        "limit": args.limit,
        "seed": args.seed,
        "started_at": started.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "model": {"id": args.model, "revision": args.revision, "dtype": "bfloat16"},
        "generation": asdict(config),
        "prompt": pipeline.describe(),
        "data": {"file": data_path.relative_to(ROOT).as_posix(), "sha256": sha256_file(data_path),
                 "label_field": label_field},
        "code": {"git_commit": git_commit(),
                 "sha256": {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in code}},
        "environment": {"python": platform.python_version(),
                        **{pkg: version(pkg) for pkg in ("torch", "transformers")}},
    }


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", choices={**STAGES, **ABLATIONS}, required=True)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--limit", type=int, help="hanya N klaim pertama, untuk uji coba")
    parser.add_argument("--top-k", type=int, help="jumlah bukti (mulai B2); hasilnya masuk folder sendiri, mis. b2_k3")
    parser.add_argument("--temperature", type=float, default=GenConfig.temperature)
    parser.add_argument("--model", default=MODEL_ID)
    parser.add_argument("--revision", help="default: revisi terkunci untuk model bawaan")
    args = parser.parse_args()
    if args.revision is None and args.model == MODEL_ID:
        args.revision = MODEL_REVISION
    return args


def main() -> None:
    args = parse_args()
    claims, golds = load_split(args.split, args.limit)
    config = GenConfig(temperature=args.temperature)
    options = {} if args.top_k is None else {"top_k": args.top_k}
    pipeline = {**STAGES, **ABLATIONS}[args.stage](HFModel(config, args.model, args.revision), **options)
    name = args.stage if args.top_k is None else f"{args.stage}_k{args.top_k}"

    started = datetime.now(timezone.utc)
    run_dir = ROOT / "runs" / name / args.split / f"{started:%Y%m%dT%H%M%SZ}_seed{args.seed}"
    run_dir.mkdir(parents=True)

    predictions = []
    with (run_dir / "predictions.jsonl").open("w", encoding="utf-8") as out:
        for i, claim in enumerate(claims, 1):
            gold = golds[i - 1]["label"] if golds else None
            prediction = pipeline.predict(claim, args.seed)
            predictions.append(prediction)
            row = {**asdict(prediction), "claim": claim.text, "as_of": claim.as_of, "gold": gold}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            print(f"[{i}/{len(claims)}] {claim.claim_id} gold={gold} pred={prediction.label}")

    write_json(run_dir / "manifest.json", build_manifest(args, pipeline, config, started))
    if golds is None:
        print(f"\nHasil: {run_dir.relative_to(ROOT).as_posix()} (skor: python -m evaluation.score_test score)")
        return
    metrics = evaluate(golds, predictions)
    write_json(run_dir / "metrics.json", metrics)
    print(f"\nMacro-F1 {metrics['macro_f1']:.3f} | akurasi {metrics['accuracy']:.3f} | "
          f"tidak terbaca {metrics['invalid_rate']:.1%} | format salah {metrics['format_error_rate']:.1%} | {metrics['latency_mean_s']:.2f} s/klaim")
    print(f"Hasil: {run_dir.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
