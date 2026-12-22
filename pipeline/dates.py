"""Parser tanggal Indonesia, dipakai garis waktu B6 dan cek tanggal B4."""

from __future__ import annotations

BULAN = {b: i for i, b in enumerate(("januari", "februari", "maret", "april", "mei", "juni", "juli", "agustus",
                                     "september", "oktober", "november", "desember"), 1)}
DATE = r"(?:\d{1,2} [A-Za-z]+ )?\d{4}"


def to_date(text: str, end: bool = False) -> str:
    """"6 Juli 2023" -> 2023-07-06; "2013" -> 2013-01-01 (atau 2013-12-31 untuk akhir periode)."""
    parts = text.split()
    if len(parts) == 3 and parts[1].lower() in BULAN:
        return f"{int(parts[2]):04d}-{BULAN[parts[1].lower()]:02d}-{int(parts[0]):02d}"
    year = int(parts[-1])
    return f"{year:04d}-12-31" if end else f"{year:04d}-01-01"
