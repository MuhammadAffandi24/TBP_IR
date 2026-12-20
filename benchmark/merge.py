#!/usr/bin/env python3
"""
BolaCek - Gabungkan anotasi B dan C menjadi test set final, lalu kunci.

Perintah:
  python benchmark/merge.py build    -> annotations/, disagreement_log.csv, test.jsonl, qrels/, manifest.json
  python benchmark/merge.py verify   -> cek SHA-256 semua file terhadap manifest.json

Aturan penggabungan: benchmark/README.md bagian 2.1 dan 6.3.
Keputusan manusia (adjudikasi) dibaca dari adjudication.json; script tidak memutuskan sendiri
dan berhenti jika ada perbedaan yang belum diputuskan.
`build` menolak menimpa test set yang sudah terkunci, kecuali dengan --force.
"""

import argparse
import collections
import csv
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "benchmark"
CHUNKS = ROOT / "data" / "processed" / "chunking"
INDEX = ROOT / "data" / "index_chunking"
SHEETS = {"B": BENCH / "untuk_annotator/annotator_B_Affan/lembar_B.xlsx",
          "C": BENCH / "untuk_annotator/annotator_C_Tio/lembar_C.xlsx"}
TEST_CLAIMS = BENCH / "claims" / "test_claims.jsonl"
POOLS = BENCH / "claims" / "pools.jsonl"
ADJUDICATION = BENCH / "adjudication.json"
GUIDELINE = BENCH / "annotation_guideline.md"
MANIFEST = BENCH / "manifest.json"
LABELS = ("SUPPORTED", "REFUTED", "NOT_ENOUGH_EVIDENCE")
NEE = "NOT_ENOUGH_EVIDENCE"
STANCE_OF = {"SUPPORTED": "for", "REFUTED": "against"}
VARIANTS = ("fixed", "heading", "hierarchical")
MIN_PARTIAL = 0.5  # bagian kutipan (dalam karakter) yang harus ada agar potongan terpotong bernilai 1


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_jsonl(path, rows):
    write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def sha256(path):
    """Hash file; untuk file teks akhir baris disamakan ke LF agar tahan konversi git di Windows."""
    data = path.read_bytes()
    if path.suffix != ".xlsx":
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def norm(text):
    """Huruf kecil, tanpa spasi dan tanda baca. Perlu karena sel tabel sering menempel ("BatolaAsisten")."""
    return re.sub(r"[\W_]+", "", text.lower())


def contains(quote, text):
    return norm(quote) in norm(text)


def contains_part(quote, text):
    """Kutipan terpotong di batas chunk: awal kutipan di akhir teks, atau sebaliknya."""
    q = norm(quote)
    bodies = [norm(text), norm(text.partition("\n")[2])]  # baris pertama chunk = judul
    need = max(15, int(len(q) * MIN_PARTIAL + 0.999))
    return any(b.endswith(q[:n]) or b.startswith(q[-n:]) for b in bodies if b for n in range(need, len(q)))


# ------------------------------------------------------------------ baca lembar
def read_sheet(who, claims, pools, passages):
    rows = list(load_workbook(SHEETS[who], read_only=True)["lembar"].iter_rows(values_only=True))
    head = rows[2]
    by_claim = collections.OrderedDict()
    for r in rows[3:]:
        if r[0]:
            by_claim.setdefault(r[0], []).append(dict(zip(head, r)))
    if list(by_claim) != [c["claim_id"] for c in claims]:
        sys.exit(f"[!] Lembar {who}: daftar klaim tidak sama dengan test_claims.jsonl")
    out = []
    for c in claims:
        cid, g = c["claim_id"], by_claim[c["claim_id"]]
        first, pool = g[0], pools[cid]
        if first["klaim"] != c["claim"] or first["as_of"] != c["as_of"] or len(g) != len(pool):
            sys.exit(f"[!] Lembar {who} {cid}: klaim/as_of/jumlah potongan berubah")
        if first["label"] not in LABELS or first["konflik"] not in ("ya", "tidak"):
            sys.exit(f"[!] Lembar {who} {cid}: label atau konflik kosong/tidak valid")
        judgments = []
        for i, (r, pid) in enumerate(zip(g, pool), 1):
            if r["potongan_id"] != f"P{i}" or r["teks_potongan"] != passages[pid]["text"]:
                sys.exit(f"[!] Lembar {who} {cid} P{i}: isi potongan berubah")
            rel, stance = int(r["relevance"]), r["stance"] or None
            if rel not in (0, 1, 2) or (rel > 0) != (stance in ("for", "against")):
                sys.exit(f"[!] Lembar {who} {cid} P{i}: relevance/stance tidak valid")
            judgments.append({"potongan_id": f"P{i}", "passage_id": pid, "relevance": rel,
                              "stance": stance, "note": r["catatan"] or ""})
        out.append({
            "claim_id": cid, "annotator": who, "label": first["label"], "conflict": first["konflik"] == "ya",
            "quotes": [q.strip() for q in (first["kutipan_bukti"] or "").split("||") if q.strip()],
            "decomposition": [dict(zip(("claim", "label"), (x.strip() for x in line.split("→"))))
                              for line in (first["dekomposisi"] or "").splitlines() if line.strip()],
            "judgments": judgments,
        })
    return out


# ------------------------------------------------------------------ agreement
def kappa(x, y, weight=lambda a, b: float(a != b)):
    n, cx, cy = len(x), collections.Counter(x), collections.Counter(y)
    observed = sum(weight(a, b) for a, b in zip(x, y)) / n
    expected = sum(cx[a] * cy[b] * weight(a, b) for a in cx for b in cy) / n ** 2
    return round(1 - observed / expected, 4)


def agreement(B, C):
    lb, lc = [a["label"] for a in B], [a["label"] for a in C]
    rb = [j["relevance"] for a in B for j in a["judgments"]]
    rc = [j["relevance"] for a in C for j in a["judgments"]]
    same = lambda x, y: sum(a == b for a, b in zip(x, y))
    return {
        "note": "Dihitung dari anotasi asli, sebelum adjudikasi.",
        "label": {"n": len(lb), "agreed": same(lb, lc), "cohen_kappa": kappa(lb, lc)},
        "relevance": {"n": len(rb), "agreed": same(rb, rc), "cohen_kappa": kappa(rb, rc),
                      "weighted_kappa_quadratic": kappa(rb, rc, lambda a, b: float((a - b) ** 2))},
        "conflict": {"n": len(B), "agreed": same([a["conflict"] for a in B], [a["conflict"] for a in C])},
    }


# ------------------------------------------------------------------ gabung
def merge_claim(claim, b, c, adj, passages, log, warnings):
    cid = claim["claim_id"]
    notes = {w: " | ".join(f"{j['potongan_id']}: {j['note']}" for j in a["judgments"] if j["note"])
             for w, a in (("B", b), ("C", c))}

    def log_row(kind, result, final, reason):
        log.append([cid, b["label"], c["label"], kind, notes["B"], notes["C"], result, final, reason,
                    adj["decided_by"]])

    agreed = b["label"] == c["label"] and b["conflict"] == c["conflict"]
    if agreed:
        label, conflict = b["label"], b["conflict"]
    else:
        d = adj["labels"].get(cid) or sys.exit(f"[!] {cid}: label/konflik beda, belum ada di adjudication.json")
        label, conflict = d["label"], d["conflict"]
        kind = "label + konflik" if b["conflict"] != c["conflict"] else "label"
        log_row(kind, f"{label}, konflik {'ya' if conflict else 'tidak'}", label, d["reason"])

    # Kutipan: cari potongan pool yang memuatnya dan dinilai relevan oleh salah satu annotator.
    evidence = {}
    for q in dict.fromkeys(b["quotes"] + c["quotes"]):
        hits = [(jb, jc) for jb, jc in zip(b["judgments"], c["judgments"])
                if contains(q, passages[jb["passage_id"]]["text"]) and max(jb["relevance"], jc["relevance"]) > 0]
        if not hits:
            sys.exit(f"[!] {cid}: kutipan tidak ditemukan di potongan relevan: {q}")
        for jb, jc in hits:
            stance = jb["stance"] or jc["stance"]
            if not agreed and stance != STANCE_OF.get(label):
                continue  # README 2.1: hanya kutipan yang sesuai label final
            p = passages[jb["passage_id"]]
            evidence[(p["doc_id"], norm(q))] = {
                "source": p["source"], "doc_id": p["doc_id"], "quote": q, "stance": stance}

    judgments = []
    for jb, jc in zip(b["judgments"], c["judgments"]):
        pid, rb, rc = jb["passage_id"], jb["relevance"], jc["relevance"]
        stances = {s for s in (jb["stance"], jc["stance"]) if s}
        if len(stances) > 1:
            if max(rb, rc) == 2:
                sys.exit(f"[!] {cid} {jb['potongan_id']}: stance B dan C berlawanan, perlu adjudikasi")
            # Potongan pendukung (relevance 1) saja: tidak memengaruhi label, jadi stance dikosongkan.
            log.append([cid, b["label"], c["label"], f"stance {jb['potongan_id']} (B={jb['stance']}, C={jc['stance']})",
                        notes["B"], notes["C"], "belum dibahas; stance dikosongkan", label,
                        "Relevance 1, tidak memengaruhi label maupun qrels.", "aturan script"])
            stances = set()
        stance = stances.pop() if stances else None
        if rb == rc:
            rel = rb
        elif abs(rb - rc) == 2:
            key = f"{cid}/{jb['potongan_id']}"
            d = adj["relevance"].get(key) or sys.exit(f"[!] {key}: relevance 2 vs 0, belum ada di adjudication.json")
            rel, stance = d["relevance"], d["stance"]
            log_row(f"relevance {jb['potongan_id']} (B={rb}, C={rc})", f"{jb['potongan_id']} = {rel}", label, d["reason"])
        else:
            p = passages[pid]
            quoted = any(e["doc_id"] == p["doc_id"] and contains(e["quote"], p["text"]) for e in evidence.values())
            rel = 2 if quoted else min(rb, rc)
        judgments.append({"passage_id": pid, "relevance": rel, "stance": stance if rel else None})

    # Kutipan dari potongan yang akhirnya dinilai 0 (mis. vandalisme) tidak boleh jadi bukti.
    keep = [e for e in evidence.values()
            if any(j["relevance"] > 0 and passages[j["passage_id"]]["doc_id"] == e["doc_id"]
                   and contains(e["quote"], passages[j["passage_id"]]["text"]) for j in judgments)]
    if len(keep) < len(evidence):
        warnings.append(f"{cid}: {len(evidence) - len(keep)} kutipan dibuang karena potongannya bernilai 0")
    if label != NEE and not any(e["stance"] == STANCE_OF[label] for e in keep):
        sys.exit(f"[!] {cid}: label {label} tanpa kutipan yang sesuai")
    if label != NEE and not any(j["relevance"] == 2 for j in judgments):
        warnings.append(f"{cid}: {label} tanpa potongan bernilai 2")

    sub = [[x["label"] for x in a["decomposition"]] for a in (b, c)]
    if agreed and sub[0] != sub[1]:
        sys.exit(f"[!] {cid}: label sub-klaim B dan C beda, perlu adjudikasi")
    decomposition = b["decomposition"]  # isi sama; kalimat B dipakai karena bisa dibaca berdiri sendiri

    return {
        "claim_id": cid, "claim": claim["claim"], "as_of": claim["as_of"], "label": label,
        "slice": claim["slice"], "kind": claim["kind"], "subject": claim["subject"],
        "entity_type": claim["entity_type"], "entities": claim["entities"],
        "decomposition": decomposition, "evidence": keep, "pool_judgments": judgments,
        "conflict": conflict, "answerable": label != NEE or conflict, "origin": claim["origin"],
        "draft_label": claim["draft_label"],
        "annotation": {"annotators": ["B", "C"], "label_B": b["label"], "label_C": c["label"],
                       "conflict_B": b["conflict"], "conflict_C": c["conflict"],
                       "agreed": agreed, "adjudicated": not agreed},
        "guideline_version": "v0.2" if agreed else "v0.2, adjudikasi v0.3",
    }


# ------------------------------------------------------------------ qrels
def build_qrels(test, all_passages):
    """Format TREC. Dasar: kutipan + dokumen (README 6.3), berlaku untuk semua varian chunking."""
    files, stats = {}, {}
    for variant in VARIANTS:
        ids = json.loads((INDEX / variant / "passage_ids.json").read_text(encoding="utf-8"))
        by_doc = collections.defaultdict(list)
        for pid in ids:
            by_doc[all_passages[pid]["doc_id"]].append(all_passages[pid])
        lines, missing, no_full, per_level = [], [], [], collections.Counter()
        for t in test:
            if not t["answerable"]:
                continue
            rel = {}
            for e in t["evidence"]:
                found = False
                for p in by_doc[e["doc_id"]]:
                    value = 2 if contains(e["quote"], p["text"]) else 1 if contains_part(e["quote"], p["text"]) else 0
                    if value:
                        found = True
                        rel[p["passage_id"]] = max(value, rel.get(p["passage_id"], 0))
                if not found:
                    missing.append([t["claim_id"], e["doc_id"], e["quote"]])
            if 2 not in rel.values():
                no_full.append(t["claim_id"])
            per_level.update(rel.values())
            lines += [f"{t['claim_id']}\t0\t{pid}\t{v}" for pid, v in sorted(rel.items())]
        files[f"{variant}_test.tsv"] = "\n".join(lines) + "\n"
        stats[variant] = {"passages_in_index": len(ids), "relevant_2": per_level[2], "relevant_1": per_level[1],
                          "claims_without_relevant_2": no_full, "quotes_not_found": missing}
    pool = [f"{t['claim_id']}\t0\t{j['passage_id']}\t{j['relevance']}" for t in test if t["answerable"]
            for j in t["pool_judgments"]]
    files["heading_pool_test.tsv"] = "\n".join(pool) + "\n"
    files["unanswerable_test.txt"] = "".join(t["claim_id"] + "\n" for t in test if not t["answerable"])
    return files, stats


# ------------------------------------------------------------------ perintah
def step_build(args):
    if MANIFEST.exists() and not args.force:
        sys.exit("[!] Test set sudah terkunci (manifest.json ada). Pakai --force hanya jika memang membuat versi baru.")
    claims = read_jsonl(TEST_CLAIMS)
    pools = {p["claim_id"]: p["passages"] for p in read_jsonl(POOLS)}
    adj = json.loads(ADJUDICATION.read_text(encoding="utf-8"))
    passages = {r["passage_id"]: r for name in ("wikipedia_heading", "wikipedia_infobox", "wikidata",
                                                "wikipedia_fixed", "wikipedia_hierarchical")
                for r in read_jsonl(CHUNKS / f"{name}.jsonl")}
    for c in claims:
        for pid in pools[c["claim_id"]]:
            if passages[pid]["valid_from"][:10] > c["as_of"]:
                sys.exit(f"[!] {c['claim_id']}: {pid} berasal dari setelah as_of")

    B, C = (read_sheet(w, claims, pools, passages) for w in ("B", "C"))
    log, warnings = [], []
    test = [merge_claim(cl, b, c, adj, passages, log, warnings) for cl, b, c in zip(claims, B, C)]
    unused = set(adj["labels"]) - {t["claim_id"] for t in test if t["annotation"]["adjudicated"]}
    if unused:
        sys.exit(f"[!] adjudication.json memuat klaim yang tidak berbeda: {unused}")
    qrels, qstats = build_qrels(test, passages)

    write_jsonl(BENCH / "annotations" / "B.jsonl", B)
    write_jsonl(BENCH / "annotations" / "C.jsonl", C)
    with open(BENCH / "disagreement_log.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["claim_id", "label_B", "label_C", "jenis_beda", "catatan_B", "catatan_C",
                    "hasil_diskusi_BC", "label_final", "alasan", "diputuskan_oleh"])
        w.writerows(log)
    write_jsonl(BENCH / "test.jsonl", test)
    for name, text in qrels.items():
        write_text(BENCH / "qrels" / name, text)

    count = lambda key: dict(collections.Counter(key(t) for t in test))
    by_slice = collections.defaultdict(collections.Counter)
    for t in test:
        for s in t["slice"]:
            by_slice[s][t["label"]] += 1
    outputs = [BENCH / "test.jsonl", BENCH / "disagreement_log.csv", BENCH / "annotations/B.jsonl",
               BENCH / "annotations/C.jsonl", *(BENCH / "qrels" / n for n in qrels)]
    inputs = [TEST_CLAIMS, POOLS, ADJUDICATION, GUIDELINE, *SHEETS.values(), Path(__file__).resolve(),
              ROOT / "data/manifests/corpus_v2_manifest.json"]
    manifest = {
        "version": "test-v1.0", "locked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "guideline_version": {"annotation": "v0.2", "adjudication": "v0.3"},
        "counts": {"claims": len(test), "label": count(lambda t: t["label"]),
                   "slice": {s: dict(c) for s, c in sorted(by_slice.items())},
                   "entity_type": count(lambda t: t["entity_type"]),
                   "conflict_true": sum(t["conflict"] for t in test),
                   "answerable": sum(t["answerable"] for t in test),
                   "adjudicated_labels": sum(t["annotation"]["adjudicated"] for t in test),
                   "draft_label_equals_final": sum(t["draft_label"] == t["label"] for t in test)},
        "agreement": agreement(B, C), "qrels": qstats, "warnings": warnings,
        "sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in outputs},
        "inputs_sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in inputs},
    }
    write_text(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in ("counts", "agreement", "qrels", "warnings")}, ensure_ascii=False, indent=1))


def step_verify(args):
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    bad = [p for group in ("sha256", "inputs_sha256") for p, h in m[group].items()
           if not (ROOT / p).exists() or sha256(ROOT / p) != h]
    if bad:
        sys.exit("[!] Berubah sejak dikunci: " + ", ".join(bad))
    print(f"[OK] {m['version']}: {len(m['sha256'])} file hasil dan {len(m['inputs_sha256'])} file masukan cocok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["build", "verify"])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    {"build": step_build, "verify": step_verify}[a.step](a)
