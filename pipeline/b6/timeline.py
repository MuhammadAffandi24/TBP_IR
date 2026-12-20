"""Garis waktu satu kolom (tool `riwayat_kolom` di B6), disusun dari corpus yang sama dengan pencarian.

Sumber (keputusan 2026-12-20, lihat notes.md):
- utama: infobox Wikipedia per revisi. Setiap revisi berlaku dari `valid_from` sampai `valid_to`
  (revisi tersimpan berikutnya), sama dengan filter versi di B3.
- tambahan: pernyataan Wikidata yang punya keterangan waktu ("sejak ... hingga ..."), dari revisi
  item Wikidata yang berlaku pada `as_of`. Pernyataan tanpa tanggal tidak dipakai.
Semua data setelah `as_of` dibuang, jadi garis waktu tidak bisa membocorkan masa depan.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from pipeline.b4.b4 import normalize

CHUNKS = Path(__file__).resolve().parents[2] / "data/processed/chunking"
INFOBOX = CHUNKS / "wikipedia_infobox.jsonl"
WIKIDATA = CHUNKS / "wikidata.jsonl"

# kolom yang boleh diminta -> kunci infobox (urutan = prioritas) dan properti Wikidata
COLUMNS = {
    "klub": (("currentclub",), "P54"),
    "nomor_punggung": (("clubnumber",), "P1618"),
    "posisi": (("position",), "P413"),
    "pelatih": (("coach", "pelatih"), "P286"),   # manager hanya jika mgrtitle = pelatih, lihat field_value
    "stadion": (("ground",), "P115"),
    "liga": (("league",), "P118"),
    "pemilik": (("owner",), "P127"),
    "ketua": (("chairman",), "P488"),
}
BULAN = {b: i for i, b in enumerate(("januari", "februari", "maret", "april", "mei", "juni", "juli", "agustus",
                                     "september", "oktober", "november", "desember"), 1)}
DATE = r"(?:\d{1,2} [A-Za-z]+ )?\d{4}"
# "<subjek> bermain untuk <nilai> sejak <tanggal>[ hingga <tanggal>][ (statistik)]."
# Nilai boleh memuat titik ("Port F.C.") tetapi tidak boleh melewati batas kalimat atau kata kerja berikutnya.
DATED = re.compile(rf"(?:untuk|adalah|di|oleh)\s+(?P<value>(?:(?!\. [A-Z]|\s(?:untuk|adalah|oleh)\s)[^()])+?)"
                   rf"\s+sejak\s+(?P<start>{DATE})(?:\s+hingga\s+(?P<end>{DATE}))?")


@dataclass
class Period:
    source: str          # "wikipedia" atau "wikidata"
    value: str
    start: str           # YYYY-MM-DD
    end: str | None      # None = masih berlaku pada as_of


@dataclass
class History:
    entity: str
    column: str
    as_of: str
    periods: list[Period] = field(default_factory=list)
    latest_revision: str | None = None   # valid_from revisi terbaru yang dipakai (untuk as_of_violations)

    def current(self) -> dict[str, set[str]]:
        """Nilai yang berlaku pada as_of, per sumber."""
        values: dict[str, set[str]] = {}
        for p in self.periods:
            if p.end is None:
                values.setdefault(p.source, set()).add(p.value)
        return values

    def conflict_between_sources(self) -> bool:
        now = self.current()
        if len(now) < 2:
            return False
        return not any(same_value(a, b) for a in now["wikipedia"] for b in now["wikidata"])

    def render(self) -> str:
        if not self.periods:
            return f"Riwayat kolom {self.column} untuk {self.entity} sampai {self.as_of}: tidak ada data."
        lines = [f"Riwayat kolom {self.column} untuk {self.entity} sampai {self.as_of}:"]
        for p in self.periods:
            until = "sekarang (as_of)" if p.end is None else p.end
            lines.append(f"- [{p.source.capitalize()}] {p.start} s.d. {until}: {p.value}")
        if self.conflict_between_sources():
            lines.append("Catatan: nilai yang berlaku menurut Wikipedia dan Wikidata berbeda.")
        return "\n".join(lines)


def same_value(a: str, b: str) -> bool:
    """Nilai sama jika token salah satunya termasuk di yang lain ("Persib" = "Persib Bandung")."""
    ta, tb = set(normalize(a).split()), set(normalize(b).split())
    return bool(ta and tb) and (ta <= tb or tb <= ta)


def to_date(text: str, end: bool = False) -> str:
    """"6 Juli 2023" -> 2023-07-06; "2013" -> 2013-01-01 (atau 2013-12-31 untuk akhir periode)."""
    parts = text.split()
    if len(parts) == 3 and parts[1].lower() in BULAN:
        return f"{int(parts[2]):04d}-{BULAN[parts[1].lower()]:02d}-{int(parts[0]):02d}"
    year = int(parts[-1])
    return f"{year:04d}-12-31" if end else f"{year:04d}-01-01"


PERSON_COLUMNS = {"pelatih", "pemilik", "ketua"}
# Klub di Wikidata ikut mencatat tim nasional dan tim junior; kolom klub infobox (currentclub) tidak.
NATIONAL = re.compile(r"nasional|national|timnas|\bU-?\d{2}\b|under-\d", re.I)
MAX_WIKIDATA = 3  # hanya pernyataan bertanggal terbaru; yang lama sering tanpa tanggal akhir


def field_value(fields: dict[str, str], column: str) -> str | None:
    """Nilai kolom dari satu infobox. Aturan pelatih sama dengan club_coach() di data_prep/bolacek_claims.py:
    field `manager` biasanya manajer tim, dipakai hanya jika mgrtitle menyebut pelatih/head coach."""
    keys, _ = COLUMNS[column]
    value = next((fields[k] for k in keys if fields.get(k)), None)
    if value is None and column == "pelatih" and re.search(r"pelatih|head coach", fields.get("mgrtitle", ""), re.I):
        value = fields.get("manager")
    if value and column in PERSON_COLUMNS:
        value = re.sub(r"^[A-Z]{2,3}\s+(?=[A-Z])", "", value)  # kode negara di depan nama orang ("IDN ", "SPA ")
    return value or None


def infobox_fields(text: str) -> dict[str, str]:
    body = text.partition("(infobox). ")[2]
    fields = {}
    for item in body.split("; "):
        key, sep, value = item.partition(": ")
        if sep and key.strip() and value.strip() and key.strip() not in fields:
            fields[key.strip()] = value.strip().rstrip(".")
    return fields


class Timeline:
    def __init__(self, infobox: list[dict], wikidata: list[dict]):
        self.infobox: dict[str, list[dict]] = {}
        for row in infobox:
            self.infobox.setdefault(normalize(row["title"]), []).append(row)
        self.wikidata: dict[str, list[dict]] = {}
        for row in wikidata:
            self.wikidata.setdefault(normalize(row["title"]), []).append(row)
        self.titles = {key: rows[0]["title"] for key, rows in {**self.wikidata, **self.infobox}.items()}
        self.files: dict[str, str] = {}  # sha256 file sumber, diisi load()

    @classmethod
    def load(cls, infobox: Path = INFOBOX, wikidata: Path = WIKIDATA) -> Timeline:
        def read(path: Path) -> list[dict]:
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        timeline = cls(read(infobox), read(wikidata))
        timeline.files = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (infobox, wikidata)}
        return timeline

    def resolve(self, entity: str) -> str | None:
        """Nama di argumen -> judul di corpus: sama persis, atau judul terpendek yang memuat semua tokennya."""
        key = normalize(entity)
        if key in self.titles:
            return key
        tokens = set(key.split())
        matches = [t for t in self.titles if tokens and tokens <= set(t.split())]
        return min(matches, key=len) if matches else None

    def history(self, entity: str, column: str, as_of: str) -> History | None:
        """None jika entitas tidak ada di corpus. Kolom harus salah satu dari COLUMNS (dicek guard)."""
        key = self.resolve(entity)
        if key is None:
            return None
        _, pid = COLUMNS[column]
        moment = f"{as_of}T00:00:00Z"
        result = History(self.titles[key], column, as_of)

        # infobox: satu nilai per revisi yang sudah terbit pada as_of; revisi berurutan dengan nilai sama digabung
        revisions = sorted((r for r in self.infobox.get(key, []) if r["valid_from"] <= moment),
                           key=lambda r: r["valid_from"])
        for row in revisions:
            fields = infobox_fields(row["text"])
            value = field_value(fields, column)
            start = row["valid_from"][:10]
            end = row["valid_to"][:10] if row.get("valid_to") and row["valid_to"] <= moment else None
            if value is None:
                continue
            last = result.periods[-1] if result.periods else None
            if last and last.source == "wikipedia" and last.value == value:
                last.end = end
            else:
                if last and last.source == "wikipedia" and last.end is None:
                    last.end = start
                result.periods.append(Period("wikipedia", value, start, end))
            result.latest_revision = max(result.latest_revision or "", row["valid_from"])

        # Wikidata: revisi item yang berlaku pada as_of, hanya pernyataan bertanggal yang sudah dimulai
        rows = [r for r in self.wikidata.get(key, []) if r.get("pid") == pid and r["valid_from"] <= moment
                and not (r.get("valid_to") and r["valid_to"] <= moment)]
        dated = []
        for row in rows:
            for match in DATED.finditer(row["text"].split("\n", 1)[-1]):
                value, start = match["value"].strip(), to_date(match["start"])
                if start > as_of or (column == "klub" and NATIONAL.search(value)):
                    continue
                end = to_date(match["end"], end=True) if match["end"] else None
                dated.append(Period("wikidata", value, start, end if end and end <= as_of else None))
            result.latest_revision = max(result.latest_revision or "", row["valid_from"])
        dated = sorted(dated, key=lambda p: p.start)[-MAX_WIKIDATA:]
        for p in dated[:-1]:  # hanya pernyataan terbaru yang boleh dianggap masih berlaku
            if p.end is None:
                p.end = dated[-1].start
        result.periods += dated
        result.periods.sort(key=lambda p: (p.source != "wikipedia", p.start))
        return result
