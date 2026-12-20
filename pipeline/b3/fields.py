"""Padanan Indonesia untuk nama kolom infobox, hanya untuk teks pencarian."""

from __future__ import annotations

import re

FIELDS = {
    "coach": "pelatih kepala", "pelatih": "pelatih kepala", "manajer": "manajer tim", "ground": "stadion kandang, markas",
    "home stadium": "stadion kandang, markas", "nickname": "julukan", "founded": "didirikan", "league": "liga",
    "chairman": "ketua", "owner": "pemilik", "capacity": "kapasitas stadion", "captain": "kapten",
    "most caps": "penampilan terbanyak", "top scorer": "pencetak gol terbanyak",
    "league topscorer": "pencetak gol terbanyak", "winners": "juara", "relegated": "terdegradasi",
    "currentclub": "klub saat ini, bermain untuk", "birth_date": "tanggal lahir", "birth_place": "tempat lahir",
    "dateofbirth": "tanggal lahir", "cityofbirth": "tempat lahir", "height": "tinggi badan", "position": "posisi",
    "clubnumber": "nomor punggung",
}
NUMBERED = {"clubs": "pernah bermain untuk", "youthclubs": "klub junior", "nationalteam": "tim nasional",
            "managerclubs": "pernah melatih"}


def with_indonesian_fields(text: str) -> str:
    """"Coach: Shin Tae-yong" menjadi "Coach (pelatih kepala): Shin Tae-yong". Teks non-infobox tidak berubah."""
    head, mark, body = text.partition("(infobox). ")
    if not mark:
        return text
    parts = []
    for part in body.split("; "):
        key, colon, value = part.partition(": ")
        numbered = re.fullmatch(r"([a-z]+)\d+", key)
        alias = FIELDS.get(key.lower()) or (NUMBERED.get(numbered[1]) if numbered else None)
        parts.append(f"{key} ({alias}): {value}" if colon and alias and alias != key.lower() else part)
    return head + mark + "; ".join(parts)
