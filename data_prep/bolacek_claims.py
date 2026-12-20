#!/usr/bin/env python3
"""
BolaCek - generator klaim benchmark (template), pool potongan, dan lembar anotasi.

Alur (disepakati 2026-12-20): klaim dibuat SCRIPT dari data terstruktur corpus
(infobox Wikipedia + pernyataan Wikidata), lalu diperiksa A (Althafino), lalu
dianotasi blind oleh B (Affan) dan C (Tio).

Langkah:
  candidates   -> semua kandidat klaim + label draf + dasar label draf
                  benchmark/claims/candidates.jsonl
  select       -> pilih klaim test (±110) dan latihan (10) sesuai target slice/label
                  benchmark/claims/test_claims.jsonl, latihan_claims.jsonl
  pool         -> pool potongan per klaim: top-10 BM25 + top-10 dense (indeks varian
                  `heading`), hanya potongan yang berlaku pada as_of, + potongan asal
                  bahan; duplikat dibuang; urutan diacak (seed tetap)
                  benchmark/claims/pools.jsonl
  review       -> lembar pemeriksaan untuk A: benchmark/claims/review_A_Althafino.xlsx
  apply-review -> baca hasil pemeriksaan A (hapus / ganti kalimat / ganti label draf)
  sheets       -> lembar anotasi (tanpa label draf) ke folder annotator:
                  lembar_latihan.xlsx, lembar_B.xlsx / lembar_C.xlsx
  dev          -> klaim dev (±105) dengan label draf: benchmark/claims/dev_claims.jsonl.
                  Teksnya tidak ada di test/latihan; tidak mengubah file test.
  all          -> candidates, select, pool, review, sheets

Semua acak memakai seed 20261220 sehingga hasil bisa diulang.
as_of selalu salah satu dari 12 tanggal snapshot (1 Jan / 1 Jul 2021-2026). Untuk tanggal
snapshot D, revisi snapshot selalu memenuhi valid_from <= D < exact_valid_to, jadi
potongannya pasti berlaku pada D.
"""

import argparse
import collections
import csv
import json
import os
import pickle
import random
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmark"))
from sheets import build_sheet, PEOPLE, OUT as ANN_OUT  # noqa: E402

SEED = 20261220
DATES = [f"{y}-{m}-01" for y in range(2021, 2027) for m in ("01", "07")]
HOME = Path(os.environ.get("BOLACEK_HOME", ROOT))  # bolacek_train.py memakai folder terpisah
CH = HOME / "data" / "processed" / "chunking"
F_WIKI = CH / "wikipedia_heading.jsonl"
F_INFOBOX = CH / "wikipedia_infobox.jsonl"
F_WIKIDATA = CH / "wikidata.jsonl"
F_STMT = HOME / "data" / "processed" / "wikidata" / "statements.csv"
IDX = ROOT / "data" / "index_chunking" / "heading"
EMBED_MODEL = "intfloat/multilingual-e5-base"

OUTD = ROOT / "benchmark" / "claims"
F_CAND = OUTD / "candidates.jsonl"
F_TEST = OUTD / "test_claims.jsonl"
F_LAT = OUTD / "latihan_claims.jsonl"
F_DEV = OUTD / "dev_claims.jsonl"
F_POOL = OUTD / "pools.jsonl"
F_REVIEW = OUTD / f"review_A_{PEOPLE['A']}.xlsx"
GEN_VERSION = "template_v2"

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]

# Target test (bagian 5.1 README). (jenis, label) -> jumlah
QUOTA_TEST = {
    ("temporal_club", "SUPPORTED"): 7, ("temporal_club", "REFUTED"): 7,
    ("temporal_coach", "SUPPORTED"): 4, ("temporal_coach", "REFUTED"): 4,
    ("season_winner", "SUPPORTED"): 2, ("season_winner", "REFUTED"): 2,
    ("season_ongoing", "NOT_ENOUGH_EVIDENCE"): 7,
    ("easy", "SUPPORTED"): 10, ("easy", "REFUTED"): 10,
    ("numeric", "SUPPORTED"): 6, ("numeric", "REFUTED"): 6,
    ("attribute_missing", "NOT_ENOUGH_EVIDENCE"): 5,
    ("multi_hop", "SUPPORTED"): 8, ("multi_hop", "REFUTED"): 7,
    ("conflict", "*"): 12,
    ("absent_subject", "NOT_ENOUGH_EVIDENCE"): 6,
    ("unmentioned_club", "NOT_ENOUGH_EVIDENCE"): 7,
}
QUOTA_LATIHAN = {("easy", "SUPPORTED"): 2, ("temporal_club", "REFUTED"): 2, ("multi_hop", "SUPPORTED"): 1,
                 ("numeric", "REFUTED"): 1, ("unmentioned_club", "NOT_ENOUGH_EVIDENCE"): 2,
                 ("season_ongoing", "NOT_ENOUGH_EVIDENCE"): 1, ("temporal_coach", "SUPPORTED"): 1}
# Dev: untuk memilih prompt dan setelan. Jenis past_club dan foot_side menyeimbangkan klaim "pernah
# bermain" dan "kaki dominan", yang di kandidat biasa selalu NEE (bisa ditebak dari kalimatnya saja).
QUOTA_DEV = {
    ("conflict", "*"): 2,
    ("multi_hop", "SUPPORTED"): 8, ("multi_hop", "REFUTED"): 8,
    ("temporal_club", "SUPPORTED"): 6, ("temporal_club", "REFUTED"): 3,
    ("temporal_coach", "SUPPORTED"): 6, ("temporal_coach", "REFUTED"): 9,
    ("season_winner", "SUPPORTED"): 1, ("season_winner", "REFUTED"): 3,
    ("season_ongoing", "NOT_ENOUGH_EVIDENCE"): 5,
    ("absent_subject", "NOT_ENOUGH_EVIDENCE"): 1,
    ("attribute_missing", "NOT_ENOUGH_EVIDENCE"): 11,
    ("unmentioned_club", "NOT_ENOUGH_EVIDENCE"): 16,
    ("past_club", "SUPPORTED"): 8,
    ("foot_side", "SUPPORTED"): 2, ("foot_side", "REFUTED"): 4,
    ("easy", "SUPPORTED"): 3, ("easy", "REFUTED"): 4,
    ("numeric", "SUPPORTED"): 2, ("numeric", "REFUTED"): 4,
}
# Subjek contoh few-shot B1: tidak boleh muncul di test, latihan, atau dev.
FEWSHOT_SUBJECTS = {"Stefano Lilipaly", "Elkan Baggott", "Irfan Bachdim", "Egy Maulana Vikri",
                    "Bhayangkara Presisi Lampung FC", "Ponaryo Astaman"}
MAX_PER_SUBJECT = 3
MAX_SMALL_TYPE = 6      # timnas (5 subjek) dan musim (5 subjek) boleh lebih sering


# ------------------------------------------------------------------ util
def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def z(d):
    return d + "T00:00:00Z"


def fmt_date(iso):
    y, m, d = iso[:10].split("-")
    return f"{int(d)} {BULAN[int(m) - 1]} {y}"


def clean_label(s):
    s = re.sub(r"\s*\([^)]*\)", "", s or "").strip()
    return {"Swansea": "Swansea City"}.get(s, s)   # label Wikidata untuk klub ini ambigu dengan nama kota


STOP = {"fc", "f", "c", "sc", "cf", "afc", "club", "klub", "football", "the", "pinjam", "de", "cd", "ud"}


def toks(s):
    s = unicodedata.normalize("NFKD", (s or "").lower().replace("→", " "))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"\b(?:\w\.){2,}\w?", lambda m: m.group(0).replace(".", "") + " ", s)  # n.e.c. -> nec
    s = re.sub(r"\([^)]*\)", " ", s)
    return {t for t in re.findall(r"\w+", s) if t not in STOP}


def same_name(a, b):
    ta, tb = toks(a), toks(b)
    if not ta or not tb:
        return False
    return ta <= tb or tb <= ta or len(ta & tb) / len(ta | tb) >= 0.5


def is_natteam(lab):
    l = lab.lower()
    return ("nasional" in l or "national" in l or re.search(r"\bu-?\d\d\b", l) is not None
            or "olimpiade" in l or "olympic" in l)


def disp(title, start=False):
    """Nama subjek untuk kalimat klaim."""
    t = title
    m = re.match(r"(Liga 1|Liga Super) \(Indonesia\) (\d{4}–\d{4})", t)
    if m:
        return f"{m.group(1)} {m.group(2)}"
    if t.startswith("Tim nasional") and not start:
        t = "t" + t[1:]
    return t


def parse_infobox(text):
    body = text.split("(infobox). ", 1)[-1]
    out = {}
    for part in body.split("; "):
        if ": " in part:
            k, v = part.split(": ", 1)
            out[k.strip()] = v.strip()
    return out


def strip_cc(v):
    """'KOR Shin Tae-yong' -> 'Shin Tae-yong' (kode negara 3 huruf di infobox)."""
    return re.sub(r"^[A-Z]{3}\s+", "", v or "").strip()


# Isian infobox sering menempel ("PersibGelar ke-2", "Stadion A(Kapasitas..)Stadion B"), jadi nama
# stadion, julukan, dan juara dicocokkan ke daftar nama baku ini; yang tidak cocok tidak dipakai.
GROUNDS = {"Gelora Bandung Lautan Api": "Stadion Gelora Bandung Lautan Api", "Si Jalak Harupat": "Stadion Si Jalak Harupat",
           "Gelora Bumi Kartini": "Stadion Gelora Bumi Kartini", "Andi Mattalatta": "Stadion Andi Mattalatta",
           "Indomilk Arena": "Indomilk Arena", "B.J. Habibie": "Stadion Gelora B.J. Habibie",
           "Patriot Candrabhaga": "Stadion Patriot Candrabhaga", "Teladan": "Stadion Teladan",
           "Utama Sumatera Utara": "Stadion Utama Sumatera Utara", "Internasional Jakarta": "Jakarta International Stadium",
           "Jakarta International": "Jakarta International Stadium", "Utama Gelora Bung Karno": "Stadion Utama Gelora Bung Karno",
           "Brawijaya": "Stadion Brawijaya", "Gelora Daha Jayati": "Stadion Gelora Daha Jayati",
           "Lukas Enembe": "Stadion Lukas Enembe", "Haji Agus Salim": "Stadion Haji Agus Salim",
           "Sultan Agung": "Stadion Sultan Agung", "Manahan": "Stadion Manahan", "Mandala Krida": "Stadion Mandala Krida",
           "Kapten I Wayan Dipta": "Stadion Kapten I Wayan Dipta", "Maguwoharjo": "Stadion Maguwoharjo",
           "Wibawa Mukti": "Stadion Wibawa Mukti", "Jatidiri": "Stadion Jatidiri", "Gelora Bung Tomo": "Stadion Gelora Bung Tomo",
           "17 Mei": "Stadion 17 Mei", "Demang Lehman": "Stadion Demang Lehman", "Kanjuruhan": "Stadion Kanjuruhan",
           "Internasional Banten": "Stadion Internasional Banten", "Segiri": "Stadion Segiri",
           "Sumpah Pemuda": "Stadion Sumpah Pemuda", "Gajayana": "Stadion Gajayana", "Bangkalan": "Stadion Gelora Bangkalan",
           "Gelora Madura": "Stadion Gelora Madura Ratu Pamelingan"}
NICKS = ["Macan Kemayoran", "Super Elang Jawa", "Laskar Antasari", "Singo Edan", "Ayam Kinantan", "Laskar Mataram",
         "Macan Putih", "Green Force", "Bajul Ijo", "Laskar Kalinyamat", "Pendekar Cisadane", "Maung Bandung",
         "Pangeran Biru", "Badai Pasifik", "Kabau Sirah", "Juku Eja", "Pasukan Ramang", "Ayam Jantan dari Timur",
         "Serdadu Tridatu", "Pesut Etam", "Mutiara Hitam", "Laskar Mahesa Jenar", "The Guardian"]
TIMNAS_NICKS = ["Garuda Pertiwi", "Garuda Asia", "Garuda Nusantara", "Garuda Muda"]
NOT_CITY = {"Indonesia", "Belanda", "Malaysia", "Spanyol", "Jerman", "Inggris", "Argentina"}
NEGARA = r"^(Portugal|Indonesia|Brasil|Brazil|Spanyol|Belanda|Argentina|Serbia)\s+(?=\S)"


def grounds_in(v):
    low = (v or "").lower()
    return sorted({name for k, name in GROUNDS.items() if k.lower() in low})


def coach_name(v):
    """Nama pelatih bersih, atau '' bila kosong/lowong/sementara/lebih dari satu orang."""
    v = re.sub(NEGARA, "", strip_cc(first_val(v)))
    if not v or "(" in v or "lowong" in v.lower() or not 2 <= len(v.split()) <= 4:
        return ""
    return v.title() if v.isupper() else v


def club_coach(kib):
    """Pelatih kepala klub. Field `manager` di infobox biasanya MANAJER TIM, bukan pelatih; hanya dipakai
    jika mgrtitle menyatakan pelatih. Selain itu dipakai field coach/pelatih."""
    v = kib.get("coach") or kib.get("pelatih")
    if not v and re.search(r"pelatih|head coach", kib.get("mgrtitle", ""), re.I):
        v = kib.get("manager", "")
    return coach_name(v)


def first_val(v):
    """Ambil nilai pertama dari isian infobox yang menempel (mis. 'PersisPSBS')."""
    v = re.split(r"\s{2,}|<|\[", v or "")[0]
    return v.strip(" ,;")


# ------------------------------------------------------------------ data
class Corpus:
    def __init__(self):
        self.docs = collections.defaultdict(list)       # (source, title) -> [doc meta]
        self.passages = {}                              # passage_id -> row (varian heading)
        self.by_doc = collections.defaultdict(list)     # doc_id -> [passage rows]
        self.infobox = {}                               # doc_id -> (dict, passage_id)
        self.stmts = collections.defaultdict(list)      # doc_id -> [statement rows]
        self.etype = {}
        seen = set()
        for f in (F_WIKI, F_INFOBOX, F_WIKIDATA):
            for r in read_jsonl(f):
                self.passages[r["passage_id"]] = r
                self.by_doc[r["doc_id"]].append(r)
                self.etype[r["title"]] = r["entity_type"]
                if r["doc_id"] not in seen:
                    seen.add(r["doc_id"])
                    self.docs[(r["source"], r["title"])].append(
                        {k: r.get(k, "") for k in ("doc_id", "revid", "valid_from", "valid_to", "exact_valid_to")})
                if r.get("section") == "infobox":
                    self.infobox[r["doc_id"]] = (parse_infobox(r["text"]), r["passage_id"])
        with open(F_STMT, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self.stmts[r["doc_id"]].append(r)
        self.titles = sorted({t for (_, t) in self.docs})

    def doc_at(self, source, title, d):
        dz = z(d)
        for m in self.docs.get((source, title), []):
            if m["valid_from"] <= dz and (not m["valid_to"] or m["valid_to"] > dz) \
                    and (not m["exact_valid_to"] or m["exact_valid_to"] > dz):
                return m
        return None

    def valid(self, row, d):
        dz = z(d)
        return row["valid_from"] <= dz and (not row.get("valid_to") or row["valid_to"] > dz) \
            and (not row.get("exact_valid_to") or row["exact_valid_to"] > dz)

    def ib(self, title, d):
        m = self.doc_at("wikipedia", title, d)
        if not m or m["doc_id"] not in self.infobox:
            return None, None, m
        dct, pid = self.infobox[m["doc_id"]]
        return dct, pid, m

    def wd(self, title, d):
        m = self.doc_at("wikidata", title, d)
        return (self.stmts.get(m["doc_id"], []) if m else []), m

    def text_at(self, title, d):
        out = []
        for src in ("wikipedia", "wikidata"):
            m = self.doc_at(src, title, d)
            if m:
                out += [p["text"] for p in self.by_doc[m["doc_id"]]]
        return "\n".join(out)


def wd_values(stmts, pid):
    return [s for s in stmts if s["pid"] == pid and s["rank"] != "deprecated"]


def wd_clubs(stmts, d):
    """Klub (bukan timnas) yang sedang dibela pada d dan yang sudah selesai sebelum d.
    Hanya pernyataan bertanggal lengkap (YYYY-MM-DD) yang dipakai."""
    cur, past = {}, {}
    for s in wd_values(stmts, "P54"):
        lab = clean_label(s["value_label"])
        if not lab or re.fullmatch(r"Q\d+", lab) or is_natteam(lab):
            continue
        st, en = s["fact_start"], s["fact_end"]
        if len(st) == 10 and st <= d and (not en or (len(en) == 10 and en > d)):
            cur[s["value_id"]] = (lab, s)
        elif len(en) == 10 and en <= d:
            past[s["value_id"]] = (lab, s)
    for k in cur:
        past.pop(k, None)
    return cur, past


def wd_current(stmts, pid, d):
    cur, past = {}, {}
    for s in wd_values(stmts, pid):
        lab = clean_label(s["value_label"])
        st, en = s["fact_start"], s["fact_end"]
        if not lab or re.fullmatch(r"Q\d+", lab):
            continue
        if len(st) == 10 and st <= d and (not en or (len(en) == 10 and en > d)):
            cur[s["value_id"]] = (lab, s)
        elif len(en) == 10 and en <= d:
            past[s["value_id"]] = (lab, s)
    for k in cur:
        past.pop(k, None)
    return cur, past


def has_word(txt, w):
    return re.search(r"(?<!\w)" + re.escape(w.lower()) + r"(?!\w)", txt.lower()) is not None


def wiki_text(C, t, d):
    m = C.doc_at("wikipedia", t, d)
    return "\n".join(p["text"] for p in C.by_doc[m["doc_id"]]) if m else ""


def date_in(txt, iso):
    y, m, dd = int(iso[:4]), int(iso[5:7]), int(iso[8:10])
    return has_word(txt, fmt_date(iso)) or has_word(txt, f"{y} {m} {dd}") or iso in txt


def height_in(txt, cm):
    return re.search(rf"(?<!\d)({cm}|{cm // 100}[.,]{cm % 100:02d})(?!\d)", txt) is not None


def single(stmts, pid):
    vals = {}
    for s in wd_values(stmts, pid):
        vals.setdefault(s["value_raw"], s)
    return list(vals.values())[0] if len(vals) == 1 else None


# ------------------------------------------------------------------ kandidat
def cand(kind, claim, d, label, slices, subject, etype, entities, origin, basis, **kw):
    c = {"kind": kind, "claim": claim, "as_of": d, "draft_label": label, "slice": slices,
         "subject": subject, "entity_type": etype, "entities": entities,
         "origin_passages": origin, "basis": basis, "generator": GEN_VERSION}
    c["claim"] = re.sub(r"\.\.$", ".", c["claim"])
    c.update(kw)
    return c


def gen_candidates(C):
    rng = random.Random(SEED)
    out = []
    E = C.etype
    players = [t for t in C.titles if E.get(t) == "pemain"]
    coaches = [t for t in C.titles if E.get(t) == "pelatih"]
    clubs = [t for t in C.titles if E.get(t) == "klub"]
    timnas = [t for t in C.titles if E.get(t) == "timnas"]
    seasons = [t for t in C.titles if E.get(t) == "musim" and re.search(r"\d{4}–\d{4}$", t)]

    def club_subject(label):
        return next((k for k in clubs if same_name(label, k)), None)

    # ---- pemain: klub saat ini (Wikidata) vs infobox currentclub
    pool_birthplace, pool_nat = [], []
    for X in players:
        for d in DATES:
            stmts, wm = C.wd(X, d)
            ibd, ibp, pm = C.ib(X, d)
            if stmts:
                cur, past = wd_clubs(stmts, d)
                wp_club = first_val((ibd or {}).get("currentclub", "")) if ibd else ""
                wp_club = "" if wp_club in ("", "–", "-", "—") else wp_club
                if len(cur) == 1:
                    (lab, s), = cur.values()
                    agree = bool(wp_club) and same_name(wp_club, lab)
                    if not agree and toks(lab) & {t for t in re.findall(r"\w+", " ".join(
                            re.findall(r"\(([^)]*)\)?", (ibd or {}).get("currentclub", "").lower())))}:
                        continue_conflict = False      # pinjaman dari klub itu: bukan konflik
                    else:
                        continue_conflict = True
                    if agree:
                        origin = [s["passage_id"]] + ([ibp] if ibp else [])
                        out.append(cand("temporal_club", f"{X} bermain untuk {lab}.", d, "SUPPORTED",
                                        ["temporal"], X, "pemain", [X, lab], origin,
                                        f"Wikidata rev {wm['revid']}: P54 {lab} sejak {s['fact_start']} tanpa tanggal "
                                        f"selesai sebelum {d}" + (f"; infobox Wikipedia currentclub = {wp_club}" if wp_club else "")))
                        for plab, ps in past.values():
                            if same_name(plab, lab):
                                continue
                            out.append(cand("temporal_club", f"{X} bermain untuk {plab}.", d, "REFUTED",
                                            ["temporal"], X, "pemain", [X, plab], [ps["passage_id"], s["passage_id"]] + ([ibp] if ibp else []),
                                            f"Wikidata rev {wm['revid']}: P54 {plab} berakhir {ps['fact_end']} (sebelum {d}); "
                                            f"klub pada {d} = {lab}"))
                        # multi-hop lewat klub yang juga subjek corpus
                        K = club_subject(lab)
                        kib, kibp, _ = C.ib(K, d) if K else (None, None, None)
                        if kib:
                            gs = grounds_in(kib.get("ground", ""))
                            ground = gs[0] if len(gs) == 1 else ""
                            mgr = club_coach(kib)
                            if ground:
                                out.append(cand("multi_hop", f"{X} bermain untuk klub yang bermarkas di {ground}.", d,
                                                "SUPPORTED", ["multi_hop"], X, "pemain", [X, K, ground],
                                                [s["passage_id"], kibp],
                                                f"hop1 Wikidata: {X} di {lab} pada {d}; hop2 infobox {K}: ground = {ground}",
                                                hop_key=("ground", K)))
                            if mgr:
                                out.append(cand("multi_hop", f"{X} bermain untuk klub yang dilatih oleh {mgr}.", d,
                                                "SUPPORTED", ["multi_hop"], X, "pemain", [X, K, mgr],
                                                [s["passage_id"], kibp],
                                                f"hop1 Wikidata: {X} di {lab} pada {d}; hop2 infobox {K}: pelatih = {mgr}",
                                                hop_key=("manager", K)))
                    elif wp_club and wm and pm and continue_conflict:
                        gap = abs((date.fromisoformat(wm["valid_from"][:10]) - date.fromisoformat(pm["valid_from"][:10])).days)
                        newer = "wikidata" if wm["valid_from"] > pm["valid_from"] else "wikipedia"
                        if gap <= 60:
                            label, rule = "NOT_ENOUGH_EVIDENCE", f"kedua revisi berselisih {gap} hari (<= 60) -> konflik sungguhan"
                        else:
                            label = "SUPPORTED" if newer == "wikidata" else "REFUTED"
                            rule = f"revisi {newer} lebih baru ({gap} hari) -> ikuti sumber yang lebih baru (guideline 5)"
                        out.append(cand("conflict", f"{X} bermain untuk {lab}.", d, label, ["conflict"], X, "pemain",
                                        [X, lab, wp_club], [s["passage_id"], ibp],
                                        f"Wikidata rev {wm['revid']} ({wm['valid_from'][:10]}): klub = {lab}; "
                                        f"Wikipedia rev {pm['revid']} ({pm['valid_from'][:10]}): currentclub = {wp_club}; {rule}",
                                        conflict=True))
            # easy / numeric dari Wikidata
            if stmts:
                bp = single(stmts, "P19")
                if bp:
                    pool_birthplace.append((X, d, clean_label(bp["value_label"]), bp))
                bd = single(stmts, "P569")
                if bd and len(bd["value_raw"]) == 10:
                    pool_nat.append(("birth", X, d, bd))
                h = single(stmts, "P2048")
                if h:
                    pool_nat.append(("height", X, d, h))
        # absent subject: tidak ada artikel maupun item pada d, ada di revisi Wikidata lebih baru
        for d in DATES:
            if C.doc_at("wikipedia", X, d) or C.doc_at("wikidata", X, d):
                continue
            later = [m for m in C.docs.get(("wikidata", X), []) if m["valid_from"] > z(d)]
            if not later:
                continue
            m = min(later, key=lambda m: m["valid_from"])
            ls = C.stmts.get(m["doc_id"], [])
            facts = []
            bp, bd = single(ls, "P19"), single(ls, "P569")
            if bp and clean_label(bp["value_label"]) not in NOT_CITY:
                facts.append((f"{X} lahir di {clean_label(bp['value_label'])}.", clean_label(bp["value_label"])))
            if bd and len(bd["value_raw"]) == 10:
                facts.append((f"{X} lahir pada {fmt_date(bd['value_raw'])}.", bd["value_raw"]))
            for txt, val in facts:
                out.append(cand("absent_subject", txt, d, "NOT_ENOUGH_EVIDENCE", ["no_evidence"], X, "pemain", [X, val], [],
                                f"Tidak ada artikel Wikipedia maupun item Wikidata {X} yang berlaku pada {d}. Fakta diambil "
                                f"dari revisi Wikidata lebih baru (rev {m['revid']}, {m['valid_from'][:10]}).", answerable=False))
        # klub yang tidak pernah disebut di dokumen pemain
        for d in DATES:
            if not C.doc_at("wikipedia", X, d):
                continue
            txt = C.text_at(X, d).lower()
            for K in rng.sample(clubs, len(clubs)):
                key = sorted(toks(K), key=len, reverse=True)
                if any(k in txt for k in toks(K) if len(k) >= 3):
                    continue
                if X.lower().split()[0] in C.text_at(K, d).lower() and X.split()[-1].lower() in C.text_at(K, d).lower():
                    continue
                out.append(cand("unmentioned_club", f"{X} pernah bermain untuk {K}.", d, "NOT_ENOUGH_EVIDENCE",
                                ["no_evidence"], X, "pemain", [X, K], [],
                                f"Nama {K} (token {sorted(toks(K))}) tidak muncul di artikel Wikipedia maupun item "
                                f"Wikidata {X} pada {d}, dan nama {X} tidak muncul di artikel {K}. Tidak disebut != dibantah (3.1).",
                                answerable=False))
                break
        # atribut (tinggi, kaki dominan) tidak tercatat pada d tetapi tercatat belakangan
        for pid, pat, sl in (("P2048", r"tinggi badan|height:|\d{3}\s?cm|\d[.,]\d\d\s?m\b", ["numeric", "no_evidence"]),
                             ("P8006", r"kaki (dominan|kanan|kiri)|kidal", ["no_evidence"])):
            for d in DATES:
                stmts, _ = C.wd(X, d)
                if not C.doc_at("wikipedia", X, d) or wd_values(stmts, pid) or re.search(pat, C.text_at(X, d).lower()):
                    continue
                hv = None
                for m in sorted([m for m in C.docs.get(("wikidata", X), []) if m["valid_from"] > z(d)], key=lambda m: m["valid_from"]):
                    hv = single(C.stmts.get(m["doc_id"], []), pid)
                    if hv:
                        break
                if not hv:
                    continue
                if pid == "P2048":
                    v = float(hv["value_raw"])
                    claim = f"Tinggi badan {X} adalah {round(v * 100) if v < 3 else round(v)} cm."
                else:
                    claim = f"Kaki dominan {X} adalah {hv['value_label'].lower()}."
                out.append(cand("attribute_missing", claim, d, "NOT_ENOUGH_EVIDENCE", sl, X, "pemain", [X], [],
                                f"Pada {d} atribut {pid} {X} tidak tercatat di Wikidata maupun artikel/infobox Wikipedia; "
                                f"nilai diambil dari revisi Wikidata lebih baru ({hv['doc_id']}).", answerable=False))

    # ---- easy: tempat lahir (pemain & pelatih)
    for t in coaches:
        for d in DATES:
            stmts, _ = C.wd(t, d)
            bp = single(stmts, "P19")
            if bp:
                pool_birthplace.append((t, d, clean_label(bp["value_label"]), bp))
            bd = single(stmts, "P569")
            if bd and len(bd["value_raw"]) == 10:
                pool_nat.append(("birth", t, d, bd))
            nat = single(stmts, "P27")
            if nat and has_word(wiki_text(C, t, d), clean_label(nat["value_label"])):
                out.append(cand("easy", f"{t} berkewarganegaraan {clean_label(nat['value_label'])}.", d, "SUPPORTED",
                                ["easy"], t, "pelatih", [t, nat["value_label"]], [nat["passage_id"]],
                                f"Wikidata {nat['doc_id']}: P27 = {nat['value_label']} (satu-satunya nilai)", nat_of=nat["value_label"]))
    # Wikidata saja tidak cukup: kota harus juga disebut di artikel Wikipedia pada tanggal itu
    pool_birthplace = [x for x in pool_birthplace if x[2] not in NOT_CITY and has_word(wiki_text(C, x[0], x[1]), x[2])]
    cities = sorted({c for (_, _, c, _) in pool_birthplace})
    for (t, d, city, s) in pool_birthplace:
        out.append(cand("easy", f"{t} lahir di {city}.", d, "SUPPORTED", ["easy"], t, E[t], [t, city],
                        [s["passage_id"]], f"Wikidata {s['doc_id']}: P19 = {city} (satu-satunya nilai)"))
        other = rng.choice([c for c in cities if not same_name(c, city) and not has_word(C.text_at(t, d), c)])
        out.append(cand("easy", f"{t} lahir di {other}.", d, "REFUTED", ["easy"], t, E[t], [t, other],
                        [s["passage_id"]], f"Wikidata {s['doc_id']}: P19 = {city}, bukan {other} (tempat lahir hanya satu)"))
    # kewarganegaraan pelatih: REFUTED dengan kewarganegaraan pelatih lain
    nats = sorted({c["nat_of"] for c in out if c.get("nat_of")})
    for c in [c for c in out if c.get("nat_of")]:
        txt = C.text_at(c["subject"], c["as_of"])
        opts = [n for n in sorted(set(nats) | {"Brasil", "Jepang", "Argentina"}) if n != c["nat_of"] and not has_word(txt, n)]
        if not opts:
            continue
        other = rng.choice(opts)
        out.append(cand("easy", f"{c['subject']} berkewarganegaraan {other}.", c["as_of"], "REFUTED", ["easy"],
                        c["subject"], "pelatih", [c["subject"], other], c["origin_passages"],
                        c["basis"].replace("(satu-satunya nilai)", f"(satu-satunya nilai), bukan {other}"),
                        nat_wrong=other))

    # ---- numeric: tanggal lahir, tinggi
    for (kind, t, d, s) in pool_nat:
        if kind == "birth":
            iso = s["value_raw"]
            if not date_in(wiki_text(C, t, d), iso):
                continue
            out.append(cand("numeric", f"{t} lahir pada {fmt_date(iso)}.", d, "SUPPORTED", ["numeric"], t, E[t],
                            [t], [s["passage_id"]], f"Wikidata {s['doc_id']}: P569 = {iso}"))
            y = int(iso[:4]) + rng.choice([-2, -1, 1, 2])
            wrong = f"{y}{iso[4:]}"
            out.append(cand("numeric", f"{t} lahir pada {fmt_date(wrong)}.", d, "REFUTED", ["numeric"], t, E[t],
                            [t], [s["passage_id"]], f"Wikidata {s['doc_id']}: P569 = {iso}; klaim memakai tahun {y}"))
        else:
            raw = s["value_raw"]
            try:
                cm = round(float(raw) * 100) if float(raw) < 3 else round(float(raw))
            except ValueError:
                continue
            if not height_in(wiki_text(C, t, d), cm):
                continue
            out.append(cand("numeric", f"Tinggi badan {t} adalah {cm} cm.", d, "SUPPORTED", ["numeric"], t, E[t], [t],
                            [s["passage_id"]], f"Wikidata {s['doc_id']}: P2048 = {s['value_label']}"))
            wrong = cm + rng.choice([-7, -5, 5, 7])
            out.append(cand("numeric", f"Tinggi badan {t} adalah {wrong} cm.", d, "REFUTED", ["numeric"], t, E[t], [t],
                            [s["passage_id"]], f"Wikidata {s['doc_id']}: P2048 = {s['value_label']}; klaim {wrong} cm"))

    # ---- klub: pelatih (infobox manager, berubah antar-snapshot), stadion, julukan, tahun berdiri
    grounds = {}
    for K in clubs:
        hist = []
        for d in DATES:
            kib, kibp, km = C.ib(K, d)
            if not kib:
                continue
            mgr = club_coach(kib)
            gs = grounds_in(kib.get("ground", ""))
            grounds.setdefault(K, set()).update(gs)
            ground = gs[0] if len(gs) == 1 else ""
            nick = next((n for n in NICKS if n.lower() in kib.get("nickname", "").lower()), "")
            if ground:
                out.append(cand("easy", f"{K} bermarkas di {ground}.", d, "SUPPORTED", ["easy"], K, "klub", [K, ground],
                                [kibp], f"infobox {K} rev {km['revid']}: ground = {ground}", ground_of=ground))
            if nick:
                out.append(cand("easy", f"{K} memiliki julukan {nick}.", d, "SUPPORTED", ["easy"], K, "klub", [K, nick],
                                [kibp], f"infobox {K} rev {km['revid']}: nickname = {nick}", nick_of=nick))
            if mgr:
                for (d0, m0, p0) in hist:
                    if not same_name(m0, mgr):
                        out.append(cand("temporal_coach", f"Pelatih kepala {K} adalah {m0}.", d, "REFUTED", ["temporal"],
                                        K, "klub", [K, m0], [kibp],
                                        f"infobox {K} pada {d0} pelatih = {m0}; pada {d} (rev {km['revid']}) pelatih = {mgr}"))
                if hist and not same_name(hist[-1][1], mgr):
                    out.append(cand("temporal_coach", f"Pelatih kepala {K} adalah {mgr}.", d, "SUPPORTED", ["temporal"],
                                    K, "klub", [K, mgr], [kibp],
                                    f"infobox {K} rev {km['revid']}: pelatih = {mgr} (berbeda dari snapshot sebelumnya: {hist[-1][1]})"))
                hist.append((d, mgr, kibp))
            stmts, _ = C.wd(K, d)
            inc = single(stmts, "P571")
            if inc:
                y = inc["value_raw"][:4]
                if not has_word(kib.get("founded", ""), y):
                    continue
                out.append(cand("numeric", f"{K} didirikan pada tahun {y}.", d, "SUPPORTED", ["numeric"], K, "klub", [K],
                                [inc["passage_id"]], f"Wikidata {inc['doc_id']}: P571 = {inc['value_raw']} (satu-satunya nilai)"))
                wy = int(y) + rng.choice([w for w in (-9, -5, 4, 8) if str(int(y) + w) not in kib.get("founded", "")])
                out.append(cand("numeric", f"{K} didirikan pada tahun {wy}.", d, "REFUTED", ["numeric"], K, "klub", [K],
                                [inc["passage_id"]], f"Wikidata {inc['doc_id']}: P571 = {inc['value_raw']}; klaim {wy}"))
    allgrounds = sorted({g for gs in grounds.values() for g in gs})
    nicks = sorted({c["nick_of"] for c in out if c.get("nick_of")})
    for c in [c for c in out if c.get("ground_of") or c.get("nick_of")]:
        K = c["subject"]
        if c.get("ground_of"):
            other = rng.choice([g for g in allgrounds if g not in grounds.get(K, set()) and not same_name(g, c["ground_of"])])
            out.append(cand("easy", f"{K} bermarkas di {other}.", c["as_of"], "REFUTED", ["easy"], K, "klub", [K, other],
                            c["origin_passages"], c["basis"] + f"; bukan {other}"))
        else:
            unused = lambda names: [n for n in names if n != c["nick_of"] and not has_word(C.text_at(K, c["as_of"]), n)]
            other = rng.choice(unused(nicks) or unused(NICKS))  # NICKS: jika corpus hanya punya sedikit julukan
            out.append(cand("easy", f"{K} memiliki julukan {other}.", c["as_of"], "REFUTED", ["easy"], K, "klub",
                            [K, other], c["origin_passages"], c["basis"] + f"; bukan {other}"))
    # multi-hop REFUTED: ganti hop2 dengan stadion/pelatih klub lain pada tanggal sama
    for c in [c for c in out if c["kind"] == "multi_hop" and c.get("hop_key")]:
        what, K = c["hop_key"]
        d = c["as_of"]
        alts = []
        for K2 in clubs:
            if K2 == K:
                continue
            kib, kibp, _ = C.ib(K2, d)
            if kib:
                gs = grounds_in(kib.get("ground", ""))
                v = (gs[0] if len(gs) == 1 else "") if what == "ground" else club_coach(kib)
                own = grounds.get(K, set()) if what == "ground" else {c["entities"][2]}
                if v and not any(same_name(v, o) for o in own):
                    alts.append((v, K2, kibp))
        if alts:
            v, K2, kibp = rng.choice(alts)
            X = c["subject"]
            tpl = f"{X} bermain untuk klub yang bermarkas di {v}." if what == "ground" else f"{X} bermain untuk klub yang dilatih oleh {v}."
            out.append(cand("multi_hop", tpl, d, "REFUTED", ["multi_hop"], X, "pemain", [X, K, v],
                            c["origin_passages"] + [kibp],
                            c["basis"] + f"; klaim menyebut {v} (milik {K2}), bukan milik {K}"))

    # ---- timnas: pelatih (Wikidata P286 bertanggal / infobox Coach), julukan, multi-hop kewarganegaraan pelatih
    natmap = {}
    for t in coaches:
        for d in DATES:
            stmts, _ = C.wd(t, d)
            n = single(stmts, "P27")
            if n and has_word(wiki_text(C, t, d), clean_label(n["value_label"])):
                natmap[(t, d)] = (clean_label(n["value_label"]), n["passage_id"])
    tn_nicks = {}
    for T in timnas:
        hist = []
        for d in DATES:
            tib, tibp, tm = C.ib(T, d)
            stmts, wm = C.wd(T, d)
            cur, past = wd_current(stmts, "P286", d)
            coach = coach_name((tib or {}).get("Coach", ""))
            nk = next((n for n in TIMNAS_NICKS if tib and n.lower() in tib.get("Nickname", "").lower()), None)
            if nk:
                tn_nicks.setdefault(T, []).append((d, nk, tibp, tm))
            if coach:
                wd_coach = list(cur.values())[0][0] if len(cur) == 1 else None
                if wd_coach and not same_name(wd_coach, coach):
                    (lab, s), = cur.values()
                    gap = abs((date.fromisoformat(wm["valid_from"][:10]) - date.fromisoformat(tm["valid_from"][:10])).days)
                    newer = "wikidata" if wm["valid_from"] > tm["valid_from"] else "wikipedia"
                    if gap <= 60:
                        label, rule = "NOT_ENOUGH_EVIDENCE", f"selisih revisi {gap} hari (<= 60) -> konflik sungguhan"
                    else:
                        label = "SUPPORTED" if newer == "wikipedia" else "REFUTED"
                        rule = f"revisi {newer} lebih baru ({gap} hari) -> ikuti sumber yang lebih baru"
                    out.append(cand("conflict", f"Pelatih kepala {disp(T)} adalah {coach}.", d, label, ["conflict"], T,
                                    "timnas", [T, coach, lab], [tibp, s["passage_id"]],
                                    f"infobox rev {tm['revid']} ({tm['valid_from'][:10]}): Coach = {coach}; Wikidata rev "
                                    f"{wm['revid']} ({wm['valid_from'][:10]}): P286 = {lab}; {rule}", conflict=True))
                else:
                    origin = [tibp] + ([list(cur.values())[0][1]["passage_id"]] if wd_coach else [])
                    out.append(cand("temporal_coach", f"Pelatih kepala {disp(T)} adalah {coach}.", d, "SUPPORTED",
                                    ["temporal"], T, "timnas", [T, coach], origin,
                                    f"infobox {T} rev {tm['revid']}: Coach = {coach}" + (f"; Wikidata P286 saat itu = {wd_coach}" if wd_coach else "")))
                    for (d0, c0, p0) in hist:
                        if not same_name(c0, coach):
                            out.append(cand("temporal_coach", f"Pelatih kepala {disp(T)} adalah {c0}.", d, "REFUTED",
                                            ["temporal"], T, "timnas", [T, c0], [tibp],
                                            f"infobox {T} pada {d0}: Coach = {c0}; pada {d} (rev {tm['revid']}): Coach = {coach}"))
                    hist.append((d, coach, tibp))
                    # multi-hop: kewarganegaraan pelatih (pelatih harus subjek corpus)
                    P = next((p for p in coaches if same_name(p, coach)), None)
                    if P and (P, d) in natmap:
                        nat, npid = natmap[(P, d)]
                        out.append(cand("multi_hop", f"Pelatih kepala {disp(T)} berkewarganegaraan {nat}.", d, "SUPPORTED",
                                        ["multi_hop"], T, "timnas", [T, P, nat], [tibp, npid],
                                        f"hop1 infobox {T}: Coach = {coach}; hop2 Wikidata {P}: P27 = {nat}", hop_nat=nat))
    allnats = sorted({n for (n, _) in natmap.values()} | {"Brasil", "Jepang", "Spanyol"})
    for c in [c for c in out if c.get("hop_nat")]:
        other = rng.choice([n for n in allnats if n != c["hop_nat"]])
        out.append(cand("multi_hop", f"Pelatih kepala {disp(c['subject'])} berkewarganegaraan {other}.", c["as_of"], "REFUTED",
                        ["multi_hop"], c["subject"], "timnas", [c["subject"], c["entities"][1], other], c["origin_passages"],
                        c["basis"] + f"; klaim menyebut {other}"))
    tn_list = [(T, d, n, p, m) for T, v in tn_nicks.items() for (d, n, p, m) in v]
    for (T, d, n, p, m) in tn_list:
        out.append(cand("easy", f"Julukan {disp(T)} adalah {n}.", d, "SUPPORTED", ["easy"], T, "timnas", [T, n], [p],
                        f"infobox {T} rev {m['revid']}: Nickname = {n}"))
        others = sorted({n2 for (T2, _, n2, _, _) in tn_list if T2 != T and n2 != n and not has_word(C.text_at(T, d), n2)})
        if others:
            o = rng.choice(others)
            out.append(cand("easy", f"Julukan {disp(T)} adalah {o}.", d, "REFUTED", ["easy"], T, "timnas", [T, o], [p],
                            f"infobox {T} rev {m['revid']}: Nickname = {n}, bukan {o} (julukan tim lain)"))

    # ---- musim: juara, musim yang sedang berjalan, top skor
    for S in seasons:
        later_winner = None
        for d in reversed(DATES):
            sib, _, _ = C.ib(S, d)
            w = next((k for k in ("Persib Bandung", "PSM Makassar", "Bali United")
                      if (sib or {}).get("winners", "").startswith(k.replace(" Bandung", ""))), "")
            if w:
                later_winner = w
                break
        for d in DATES:
            sib, sibp, sm = C.ib(S, d)
            if not sib:
                continue
            w = later_winner if sib.get("winners") else ""
            comp = disp(S)
            if w:
                out.append(cand("season_winner", f"{w} menjadi juara {comp}.", d, "SUPPORTED", ["temporal"], S, "musim",
                                [S, w], [sibp], f"infobox {S} rev {sm['revid']}: winners = {w}"))
                o = rng.choice([k for k in clubs if not same_name(k, w)])
                out.append(cand("season_winner", f"{o} menjadi juara {comp}.", d, "REFUTED", ["temporal"], S, "musim",
                                [S, o], [sibp], f"infobox {S} rev {sm['revid']}: winners = {w}, bukan {o}"))
                ts = sib.get("league topscorer", "")
                mm = re.match(r"(.+?)\s*\((\d+) gol\)", ts)
                if mm:
                    nm, n = mm.group(1).strip(), int(mm.group(2))
                    out.append(cand("numeric", f"Pencetak gol terbanyak {comp} adalah {nm} dengan {n} gol.", d, "SUPPORTED",
                                    ["numeric"], S, "musim", [S, nm], [sibp], f"infobox {S} rev {sm['revid']}: league topscorer = {ts}"))
                    out.append(cand("numeric", f"Pencetak gol terbanyak {comp} adalah {nm} dengan {n + 4} gol.", d, "REFUTED",
                                    ["numeric"], S, "musim", [S, nm], [sibp],
                                    f"infobox {S} rev {sm['revid']}: league topscorer = {ts}; klaim {n + 4} gol"))
            elif later_winner and d <= f"{S[-4:]}-01-01":
                for k in [later_winner] + rng.sample([k for k in clubs if not same_name(k, later_winner) and toks(k) & toks(C.text_at(S, d))], 1):
                    out.append(cand("season_ongoing", f"{k} menjadi juara {comp}.", d, "NOT_ENOUGH_EVIDENCE",
                                    ["temporal", "no_evidence"], S, "musim", [S, k], [sibp],
                                    f"Artikel {S} rev {sm['revid']} pada {d} belum mencantumkan juara (musim belum selesai); "
                                    f"juara {later_winner} baru tercatat di revisi yang lebih baru.", answerable=False))

    # dedup (klaim, as_of) dan buang field bantu
    seen, uniq = set(), []
    for c in out:
        k = (c["claim"], c["as_of"])
        if k in seen:
            continue
        seen.add(k)
        for f in ("nat_of", "nat_wrong", "ground_of", "nick_of", "hop_key", "hop_nat"):
            c.pop(f, None)
        c.setdefault("answerable", True)
        c.setdefault("conflict", False)
        uniq.append(c)
    return uniq


# ------------------------------------------------------------------ seleksi
def pick(cands, quota, rng, used_subj, used_date, used_text, max_subj=MAX_PER_SUBJECT):
    chosen = []
    used_type = collections.Counter()
    limit = lambda c: max(max_subj, MAX_SMALL_TYPE) if c["entity_type"] in ("timnas", "musim") else max_subj
    for (kind, label), q in quota.items():
        pool = [c for c in cands if c["kind"] == kind and (label == "*" or c["draft_label"] == label)]
        rng.shuffle(pool)
        for _ in range(q):
            pool = [c for c in pool if used_subj[c["subject"]] < limit(c) and c["claim"] not in used_text]
            if not pool:
                print(f"[!] kandidat habis untuk {kind}/{label}")
                break
            pool.sort(key=lambda c: (used_type[c["entity_type"]] if kind in ("easy", "numeric") else 0, used_subj[c["subject"]], used_date[c["as_of"]]))
            c = pool.pop(0)
            chosen.append(c)
            used_subj[c["subject"]] += 1
            used_date[c["as_of"]] += 1
            used_type[c["entity_type"]] += kind in ("easy", "numeric")
            used_text.add(c["claim"])
    return chosen


def gen_balance(C):
    """Klaim "pernah bermain" yang benar (riwayat klub infobox) dan "kaki dominan" benar/salah (P8006)."""
    out = []
    for X in [t for t in C.titles if C.etype.get(t) == "pemain"]:
        for d in DATES:
            ibd, ibp, pm = C.ib(X, d)
            for key, club in (ibd or {}).items():
                m = re.fullmatch(r"clubs(\d+)", key)
                years = re.fullmatch(r"\d{4}[–-](\d{4})", ibd.get(f"years{m[1]}", "")) if m else None
                club = clean_label(club).replace("→", "").strip()
                if years and int(years[1]) < int(d[:4]) and toks(club) and not is_natteam(club) and len(club) < 35:
                    out.append(cand("past_club", f"{X} pernah bermain untuk {club}.", d, "SUPPORTED", ["easy"], X,
                                    "pemain", [X, club], [ibp],
                                    f"infobox {X} rev {pm['revid']}: {key} = {club}, {years[0]}"))
            foot = single(C.wd(X, d)[0], "P8006")
            if foot:
                side = foot["value_label"].lower()
                other = "kaki kiri" if side == "kaki kanan" else "kaki kanan"
                for value, label in ((side, "SUPPORTED"), (other, "REFUTED")):
                    out.append(cand("foot_side", f"Kaki dominan {X} adalah {value}.", d, label, ["easy"], X, "pemain",
                                    [X, value], [foot["passage_id"]], f"Wikidata {foot['doc_id']}: P8006 = {side}"))
    for c in out:
        c.update(answerable=True, conflict=False)
    return out


def step_dev(args):
    other = read_jsonl(F_TEST) + read_jsonl(F_LAT)
    cands = [c for c in read_jsonl(F_CAND) + gen_balance(Corpus())
             if c["subject"] not in FEWSHOT_SUBJECTS and "Northern Ireland" not in c["claim"]]
    rng = random.Random(SEED + 1)
    # Subjek test diberi hitungan awal 1, supaya subjek yang bebas dari test terpilih lebih dulu.
    used_subj = collections.Counter({c["subject"]: 1 for c in other})
    dev = pick(cands, QUOTA_DEV, rng, used_subj, collections.Counter(), {c["claim"] for c in other}, max_subj=4)
    rng.shuffle(dev)
    for i, c in enumerate(dev, 1):
        c.update(claim_id=f"DEV-{i:04d}", origin=f"generated:{GEN_VERSION}", review_A=None)
    write_jsonl(F_DEV, dev)
    report(dev, "dev")
    subj = {c["subject"] for c in other}
    print(f"     klaim dev yang subjeknya juga ada di test/latihan: {sum(c['subject'] in subj for c in dev)}/{len(dev)}")


def step_candidates(args):
    C = Corpus()
    cands = gen_candidates(C)
    write_jsonl(F_CAND, cands)
    cnt = collections.Counter((c["kind"], c["draft_label"]) for c in cands)
    print(f"[OK] {len(cands)} kandidat -> {F_CAND}")
    for k, v in sorted(cnt.items()):
        print(f"     {k[0]:18s} {k[1]:22s} {v}")


def guard_review():
    """Berhenti jika A sudah mengisi lembar pemeriksaan, supaya hasilnya tidak tertimpa."""
    if not F_REVIEW.exists():
        return
    from openpyxl import load_workbook
    ws = load_workbook(F_REVIEW)["periksa"]
    if any(v for row in ws.iter_rows(min_row=4, min_col=8, values_only=True) for v in row):
        sys.exit(f"[!] {F_REVIEW.name} sudah diisi A; tidak ditimpa. Pindahkan dulu filenya jika memang mau dibuat ulang.")


def step_select(args):
    guard_review()
    cands = read_jsonl(F_CAND)
    rng = random.Random(SEED)
    used_subj, used_date, used_text = collections.Counter(), collections.Counter(), set()
    test = pick(cands, QUOTA_TEST, rng, used_subj, used_date, used_text)
    # latihan: subjek berbeda dari test sebisa mungkin
    lat = pick(cands, QUOTA_LATIHAN, rng, collections.Counter({s: 2 for s in used_subj}), collections.Counter(),
               used_text, max_subj=3)
    rng.shuffle(test)
    rng.shuffle(lat)
    for i, c in enumerate(test, 1):
        c["claim_id"] = f"BC-{i:04d}"
        c["origin"] = f"generated:{GEN_VERSION}"
        c["review_A"] = None
    for i, c in enumerate(lat, 1):
        c["claim_id"] = f"LAT-{i:02d}"
        c["origin"] = f"generated:{GEN_VERSION}"
        c["review_A"] = None
    write_jsonl(F_TEST, test)
    write_jsonl(F_LAT, lat)
    report(test, "test")
    report(lat, "latihan")


def report(rows, name):
    lab = collections.Counter(c["draft_label"] for c in rows)
    sl = collections.Counter(s for c in rows for s in c["slice"])
    et = collections.Counter(c["entity_type"] for c in rows)
    dt = collections.Counter(c["as_of"][:4] for c in rows)
    print(f"[OK] {name}: {len(rows)} klaim")
    print(f"     label draf : {dict(lab)}")
    print(f"     slice      : {dict(sl)}")
    print(f"     entity_type: {dict(et)}")
    print(f"     tahun as_of: {dict(sorted(dt.items()))}")


# ------------------------------------------------------------------ pool
def step_pool(args):
    import numpy as np
    from sentence_transformers import SentenceTransformer
    C = Corpus()
    with open(IDX / "bm25.pkl", "rb") as f:
        bm = pickle.load(f)
    ids, bm25 = bm["ids"], bm["bm25"]
    ids_dense = json.loads((IDX / "passage_ids.json").read_text(encoding="utf-8"))
    assert ids == ids_dense
    emb = np.load(IDX / "embeddings.npy")
    model = SentenceTransformer(EMBED_MODEL)
    claims = read_jsonl(F_TEST) + read_jsonl(F_LAT)
    qemb = model.encode(["query: " + c["claim"] for c in claims], normalize_embeddings=True,
                        convert_to_numpy=True).astype("float32")
    rng = random.Random(SEED)
    pools = []
    for c, qe in zip(claims, qemb):
        d = c["as_of"]
        valid = np.array([C.valid(C.passages[p], d) for p in ids])
        bs = np.array(bm25.get_scores(re.findall(r"\w+", c["claim"].lower())))
        bs[~valid] = -1e9
        ds = emb @ qe
        ds[~valid] = -1e9
        top_b = [ids[i] for i in np.argsort(-bs)[:10] if bs[i] > -1e9]
        top_d = [ids[i] for i in np.argsort(-ds)[:10] if ds[i] > -1e9]
        origin = [p for p in c["origin_passages"] if p in C.passages and C.valid(C.passages[p], d)]
        bad = [p for p in c["origin_passages"] if p not in origin]
        if bad:
            print(f"[!] {c['claim_id']}: potongan asal tidak berlaku pada {d}: {bad}")
        members = list(dict.fromkeys(origin + top_b + top_d))
        rng.shuffle(members)
        pools.append({"claim_id": c["claim_id"], "as_of": d, "passages": members,
                      "from": {p: [s for s, L in (("origin", origin), ("bm25", top_b), ("dense", top_d)) if p in L]
                               for p in members}})
    write_jsonl(F_POOL, pools)
    sizes = [len(p["passages"]) for p in pools]
    print(f"[OK] pool {len(pools)} klaim -> {F_POOL}; ukuran min {min(sizes)}, rata2 {sum(sizes)/len(sizes):.1f}, max {max(sizes)}")


# ------------------------------------------------------------------ lembar
def sheet_rows(claims, pools, C_pass):
    P = {p["claim_id"]: p for p in pools}
    rows = []
    for c in claims:
        for i, pid in enumerate(P[c["claim_id"]]["passages"], 1):
            p = C_pass[pid]
            rows.append({"claim_id": c["claim_id"], "klaim": c["claim"], "as_of": c["as_of"],
                         "potongan_id": f"P{i}", "sumber": p["source"], "berlaku_sejak": p["valid_from"][:10],
                         "teks_potongan": p["text"]})
    return rows


def load_pass():
    out = {}
    for f in (F_WIKI, F_INFOBOX, F_WIKIDATA):
        for r in read_jsonl(f):
            out[r["passage_id"]] = r
    return out


def step_sheets(args):
    pools = read_jsonl(F_POOL)
    test, lat = read_jsonl(F_TEST), read_jsonl(F_LAT)
    pool_ids = {p["claim_id"] for p in pools}
    missing = [c["claim_id"] for c in test + lat if c["claim_id"] not in pool_ids]
    if missing:
        sys.exit(f"[!] pool belum ada untuk {missing[:5]}...; jalankan langkah pool dulu")
    CP = load_pass()
    for who in ("B", "C"):
        d = ANN_OUT / f"annotator_{who}_{PEOPLE[who]}"
        d.mkdir(parents=True, exist_ok=True)
        build_sheet(sheet_rows(lat, pools, CP), d / "lembar_latihan.xlsx",
                    title_note="LEMBAR LATIHAN (kalibrasi) - tidak masuk penilaian. Kerjakan sendiri, lalu dibahas bersama.")
        build_sheet(sheet_rows(test, pools, CP), d / f"lembar_{who}.xlsx",
                    title_note=f"LEMBAR ANOTASI {who} ({PEOPLE[who]}) - kerjakan sendiri (blind). Kirim kembali ke {PEOPLE['A']}.")
        print(f"[OK] {d.name}: lembar_latihan.xlsx ({len(lat)} klaim), lembar_{who}.xlsx ({len(test)} klaim)")


REVIEW_COLS = [("claim_id", 11), ("klaim", 55), ("as_of", 11), ("label_draf", 22), ("jenis", 16), ("slice", 18),
               ("dasar_label_draf", 70), ("setuju", 9), ("kalimat_perbaikan", 45), ("label_draf_perbaikan", 22),
               ("catatan", 30)]


def step_review(args):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    guard_review()
    wb = Workbook()
    ws = wb.active
    ws.title = "periksa"
    ws.cell(row=1, column=1, value=f"PEMERIKSAAN KLAIM oleh {PEOPLE['A']} (A). Jangan dibagikan ke annotator: berisi label draf.").font = Font(bold=True, color="C00000")
    for ci, (n, w) in enumerate(REVIEW_COLS, 1):
        c = ws.cell(row=3, column=ci, value=n)
        c.font = Font(bold=True)
        ws.column_dimensions[c.column_letter].width = w
    r = 4
    for c in read_jsonl(F_TEST) + read_jsonl(F_LAT):
        vals = [c["claim_id"], c["claim"], c["as_of"], c["draft_label"], c["kind"], ", ".join(c["slice"]), c["basis"]]
        for ci, v in enumerate(vals, 1):
            ws.cell(row=r, column=ci, value=v).alignment = Alignment(wrap_text=True, vertical="top")
        for ci in range(8, 12):
            ws.cell(row=r, column=ci).fill = PatternFill("solid", fgColor="FFF7D6")
        r += 1
    for col, f in (("H", '"ya,tidak"'), ("J", '"SUPPORTED,REFUTED,NOT_ENOUGH_EVIDENCE"')):
        dv = DataValidation(type="list", formula1=f, allow_blank=True)
        dv.add(f"{col}4:{col}{r}")
        ws.add_data_validation(dv)
    ws.freeze_panes = "C4"
    info = wb.create_sheet("cara_periksa")
    for i, line in enumerate([
        "Untuk tiap klaim, isi kolom 'setuju':",
        "  ya    = kalimat jelas, tidak ambigu, label draf masuk akal -> dipakai apa adanya.",
        "  tidak = ada masalah. Jika bisa diperbaiki, tulis kalimat baru di 'kalimat_perbaikan'",
        "          (dan label baru di 'label_draf_perbaikan' bila labelnya ikut berubah).",
        "          Jika 'tidak' dan kalimat_perbaikan kosong -> klaim DIBUANG.",
        "Yang dicek: (1) kalimat wajar dan tidak ambigu (mis. timnas senior vs U-23 jelas);",
        "            (2) label draf sesuai 'dasar_label_draf'; (3) tidak ada klaim yang terlalu mirip satu sama lain.",
        "Setelah selesai, simpan file ini, lalu jalankan: python data_prep/bolacek_claims.py apply-review lalu pool lalu sheets.",
    ], 1):
        info.cell(row=i, column=1, value=line)
    info.column_dimensions["A"].width = 110
    wb.save(F_REVIEW)
    print(f"[OK] lembar pemeriksaan A -> {F_REVIEW}")


def step_apply_review(args):
    from openpyxl import load_workbook
    ws = load_workbook(F_REVIEW)["periksa"]
    rev = {}
    for row in ws.iter_rows(min_row=4, values_only=True):
        if row[0]:
            rev[row[0]] = {"setuju": (row[7] or "").strip(), "kalimat": (row[8] or "").strip(),
                           "label": (row[9] or "").strip(), "catatan": (row[10] or "").strip()}
    for f in (F_TEST, F_LAT):
        kept, dropped, changed = [], 0, 0
        for c in read_jsonl(f):
            r = rev.get(c["claim_id"], {})
            if not r.get("setuju"):
                kept.append(c)
                continue
            c["review_A"] = r
            if r["setuju"] == "tidak" and not r["kalimat"]:
                dropped += 1
                continue
            if r["kalimat"]:
                c["claim_generated"] = c.get("claim_generated", c["claim"])
                c["claim"] = r["kalimat"]
                c["origin"] = f"generated:{GEN_VERSION}+edited:A"
                changed += 1
            if r["label"]:
                c["draft_label"] = r["label"]
            kept.append(c)
        write_jsonl(f, kept)
        print(f"[OK] {f.name}: {len(kept)} dipakai, {changed} kalimat diubah, {dropped} dibuang")
    print("     Lanjutkan: python data_prep/bolacek_claims.py pool ; python data_prep/bolacek_claims.py sheets")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["candidates", "select", "pool", "review", "apply-review", "sheets", "dev", "all"])
    a = ap.parse_args()
    steps = {"candidates": step_candidates, "select": step_select, "pool": step_pool, "review": step_review,
             "apply-review": step_apply_review, "sheets": step_sheets, "dev": step_dev}
    if a.step == "all":
        for s in ("candidates", "select", "pool", "review", "sheets"):
            steps[s](a)
    else:
        steps[a.step](a)


if __name__ == "__main__":
    main()
