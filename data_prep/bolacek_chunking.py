#!/usr/bin/env python3
"""
BolaCek - Varian chunking untuk ablation A1 (fixed vs heading-aware vs hierarchical)
=====================================================================================

Hanya bagian TEKS ARTIKEL Wikipedia yang dipotong berbeda. Supaya hanya satu variabel
yang berubah, dua hal dibuat SAMA di semua varian:
  - passage infobox Wikipedia (disalin dari corpus v1)
  - passage Wikidata (disalin dari corpus v2; strukturnya per properti, bukan artikel)
Setiap varian memakai teks bersih yang sama (pembersihan identik dengan v1) dan
batas panjang potongan utama yang sama (300 kata), kecuali anak di hierarchical.

Varian:
  fixed         Seluruh teks artikel (tanpa memperhatikan heading) dipotong setiap
                300 kata, tanpa overlap. Prefix hanya judul artikel.
  heading       = chunking v1 (section_v1): potong per section level-2, maks 300 kata,
                prefix "Judul - Section". Disalin dari corpus v2 apa adanya.
  hierarchical  Dua tingkat. INDUK = section level-2 (maks 600 kata). ANAK = potongan
                kecil (maks 100 kata) di dalam sub-section level-3, prefix jalur heading
                "Judul > Section > Subsection". Yang diindeks: ANAK. Saat dipakai,
                anak bisa diganti induknya (small-to-big) lewat parent_id.

Output (data/processed/chunking/):
  4 kumpulan data utama
    wikipedia_fixed.jsonl          teks artikel, varian fixed
    wikipedia_heading.jsonl        teks artikel, varian heading-aware (= v1)
    wikipedia_hierarchical.jsonl   teks artikel, varian hierarchical (ANAK, yang diindeks)
    wikidata.jsonl                 kalimat Wikidata (sama untuk semua varian)
  file pendukung
    wikipedia_infobox.jsonl                passage infobox (sama untuk semua varian)
    wikipedia_hierarchical_parents.jsonl   INDUK hierarchical (konteks, tidak diindeks)
  Index varian X = wikipedia_X + wikipedia_infobox + wikidata.

Perintah:
  build    -> tulis file-file di atas
  index    -> BM25 + dense per varian -> data/index_chunking/<varian>/
  stats    -> statistik per varian -> data/manifests/chunking_stats.json
  all      -> build, index, stats
"""

import argparse
import json
import pickle
import re
from collections import Counter

from bolacek_corpus import (PROC, DATA, MANI, SNAP_CLEAN, DOCS, PASSAGES as V1_PASSAGES,
                            SKIP_SECTIONS, EMBED_MODEL, WIKI_LANG, LICENSE,
                            read_jsonl, write_jsonl, sha256_text, sha256_file, now_iso,
                            _remove_noise, _find_infobox, _sections, _clean_ws, _chunk,
                            _tokenize, _try_faiss)
from bolacek_corpus_v2 import WD_PASSAGES

CH_PROC = PROC / "chunking"
CH_IDX = DATA / "index_chunking"
VARIANTS = ("fixed", "heading", "hierarchical")
FIXED_WORDS = 300
PARENT_WORDS = 600
CHILD_WORDS = 100

F_WIKI = {v: CH_PROC / f"wikipedia_{v}.jsonl" for v in VARIANTS}
F_INFOBOX = CH_PROC / "wikipedia_infobox.jsonl"
F_PARENTS = CH_PROC / "wikipedia_hierarchical_parents.jsonl"
F_WIKIDATA = CH_PROC / "wikidata.jsonl"


def variant_rows(v):
    """Passage yang diindeks untuk varian v: artikel varian v + infobox + Wikidata."""
    return read_jsonl(F_WIKI[v]) + read_jsonl(F_INFOBOX) + read_jsonl(F_WIKIDATA)


# ------------------------------------------------------------
# Teks bersih per section (pembersihan sama dengan v1)
# ------------------------------------------------------------
# Kode gambar jersey di infobox klub dan timnas, misalnya "pattern_b1: _vneckblack; body1: 00008b".
KIT_KEY = re.compile(r"pattern_\w+|(leftarm|rightarm|body|shorts|socks)\d*")


def drop_kit(passage):
    """Infobox tanpa kode jersey. Corpus v1 tidak diubah; pembersihan hanya di data yang diindeks."""
    head, mark, body = passage["text"].partition("(infobox). ")
    kept = [part for part in body.split("; ") if not KIT_KEY.fullmatch(part.split(": ")[0].strip())]
    text = head + mark + "; ".join(kept)
    return {**passage, "text": text, "sha256": sha256_text(text)}


def clean_text(mwp, wikitext):
    return _clean_ws(mwp.parse(wikitext).strip_code(normalize=True, collapse=True))


def subsections(mwp, body):
    """Pecah isi section level-2 menjadi [(nama_sub atau None, teks_bersih)]."""
    code = mwp.parse(body)
    out = []
    for sec in code.get_sections(levels=[3], include_lead=True):
        raw = str(sec).lstrip()
        heads = sec.filter_headings(recursive=False)
        if raw.startswith("===") and heads:
            name = _clean_ws(heads[0].title.strip_code())
            text = clean_text(mwp, str(sec)[len(str(heads[0])):])
        else:
            name, text = None, clean_text(mwp, str(sec))
        if text:
            out.append((name, text))
    return out


def split_long(paragraph, max_words):
    """Pecah paragraf panjang per kalimat; kalimat yang sendirian terlalu panjang dipotong per kata."""
    if len(paragraph.split()) <= max_words:
        return [paragraph]
    sents = re.split(r"(?<=[.!?])\s+", paragraph)
    out, cur, n = [], [], 0
    for s in sents:
        w = s.split()
        if len(w) > max_words:
            if cur:
                out.append(" ".join(cur))
                cur, n = [], 0
            out += [" ".join(w[i:i + max_words]) for i in range(0, len(w), max_words)]
            continue
        if cur and n + len(w) > max_words:
            out.append(" ".join(cur))
            cur, n = [], 0
        cur.append(s)
        n += len(w)
    if cur:
        out.append(" ".join(cur))
    return out


def group_paras(paras, max_words):
    """Gabungkan paragraf berurutan sampai max_words (paragraf terlalu panjang dipecah dulu)."""
    units = [u for p in paras for u in split_long(p, max_words)]
    groups, cur, n = [], [], 0
    for u in units:
        w = len(u.split())
        if cur and n + w > max_words:
            groups.append(cur)
            cur, n = [], 0
        cur.append(u)
        n += w
    if cur:
        groups.append(cur)
    return groups


# ------------------------------------------------------------
# Build
# ------------------------------------------------------------
def step_build(args):
    import mwparserfromhell as mwp
    wikitext = {s["doc_id"]: s["wikitext"] for s in read_jsonl(SNAP_CLEAN)}
    docs = read_jsonl(DOCS)
    v1 = read_jsonl(V1_PASSAGES)
    infobox = [drop_kit(p) for p in v1 if p["section"] == "infobox"]
    v1_body = [p for p in v1 if p["section"] != "infobox"]
    wd = read_jsonl(WD_PASSAGES)
    for p in infobox + v1_body:
        p.setdefault("source", "wikipedia")

    fixed, hier_children, hier_parents = [], [], []
    for doc in docs:
        code = mwp.parse(wikitext[doc["doc_id"]])
        _remove_noise(code)
        tpl = _find_infobox(code)
        if tpl is not None:
            try:
                code.remove(tpl)
            except ValueError:
                pass
        base = {k: doc[k] for k in ("doc_id", "title", "entity_type", "groups", "revid",
                                     "rev_timestamp", "valid_from", "valid_to", "exact_valid_to")}
        base.update({"source": "wikipedia", "lang": WIKI_LANG, "source_url": doc["url"],
                     "license": LICENSE})
        title = doc["title"]

        all_paras = []      # untuk fixed
        ci_child = 0
        for si, (name, body) in enumerate(_sections(code)):
            if name.strip().lower() in SKIP_SECTIONS:
                continue
            subs = subsections(mwp, body)
            sec_text = "\n".join(t for _, t in subs)
            if len(sec_text.split()) < 15:      # aturan v1: section terlalu pendek dibuang
                continue
            # --- fixed: kumpulkan teks section (heading level-3 ikut sebagai baris biasa,
            #     seperti v1); heading level-2 tidak dipakai
            for sub, text in subs:
                if sub:
                    all_paras.append(sub)
                all_paras += [p for p in text.split("\n") if p.strip()]

            # --- hierarchical: induk = section level-2 (dipotong per 600 kata),
            #     anak = potongan <=100 kata di dalam tiap sub-section
            flat = []   # (sub, paragraf)
            for sub, text in subs:
                flat += [(sub, p) for p in text.split("\n") if p.strip()]
            parents_groups, cur, n = [], [], 0
            for sub, p in flat:
                for u in split_long(p, PARENT_WORDS):
                    w = len(u.split())
                    if cur and n + w > PARENT_WORDS:
                        parents_groups.append(cur)
                        cur, n = [], 0
                    cur.append((sub, u))
                    n += w
            if cur:
                parents_groups.append(cur)
            for pi, pg in enumerate(parents_groups):
                parent_id = f"{doc['doc_id']}#h{si}p{pi}"
                lines, last = [], object()
                for sub, u in pg:
                    if sub != last and sub:
                        lines.append(f"[{sub}]")
                    last = sub
                    lines.append(u)
                ptext = f"{title} > {name}\n" + "\n".join(lines)
                hier_parents.append({**base, "passage_id": parent_id, "level": "parent",
                                     "section": name, "heading_path": f"{title} > {name}",
                                     "chunking": "hierarchical_v1", "chunk_index": pi,
                                     "text": ptext, "sha256": sha256_text(ptext)})
                # anak: per sub-section di dalam induk ini
                runs, cur_sub, cur_paras = [], object(), []
                for sub, u in pg:
                    if sub != cur_sub and cur_paras:
                        runs.append((cur_sub, cur_paras))
                        cur_paras = []
                    cur_sub = sub
                    cur_paras.append(u)
                if cur_paras:
                    runs.append((cur_sub, cur_paras))
                for sub, paras in runs:
                    path = f"{title} > {name}" + (f" > {sub}" if sub else "")
                    for g in group_paras(paras, CHILD_WORDS):
                        ctext = f"{path}\n" + "\n".join(g)
                        hier_children.append({**base, "passage_id": f"{doc['doc_id']}#h{si}c{ci_child}",
                                              "level": "child", "parent_id": parent_id,
                                              "section": name, "subsection": sub or "",
                                              "heading_path": path, "chunking": "hierarchical_v1",
                                              "chunk_index": ci_child,
                                              "text": ctext, "sha256": sha256_text(ctext)})
                        ci_child += 1

        # --- fixed: seluruh teks artikel, potong tiap 300 kata tanpa memperhatikan struktur
        words = " ".join(all_paras).split()
        for ci in range(0, len(words), FIXED_WORDS):
            chunk = " ".join(words[ci:ci + FIXED_WORDS])
            text = f"{title}\n{chunk}"
            fixed.append({**base, "passage_id": f"{doc['doc_id']}#f{ci // FIXED_WORDS}",
                          "section": "", "chunking": f"fixed_{FIXED_WORDS}w",
                          "chunk_index": ci // FIXED_WORDS, "text": text, "sha256": sha256_text(text)})

    CH_PROC.mkdir(parents=True, exist_ok=True)
    out = {F_WIKI["fixed"]: fixed, F_WIKI["heading"]: v1_body, F_WIKI["hierarchical"]: hier_children,
           F_WIKIDATA: wd, F_INFOBOX: infobox, F_PARENTS: hier_parents}
    for path, rows in out.items():
        write_jsonl(path, rows)
        print(f"[OK] {path.name:40s} {len(rows):6d} passage")
    for v in VARIANTS:
        n = len(out[F_WIKI[v]]) + len(infobox) + len(wd)
        print(f"     index {v:13s} = {len(out[F_WIKI[v]])} artikel + {len(infobox)} infobox "
              f"+ {len(wd)} wikidata = {n}")


# ------------------------------------------------------------
# Index & statistik
# ------------------------------------------------------------
def step_index(args):
    import numpy as np
    from rank_bm25 import BM25Okapi
    from sentence_transformers import SentenceTransformer
    faiss = _try_faiss()
    model = SentenceTransformer(EMBED_MODEL)
    for v in (args.only or VARIANTS):
        rows = variant_rows(v)
        ids, texts = [r["passage_id"] for r in rows], [r["text"] for r in rows]
        d = CH_IDX / v
        d.mkdir(parents=True, exist_ok=True)
        bm25 = BM25Okapi([_tokenize(t) for t in texts])
        with open(d / "bm25.pkl", "wb") as f:
            pickle.dump({"ids": ids, "bm25": bm25}, f)
        emb = model.encode(["passage: " + t for t in texts], batch_size=64, normalize_embeddings=True,
                           show_progress_bar=False, convert_to_numpy=True).astype("float32")
        np.save(d / "embeddings.npy", emb)
        (d / "passage_ids.json").write_text(json.dumps(ids, ensure_ascii=False), encoding="utf-8")
        files = ["bm25.pkl", "embeddings.npy", "passage_ids.json"]
        if faiss is not None:
            index = faiss.IndexFlatIP(emb.shape[1])
            index.add(emb)
            faiss.write_index(index, str(d / "dense.faiss"))
            files.append("dense.faiss")
        man = {"created_at": now_iso(), "variant": v, "embedding_model": EMBED_MODEL,
               "embedding_prefix": "passage: ", "n_passages": len(ids),
               "input_files": {p.name: sha256_file(p) for p in (F_WIKI[v], F_INFOBOX, F_WIKIDATA)},
               "files": {fn: sha256_file(d / fn) for fn in files}}
        (d / "index_manifest.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
        print(f"[OK] index {v}: {len(ids)} passage -> {d}")


def step_stats(args):
    stats = {"created_at": now_iso(),
             "settings": {"fixed_words": FIXED_WORDS, "heading_max_words": 300,
                          "hier_parent_words": PARENT_WORDS, "hier_child_words": CHILD_WORDS},
             "variants": {}}
    for v in VARIANTS:
        rows = variant_rows(v)
        art = read_jsonl(F_WIKI[v])
        lens = sorted(len(r["text"].split()) for r in art)
        idx_dir = CH_IDX / v
        size = sum(p.stat().st_size for p in idx_dir.glob("*") if p.is_file()) if idx_dir.exists() else None
        s = {"n_indexed": len(rows), "n_article_chunks": len(art),
             "article_words_mean": round(sum(lens) / len(lens), 1) if lens else 0,
             "article_words_median": lens[len(lens) // 2] if lens else 0,
             "article_words_max": lens[-1] if lens else 0,
             "index_bytes": size,
             "article_file_sha256": sha256_file(F_WIKI[v])}
        if v == "hierarchical":
            par = read_jsonl(F_PARENTS)
            pl = sorted(len(r["text"].split()) for r in par)
            s.update({"n_parents": len(par), "parent_words_mean": round(sum(pl) / len(pl), 1),
                      "parent_words_max": pl[-1]})
        stats["variants"][v] = s
    (MANI / "chunking_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    for v, s in stats["variants"].items():
        print(v, s)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="BolaCek varian chunking (A1)")
    ap.add_argument("step", choices=["build", "index", "stats", "all"])
    ap.add_argument("--only", nargs="+", choices=VARIANTS)
    args = ap.parse_args()
    if args.step in ("build", "all"):
        step_build(args)
    if args.step in ("index", "all"):
        step_index(args)
    if args.step in ("stats", "all"):
        step_stats(args)
