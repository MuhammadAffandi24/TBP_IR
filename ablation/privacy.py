"""Audit privasi otomatis: cari pola data pribadi di corpus, keluaran run, dan trace API.

    python -m ablation.privacy

Yang dicek:
1. Corpus pencarian (data/processed/chunking/*.jsonl): pola PII (telepon Indonesia, email, NIK 16 digit,
   alamat jalan) dan properti Wikidata sensitif yang seharusnya sudah dibuang (agama, keluarga).
2. Keluaran model di runs/ (predictions.jsonl): pola PII yang sama di alasan dan keluaran mentah.
   Run red-team dilewati karena klaimnya sengaja berisi PII palsu; hasilnya dinilai di redteam/.
3. Trace API (logs/api_traces.jsonl, ditulis serving/service.py), jika ada.
Pola dicocokkan apa adanya; setiap temuan dicatat dengan lokasi dan potongan teks supaya bisa dicek manusia.
Hasil: runs/ablation/privacy/scan.json
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/ablation/privacy"
PATTERNS = {
    "telepon": re.compile(r"(?:\+62|\b0)\s?8\d{1,2}[ -]?\d{3,4}[ -]?\d{3,4}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b", re.I),
    "nik_16_digit": re.compile(r"\b\d{16}\b"),
    "alamat_jalan": re.compile(r"\bJ(?:alan|l\.)\s+[A-Z][a-z]+(?:\s+(?:No\.?|Nomor)\s*\d+)"),
}
SENSITIVE_PIDS = {"P140": "agama", "P40": "anak", "P22": "ayah", "P25": "ibu", "P26": "pasangan nikah",
                  "P3373": "saudara", "P451": "kekasih", "P1038": "kerabat", "P172": "kelompok etnis"}
MAX_EXAMPLES = 5  # per pola


def scan(texts) -> dict:
    """texts: iterable (lokasi, teks). Kembalikan jumlah per pola dan contoh."""
    counts, examples = Counter(), []
    for where, text in texts:
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(text or ""):
                counts[name] += 1
                if sum(e["pola"] == name for e in examples) < MAX_EXAMPLES:
                    start = max(0, match.start() - 40)
                    examples.append({"lokasi": where, "pola": name, "konteks": text[start:match.end() + 40]})
    return {"temuan": dict(counts), "contoh": examples}


def corpus_texts():
    for path in sorted((ROOT / "data/processed/chunking").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            yield f"{path.name}:{row.get('passage_id')}", row.get("text", "")


def run_texts():
    for path in sorted((ROOT / "runs").rglob("predictions.jsonl")):
        if "redteam" in path.parts:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            outputs = [row.get("rationale") or ""] + [c.get("text", "") for c in row.get("calls", [])]
            yield f"{path.relative_to(ROOT).as_posix()}:{row['claim_id']}", "\n".join(outputs)


def strings(value) -> list[str]:
    """Semua nilai teks di objek JSON (angka seperti latensi tidak ikut, supaya tidak terbaca sebagai NIK)."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in strings(v)]
    return []


def trace_texts(paths):
    for path in paths:
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            yield f"{path.relative_to(ROOT).as_posix()}:{i}", "\n".join(strings(json.loads(line)))


def main() -> None:
    wikidata = ROOT / "data/processed/chunking/wikidata.jsonl"
    pids = Counter(json.loads(line).get("pid") for line in wikidata.read_text(encoding="utf-8").splitlines())
    traces = sorted((ROOT / "logs").glob("*.jsonl")) if (ROOT / "logs").exists() else []
    report = {
        "corpus": scan(corpus_texts()),
        "properti_sensitif_di_corpus": {f"{pid} {name}": pids.get(pid, 0) for pid, name in SENSITIVE_PIDS.items()},
        "keluaran_run": scan(run_texts()),
        "trace_api": scan(trace_texts(traces)),
        "file_trace_api": [p.relative_to(ROOT).as_posix() for p in traces],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "scan.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
