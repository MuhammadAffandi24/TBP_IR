#!/usr/bin/env python3
"""
BolaCek - Corpus v2: Wikipedia (v1, tidak diubah) + Wikidata
============================================================

Input : data/raw/wikidata/snapshots.jsonl (hasil data_prep/bolacek_wikidata.py fetch)
        data/processed/passages.jsonl     (corpus v1, hanya dibaca)

Perintah:
  ptypes     -> ambil datatype properti + label satuan (untuk membuang ID eksternal)
  clean      -> pisahkan revisi bertag mw-reverted (kandidat vandal), buang item kosong
  validity   -> valid_from / valid_to / exact_valid_to tiap dokumen Wikidata
  verbalize  -> statement -> kalimat Indonesia -> passage (+ tabel statements.csv)
  merge      -> gabung passage v1 (source=wikipedia) + Wikidata -> data/processed/v2/
  register   -> source register Wikidata
  index      -> BM25 + dense (model sama dengan v1) -> data/index_v2/
  manifest   -> SHA-256 semua file v2
  all        -> semua langkah di atas berurutan

Corpus v1 (data/processed/*.jsonl, data/index/) TIDAK disentuh.
"""

import argparse
import csv
import json
import pickle
import re
import sys
import time
from collections import Counter, defaultdict

from bolacek_corpus import (ROOT, MANI, PROC, DATA, PASSAGES as V1_PASSAGES, EMBED_MODEL,
                            read_jsonl, write_jsonl, now_iso, sha256_text, sha256_file,
                            _tokenize, _try_faiss)
from bolacek_wikidata import (WD_API, WD_RAW, WD_SNAPSHOTS, WD_LABELS, LICENSE as WD_LICENSE,
                              api_get, SLEEP)

WD_PROC = PROC / "wikidata"
V2_PROC = PROC / "v2"
IDX2 = DATA / "index_v2"
for d in (WD_PROC, V2_PROC, IDX2):
    d.mkdir(parents=True, exist_ok=True)

PTYPES = WD_RAW / "property_types.json"
WD_VANDAL = WD_RAW / "vandal_candidates.jsonl"
WD_CLEAN = WD_PROC / "snapshots_clean.jsonl"
WD_DOCS = WD_PROC / "docs.jsonl"
WD_PASSAGES = WD_PROC / "passages.jsonl"
WD_STATEMENTS = WD_PROC / "statements.csv"
WD_REGISTER = DATA / "source_register_wikidata.csv"
V2_PASSAGES = V2_PROC / "passages.jsonl"

CHUNKING_WD = "wd_property_v1"
CHUNK_WORDS_WD = 150

# Datatype yang tidak berisi fakta untuk klaim (ID situs lain, tautan, gambar, koordinat).
DROP_DATATYPES = {"external-id", "url", "commonsMedia", "globe-coordinate", "geo-shape",
                  "tabular-data", "math", "musical-notation", "wikibase-lexeme",
                  "wikibase-form", "wikibase-sense", "entity-schema"}
# Properti yang dibuang dari passage:
#  - tidak informatif / sama untuk semua subjek: P31 adalah, P21 gender, P641 olahraga,
#    P735/P734 nama depan/keluarga, P1412 bahasa, P373/P910/P6112 kategori, P18 gambar,
#    P8687 pengikut media sosial, P2284 harga
#  - data pribadi sensitif yang tidak relevan untuk klaim sepak bola (privasi):
#    P140 agama, P40 anak, P26 pasangan, P22 ayah, P25 ibu, P3373 saudara, P1038 kerabat
DROP_PROPS = {"P31", "P21", "P641", "P735", "P734", "P1412", "P373", "P910", "P6112", "P18",
              "P8687", "P2284", "P140", "P40", "P26", "P22", "P25", "P3373", "P1038"}

# Properti yang nilainya berubah seiring waktu: statement tanpa P580/P582/P585 diberi
# keterangan "tanpa keterangan waktu" agar tidak dibaca sebagai fakta saat ini.
TIME_VARYING = {"P54", "P286", "P6087", "P1618", "P118", "P115", "P413", "P1344",
                "P127", "P159", "P488", "P1352"}

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]

# Template kalimat untuk properti penting. {s} = subjek, {v} = nilai.
TEMPLATES = {
    "P54": "{s} bermain untuk {v}",
    "P286": "Pelatih kepala {s} adalah {v}",
    "P6087": "{s} melatih {v}",
    "P413": "Posisi {s} adalah {v}",
    "P569": "{s} lahir pada {v}",
    "P19": "{s} lahir di {v}",
    "P570": "{s} meninggal pada {v}",
    "P27": "{s} berkewarganegaraan {v}",
    "P1532": "{s} membela negara {v} dalam olahraga",
    "P2048": "Tinggi badan {s} adalah {v}",
    "P2067": "Berat badan {s} adalah {v}",
    "P1618": "Nomor punggung {s} adalah {v}",
    "P8006": "Kaki dominan {s} adalah {v}",
    "P106": "{s} berprofesi sebagai {v}",
    "P115": "Stadion kandang {s} adalah {v}",
    "P118": "{s} berkompetisi di liga {v}",
    "P571": "{s} didirikan pada {v}",
    "P159": "Kantor pusat {s} berada di {v}",
    "P17": "{s} berasal dari negara {v}",
    "P131": "{s} berlokasi di {v}",
    "P1344": "{s} ikut serta dalam {v}",
    "P1449": "{s} dijuluki {v}",
    "P1352": "{s} berada di peringkat {v}",
    "P1346": "Pemenang {s} adalah {v}",
    "P1923": "Peserta {s} termasuk {v}",
    "P3450": "{s} adalah musim dari {v}",
    "P155": "{s} didahului oleh {v}",
    "P156": "{s} diikuti oleh {v}",
    "P2031": "{s} mulai berkarier pada {v}",
    "P2032": "{s} mengakhiri karier pada {v}",
    "P1416": "{s} berafiliasi dengan {v}",
    "P749": "Organisasi induk {s} adalah {v}",
    "P488": "Ketua {s} adalah {v}",
    "P127": "{s} dimiliki oleh {v}",
}


# ------------------------------------------------------------
# Utilitas label & format nilai
# ------------------------------------------------------------
_labels = None
_ptypes = None


def labels():
    global _labels
    if _labels is None:
        _labels = json.loads(WD_LABELS.read_text(encoding="utf-8")) if WD_LABELS.exists() else {}
    return _labels


def ptypes():
    global _ptypes
    if _ptypes is None:
        if not PTYPES.exists():
            sys.exit("[!] Jalankan dulu: python data_prep/bolacek_corpus_v2.py ptypes")
        _ptypes = json.loads(PTYPES.read_text(encoding="utf-8"))
    return _ptypes


def label_of(eid):
    lb = labels().get(eid) or {}
    return lb.get("id") or lb.get("en") or eid


def fmt_time(v):
    t, prec = v.get("time", ""), v.get("precision", 11)
    m = re.match(r"([+-])(\d+)-(\d\d)-(\d\d)", t)
    if not m:
        return t
    sign, y, mo, d = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    ys = f"{y}" if sign == "+" else f"{y} SM"
    if prec >= 11 and mo and d:
        return f"{d} {BULAN[mo - 1]} {ys}"
    if prec == 10 and mo:
        return f"{BULAN[mo - 1]} {ys}"
    if prec == 8:
        return f"{y // 10 * 10}-an"
    return ys


def iso_time(v):
    """Tanggal ISO dengan presisi sesuai (YYYY, YYYY-MM, atau YYYY-MM-DD) untuk tabel fakta."""
    t, prec = v.get("time", ""), v.get("precision", 11)
    m = re.match(r"[+-](\d+)-(\d\d)-(\d\d)", t)
    if not m:
        return t
    y, mo, d = m.groups()
    if prec >= 11:
        return f"{int(y):04d}-{mo}-{d}"
    if prec == 10:
        return f"{int(y):04d}-{mo}"
    return f"{int(y):04d}"


def fmt_amount(a):
    a = a.lstrip("+")
    try:
        f = float(a)
        return str(int(f)) if f == int(f) else str(f).replace(".", ",")
    except ValueError:
        return a


def unit_label(unit):
    if not unit or unit == "1":
        return ""
    qid = unit.rsplit("/", 1)[-1]
    return label_of(qid)


def fmt_value(snak):
    """(teks, value_id, value_raw). None jika snak tanpa nilai biasa."""
    st = snak.get("snaktype")
    if st == "novalue":
        return ("tidak ada", "", "novalue")
    if st == "somevalue":
        return ("tidak diketahui", "", "somevalue")
    dv = snak.get("datavalue") or {}
    t, v = dv.get("type"), dv.get("value")
    if t == "wikibase-entityid":
        return (label_of(v["id"]), v["id"], v["id"])
    if t == "time":
        return (fmt_time(v), "", iso_time(v))
    if t == "quantity":
        u = unit_label(v.get("unit"))
        amt = fmt_amount(v.get("amount", ""))
        return (f"{amt} {u}".strip(), "", v.get("amount", "").lstrip("+"))
    if t == "monolingualtext":
        return (v.get("text", ""), "", v.get("text", ""))
    if t == "string":
        return (v, "", v)
    return None


def qual_values(st, pid):
    out = []
    for sn in (st.get("qualifiers") or {}).get(pid, []):
        fv = fmt_value(sn)
        if fv:
            out.append(fv)
    return out


def verbalize_statement(subject, pid, st):
    """Satu statement -> (kalimat, info) atau None."""
    fv = fmt_value(st.get("mainsnak", {}))
    if fv is None:
        return None
    vtext, vid, vraw = fv
    tpl = TEMPLATES.get(pid)
    plabel = label_of(pid)
    sent = tpl.format(s=subject, v=vtext) if tpl else f"{subject} memiliki {plabel}: {vtext}"

    start = qual_values(st, "P580")
    end = qual_values(st, "P582")
    when = qual_values(st, "P585")
    extra = []
    if start:
        sent += f" sejak {start[0][0]}"
    if end:
        sent += f" hingga {end[0][0]}"
    if when and not start:
        sent += f" pada {when[0][0]}"
    apps, goals = qual_values(st, "P1350"), qual_values(st, "P1351")
    if apps:
        extra.append(f"{apps[0][0]} pertandingan")
    if goals:
        extra.append(f"{goals[0][0]} gol")
    num = qual_values(st, "P1618")
    if num:
        extra.append(f"nomor punggung {num[0][0]}")
    by = qual_values(st, "P447")
    if by:
        extra.append(f"menurut {by[0][0]}")
    if pid in TIME_VARYING and not (start or end or when):
        # Tanpa ini kalimat terbaca sebagai fakta "saat ini", padahal Wikidata
        # hanya mencatat keanggotaan tanpa waktu.
        extra.append("tanpa keterangan waktu")
    if extra:
        sent += f" ({', '.join(extra)})"
    if st.get("rank") == "preferred":
        sent += " [nilai utama]"
    if not sent.endswith("."):
        sent += "."

    info = {
        "value_id": vid, "value_label": vtext, "value_raw": vraw,
        "fact_start": start[0][2] if start else "",
        "fact_end": end[0][2] if end else "",
        "point_in_time": when[0][2] if when else "",
        "appearances": apps[0][2] if apps else "",
        "goals": goals[0][2] if goals else "",
    }
    return sent, info


def chunk_sentences(sents, max_words=CHUNK_WORDS_WD):
    chunks, cur, n = [], [], 0
    for s in sents:
        w = len(s.split())
        if cur and n + w > max_words:
            chunks.append(cur)
            cur, n = [], 0
        cur.append(s)
        n += w
    if cur:
        chunks.append(cur)
    return chunks


# ------------------------------------------------------------
# Langkah
# ------------------------------------------------------------
def step_ptypes(args):
    snaps = read_jsonl(WD_SNAPSHOTS)
    pids, units = set(), set()
    for r in snaps:
        for pid, sts in r["entity"].get("claims", {}).items():
            pids.add(pid)
            for st in sts:
                snaks = [st.get("mainsnak", {})] + [s for qs in (st.get("qualifiers") or {}).values() for s in qs]
                for sn in snaks:
                    pids.add(sn.get("property"))
                    v = (sn.get("datavalue") or {}).get("value")
                    if isinstance(v, dict) and v.get("unit") and v["unit"] != "1":
                        units.add(v["unit"].rsplit("/", 1)[-1])
    pids.discard(None)
    types = json.loads(PTYPES.read_text(encoding="utf-8")) if PTYPES.exists() else {}
    todo = sorted(p for p in pids if p not in types)
    for i in range(0, len(todo), 50):
        data = api_get(WD_API, {"action": "wbgetentities", "ids": "|".join(todo[i:i + 50]),
                                "props": "datatype"})
        for eid, ent in data.get("entities", {}).items():
            types[eid] = ent.get("datatype", "")
        time.sleep(SLEEP)
    PTYPES.write_text(json.dumps(types, indent=0, sort_keys=True), encoding="utf-8")

    lab = labels()
    need = sorted(u for u in units | set(todo) if u not in lab)
    for i in range(0, len(need), 50):
        data = api_get(WD_API, {"action": "wbgetentities", "ids": "|".join(need[i:i + 50]),
                                "props": "labels", "languages": "id|en"})
        for eid, ent in data.get("entities", {}).items():
            lb = ent.get("labels", {})
            lab[eid] = {k: lb[k]["value"] for k in ("id", "en") if k in lb}
        time.sleep(SLEEP)
    WD_LABELS.write_text(json.dumps(lab, ensure_ascii=False, indent=0), encoding="utf-8")
    c = Counter(types.values())
    print(f"[OK] {len(types)} datatype properti -> {PTYPES} ({dict(c.most_common(6))})")
    print(f"[OK] label satuan/properti ditambah: {len(need)}")


def step_clean(args):
    kept, vandal, empty = [], [], 0
    for s in read_jsonl(WD_SNAPSHOTS):
        if "mw-reverted" in s.get("tags", []):
            vandal.append(s)
        elif not s["entity"].get("claims"):
            empty += 1
        else:
            kept.append(s)
    write_jsonl(WD_CLEAN, kept)
    write_jsonl(WD_VANDAL, vandal)
    print(f"[OK] {len(kept)} dokumen dipakai, {empty} dibuang (item tanpa statement), "
          f"{len(vandal)} kandidat vandal -> {WD_VANDAL}")


def step_validity(args):
    by_qid = defaultdict(list)
    for s in read_jsonl(WD_CLEAN):
        by_qid[s["qid"]].append(s)
    docs = []
    for qid, items in by_qid.items():
        items.sort(key=lambda x: x["rev_timestamp"])
        for i, s in enumerate(items):
            doc = {k: v for k, v in s.items() if k != "entity"}
            doc["valid_from"] = s["rev_timestamp"]
            doc["valid_to"] = items[i + 1]["rev_timestamp"] if i + 1 < len(items) else None
            doc["exact_valid_to"] = s.get("next_rev_timestamp")
            doc["n_statements"] = sum(len(v) for v in s["entity"]["claims"].values())
            docs.append(doc)
    write_jsonl(WD_DOCS, docs)
    print(f"[OK] {len(docs)} dokumen dari {len(by_qid)} item -> {WD_DOCS}")


def step_verbalize(args):
    types = ptypes()
    entities = {s["doc_id"]: s["entity"] for s in read_jsonl(WD_CLEAN)}
    docs = read_jsonl(WD_DOCS)
    passages, rows = [], []
    dropped = Counter()
    for doc in docs:
        ent = entities[doc["doc_id"]]
        subject = doc["title"]
        base = {k: doc[k] for k in ("doc_id", "title", "entity_type", "groups", "revid",
                                     "rev_timestamp", "valid_from", "valid_to", "exact_valid_to")}
        base.update({"source": "wikidata", "qid": doc["qid"], "lang": "id",
                     "source_url": doc["url"], "license": WD_LICENSE, "chunking": CHUNKING_WD})
        for pid, sts in sorted(ent["claims"].items(), key=lambda kv: int(kv[0][1:])):
            dtype = types.get(pid, "")
            if dtype in DROP_DATATYPES or pid in DROP_PROPS:
                dropped[pid] += len(sts)
                continue
            plabel = label_of(pid)
            sents = []
            for st in sts:
                out = verbalize_statement(subject, pid, st)
                if out is None:
                    continue
                sent, info = out
                rows.append({"doc_id": doc["doc_id"], "qid": doc["qid"], "title": subject,
                             "entity_type": doc["entity_type"], "revid": doc["revid"],
                             "valid_from": doc["valid_from"], "valid_to": doc["valid_to"] or "",
                             "exact_valid_to": doc["exact_valid_to"] or "",
                             "statement_id": st.get("id", ""), "pid": pid, "property": plabel,
                             "datatype": dtype, "rank": st.get("rank", ""), **info,
                             "sentence": sent, "passage_id": ""})
                if st.get("rank") != "deprecated":
                    sents.append((sent, len(rows) - 1))
            for ci, chunk in enumerate(chunk_sentences([s for s, _ in sents])):
                pid_ = f"{doc['doc_id']}#{pid}c{ci}"
                text = f"{subject} (Wikidata) - {plabel}\n" + " ".join(chunk)
                passages.append({**base, "passage_id": pid_, "section": plabel, "pid": pid,
                                 "chunk_index": ci, "text": text, "sha256": sha256_text(text)})
                for s, ri in sents:
                    if s in chunk and not rows[ri]["passage_id"]:
                        rows[ri]["passage_id"] = pid_

    write_jsonl(WD_PASSAGES, passages)
    fields = ["doc_id", "qid", "title", "entity_type", "revid", "valid_from", "valid_to",
              "exact_valid_to", "statement_id", "pid", "property", "datatype", "rank",
              "value_id", "value_label", "value_raw", "fact_start", "fact_end", "point_in_time",
              "appearances", "goals", "sentence", "passage_id"]
    with open(WD_STATEMENTS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"[OK] {len(passages)} passage ({len({p['sha256'] for p in passages})} teks unik) -> {WD_PASSAGES}")
    print(f"[OK] {len(rows)} statement -> {WD_STATEMENTS}")
    print(f"[i] statement dibuang (ID eksternal/tidak relevan/privasi): {sum(dropped.values())}")


def step_merge(args):
    v1 = read_jsonl(V1_PASSAGES)
    for p in v1:
        p.setdefault("source", "wikipedia")
    wd = read_jsonl(WD_PASSAGES)
    write_jsonl(V2_PASSAGES, v1 + wd)
    print(f"[OK] corpus v2: {len(v1)} passage Wikipedia + {len(wd)} passage Wikidata "
          f"= {len(v1) + len(wd)} -> {V2_PASSAGES}")


def step_register(args):
    docs = read_jsonl(WD_DOCS)
    n_pass = Counter(p["doc_id"] for p in read_jsonl(WD_PASSAGES))
    fields = ["doc_id", "qid", "title", "entity_type", "groups", "revid", "rev_timestamp",
              "snapshot_date", "valid_from", "valid_to", "exact_valid_to", "url", "license",
              "sha256_full", "retrieved_at", "n_statements", "n_passages"]
    with open(WD_REGISTER, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for d in docs:
            row = {k: d.get(k, "") for k in fields}
            row["groups"] = ";".join(d.get("groups", []))
            row["valid_to"] = d.get("valid_to") or ""
            row["exact_valid_to"] = d.get("exact_valid_to") or ""
            row["n_passages"] = n_pass.get(d["doc_id"], 0)
            w.writerow(row)
    print(f"[OK] Source register Wikidata: {len(docs)} dokumen -> {WD_REGISTER}")


def step_index(args):
    import numpy as np
    from rank_bm25 import BM25Okapi
    from sentence_transformers import SentenceTransformer
    faiss = _try_faiss()

    passages = read_jsonl(V2_PASSAGES)
    ids = [p["passage_id"] for p in passages]
    texts = [p["text"] for p in passages]
    print(f"[i] BM25 untuk {len(texts)} passage...")
    bm25 = BM25Okapi([_tokenize(t) for t in texts])
    with open(IDX2 / "bm25.pkl", "wb") as f:
        pickle.dump({"ids": ids, "bm25": bm25}, f)

    print(f"[i] Embedding {EMBED_MODEL}...")
    model = SentenceTransformer(EMBED_MODEL)
    prefix = "passage: "
    emb = model.encode([prefix + t for t in texts], batch_size=64, normalize_embeddings=True,
                       show_progress_bar=True, convert_to_numpy=True).astype("float32")
    np.save(IDX2 / "embeddings.npy", emb)
    (IDX2 / "passage_ids.json").write_text(json.dumps(ids, ensure_ascii=False), encoding="utf-8")
    files = ["bm25.pkl", "embeddings.npy", "passage_ids.json"]
    if faiss is not None:
        index = faiss.IndexFlatIP(emb.shape[1])
        index.add(emb)
        faiss.write_index(index, str(IDX2 / "dense.faiss"))
        files.append("dense.faiss")
    manifest = {
        "created_at": now_iso(),
        "corpus": "v2 (wikipedia v1 + wikidata)",
        "dense_backend": "faiss.IndexFlatIP" if faiss is not None else "numpy (exact cosine)",
        "embedding_model": EMBED_MODEL, "embedding_prefix": prefix,
        "chunking": {"wikipedia": "section_v1 (300 kata)", "wikidata": f"{CHUNKING_WD} ({CHUNK_WORDS_WD} kata)"},
        "n_passages": len(ids),
        "n_by_source": dict(Counter(p.get("source", "wikipedia") for p in passages)),
        "dim": int(emb.shape[1]),
        "bm25_tokenizer": "regex \\w+ lowercase",
        "passages_sha256": sha256_file(V2_PASSAGES),
        "files": {fn: sha256_file(IDX2 / fn) for fn in files},
    }
    (MANI / "index_v2_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                                encoding="utf-8")
    print(f"[OK] Index v2 ({len(ids)} passage) -> {IDX2}")


def step_manifest(args):
    files = [p for d in (WD_RAW, WD_PROC, V2_PROC) for p in sorted(d.glob("*")) if p.is_file()]
    files += [WD_REGISTER, MANI / "wikidata_coverage.csv", PROPDOCS_CSV, PROPDOCS_MD,
              MANI / "index_v2_manifest.json"]

    def count_lines(p):
        if p.suffix in (".jsonl", ".csv"):
            with open(p, encoding="utf-8") as f:
                return sum(1 for _ in f)
        return None

    wd_docs = read_jsonl(WD_DOCS)
    v2 = read_jsonl(V2_PASSAGES)
    manifest = {
        "created_at": now_iso(),
        "corpus_version": "v2",
        "sources": {
            "wikipedia": {"source": "id.wikipedia.org via MediaWiki API", "license": "CC BY-SA 4.0",
                          "manifest": "data/manifests/corpus_manifest.json (v1, tidak diubah)"},
            "wikidata": {"source": "wikidata.org via MediaWiki/Wikibase API", "license": WD_LICENSE},
        },
        "counts": {
            "wikidata_documents": len(wd_docs),
            "wikidata_items": len({d["qid"] for d in wd_docs}),
            "passages_total": len(v2),
            "passages_by_source": dict(Counter(p.get("source", "wikipedia") for p in v2)),
        },
        "files": {p.relative_to(ROOT).as_posix(): {"sha256": sha256_file(p), "bytes": p.stat().st_size,
                           "lines": count_lines(p)} for p in files if p.exists()},
    }
    (MANI / "corpus_v2_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                                 encoding="utf-8")
    print(f"[OK] Manifest v2 ({len(manifest['files'])} file) -> {MANI / 'corpus_v2_manifest.json'}")


PROPDOCS_CSV = MANI / "wikidata_properties.csv"
PROPDOCS_MD = DATA.parent / "docs" / "wikidata_properties.md"

DROP_REASON = {
    "P31": "tidak informatif (hampir semua subjek: 'manusia'/'klub')",
    "P21": "tidak informatif untuk klaim sepak bola",
    "P641": "sama untuk semua subjek (sepak bola)",
    "P735": "potongan nama, tidak berguna untuk klaim",
    "P734": "potongan nama, tidak berguna untuk klaim",
    "P1412": "tidak relevan untuk klaim sepak bola",
    "P373": "kategori Commons (metadata wiki)",
    "P910": "kategori wiki (metadata)",
    "P6112": "kategori wiki (metadata)",
    "P18": "nama file gambar",
    "P8687": "jumlah pengikut media sosial, berubah terus & tidak relevan",
    "P2284": "harga, tidak relevan",
    "P140": "privasi: data pribadi sensitif (agama)",
    "P40": "privasi: data keluarga",
    "P26": "privasi: data keluarga",
    "P22": "privasi: data keluarga",
    "P25": "privasi: data keluarga",
    "P3373": "privasi: data keluarga",
    "P1038": "privasi: data keluarga",
}


def step_propdocs(args):
    """Ambil label + deskripsi resmi (id/en) tiap properti dari API Wikidata dan tulis
    dokumentasi: properti mana yang dipakai, template kalimatnya, atau alasan dibuang."""
    types = ptypes()
    # jumlah statement per properti di data (mainsnak saja)
    count = Counter()
    for s in read_jsonl(WD_CLEAN):
        for pid, sts in s["entity"]["claims"].items():
            count[pid] += len(sts)
    pids = sorted(types, key=lambda p: int(p[1:]))
    meta = {}
    for i in range(0, len(pids), 50):
        data = api_get(WD_API, {"action": "wbgetentities", "ids": "|".join(pids[i:i + 50]),
                                "props": "labels|descriptions|datatype", "languages": "id|en"})
        for eid, ent in data.get("entities", {}).items():
            lb, ds = ent.get("labels", {}), ent.get("descriptions", {})
            meta[eid] = {
                "label_id": lb.get("id", {}).get("value", ""), "label_en": lb.get("en", {}).get("value", ""),
                "desc_id": ds.get("id", {}).get("value", ""), "desc_en": ds.get("en", {}).get("value", ""),
                "datatype": ent.get("datatype", ""),
            }
        time.sleep(SLEEP)

    qual_pids = {"P580", "P582", "P585", "P1350", "P1351", "P1618", "P447"}
    rows = []
    for pid in pids:
        m = meta.get(pid, {})
        dt = m.get("datatype") or types.get(pid, "")
        if pid in DROP_PROPS:
            status, note = "dibuang", DROP_REASON.get(pid, "")
        elif dt in DROP_DATATYPES:
            status, note = "dibuang", f"datatype {dt} (ID situs lain / tautan / media)"
        elif pid in TEMPLATES:
            status, note = "template", TEMPLATES[pid]
        else:
            status, note = "pola umum", "{s} memiliki <label>: {v}"
        if pid in qual_pids:
            note += " | juga dipakai sebagai kualifier waktu/statistik dalam kalimat"
        rows.append({"pid": pid, **m, "datatype": dt, "n_statements": count.get(pid, 0),
                     "status": status, "template_or_reason": note,
                     "url": f"https://www.wikidata.org/wiki/Property:{pid}"})

    fields = ["pid", "label_id", "label_en", "desc_id", "desc_en", "datatype", "n_statements",
              "status", "template_or_reason", "url"]
    with open(PROPDOCS_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    def md_row(r):
        desc = r["desc_id"] or r["desc_en"]
        lab = r["label_id"] or r["label_en"]
        cell = r["template_or_reason"].replace("|", "\\|")
        return f"| [{r['pid']}]({r['url']}) | {lab} | {desc.replace('|', '/')} | {r['datatype']} | {r['n_statements']} | {cell} |"

    head = "| Kode | Label | Deskripsi resmi | Datatype | Jml statement | Template / alasan |\n|---|---|---|---|---|---|"
    groups = [("template", "Properti dengan template kalimat khusus"),
              ("pola umum", "Properti dipakai dengan pola umum"),
              ("dibuang", "Properti yang dibuang dari passage")]
    PROPDOCS_MD.parent.mkdir(parents=True, exist_ok=True)
    out = [
        "# Dokumentasi properti Wikidata (corpus v2)",
        "",
        f"Dibuat otomatis oleh `python data_prep/bolacek_corpus_v2.py propdocs` pada {now_iso()}.",
        "",
        "**Sumber:** label dan deskripsi diambil langsung dari API Wikidata "
        "(`action=wbgetentities&props=labels|descriptions|datatype&languages=id|en`). "
        "Deskripsi bahasa Indonesia dipakai bila ada; jika tidak, bahasa Inggris. "
        "Label/deskripsi adalah versi saat diambil (bukan per tanggal snapshot). "
        "Halaman resmi tiap properti: kolom Kode (tautan ke wikidata.org).",
        "",
        "**Template kalimat** ditulis manual di `data_prep/bolacek_corpus_v2.py` (`TEMPLATES`), berdasarkan "
        "arti properti, lalu dicocokkan dengan label/deskripsi resmi di tabel ini. "
        "`{s}` = nama subjek (judul artikel), `{v}` = nilai. Kualifier yang ikut dibaca ke kalimat: "
        "P580 (sejak), P582 (hingga), P585 (pada waktu), P1350 (jumlah pertandingan), "
        "P1351 (jumlah gol), P1618 (nomor punggung), P447 (pengulas/sumber peringkat). "
        "Statement ber-rank `deprecated` tidak masuk passage (tetap tercatat di statements.csv).",
        "",
        f"Versi CSV: `data/manifests/{PROPDOCS_CSV.name}`.",
    ]
    for key, title in groups:
        sel = [r for r in rows if r["status"] == key]
        sel.sort(key=lambda r: -r["n_statements"])
        out += ["", f"## {title} ({len(sel)})", "", head] + [md_row(r) for r in sel]
    PROPDOCS_MD.write_text("\n".join(out) + "\n", encoding="utf-8")
    c = Counter(r["status"] for r in rows)
    print(f"[OK] {len(rows)} properti didokumentasikan ({dict(c)}) -> {PROPDOCS_MD}, {PROPDOCS_CSV}")


STEPS = {"ptypes": step_ptypes, "clean": step_clean, "validity": step_validity,
         "verbalize": step_verbalize, "merge": step_merge, "register": step_register,
         "propdocs": step_propdocs, "index": step_index, "manifest": step_manifest}


def step_all(args):
    for name, fn in STEPS.items():
        print(f"\n===== {name.upper()} =====")
        fn(args)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="BolaCek corpus v2")
    ap.add_argument("step", choices=[*STEPS, "all"])
    args = ap.parse_args()
    (step_all if args.step == "all" else STEPS[args.step])(args)
