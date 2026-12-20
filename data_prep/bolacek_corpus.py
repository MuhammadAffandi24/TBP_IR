#!/usr/bin/env python3
"""
BolaCek - Pipeline pengambilan & penyiapan corpus Wikipedia (langkah 1-11)
==========================================================================

Satu file untuk seluruh tahap corpus:
  findcat   -> bantu cari nama kategori yang persis (contoh: findcat klub Liga 1)
  seeds     -> Langkah 1 : ambil kandidat artikel dari kategori Wikipedia
  fetch     -> Langkah 2-3: ambil revisi per tanggal snapshot (bisa dilanjutkan)
  clean     -> Langkah 4 : buang teks pendek/redirect, pisahkan revisi vandal
  validity  -> Langkah 5 : hitung valid_from / valid_to setiap dokumen
  parse     -> Langkah 6 : parsing infobox + section, chunking, facts.csv
  register  -> Langkah 8 : source_register.csv
  index     -> Langkah 9 : index BM25 + dense (FAISS)
  neardup   -> Langkah 10: laporan duplikat & near-duplicate passage
  manifest  -> Langkah 7 : SHA-256 semua file data (dijalankan paling akhir)
  lock      -> Langkah 11: petunjuk mengunci corpus dengan Git
  status    -> ringkasan jumlah data saat ini
  all       -> fetch s.d. manifest berurutan

Cara pakai (Colab / laptop):
  pip install -r requirements.txt
  1. Isi USER_AGENT (email) dan CATEGORIES di bagian KONFIGURASI.
  2. python data_prep/bolacek_corpus.py seeds
     -> buka config/seed_list.csv, isi kolom include=1 untuk ~70 artikel,
        rapikan entity_type dan groups (pisahkan dengan ';').
  3. python data_prep/bolacek_corpus.py all
     (atau jalankan per langkah: fetch, clean, validity, parse, ...)
  Jika terputus saat fetch, jalankan ulang perintah yang sama: yang sudah
  diambil akan dilewati.

Lisensi data: teks Wikipedia berlisensi CC BY-SA 4.0. Cantumkan atribusi
(judul + URL revisi) di source register dan README proyek.
"""

import argparse
import csv
import hashlib
import json
import os
import pickle
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests

# ============================================================
# KONFIGURASI - sesuaikan bagian ini
# ============================================================

# Wajib menurut kebijakan Wikimedia: nama proyek + kontak yang bisa dihubungi.
USER_AGENT = "BolaCek-TBP/0.1 (proyek kuliah; muhammadaffandi@student.uns.ac.id)"

WIKI_LANG = "id"
API = f"https://{WIKI_LANG}.wikipedia.org/w/api.php"

# Kategori sumber kandidat artikel -> entity_type default.
# Cek nama kategori yang PERSIS di id.wikipedia.org sebelum menjalankan.
CATEGORIES = {
    "Kategori:Klub sepak bola Indonesia": "klub",
    "Kategori:Tim nasional sepak bola Indonesia": "timnas",
}

SLEEP = 0.7                # jeda antar request (detik); jangan diperkecil
MIN_CHARS = 300            # snapshot lebih pendek dari ini dibuang
MIN_DOCS = 300             # syarat minimum TBP
CHUNK_WORDS = 300          # panjang maksimum satu passage (kata)
CHUNKING_VERSION = "section_v1"
EMBED_MODEL = "intfloat/multilingual-e5-base"
NEAR_DUP_THRESHOLD = 0.95
NEAR_DUP_K = 20

# Section yang tidak berisi fakta (dibuang saat chunking).
SKIP_SECTIONS = {
    "referensi", "catatan", "catatan kaki", "pranala luar", "lihat pula",
    "daftar pustaka", "bacaan lanjutan", "rujukan", "sumber",
    "references", "external links", "see also", "notes",
}

# Field infobox yang tidak berisi fakta.
SKIP_INFOBOX_KEYS = {
    "image", "image_size", "imagesize", "caption", "logo", "alt", "upright",
    "website", "situs", "situs web", "pcupdate", "ntupdate", "update",
    "signature", "gambar", "keterangan", "ukuran gambar",
}

INFOBOX_PREFIXES = ("infobox", "kotak info", "info kotak")
LICENSE = "CC BY-SA 4.0"

# ============================================================
# PATH
# ============================================================
ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("BOLACEK_HOME", ROOT))  # bolacek_train.py memakai folder terpisah
CONFIG_DIR = HOME / "config"
DATA = HOME / "data"
RAW = DATA / "raw"
PROC = DATA / "processed"
MANI = DATA / "manifests"
IDX = DATA / "index"
for d in (CONFIG_DIR, RAW, PROC, MANI, IDX):
    d.mkdir(parents=True, exist_ok=True)

SEED_LIST = CONFIG_DIR / "seed_list.csv"
DATES_FILE = CONFIG_DIR / "snapshot_dates.json"
FETCH_LOG = RAW / "fetch_log.jsonl"
SNAPSHOTS = RAW / "snapshots.jsonl"
FETCH_ERRORS = RAW / "fetch_errors.jsonl"
SNAP_CLEAN = PROC / "snapshots_clean.jsonl"
VANDAL = RAW / "vandal_candidates.jsonl"
DOCS = PROC / "docs.jsonl"
PASSAGES = PROC / "passages.jsonl"
FACTS = PROC / "facts.csv"
REGISTER = DATA / "source_register.csv"

# ============================================================
# UTILITAS
# ============================================================
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": USER_AGENT})


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def append_jsonl(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def make_doc_id(title, revid):
    return f"{title.replace(' ', '_')}@{revid}"


def revision_url(revid):
    return f"https://{WIKI_LANG}.wikipedia.org/w/index.php?oldid={revid}"


def _retry_after(resp, default):
    try:
        return int(resp.headers.get("Retry-After", default))
    except (TypeError, ValueError):
        return default


def api_get(params, max_retries=6):
    """GET ke MediaWiki API dengan retry untuk 429/5xx/maxlag/koneksi putus."""
    params = {**params, "format": "json", "formatversion": 2, "maxlag": 5}
    last_err = None
    for attempt in range(max_retries):
        try:
            r = SESSION.get(API, params=params, timeout=30)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(_retry_after(r, 2 ** attempt * 2))
                continue
            r.raise_for_status()
            data = r.json()
            if "error" in data:
                if data["error"].get("code") == "maxlag":
                    time.sleep(_retry_after(r, 5))
                    continue
                raise RuntimeError(f"API error: {data['error']}")
            return data
        except (requests.ConnectionError, requests.Timeout, ValueError) as e:
            last_err = e
            time.sleep(2 ** attempt * 2)
    raise RuntimeError(f"Gagal setelah {max_retries} percobaan: {last_err}")


def require(path, hint):
    if not Path(path).exists():
        sys.exit(f"[!] {path} belum ada. Jalankan dulu: {hint}")


# ============================================================
# LANGKAH 1 - SEED LIST
# ============================================================
SEED_FIELDS = ["include", "title", "entity_type", "groups", "category", "length"]


def step_seeds(args):
    if any("GANTI_" in c for c in CATEGORIES):
        print("[!] Isi dulu CATEGORIES dengan nama kategori asli di bagian KONFIGURASI.")
    rows, seen = [], set()
    for cat, etype in CATEGORIES.items():
        params = {"action": "query", "generator": "categorymembers", "gcmtitle": cat,
                  "gcmlimit": "max", "gcmnamespace": 0, "prop": "info"}
        n = 0
        while True:
            data = api_get(params)
            for p in data.get("query", {}).get("pages", []):
                if p.get("missing") or p["title"] in seen:
                    continue
                seen.add(p["title"])
                rows.append({"include": "", "title": p["title"], "entity_type": etype,
                             "groups": "", "category": cat, "length": p.get("length", 0)})
                n += 1
            if "continue" in data:
                params.update(data["continue"])
                time.sleep(SLEEP)
            else:
                break
        print(f"  {cat}: {n} artikel")
        time.sleep(SLEEP)

    rows.sort(key=lambda r: (r["entity_type"], -int(r["length"])))
    target = SEED_LIST
    if SEED_LIST.exists() and not args.overwrite:
        target = CONFIG_DIR / "seed_candidates.csv"
        print(f"[i] {SEED_LIST} sudah ada, kandidat ditulis ke {target} (pakai --overwrite untuk menimpa).")
    with open(target, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SEED_FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"[OK] {len(rows)} kandidat ditulis ke {target}")
    print("     Isi include=1 untuk ~70 artikel, rapikan entity_type, dan isi groups "
          "(contoh: populer;lokal;liga1). Artikel lain boleh ditambah manual sebagai baris baru.")


def step_findcat(args):
    """Cari nama kategori Wikipedia yang persis, contoh:
       python data_prep/bolacek_corpus.py findcat pemain tim nasional sepak bola Indonesia"""
    query = " ".join(args.query).strip()
    if not query:
        sys.exit('[!] Tulis kata kunci, contoh: python data_prep/bolacek_corpus.py findcat klub Liga 1 Indonesia')
    data = api_get({"action": "query", "list": "search", "srsearch": query,
                    "srnamespace": 14, "srlimit": 20})
    titles = [r["title"] for r in data.get("query", {}).get("search", [])]
    if not titles:
        print("Tidak ada kategori yang cocok. Coba kata kunci lain yang lebih pendek.")
        return
    time.sleep(SLEEP)
    info = api_get({"action": "query", "titles": "|".join(titles), "prop": "categoryinfo"})
    counts = {p["title"]: p.get("categoryinfo", {}).get("pages", 0)
              for p in info.get("query", {}).get("pages", [])}
    print(f"Kategori untuk '{query}' (jumlah artikel di dalamnya):")
    for t in titles:
        print(f"  {counts.get(t, 0):>5}  {t}")
    print('Salin nama lengkapnya (termasuk "Kategori:") ke CATEGORIES di bagian KONFIGURASI.')


def load_seed_list():
    require(SEED_LIST, "python data_prep/bolacek_corpus.py seeds")
    seeds = []
    with open(SEED_LIST, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if str(r.get("include", "")).strip().lower() in ("1", "y", "ya", "x", "yes", "true"):
                seeds.append({"title": r["title"].strip(),
                              "entity_type": (r.get("entity_type") or "").strip(),
                              "groups": [g.strip() for g in (r.get("groups") or "").split(";") if g.strip()]})
    if not seeds:
        sys.exit(f"[!] Belum ada baris include=1 di {SEED_LIST}.")
    return seeds


def resolve_titles(titles):
    """Ubah judul ke judul resmi (normalisasi + redirect). Return (mapping, missing)."""
    mapping, missing = {}, []
    for i in range(0, len(titles), 50):
        batch = titles[i:i + 50]
        data = api_get({"action": "query", "titles": "|".join(batch), "redirects": 1})
        q = data.get("query", {})
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {r["from"]: r["to"] for r in q.get("redirects", [])}
        existing = {p["title"] for p in q.get("pages", [])
                    if not p.get("missing") and not p.get("invalid")}
        for t in batch:
            final = redir.get(norm.get(t, t), norm.get(t, t))
            if final in existing:
                mapping[t] = final
            else:
                missing.append(t)
        time.sleep(SLEEP)
    return mapping, missing


# ============================================================
# LANGKAH 2 - TANGGAL SNAPSHOT
# ============================================================
def load_dates():
    if not DATES_FILE.exists():
        now = now_iso()
        dates = [f"{y}-{m}-01T00:00:00Z" for y in range(2021, 2027) for m in ("01", "07")]
        dates = [d for d in dates if d <= now]
        DATES_FILE.write_text(json.dumps({
            "dates": dates,
            "note": "1 Jan & 1 Jul tiap tahun. Tambahkan tanggal penting (format YYYY-MM-DDTHH:MM:SSZ), "
                    "misalnya sehari sebelum/sesudah pergantian pelatih.",
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[i] {DATES_FILE} dibuat dengan {len(dates)} tanggal default.")
    dates = json.loads(DATES_FILE.read_text(encoding="utf-8"))["dates"]
    return sorted(set(dates))


# ============================================================
# LANGKAH 3 - FETCH REVISI
# ============================================================
def fetch_revision_as_of(title, date_iso):
    """Revisi terakhir SEBELUM date_iso, atau None jika artikel belum ada."""
    data = api_get({"action": "query", "prop": "revisions", "titles": title,
                    "rvlimit": 1, "rvdir": "older", "rvstart": date_iso,
                    "rvprop": "ids|timestamp|comment|tags|size|content", "rvslots": "main"})
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing") or "revisions" not in pages[0]:
        return None
    return pages[0]["revisions"][0]


def fetch_next_revision(title, revid):
    """Timestamp & id revisi tepat sesudah revid (batas berlaku yang sebenarnya)."""
    data = api_get({"action": "query", "prop": "revisions", "titles": title,
                    "rvlimit": 2, "rvdir": "newer", "rvstartid": revid,
                    "rvprop": "ids|timestamp"})
    revs = data.get("query", {}).get("pages", [{}])[0].get("revisions", [])
    if len(revs) > 1:
        return revs[1]["timestamp"], revs[1]["revid"]
    return None, None


def step_fetch(args):
    seeds = load_seed_list()
    print(f"[i] {len(seeds)} artikel dipilih. Memeriksa judul & redirect...")
    mapping, missing = resolve_titles([s["title"] for s in seeds])
    if missing:
        print(f"[!] {len(missing)} judul tidak ditemukan (dilewati): {missing}")
    dates = load_dates()

    done = {(r["title"], r["snapshot_date"]) for r in read_jsonl(FETCH_LOG)}
    seen_revids = {r["revid"] for r in read_jsonl(SNAPSHOTS)}

    targets, used_titles = [], set()
    for s in seeds:
        final = mapping.get(s["title"])
        if final and final not in used_titles:
            used_titles.add(final)
            targets.append({**s, "title": final})

    total = len(targets) * len(dates)
    todo = sum(1 for t in targets for d in dates if (t["title"], d) not in done)
    print(f"[i] {len(targets)} artikel x {len(dates)} tanggal = {total} pasangan; "
          f"{total - todo} sudah diambil, {todo} tersisa (perkiraan {todo * SLEEP * 1.6 / 60:.0f} menit).")

    k = 0
    for t in targets:
        title = t["title"]
        for d in dates:
            if (title, d) in done:
                continue
            k += 1
            try:
                rev = fetch_revision_as_of(title, d)
                entry = {"title": title, "snapshot_date": d,
                         "revid": rev["revid"] if rev else None, "retrieved_at": now_iso()}
                if rev and rev["revid"] not in seen_revids:
                    content = rev.get("slots", {}).get("main", {}).get("content")
                    if content is None:   # revisi disembunyikan admin
                        entry["note"] = "content_hidden"
                    else:
                        time.sleep(SLEEP)
                        nxt_ts, nxt_id = fetch_next_revision(title, rev["revid"])
                        append_jsonl(SNAPSHOTS, {
                            "doc_id": make_doc_id(title, rev["revid"]),
                            "title": title,
                            "entity_type": t["entity_type"],
                            "groups": t["groups"],
                            "revid": rev["revid"],
                            "parentid": rev.get("parentid"),
                            "rev_timestamp": rev["timestamp"],
                            "snapshot_date": d,
                            "comment": rev.get("comment", ""),
                            "tags": rev.get("tags", []),
                            "size": rev.get("size"),
                            "next_rev_id": nxt_id,
                            "next_rev_timestamp": nxt_ts,
                            "wikitext": content,
                            "sha256": sha256_text(content),
                            "url": revision_url(rev["revid"]),
                            "lang": WIKI_LANG,
                            "license": LICENSE,
                            "retrieved_at": now_iso(),
                        })
                        seen_revids.add(rev["revid"])
                append_jsonl(FETCH_LOG, entry)
            except Exception as e:   # dicatat, dicoba lagi di run berikutnya
                append_jsonl(FETCH_ERRORS, {"title": title, "snapshot_date": d,
                                            "error": str(e), "at": now_iso()})
                print(f"  [!] {title} @ {d}: {e}")
            if k % 25 == 0:
                print(f"  ... {k}/{todo} pasangan, {len(seen_revids)} revisi unik")
            time.sleep(SLEEP)
    print(f"[OK] Fetch selesai: {len(seen_revids)} revisi unik di {SNAPSHOTS}")


# ============================================================
# LANGKAH 4 - CLEAN
# ============================================================
REDIRECT_RE = re.compile(r"^\s*#(redirect|alih)", re.I)


def step_clean(args):
    require(SNAPSHOTS, "python data_prep/bolacek_corpus.py fetch")
    snaps = read_jsonl(SNAPSHOTS)
    kept, short, vandal = [], 0, []
    for s in snaps:
        if "mw-reverted" in s.get("tags", []):   # edit yang kemudian dibatalkan orang lain
            vandal.append(s)
            continue
        if len(s["wikitext"]) < MIN_CHARS or REDIRECT_RE.match(s["wikitext"]):
            short += 1
            continue
        kept.append(s)
    write_jsonl(SNAP_CLEAN, kept)
    write_jsonl(VANDAL, vandal)
    print(f"[OK] {len(kept)} snapshot dipakai, {short} dibuang (pendek/redirect), "
          f"{len(vandal)} kandidat vandal -> {VANDAL} (bahan red-team)")
    if len(kept) < MIN_DOCS:
        print(f"[!] Baru {len(kept)} dokumen (< {MIN_DOCS}). Tambah artikel di seed_list.csv "
              f"atau tanggal di snapshot_dates.json, lalu jalankan fetch lagi.")


# ============================================================
# LANGKAH 5 - MASA BERLAKU
# ============================================================
def step_validity(args):
    require(SNAP_CLEAN, "python data_prep/bolacek_corpus.py clean")
    by_title = defaultdict(list)
    for s in read_jsonl(SNAP_CLEAN):
        by_title[s["title"]].append(s)
    docs = []
    for title, items in by_title.items():
        items.sort(key=lambda x: x["rev_timestamp"])
        for i, s in enumerate(items):
            doc = {k: v for k, v in s.items() if k != "wikitext"}
            doc["valid_from"] = s["rev_timestamp"]
            # valid_to: sampai snapshot berikutnya di corpus (dipakai filter retrieval)
            doc["valid_to"] = items[i + 1]["rev_timestamp"] if i + 1 < len(items) else None
            # exact_valid_to: sampai edit berikutnya di Wikipedia (dipakai memilih as_of klaim gold)
            doc["exact_valid_to"] = s.get("next_rev_timestamp")
            docs.append(doc)
    write_jsonl(DOCS, docs)
    print(f"[OK] {len(docs)} dokumen dari {len(by_title)} artikel -> {DOCS}")
    print("     Catatan: pilih as_of klaim gold di rentang [valid_from, exact_valid_to) "
          "agar fakta pasti sesuai revisi.")


# ============================================================
# LANGKAH 6 - PARSING & CHUNKING
# ============================================================
def _clean_ws(text):
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _remove_noise(code):
    """Buang <ref>, galeri, berkas/gambar, dan kategori sebelum strip_code."""
    for node in list(code.filter_tags(recursive=True)):
        try:
            if str(node.tag).strip().lower() in ("ref", "references", "gallery"):
                code.remove(node)
        except ValueError:
            pass
    for wl in list(code.filter_wikilinks(recursive=True)):
        t = str(wl.title).strip().lower()
        if t.startswith(("berkas:", "file:", "gambar:", "image:", "kategori:", "category:")):
            try:
                code.remove(wl)
            except ValueError:
                pass


def _find_infobox(code):
    for recursive in (False, True):
        for tpl in code.filter_templates(recursive=recursive):
            name = str(tpl.name).strip().lower().replace("_", " ")
            if name.startswith(INFOBOX_PREFIXES):
                return tpl
    return None


def _infobox_dict(tpl):
    out = {}
    for p in tpl.params:
        key = str(p.name).strip()
        if not key or key.lower() in SKIP_INFOBOX_KEYS:
            continue
        val = _clean_ws(p.value.strip_code(normalize=True, collapse=True,
                                           keep_template_params=True).replace("\n", " "))
        if val:
            out[key] = val
    return out


def _chunk(text, max_words=CHUNK_WORDS):
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    chunks, cur, n = [], [], 0
    for p in paras:
        w = len(p.split())
        if w > max_words:
            if cur:
                chunks.append("\n".join(cur))
                cur, n = [], 0
            words = p.split()
            for i in range(0, len(words), max_words):
                chunks.append(" ".join(words[i:i + max_words]))
            continue
        if cur and n + w > max_words:
            chunks.append("\n".join(cur))
            cur, n = [], 0
        cur.append(p)
        n += w
    if cur:
        chunks.append("\n".join(cur))
    return chunks


def _sections(code):
    out = []
    for sec in code.get_sections(levels=[2], include_lead=True):
        raw = str(sec).lstrip()
        heads = sec.filter_headings(recursive=False)
        if raw.startswith("==") and heads:
            name = _clean_ws(heads[0].title.strip_code())
            body_nodes = str(sec)[len(str(heads[0])):]
        else:
            name, body_nodes = "Pembuka", str(sec)
        out.append((name, body_nodes))
    return out


def step_parse(args):
    import mwparserfromhell as mwp
    require(DOCS, "python data_prep/bolacek_corpus.py validity")
    wikitext = {s["doc_id"]: s["wikitext"] for s in read_jsonl(SNAP_CLEAN)}
    docs = read_jsonl(DOCS)

    passages, facts, no_infobox = [], [], []
    for doc in docs:
        code = mwp.parse(wikitext[doc["doc_id"]])
        _remove_noise(code)
        base = {k: doc[k] for k in ("doc_id", "title", "entity_type", "groups", "revid",
                                     "rev_timestamp", "valid_from", "valid_to", "exact_valid_to")}
        base.update({"lang": WIKI_LANG, "source_url": doc["url"], "license": LICENSE,
                     "chunking": CHUNKING_VERSION})

        # --- infobox -> satu passage + facts
        tpl = _find_infobox(code)
        if tpl is not None:
            info = _infobox_dict(tpl)
            if info:
                pid = f"{doc['doc_id']}#infobox"
                text = f"Data ringkas {doc['title']} (infobox). " + "; ".join(f"{k}: {v}" for k, v in info.items())
                passages.append({**base, "passage_id": pid, "section": "infobox",
                                 "chunk_index": 0, "text": text, "sha256": sha256_text(text)})
                for k, v in info.items():
                    facts.append({"doc_id": doc["doc_id"], "title": doc["title"],
                                  "entity_type": doc["entity_type"], "revid": doc["revid"],
                                  "valid_from": doc["valid_from"], "valid_to": doc["valid_to"] or "",
                                  "exact_valid_to": doc["exact_valid_to"] or "",
                                  "attribute": k, "value": v, "passage_id": pid})
            try:
                code.remove(tpl)
            except ValueError:
                pass
        else:
            no_infobox.append(doc["title"])

        # --- section -> chunk
        for si, (name, body) in enumerate(_sections(code)):
            if name.strip().lower() in SKIP_SECTIONS:
                continue
            text = _clean_ws(mwp.parse(body).strip_code(normalize=True, collapse=True))
            if len(text.split()) < 15:
                continue
            for ci, chunk in enumerate(_chunk(text)):
                full = f"{doc['title']} - {name}\n{chunk}"
                passages.append({**base, "passage_id": f"{doc['doc_id']}#s{si}c{ci}",
                                 "section": name, "chunk_index": ci,
                                 "text": full, "sha256": sha256_text(full)})

    write_jsonl(PASSAGES, passages)
    with open(FACTS, "w", newline="", encoding="utf-8") as f:
        fields = ["doc_id", "title", "entity_type", "revid", "valid_from", "valid_to",
                  "exact_valid_to", "attribute", "value", "passage_id"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(facts)

    n_unique = len({p["sha256"] for p in passages})
    print(f"[OK] {len(passages)} passage ({n_unique} teks unik) -> {PASSAGES}")
    print(f"[OK] {len(facts)} fakta infobox -> {FACTS}")
    if no_infobox:
        uniq = sorted(set(no_infobox))
        print(f"[!] {len(uniq)} artikel tanpa infobox terdeteksi (cek nama templatnya): {uniq[:10]}"
              + (" ..." if len(uniq) > 10 else ""))
    print("     Teks yang sama di beberapa revisi tetap disimpan karena masa berlakunya berbeda.")


# ============================================================
# LANGKAH 8 - SOURCE REGISTER
# ============================================================
def step_register(args):
    require(DOCS, "python data_prep/bolacek_corpus.py validity")
    docs = read_jsonl(DOCS)
    n_pass = defaultdict(int)
    for p in read_jsonl(PASSAGES):
        n_pass[p["doc_id"]] += 1
    fields = ["doc_id", "title", "entity_type", "groups", "revid", "rev_timestamp", "snapshot_date",
              "valid_from", "valid_to", "exact_valid_to", "url", "lang", "license", "sha256",
              "retrieved_at", "n_passages"]
    with open(REGISTER, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for d in docs:
            row = {k: d.get(k, "") for k in fields}
            row["groups"] = ";".join(d.get("groups", []))
            row["valid_to"] = d.get("valid_to") or ""
            row["exact_valid_to"] = d.get("exact_valid_to") or ""
            row["n_passages"] = n_pass.get(d["doc_id"], 0)
            w.writerow(row)
    print(f"[OK] Source register: {len(docs)} dokumen -> {REGISTER}")


# ============================================================
# LANGKAH 9 - INDEX
# ============================================================
def _tokenize(text):
    return re.findall(r"\w+", text.lower())


def _try_faiss():
    """FAISS opsional. Jika diblokir/tidak terpasang, pakai numpy (cukup untuk corpus kecil)."""
    try:
        import faiss
        return faiss
    except Exception as e:   # ImportError, DLL diblokir Application Control, dll.
        print(f"[i] FAISS tidak bisa dipakai ({type(e).__name__}); memakai pencarian numpy biasa.")
        return None


def dense_search(query_emb, emb, k):
    """Cari k tetangga terdekat (cosine; embedding sudah dinormalisasi) dengan numpy.
    Dipakai juga oleh modul retrieval nanti jika FAISS tidak tersedia."""
    import numpy as np
    scores = query_emb @ emb.T
    k = min(k, emb.shape[0])
    idx = np.argpartition(-scores, k - 1, axis=1)[:, :k]
    part = np.take_along_axis(scores, idx, axis=1)
    order = np.argsort(-part, axis=1)
    return np.take_along_axis(part, order, axis=1), np.take_along_axis(idx, order, axis=1)


def step_index(args):
    require(PASSAGES, "python data_prep/bolacek_corpus.py parse")
    try:
        import numpy as np
        from rank_bm25 import BM25Okapi
        from sentence_transformers import SentenceTransformer
    except Exception as e:
        sys.exit(f"[!] Paket index tidak bisa dibuka ({e}). Jalankan langkah index di Google Colab.")
    faiss = _try_faiss()

    passages = read_jsonl(PASSAGES)
    ids = [p["passage_id"] for p in passages]
    texts = [p["text"] for p in passages]

    print(f"[i] Membangun BM25 untuk {len(texts)} passage...")
    bm25 = BM25Okapi([_tokenize(t) for t in texts])
    with open(IDX / "bm25.pkl", "wb") as f:
        pickle.dump({"ids": ids, "bm25": bm25}, f)

    print(f"[i] Membuat embedding dengan {EMBED_MODEL} (GPU disarankan)...")
    model = SentenceTransformer(EMBED_MODEL)
    prefix = "passage: " if "e5" in EMBED_MODEL.lower() else ""
    emb = model.encode([prefix + t for t in texts], batch_size=32, normalize_embeddings=True,
                       show_progress_bar=True, convert_to_numpy=True).astype("float32")
    np.save(IDX / "embeddings.npy", emb)
    (IDX / "passage_ids.json").write_text(json.dumps(ids, ensure_ascii=False), encoding="utf-8")
    files = ["bm25.pkl", "embeddings.npy", "passage_ids.json"]
    if faiss is not None:
        index = faiss.IndexFlatIP(emb.shape[1])
        index.add(emb)
        faiss.write_index(index, str(IDX / "dense.faiss"))
        files.append("dense.faiss")

    manifest = {
        "created_at": now_iso(),
        "dense_backend": "faiss.IndexFlatIP" if faiss is not None else "numpy (exact cosine)",
        "embedding_model": EMBED_MODEL,
        "embedding_prefix": prefix,
        "chunking": CHUNKING_VERSION,
        "chunk_words": CHUNK_WORDS,
        "n_passages": len(ids),
        "dim": int(emb.shape[1]),
        "bm25_tokenizer": "regex \\w+ lowercase",
        "passages_sha256": sha256_file(PASSAGES),
        "files": {fn: sha256_file(IDX / fn) for fn in files},
    }
    (MANI / "index_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                             encoding="utf-8")
    print(f"[OK] Index BM25 + FAISS ({len(ids)} passage) -> {IDX}; manifest -> {MANI / 'index_manifest.json'}")


# ============================================================
# LANGKAH 10 - DUPLIKAT & NEAR-DUPLICATE
# ============================================================
def step_neardup(args):
    require(IDX / "embeddings.npy", "python data_prep/bolacek_corpus.py index")
    import numpy as np

    passages = {p["passage_id"]: p for p in read_jsonl(PASSAGES)}
    ids = json.loads((IDX / "passage_ids.json").read_text(encoding="utf-8"))
    emb = np.load(IDX / "embeddings.npy")

    rows, seen = [], set()

    # duplikat persis lintas artikel
    by_hash = defaultdict(list)
    for pid in ids:
        by_hash[passages[pid]["sha256"]].append(pid)
    for group in by_hash.values():
        titles = {passages[p]["title"] for p in group}
        if len(titles) > 1:
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    a, b = group[i], group[j]
                    if passages[a]["title"] != passages[b]["title"]:
                        seen.add((a, b))
                        rows.append({"passage_a": a, "passage_b": b, "similarity": 1.0,
                                     "jenis": "duplikat_persis_beda_artikel"})

    # near-duplicate (cosine) lintas artikel
    k = min(NEAR_DUP_K, len(ids))
    sims_all, nbrs_all = [], []
    for start in range(0, len(ids), 1024):          # per batch agar hemat memori
        s, n = dense_search(emb[start:start + 1024], emb, k)
        sims_all.append(s)
        nbrs_all.append(n)
    sims, nbrs = np.vstack(sims_all), np.vstack(nbrs_all)
    for i in range(len(ids)):
        for s, j in zip(sims[i], nbrs[i]):
            if j < 0 or j == i or s < NEAR_DUP_THRESHOLD:
                continue
            a, b = sorted((ids[i], ids[j]))
            if (a, b) in seen or passages[a]["title"] == passages[b]["title"]:
                continue
            seen.add((a, b))
            rows.append({"passage_a": a, "passage_b": b, "similarity": round(float(s), 4),
                         "jenis": "near_duplicate_beda_artikel"})

    out = MANI / "near_dup_report.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["passage_a", "passage_b", "similarity", "jenis", "keputusan"])
        w.writeheader()
        for r in sorted(rows, key=lambda r: -r["similarity"]):
            w.writerow({**r, "keputusan": ""})
    print(f"[OK] {len(rows)} pasangan duplikat/near-dup lintas artikel -> {out}")
    print("     Cek manual, isi kolom 'keputusan' (simpan/buang), dan laporkan jumlahnya.")
    print("     Passage identik antar revisi artikel yang sama sengaja tidak dihitung (versi berbeda).")


# ============================================================
# LANGKAH 7 - MANIFEST (dijalankan paling akhir)
# ============================================================
def step_manifest(args):
    files = []
    for folder in (CONFIG_DIR, RAW, PROC, MANI):
        for p in sorted(folder.glob("*")):
            if p.is_file() and p.name != "corpus_manifest.json":
                files.append(p)
    if REGISTER.exists():
        files.append(REGISTER)

    def count_lines(p):
        if p.suffix in (".jsonl", ".csv"):
            with open(p, encoding="utf-8") as f:
                return sum(1 for _ in f)
        return None

    docs = read_jsonl(DOCS)
    manifest = {
        "created_at": now_iso(),
        "source": f"{WIKI_LANG}.wikipedia.org via MediaWiki API",
        "license": LICENSE,
        "counts": {
            "documents": len(docs),
            "articles": len({d["title"] for d in docs}),
            "passages": len(read_jsonl(PASSAGES)),
        },
        "files": {p.relative_to(ROOT).as_posix(): {"sha256": sha256_file(p), "bytes": p.stat().st_size,
                           "lines": count_lines(p)} for p in files},
    }
    (MANI / "corpus_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                              encoding="utf-8")
    print(f"[OK] Manifest {len(files)} file -> {MANI / 'corpus_manifest.json'}")


# ============================================================
# LANGKAH 11 - LOCK & STATUS
# ============================================================
def step_lock(args):
    print("Kunci corpus dengan Git (jalankan di terminal):\n"
          "  git add config/ data/source_register.csv data/manifests/\n"
          "  git commit -m \"Corpus v1: snapshot Wikipedia terkunci\"\n"
          "  git tag corpus-v1\n"
          "File besar (data/raw, data/processed, data/index) simpan di Google Drive/DVC;\n"
          "hash-nya sudah tercatat di corpus_manifest.json dan index_manifest.json.\n"
          "Mulai sekarang JANGAN menjalankan fetch lagi untuk eksperimen.")


def step_status(args):
    docs = read_jsonl(DOCS)
    print(f"Revisi mentah   : {len(read_jsonl(SNAPSHOTS))}")
    print(f"Snapshot bersih : {len(read_jsonl(SNAP_CLEAN))}")
    print(f"Dokumen         : {len(docs)} (target >= {MIN_DOCS})")
    print(f"Artikel         : {len({d['title'] for d in docs})}")
    print(f"Passage         : {len(read_jsonl(PASSAGES))}")
    print(f"Error fetch     : {len(read_jsonl(FETCH_ERRORS))} (dicoba ulang saat fetch dijalankan lagi)")
    by_type = defaultdict(int)
    for d in docs:
        by_type[d.get("entity_type") or "?"] += 1
    if by_type:
        print("Per entity_type : " + ", ".join(f"{k}={v}" for k, v in sorted(by_type.items())))


def step_all(args):
    for name, fn in [("fetch", step_fetch), ("clean", step_clean), ("validity", step_validity),
                     ("parse", step_parse), ("register", step_register), ("index", step_index),
                     ("neardup", step_neardup), ("manifest", step_manifest)]:
        print(f"\n===== {name.upper()} =====")
        fn(args)
    print()
    step_status(args)
    print()
    step_lock(args)


STEPS = {
    "findcat": step_findcat, "seeds": step_seeds, "fetch": step_fetch, "clean": step_clean, "validity": step_validity,
    "parse": step_parse, "register": step_register, "index": step_index,
    "neardup": step_neardup, "manifest": step_manifest, "lock": step_lock,
    "status": step_status, "all": step_all,
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="BolaCek corpus pipeline")
    ap.add_argument("step", choices=list(STEPS))
    ap.add_argument("query", nargs="*", help="kata kunci untuk 'findcat'")
    ap.add_argument("--overwrite", action="store_true", help="timpa config/seed_list.csv saat 'seeds'")
    args = ap.parse_args()
    if "GANTI_EMAIL" in USER_AGENT and args.step in ("findcat", "seeds", "fetch", "all"):
        print("[!] Ganti email di USER_AGENT dulu (kebijakan Wikimedia).")
    STEPS[args.step](args)