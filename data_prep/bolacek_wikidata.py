#!/usr/bin/env python3
"""
BolaCek - Pengambilan corpus v2: Wikidata (sumber kedua)
========================================================

Subjek = artikel yang sama dengan corpus v1 (judul diambil dari
data/raw/snapshots.jsonl). Setiap item Wikidata diambil pada 12 tanggal
snapshot yang sama (config/snapshot_dates.json): revisi terakhir SEBELUM
tiap tanggal. Revisi yang sama di beberapa tanggal disimpan sekali.

Perintah:
  qids    -> petakan judul Wikipedia -> QID Wikidata (lewat pageprops)
  fetch   -> ambil revisi item per tanggal snapshot (bisa dilanjutkan)
  labels  -> ambil label id/en untuk semua QID/PID yang dirujuk statement
  report  -> laporan coverage: subjek tanpa item, tanggal sebelum item dibuat
  status  -> ringkasan jumlah data
  all     -> qids, fetch, labels, report

Lisensi data: Wikidata CC0 1.0.
"""

import argparse
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests

from bolacek_corpus import (USER_AGENT, SLEEP, RAW, MANI, SNAPSHOTS, load_dates,
                            read_jsonl, write_jsonl, append_jsonl, now_iso,
                            sha256_text)

WD_API = "https://www.wikidata.org/w/api.php"
WP_API = "https://id.wikipedia.org/w/api.php"
LICENSE = "CC0 1.0"

WD_RAW = RAW / "wikidata"
WD_RAW.mkdir(parents=True, exist_ok=True)
QID_MAP = WD_RAW / "qid_map.csv"
WD_FETCH_LOG = WD_RAW / "fetch_log.jsonl"
WD_SNAPSHOTS = WD_RAW / "snapshots.jsonl"
WD_ERRORS = WD_RAW / "fetch_errors.jsonl"
WD_LABELS = WD_RAW / "labels.json"
WD_COVERAGE = MANI / "wikidata_coverage.csv"

KEEP_LANGS = ("id", "en")
KEEP_SITELINKS = ("idwiki", "enwiki")
# Properti yang paling relevan untuk klaim sepak bola (dipakai di laporan).
KEY_PROPS = {
    "P54": "klub/tim (pemain)",
    "P286": "pelatih kepala",
    "P6087": "dilatih oleh / klub pelatih",
    "P413": "posisi",
    "P569": "tanggal lahir",
    "P27": "kewarganegaraan",
    "P1532": "negara yang dibela",
    "P115": "stadion kandang",
    "P118": "liga",
    "P1344": "peserta (turnamen)",
}

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": USER_AGENT})


def api_get(url, params, max_retries=10):
    params = {**params, "format": "json", "formatversion": 2, "maxlag": 5}
    last = None
    for attempt in range(max_retries):
        try:
            r = SESSION.get(url, params=params, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 2 ** attempt * 2))
                continue
            r.raise_for_status()
            data = r.json()
            if "error" in data:
                if data["error"].get("code") == "maxlag":
                    time.sleep(int(r.headers.get("Retry-After", 5) or 5))
                    continue
                raise RuntimeError(f"API error: {data['error']}")
            return data
        except (requests.ConnectionError, requests.Timeout, ValueError) as e:
            last = e
            time.sleep(min(60, 2 ** attempt * 2))
    raise RuntimeError(f"Gagal setelah {max_retries} percobaan: {last}")


# ------------------------------------------------------------
# Subjek = judul artikel corpus v1
# ------------------------------------------------------------
def load_subjects():
    if not SNAPSHOTS.exists():
        sys.exit(f"[!] {SNAPSHOTS} belum ada (corpus v1).")
    subj = {}
    for r in read_jsonl(SNAPSHOTS):
        subj.setdefault(r["title"], {"title": r["title"], "entity_type": r["entity_type"],
                                     "groups": r["groups"]})
    return list(subj.values())


def step_qids(args):
    subjects = load_subjects()
    rows = []
    titles = [s["title"] for s in subjects]
    found = {}
    for i in range(0, len(titles), 50):
        batch = titles[i:i + 50]
        data = api_get(WP_API, {"action": "query", "titles": "|".join(batch),
                                "prop": "pageprops", "ppprop": "wikibase_item", "redirects": 1})
        q = data.get("query", {})
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {r["from"]: r["to"] for r in q.get("redirects", [])}
        props = {p["title"]: p.get("pageprops", {}).get("wikibase_item") for p in q.get("pages", [])}
        for t in batch:
            final = redir.get(norm.get(t, t), norm.get(t, t))
            found[t] = props.get(final)
        time.sleep(SLEEP)
    for s in subjects:
        rows.append({"title": s["title"], "entity_type": s["entity_type"],
                     "groups": ";".join(s["groups"]), "qid": found.get(s["title"]) or ""})
    with open(QID_MAP, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["title", "entity_type", "groups", "qid"])
        w.writeheader()
        w.writerows(rows)
    missing = [r["title"] for r in rows if not r["qid"]]
    print(f"[OK] {len(rows) - len(missing)}/{len(rows)} subjek punya QID -> {QID_MAP}")
    if missing:
        print(f"[!] Tanpa item Wikidata: {missing}")


def load_qid_map():
    if not QID_MAP.exists():
        sys.exit("[!] Jalankan dulu: python data_prep/bolacek_wikidata.py qids")
    with open(QID_MAP, encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------
# Fetch revisi per tanggal
# ------------------------------------------------------------
def slim_entity(ent):
    """Simpan bagian yang dipakai: claims utuh, label/alias/deskripsi id+en,
    sitelink idwiki+enwiki. SHA-256 konten asli tetap dicatat."""
    if "redirect" in ent and "claims" not in ent:
        return {"redirect": ent.get("redirect"), "entity": ent.get("entity")}

    def d(key):  # revisi lama menyimpan field kosong sebagai [] bukan {}
        v = ent.get(key)
        return v if isinstance(v, dict) else {}

    return {
        "id": ent.get("id"),
        "type": ent.get("type"),
        "labels": {k: v["value"] for k, v in d("labels").items() if k in KEEP_LANGS},
        "descriptions": {k: v["value"] for k, v in d("descriptions").items() if k in KEEP_LANGS},
        "aliases": {k: [a["value"] for a in v] for k, v in d("aliases").items() if k in KEEP_LANGS},
        "sitelinks": {k: v.get("title") for k, v in d("sitelinks").items() if k in KEEP_SITELINKS},
        "claims": d("claims"),
    }


def fetch_revision_as_of(qid, date_iso):
    data = api_get(WD_API, {"action": "query", "prop": "revisions", "titles": qid,
                            "rvlimit": 1, "rvdir": "older", "rvstart": date_iso,
                            "rvprop": "ids|timestamp|comment|tags|size|content", "rvslots": "main"})
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing") or "revisions" not in pages[0]:
        return None
    return pages[0]["revisions"][0]


def fetch_next_revision(qid, revid):
    data = api_get(WD_API, {"action": "query", "prop": "revisions", "titles": qid,
                            "rvlimit": 2, "rvdir": "newer", "rvstartid": revid,
                            "rvprop": "ids|timestamp"})
    revs = data.get("query", {}).get("pages", [{}])[0].get("revisions", [])
    if len(revs) > 1:
        return revs[1]["timestamp"], revs[1]["revid"]
    return None, None


def step_fetch(args):
    targets = [r for r in load_qid_map() if r["qid"]]
    dates = load_dates()
    done = {(r["qid"], r["snapshot_date"]) for r in read_jsonl(WD_FETCH_LOG)}
    seen = {r["revid"] for r in read_jsonl(WD_SNAPSHOTS)}
    todo = sum(1 for t in targets for d in dates if (t["qid"], d) not in done)
    print(f"[i] {len(targets)} item x {len(dates)} tanggal; {todo} pasangan tersisa.")
    k = 0
    for t in targets:
        qid = t["qid"]
        for d in dates:
            if (qid, d) in done:
                continue
            k += 1
            try:
                rev = fetch_revision_as_of(qid, d)
                entry = {"title": t["title"], "qid": qid, "snapshot_date": d,
                         "revid": rev["revid"] if rev else None, "retrieved_at": now_iso()}
                if rev and rev["revid"] not in seen:
                    content = rev.get("slots", {}).get("main", {}).get("content")
                    if content is None:
                        entry["note"] = "content_hidden"
                    else:
                        ent = json.loads(content)
                        time.sleep(SLEEP)
                        nxt_ts, nxt_id = fetch_next_revision(qid, rev["revid"])
                        append_jsonl(WD_SNAPSHOTS, {
                            "doc_id": f"{qid}@{rev['revid']}",
                            "source": "wikidata",
                            "qid": qid,
                            "title": t["title"],
                            "entity_type": t["entity_type"],
                            "groups": [g for g in t["groups"].split(";") if g],
                            "revid": rev["revid"],
                            "parentid": rev.get("parentid"),
                            "rev_timestamp": rev["timestamp"],
                            "snapshot_date": d,
                            "comment": rev.get("comment", ""),
                            "tags": rev.get("tags", []),
                            "size": rev.get("size"),
                            "next_rev_id": nxt_id,
                            "next_rev_timestamp": nxt_ts,
                            "entity": slim_entity(ent),
                            "sha256_full": sha256_text(content),
                            "url": f"https://www.wikidata.org/w/index.php?oldid={rev['revid']}",
                            "license": LICENSE,
                            "retrieved_at": now_iso(),
                        })
                        seen.add(rev["revid"])
                append_jsonl(WD_FETCH_LOG, entry)
            except Exception as e:
                append_jsonl(WD_ERRORS, {"qid": qid, "title": t["title"], "snapshot_date": d,
                                         "error": str(e), "at": now_iso()})
                print(f"  [!] {qid} {t['title']} @ {d}: {e}")
            if k % 25 == 0:
                print(f"  ... {k}/{todo} pasangan, {len(seen)} revisi unik", flush=True)
            time.sleep(SLEEP)
    print(f"[OK] Fetch selesai: {len(seen)} revisi unik di {WD_SNAPSHOTS}")


# ------------------------------------------------------------
# Label untuk QID/PID yang dirujuk
# ------------------------------------------------------------
def _walk_ids(claims, out):
    for pid, stmts in claims.items():
        out.add(pid)
        for st in stmts:
            snaks = [st.get("mainsnak", {})]
            for qs in (st.get("qualifiers") or {}).values():
                snaks.extend(qs)
            for sn in snaks:
                out.add(sn.get("property"))
                v = (sn.get("datavalue") or {}).get("value")
                if isinstance(v, dict) and v.get("id"):
                    out.add(v["id"])


def step_labels(args):
    ids = set()
    for r in read_jsonl(WD_SNAPSHOTS):
        _walk_ids(r["entity"].get("claims", {}), ids)
    ids.discard(None)
    labels = json.loads(WD_LABELS.read_text(encoding="utf-8")) if WD_LABELS.exists() else {}
    todo = sorted(i for i in ids if i not in labels)
    print(f"[i] {len(ids)} id dirujuk, {len(todo)} label belum diambil.")
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        data = api_get(WD_API, {"action": "wbgetentities", "ids": "|".join(batch),
                                "props": "labels", "languages": "id|en"})
        for eid, ent in data.get("entities", {}).items():
            lb = ent.get("labels", {})
            labels[eid] = {k: lb[k]["value"] for k in KEEP_LANGS if k in lb}
        time.sleep(SLEEP)
    WD_LABELS.write_text(json.dumps(labels, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"[OK] {len(labels)} label -> {WD_LABELS} (label versi terkini, bukan per tanggal)")


# ------------------------------------------------------------
# Laporan coverage
# ------------------------------------------------------------
def has_dated(stmts):
    for st in stmts:
        q = st.get("qualifiers") or {}
        if "P580" in q or "P582" in q:
            return True
    return False


def step_report(args):
    qmap = load_qid_map()
    dates = load_dates()
    log = read_jsonl(WD_FETCH_LOG)
    snaps = {r["revid"]: r for r in read_jsonl(WD_SNAPSHOTS)}
    by_qid = defaultdict(list)
    for e in log:
        by_qid[e["qid"]].append(e)

    rows = []
    for r in qmap:
        row = {"title": r["title"], "entity_type": r["entity_type"], "qid": r["qid"]}
        entries = sorted(by_qid.get(r["qid"], []), key=lambda e: e["snapshot_date"]) if r["qid"] else []
        present = [e for e in entries if e["revid"]]
        row["dates_present"] = len(present)
        row["dates_absent"] = ";".join(e["snapshot_date"][:10] for e in entries if not e["revid"])
        row["unique_revs"] = len({e["revid"] for e in present})
        latest = snaps.get(present[-1]["revid"]) if present else None
        claims = latest["entity"].get("claims", {}) if latest else {}
        row["redirect"] = "1" if latest and "redirect" in latest["entity"] else ""
        row["n_props_latest"] = len(claims)
        row["n_statements_latest"] = sum(len(v) for v in claims.values())
        for pid in KEY_PROPS:
            st = claims.get(pid, [])
            row[pid] = "" if not st else (f"{len(st)}d" if has_dated(st) else f"{len(st)}")
        rows.append(row)

    fields = ["title", "entity_type", "qid", "dates_present", "dates_absent", "unique_revs",
              "redirect", "n_props_latest", "n_statements_latest", *KEY_PROPS]
    with open(WD_COVERAGE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    no_qid = [r for r in rows if not r["qid"]]
    partial = [r for r in rows if r["qid"] and r["dates_absent"]]
    errors = read_jsonl(WD_ERRORS)
    done_pairs = {(e["qid"], e["snapshot_date"]) for e in log}
    unresolved = [e for e in errors if (e["qid"], e["snapshot_date"]) not in done_pairs]
    print(f"Subjek: {len(rows)} | punya QID: {len(rows) - len(no_qid)} | tanpa QID: {len(no_qid)}")
    for r in no_qid:
        print(f"  - TANPA ITEM: {r['title']} ({r['entity_type']})")
    print(f"Item yang belum ada di sebagian tanggal (item dibuat belakangan): {len(partial)}")
    for r in partial:
        print(f"  - {r['title']} [{r['qid']}] absen: {r['dates_absent']}")
    print(f"Revisi unik: {len(snaps)} | pasangan (item, tanggal) tercatat: {len(log)} "
          f"dari {sum(1 for r in rows if r['qid']) * len(dates)} | error belum terselesaikan: {len(unresolved)}")
    print(f"[OK] Laporan -> {WD_COVERAGE}")


def step_status(args):
    print(f"qid_map: {len(load_qid_map()) if QID_MAP.exists() else 0} baris")
    print(f"fetch_log: {len(read_jsonl(WD_FETCH_LOG))} | snapshots: {len(read_jsonl(WD_SNAPSHOTS))} "
          f"| errors: {len(read_jsonl(WD_ERRORS))}")


def step_all(args):
    for fn in (step_qids, step_fetch, step_labels, step_report):
        fn(args)


def main():
    p = argparse.ArgumentParser(description="BolaCek corpus v2: Wikidata")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in [("qids", step_qids), ("fetch", step_fetch), ("labels", step_labels),
                     ("report", step_report), ("status", step_status), ("all", step_all)]:
        sub.add_parser(name).set_defaults(func=fn)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
