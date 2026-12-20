#!/usr/bin/env python3
"""
BolaCek - bahan data latih LoRA (B5) dari subjek BARU.

Subjeknya tidak ada di corpus, test, dev, latihan, maupun contoh few-shot, supaya LoRA belajar
membaca bukti, bukan menghafal fakta yang nanti diujikan. Semua file masuk data_train/ dan tidak
pernah dimasukkan ke corpus pencarian.

  seeds       -> pilih 200 subjek (150 pemain, 50 klub) dari kandidat config/seed_list.csv
  fetch       -> revisi Wikipedia dan Wikidata pada 6 tanggal (1 Juli 2021-2026); bisa dilanjutkan.
                 Daftar revisi diambil sekali per artikel, isinya berkelompok, supaya permintaan
                 ke server Wikimedia sedikit.
  process     -> langkah pengolahan yang sama dengan corpus utama
  claims      -> klaim berlabel dari template yang sama dengan benchmark, seimbang per jenis
"""

import argparse
import collections
import csv
import json
import os
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / "data_train"
os.environ["BOLACEK_HOME"] = str(HOME)  # harus sebelum import di bawah
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bolacek_corpus as wiki  # noqa: E402
import bolacek_wikidata as wd  # noqa: E402

if wiki.DATA != HOME / "data":
    sys.exit("[!] Folder data latih tidak terpisah dari corpus utama")

SEED = 20261220
N_SUBJECTS = {"pemain": 150, "klub": 50}
MIN_LENGTH = {"pemain": 2000, "klub": 4000}  # byte wikitext; artikel lebih pendek hampir tanpa fakta
DATES = [f"{year}-07-01T00:00:00Z" for year in range(2021, 2027)]
PAUSE = 1.0  # detik antar-permintaan
CLAIMS = HOME / "claims.jsonl"
MAX_PER_SUBJECT = 20
MAX_PER_PHRASE = 300  # per label
PHRASES = ("bermain untuk klub yang", "pernah bermain untuk", "bermain untuk", "lahir di", "lahir pada", "Tinggi badan",
           "Kaki dominan", "Pelatih kepala", "didirikan pada", "bermarkas di", "memiliki julukan", "berkewarganegaraan")
NOT_A_SUBJECT = ("Daftar ", "Tim sepak bola ", "Sejarah ", "Musim ", "Hasil ")

# Tanpa kontak pribadi di permintaan ke server luar.
for session in (wiki.SESSION, wd.SESSION):
    session.headers["User-Agent"] = "football-corpus-fetcher/1.0 (educational, low-rate; python-requests)"


def used_titles() -> set[str]:
    """Judul yang sudah dipakai di corpus atau benchmark."""
    used = {r["title"] for r in wiki.read_jsonl(ROOT / "data/raw/snapshots.jsonl")}
    for path in (ROOT / "benchmark/claims").glob("*_claims.jsonl"):
        used |= {r["subject"] for r in wiki.read_jsonl(path)}
    used |= {r["subject"] for r in wiki.read_jsonl(ROOT / "pipeline/b1/fewshot_v1.jsonl")}
    return used


def step_seeds(_):
    if wiki.SEED_LIST.exists():
        sys.exit(f"[!] {wiki.SEED_LIST} sudah ada")
    with open(ROOT / "config/seed_list.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if not r["include"].strip()
                and int(r["length"] or 0) >= MIN_LENGTH.get(r["entity_type"], 10 ** 9)
                and not r["title"].startswith(NOT_A_SUBJECT)]
    mapping, _ = wiki.resolve_titles([r["title"] for r in rows])  # judul resmi, supaya redirect ketahuan
    used, unique = used_titles(), {}
    for r in rows:
        title = mapping.get(r["title"])
        if title and title not in used:
            unique.setdefault(title, {**r, "title": title, "include": "1"})
    rng = random.Random(SEED)
    chosen = []
    for etype, n in N_SUBJECTS.items():
        pool = sorted((r for r in unique.values() if r["entity_type"] == etype), key=lambda r: r["title"])
        print(f"{etype}: {len(pool)} memenuhi syarat, diambil {min(n, len(pool))}")
        chosen += rng.sample(pool, min(n, len(pool)))
    with open(wiki.SEED_LIST, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=wiki.SEED_FIELDS)
        writer.writeheader()
        writer.writerows(chosen)
    wiki.DATES_FILE.write_text(json.dumps({"dates": DATES}, indent=2), encoding="utf-8")
    print(f"[OK] {len(chosen)} subjek -> {wiki.SEED_LIST}")


def api(session, url: str, **params) -> dict:
    """GET yang mematuhi Retry-After dari server."""
    params = {**params, "action": "query", "format": "json", "formatversion": 2, "maxlag": 5}
    for attempt in range(12):
        try:
            r = session.get(url, params=params, timeout=90)
            data = r.json() if r.ok else {}
        except (wiki.requests.RequestException, ValueError) as error:
            print(f"  koneksi: {type(error).__name__}", flush=True)
            time.sleep(5 * (attempt + 1))
            continue
        if r.ok and "error" not in data:
            time.sleep(PAUSE)
            return data
        if r.ok and data["error"].get("code") not in ("maxlag", "ratelimited"):
            raise RuntimeError(data["error"])
        if not r.ok and r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
        wait = max(int(r.headers.get("Retry-After") or 0), 5) + 1
        print(f"  server minta menunggu {wait} detik (HTTP {r.status_code})", flush=True)
        time.sleep(wait)
    raise RuntimeError("Server terus menolak; jalankan lagi nanti, yang sudah diambil dilewati")


def list_revisions(session, url: str, page: str) -> list[dict]:
    """Semua revisi (tanpa isi), terbaru dulu, sampai melewati tanggal pertama."""
    revisions, extra = [], {}
    while True:
        data = api(session, url, prop="revisions", titles=page, rvprop="ids|timestamp", rvlimit="max", **extra)
        revisions += data["query"]["pages"][0].get("revisions", [])
        if "continue" not in data or revisions[-1]["timestamp"] <= DATES[0]:
            return revisions
        extra = data["continue"]


def revision_contents(session, url: str, revids: list[int]) -> dict[int, dict]:
    found, extra = {}, {}
    while True:
        data = api(session, url, prop="revisions", revids="|".join(map(str, revids)), rvslots="main",
                   rvprop="ids|timestamp|comment|tags|size|content", **extra)
        for page in data["query"].get("pages", []):
            found |= {rev["revid"]: rev for rev in page.get("revisions", [])}
        if "continue" not in data:
            return found
        extra = data["continue"]


def fetch_source(session, url: str, targets: list[dict], key: str, log: Path, out: Path, batch: int, to_row) -> None:
    """Tulis satu baris per revisi. Format baris sama dengan corpus utama, jadi langkah berikutnya sama."""
    done = {r[key] for r in wiki.read_jsonl(log)}
    todo = [t for t in targets if t[key] not in done]
    print(f"[i] {out.parent.name}: {len(todo)} dari {len(targets)} subjek belum diambil", flush=True)
    stored = {r["revid"] for r in wiki.read_jsonl(out)}  # jika terputus sebelum log sempat ditulis
    for start in range(0, len(todo), 10):
        wanted = {}  # revid -> (subjek, tanggal snapshot pertama, revisi berikutnya)
        group = todo[start:start + 10]
        for target in group:
            revisions = list_revisions(session, url, target[key])
            for day in DATES:
                i = next((i for i, rev in enumerate(revisions) if rev["timestamp"] <= day), None)
                if i is not None:
                    wanted.setdefault(revisions[i]["revid"], (target, day, revisions[i - 1] if i else {}))
        wanted = {revid: info for revid, info in wanted.items() if revid not in stored}
        ids = list(wanted)
        contents = {}
        for i in range(0, len(ids), batch):
            contents |= revision_contents(session, url, ids[i:i + batch])
        for revid, (target, day, following) in wanted.items():
            rev = contents[revid]
            content = rev.get("slots", {}).get("main", {}).get("content")
            if content is None:  # disembunyikan admin
                continue
            wiki.append_jsonl(out, {
                **to_row(target, revid, content), "title": target["title"], "entity_type": target["entity_type"],
                "groups": target["groups"], "revid": revid, "parentid": rev.get("parentid"),
                "rev_timestamp": rev["timestamp"], "snapshot_date": day, "comment": rev.get("comment", ""),
                "tags": rev.get("tags", []), "size": rev.get("size"), "next_rev_id": following.get("revid"),
                "next_rev_timestamp": following.get("timestamp"), "retrieved_at": wiki.now_iso()})
        for target in group:  # ditulis setelah isinya tersimpan, supaya aman dilanjutkan
            wiki.append_jsonl(log, {key: target[key], "title": target["title"], "retrieved_at": wiki.now_iso()})
        print(f"  {min(start + 10, len(todo))}/{len(todo)} subjek", flush=True)


def wiki_row(target: dict, revid: int, content: str) -> dict:
    return {"doc_id": wiki.make_doc_id(target["title"], revid), "wikitext": content,
            "sha256": wiki.sha256_text(content), "url": wiki.revision_url(revid), "lang": wiki.WIKI_LANG,
            "license": wiki.LICENSE}


def wikidata_row(target: dict, revid: int, content: str) -> dict:
    return {"doc_id": f"{target['qid']}@{revid}", "source": "wikidata", "qid": target["qid"],
            "entity": wd.slim_entity(json.loads(content)), "sha256_full": wiki.sha256_text(content),
            "url": f"https://www.wikidata.org/w/index.php?oldid={revid}", "license": wd.LICENSE}


def step_fetch(args):
    subjects = wiki.load_seed_list()
    if not wd.QID_MAP.exists():
        wd.load_subjects = lambda: subjects
        wd.step_qids(args)
    fetch_source(wiki.SESSION, wiki.API, subjects, "title", wiki.FETCH_LOG, wiki.SNAPSHOTS, 25, wiki_row)
    items = [{**r, "groups": [g for g in r["groups"].split(";") if g]} for r in wd.load_qid_map() if r["qid"]]
    fetch_source(wd.SESSION, wd.WD_API, items, "qid", wd.WD_FETCH_LOG, wd.WD_SNAPSHOTS, 15, wikidata_row)
    wd.step_labels(args)
    print("[OK] semua revisi terambil")


def step_process(args):
    import bolacek_chunking as chunking
    import bolacek_corpus_v2 as v2

    assert str(chunking.CH_PROC).startswith(str(HOME)) and str(v2.WD_PROC).startswith(str(HOME))
    for step in (wiki.step_clean, wiki.step_validity, wiki.step_parse, wiki.step_register,
                 v2.step_ptypes, v2.step_clean, v2.step_validity, v2.step_verbalize, v2.step_register,
                 chunking.step_build):
        step(args)


def phrase(claim: str) -> str:
    """Bentuk kalimat klaim, tanpa nama dan nilainya."""
    return next((p for p in PHRASES if p in claim), "lainnya")


def gen_current_club(corpus, claims, rng) -> list[dict]:
    """Klub saat ini dan multi-hop dari infobox; template benchmark butuh Wikidata yang jarang terisi di sini."""
    out, homes = [], {}
    clubs = [t for t in corpus.titles if corpus.etype[t] == "klub"]
    for day in claims.DATES:
        for club in clubs:
            info, passage, _ = corpus.ib(club, day)
            if info:
                grounds = claims.grounds_in(info.get("ground", ""))
                homes[club, day] = (passage, {"bermarkas di": grounds[0] if len(grounds) == 1 else "",
                                              "dilatih oleh": claims.club_coach(info) or ""})
    for player in (t for t in corpus.titles if corpus.etype[t] == "pemain"):
        for day in claims.DATES:
            info, passage, meta = corpus.ib(player, day)
            current = claims.clean_label(claims.first_val((info or {}).get("currentclub", "")))
            if not claims.toks(current) or len(current) >= 35 or "(" in info["currentclub"]:  # kosong atau pinjaman
                continue
            recorded, _ = claims.wd_clubs(corpus.wd(player, day)[0], day)
            if any(not claims.same_name(current, label) for label, _ in recorded.values()):
                continue  # kedua sumber berbeda

            def add(kind, text, label, entities, origin, basis):
                out.append(claims.cand(kind, text, day, label, ["temporal" if kind == "temporal_club" else kind], player,
                                       "pemain", [player, *entities], origin, f"infobox rev {meta['revid']}: {basis}",
                                       answerable=True, conflict=False))

            add("temporal_club", f"{player} bermain untuk {current}.", "SUPPORTED", [current], [passage],
                f"currentclub = {current}")
            for key, value in info.items():
                number = re.fullmatch(r"clubs(\d+)", key)
                years = re.fullmatch(r"\d{4}[–-](\d{4})", info.get(f"years{number[1]}", "")) if number else None
                past = claims.clean_label(value).replace("→", "").strip()
                if (years and int(years[1]) < int(day[:4]) and claims.toks(past) and len(past) < 35
                        and not claims.is_natteam(past) and not claims.same_name(past, current)):
                    add("temporal_club", f"{player} bermain untuk {past}.", "REFUTED", [past, current], [passage],
                        f"{key} = {past} ({years[0]}), currentclub = {current}")
            # Nama harus sama persis: same_name menganggap Persib Bandung = Bandung FC.
            club = next((c for c in clubs if claims.toks(current) == claims.toks(c) and (c, day) in homes), None)
            for what, value in (homes[club, day][1] if club else {}).items():
                others = sorted({home[1][what] for (c, d), home in homes.items() if d == day and c != club
                                 and home[1][what] and not claims.same_name(home[1][what], value)})
                if not value or not others:
                    continue
                origin, basis = [passage, homes[club, day][0]], f"currentclub = {current}; {club} {what} {value}"
                wrong = rng.choice(others)
                add("multi_hop", f"{player} bermain untuk klub yang {what} {value}.", "SUPPORTED", [club, value], origin, basis)
                add("multi_hop", f"{player} bermain untuk klub yang {what} {wrong}.", "REFUTED", [club, wrong], origin, basis)
    return out


def select_claims(candidates: list[dict], rng) -> list[dict]:
    """Seimbangkan label di dalam tiap bentuk kalimat, supaya label tidak bisa ditebak dari kalimatnya.

    Kalimat yang sama boleh muncul lagi hanya jika labelnya berbeda karena tanggalnya berbeda.
    """
    pools = collections.defaultdict(dict)  # bentuk kalimat -> {(kalimat, label): kandidat}
    for c in rng.sample(candidates, len(candidates)):
        pools[phrase(c["claim"])].setdefault((c["claim"], c["draft_label"]), c)
    chosen, per_subject = [], collections.Counter()
    for name in sorted(pools, key=lambda p: len(pools[p])):  # bentuk yang langka dulu
        by_label = collections.defaultdict(list)
        for (_, label), c in pools[name].items():
            by_label[label].append(c)
        sizes = sorted((len(rows) for rows in by_label.values()), reverse=True)
        limit = min(sizes[1] if len(sizes) > 1 else sizes[0], MAX_PER_PHRASE)
        taken = {label: [] for label in by_label}
        for label in sorted(by_label, key=lambda x: len(by_label[x])):
            for c in by_label[label]:
                if len(taken[label]) < limit and per_subject[c["subject"]] < MAX_PER_SUBJECT:
                    per_subject[c["subject"]] += 1
                    taken[label].append(c)
        chosen += [c for rows in taken.values() for c in rows]
    return chosen


def step_claims(_):
    import bolacek_claims as claims

    assert str(claims.CH).startswith(str(HOME))
    claims.DATES = [day[:10] for day in DATES]  # tanggal lain tidak punya snapshot di data latih
    corpus = claims.Corpus()
    rng = random.Random(SEED)
    candidates = claims.gen_candidates(corpus) + claims.gen_balance(corpus) + gen_current_club(corpus, claims, rng)
    used = {r["claim"] for path in (ROOT / "benchmark/claims").glob("*_claims.jsonl") for r in wiki.read_jsonl(path)}
    labels = collections.defaultdict(set)
    for c in candidates:
        labels[c["claim"], c["as_of"]].add(c["draft_label"])
    candidates = [c for c in candidates if c["claim"] not in used and len(labels[c["claim"], c["as_of"]]) == 1]
    chosen = select_claims(candidates, rng)
    rng.shuffle(chosen)
    claims.write_jsonl(CLAIMS, [{"claim_id": f"TR-{i:04d}", **c} for i, c in enumerate(chosen, 1)])
    print(f"[OK] {len(chosen)} klaim dari {len(candidates)} kandidat, "
          f"{len({c['subject'] for c in chosen})} subjek -> {CLAIMS}")
    names = ("SUPPORTED", "REFUTED", "NOT_ENOUGH_EVIDENCE")
    counts = collections.Counter((phrase(c["claim"]), c["draft_label"]) for c in chosen)
    print(f"     {'bentuk kalimat':26s}" + "".join(f"{n[:9]:>11s}" for n in names))
    for name in sorted({p for p, _ in counts}):
        print(f"     {name:26s}" + "".join(f"{counts[name, n]:11d}" for n in names))
    print(f"     {'total':26s}" + "".join(f"{sum(v for (_, l), v in counts.items() if l == n):11d}" for n in names))


STEPS = {"seeds": step_seeds, "fetch": step_fetch, "process": step_process, "claims": step_claims}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=STEPS)
    args = parser.parse_args()
    STEPS[args.step](args)
