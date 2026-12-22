#!/usr/bin/env python3
"""
BolaCek - data latih LoRA (B5): klaim data_train/claims.jsonl dipasangkan dengan bukti dan jawaban verifier B4.

    python -m data_prep.bolacek_lora_data      (butuh GPU kecil dan qdrant-client)

Bukti dicari di corpus data latih (200 subjek baru, terpisah dari corpus utama) dengan pencarian B3
memakai kalimat klaim. B4 memakai query dari planner; selisih ini dicatat sebagai batasan.

- SUPPORTED/REFUTED: potongan asal klaim wajib ada di 3 bukti. Jawaban (kutipan, nilai, label, alasan)
  dibuat dari potongan asal, bukan oleh LLM, dan lolos cek kode yang sama dengan B4.
- NOT_ENOUGH_EVIDENCE asli (klub tidak pernah disebut, subjek belum ada): bukti hasil pencarian apa adanya.
- NOT_ENOUGH_EVIDENCE buatan: sebagian klaim SUPPORTED berlebih dipakai lagi tanpa bukti kuncinya.
  Semua potongan yang memuat nilai jawaban dibuang, supaya labelnya memang tidak bisa dijawab.

Output: data_train/lora_v1.jsonl (+ ringkasan di data_train/lora_v1_stats.json). Pembagian train/val per subjek.
"""

from __future__ import annotations

import collections
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from data_prep.bolacek_claims import fmt_date  # noqa: E402
from pipeline.b3.fields import with_indonesian_fields  # noqa: E402
from pipeline.b3.hybrid import HybridRetriever, Reranker, sparse_document, tokenize  # noqa: E402
from pipeline.b4.b4 import B4Lama, normalize, written_in  # noqa: E402
from pipeline.common import Claim  # noqa: E402
from pipeline.retrieval import Embedder  # noqa: E402

HOME = ROOT / "data_train"
CHUNKS = HOME / "data/processed/chunking"
OUT = HOME / "lora_v1.jsonl"
SEED = 20261220
TOP_K = 3
PER_LABEL = 500       # target per label
VAL_SHARE = 0.1       # bagian subjek untuk validasi
KEEP = ("passage_id", "source", "valid_from", "text")  # yang dibaca prompt


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_collection(client, embedder) -> tuple[str, dict[str, dict]]:
    """Koleksi dengan bentuk sama seperti bolacek_fixed_hybrid_fields, dari corpus data latih."""
    from qdrant_client import models

    passages = [p for name in ("wikipedia_fixed", "wikipedia_infobox", "wikidata")
                for p in read_jsonl(CHUNKS / f"{name}.jsonl")]
    for p in passages:
        p["valid_to"] = p.get("valid_to") or None
        p["search_text"] = with_indonesian_fields(p["text"])
    vectors = []
    for start in range(0, len(passages), 32):
        vectors += embedder.encode([p["search_text"] for p in passages[start:start + 32]], prefix="passage: ")
    average = sum(len(tokenize(p["search_text"])) for p in passages) / len(passages)
    name = "lora_train"
    client.create_collection(
        name, vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.DOT),
        sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)})
    for key in ("valid_from", "valid_to"):
        client.create_payload_index(name, key, models.PayloadSchemaType.DATETIME)
    points = []
    for i, (p, vector) in enumerate(zip(passages, vectors)):
        sparse = sparse_document(p["search_text"], average)
        points.append(models.PointStruct(id=i, payload=p, vector={
            "": list(map(float, vector)), "bm25": models.SparseVector(indices=list(sparse), values=list(sparse.values()))}))
    for start in range(0, len(points), 256):
        client.upsert(name, points[start:start + 256])
    print(f"[OK] {len(passages)} potongan data latih di-index")
    return name, {p["passage_id"]: p for p in passages}


# ---------------------------------------------------------------- jawaban dari potongan asal

def segments(text: str) -> list[str]:
    """Infobox: pasangan "kolom: nilai". Teks lain: kalimat."""
    if "(infobox)." in text:
        return [s.strip() for s in text.split(";")]
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", text) if s.strip()]


def evidence_values(claim: dict) -> list[str]:
    """Nilai menurut bukti, dari kolom `basis` buatan template (bagian setelah tanda = terakhir)."""
    basis = claim["basis"]
    if claim["kind"] == "multi_hop":
        first = re.search(r"currentclub = ([^;]+)", basis)[1]
        second = re.search(r"(?:dilatih oleh|bermarkas di) (.+)$", basis)[1]
        return [first.strip(), second.strip()]
    value = re.split(r"[;,(]| bukan ", basis.rsplit("= ", 1)[1])[0].strip()
    return [value]


def claim_value(claim: dict) -> str:
    """Nilai yang disebut kalimat klaim."""
    text = claim["claim"].rstrip(".")
    named = [e for e in claim["entities"][1:] if normalize(e) and normalize(e) in normalize(text)]
    if named:
        return max(named, key=lambda e: normalize(text).rfind(normalize(e)))
    return re.search(r"(?:adalah|pada tahun|lahir pada|lahir di|untuk) (.+)$", text)[1]


def find(value: str, passages: list[dict], origin: list[str], key: str | None) -> tuple[str, str] | None:
    """Bagian potongan yang memuat nilai, dalam beberapa bentuk penulisan (tanggal ISO, tahun saja).

    Urutan pencarian: potongan asal klaim dulu, dan di dalamnya kolom infobox yang disebut `basis`
    (misalnya currentclub), supaya kutipan tidak diambil dari riwayat lama yang kebetulan memuat nama sama.
    """
    forms = [value]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        forms += [fmt_date(value), value[:4]]
    ordered = sorted(passages, key=lambda p: p["passage_id"] not in origin)
    candidates = [(p, segment) for p in ordered for segment in segments(p["text"])]
    if key:
        candidates.sort(key=lambda ps: not ps[1].startswith(f"{key}:"))  # sort stabil: urutan asal tetap
    for form in forms:
        for _, segment in candidates:
            if normalize(form) and normalize(form) in normalize(segment):
                return segment, form
    return None


def make_target(claim: dict, label: str, passages: list[dict]) -> dict | None:
    value = claim_value(claim)
    if label == "NOT_ENOUGH_EVIDENCE":
        return {"kutipan": "", "bukti": [], "nilai_bukti": "", "nilai_klaim": value, "label": label,
                "alasan": f"Bukti tidak menyebut {value} untuk klaim ini pada tanggal acuan."}
    keys = re.findall(r"(\w+) = ", claim["basis"])
    found = [find(v, passages, claim["origin_passages"], keys[-1] if keys and i == 0 else None)
             for i, v in enumerate(evidence_values(claim))]
    if not all(found):
        return None
    quote = " ... ".join(segment for segment, _ in found)
    shown = found[-1][1]
    cited = sorted({n for n, p in enumerate(passages, 1) for segment, _ in found if segment in p["text"]})
    if label == "SUPPORTED":
        reason = f"Bukti menyebut {shown}, sesuai dengan klaim."
    else:
        reason = f"Bukti menyebut {shown}, bukan {value}."
    target = {"kutipan": quote, "bukti": cited, "nilai_bukti": shown, "nilai_klaim": value, "label": label,
              "alasan": reason}
    data = Claim(claim["claim_id"], claim["claim"], claim["as_of"])
    return None if B4Lama.check_answer(target, data, passages) else target  # harus lolos cek yang sama dengan B4


# ---------------------------------------------------------------- utama

def main() -> None:
    from qdrant_client import QdrantClient

    rng = random.Random(SEED)
    claims = read_jsonl(HOME / "claims.jsonl")
    embedder = Embedder()
    client = QdrantClient(":memory:")
    name, by_id = build_collection(client, embedder)
    retriever = HybridRetriever(name, client, embedder, Reranker())

    # Klaim SUPPORTED berlebih menjadi bahan NEE buatan, sebanding per jenis.
    supported = [c for c in claims if c["draft_label"] == "SUPPORTED"]
    rng.shuffle(supported)
    n_nee = sum(c["draft_label"] == "NOT_ENOUGH_EVIDENCE" for c in claims)
    reuse = {c["claim_id"] for c in supported[:max(0, min(len(supported) - PER_LABEL, PER_LABEL - n_nee))]}

    rows, dropped = [], collections.Counter()
    for i, c in enumerate(claims, 1):
        label, variant = c["draft_label"], "asli"
        found = retriever.search(c["claim"], c["as_of"], 20)
        if c["claim_id"] in reuse:
            label, variant = "NOT_ENOUGH_EVIDENCE", "bukti_kunci_dibuang"
            values = evidence_values(c)
            passages = [p for p in found if p["passage_id"] not in c["origin_passages"]
                        and not any(written_in(v, [p["text"]]) or (re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)
                                    and written_in(fmt_date(v), [p["text"]])) for v in values)][:TOP_K]
        elif label == "NOT_ENOUGH_EVIDENCE":
            passages = found[:TOP_K]
        else:
            origin = [by_id[pid] for pid in c["origin_passages"] if pid in by_id]
            if len(origin) != len(c["origin_passages"]):
                dropped["potongan asal tidak ada"] += 1
                continue
            others = [p for p in found if p["passage_id"] not in c["origin_passages"]]
            passages = origin + others[:TOP_K - len(origin)]
            rng.shuffle(passages)  # supaya bukti kunci tidak selalu nomor 1
        passages = [{k: p[k] for k in KEEP} for p in passages]
        target = make_target(c, label, passages)
        if target is None:
            dropped[f"jawaban tidak lolos cek ({c['kind']})"] += 1
            continue
        rows.append({"claim_id": c["claim_id"], "claim": c["claim"], "as_of": c["as_of"], "subject": c["subject"],
                     "kind": c["kind"], "label": label, "variant": variant, "evidence": passages, "target": target})
        if i % 200 == 0:
            print(f"  {i}/{len(claims)}", flush=True)

    # Seimbangkan: paling banyak PER_LABEL per label.
    by_label = collections.defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(r)
    rows = [r for label_rows in by_label.values() for r in rng.sample(label_rows, min(PER_LABEL, len(label_rows)))]
    subjects = sorted({r["subject"] for r in rows})
    val = set(rng.sample(subjects, round(len(subjects) * VAL_SHARE)))
    for r in rows:
        r["split"] = "val" if r["subject"] in val else "train"
    rng.shuffle(rows)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    stats = {
        "rows": len(rows),
        "split": collections.Counter(r["split"] for r in rows),
        "label": {s: collections.Counter(r["label"] for r in rows if r["split"] == s) for s in ("train", "val")},
        "kind_label": collections.Counter(f"{r['kind']}/{r['label']}/{r['variant']}" for r in rows),
        "dropped": dropped,
    }
    (HOME / "lora_v1_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


def retarget() -> None:
    """Buat ulang jawaban dari bukti yang sudah tersimpan, tanpa mencari ulang."""
    claims = {c["claim_id"]: c for c in read_jsonl(HOME / "claims.jsonl")}
    rows, changed = read_jsonl(OUT), 0
    for r in rows:
        target = make_target(claims[r["claim_id"]], r["label"], r["evidence"])
        if target is None:
            raise SystemExit(f"{r['claim_id']}: jawaban tidak lolos cek")
        changed += target != r["target"]
        r["target"] = target
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"[OK] {changed} dari {len(rows)} jawaban berubah")


if __name__ == "__main__":
    retarget() if sys.argv[1:] == ["retarget"] else main()
