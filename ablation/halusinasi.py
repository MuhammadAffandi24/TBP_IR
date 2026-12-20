"""Audit halusinasi manual untuk jawaban SUPPORTED/REFUTED B5 dan B6 (test, seed 1).

Dua langkah:
  python -m ablation.halusinasi buat   -> lembar_audit.xlsx (buta: sistem disembunyikan) + kunci_audit.json
  python -m ablation.halusinasi skor   -> hasil.json (ringkasan per sistem, dibuka dengan kunci)

Sumber butir: runs/ablation/halusinasi/sheet.jsonl (50 butir, 25 B5 + 25 B6, diambil acak seed 2026).
Penilai membaca klaim, kutipan, alasan, dan teks bukti, lalu memilih satu nilai:
  didukung       = label dan kutipan sesuai isi bukti
  sebagian       = sebagian sesuai (mis. kutipan tidak persis, atau hanya sebagian klaim yang dibahas bukti)
  tidak didukung = bukti tidak membahas atribut itu, entitasnya salah, atau bukti bertentangan dengan label
Label emas TIDAK ditampilkan ke penilai; label emas hanya dipakai saat skor.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "runs/ablation/halusinasi"
SHEET = DIR / "sheet.jsonl"
XLSX = DIR / "lembar_audit.xlsx"
KUNCI = DIR / "kunci_audit.json"
HASIL = DIR / "hasil.json"
GOLD = ROOT / "benchmark/test.jsonl"

NILAI = ["didukung", "sebagian", "tidak didukung"]
KATEGORI = [
    "atribut tidak dibahas bukti",
    "entitas salah",
    "bukti bertentangan",
    "beda penulisan nama",
    "kutipan tanpa nilai",
    "lainnya (tulis di catatan)",
]
KOLOM = [  # (judul, lebar)
    ("No", 5), ("ID", 7), ("Klaim", 38), ("As of", 11), ("Label sistem", 12),
    ("Kutipan sistem", 30), ("Alasan sistem", 36), ("Bukti yang dibaca sistem", 80),
    ("Nilai", 15), ("Kategori (jika tidak didukung)", 26), ("Catatan", 30),
]
SEED = 2027  # urutan lembar; berbeda dari seed pengambilan sampel (2026)


def _bukti(item: dict) -> str:
    return "\n\n".join(f"[{b['n']}] {b['title']} ({b['passage_id']})\n{b['text'].strip()}"
                       for b in item["bukti"])


def buat() -> None:
    if XLSX.exists():
        sys.exit(f"{XLSX.name} sudah ada; hapus dulu kalau memang mau membuat ulang (isian akan hilang).")
    items = [json.loads(l) for l in SHEET.read_text(encoding="utf-8").splitlines() if l.strip()]
    random.Random(SEED).shuffle(items)
    kunci = {}

    wb = Workbook()
    ws = wb.active
    ws.title = "Audit"
    ws.append([k for k, _ in KOLOM])
    for i, (_, w) in enumerate(KOLOM, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="DDE7F3")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    isi = PatternFill("solid", fgColor="FFF6D6")

    for no, it in enumerate(items, start=1):
        hid = f"H{no:02d}"
        kunci[hid] = {"audit_id": it["audit_id"], "stage": it["stage"], "claim_id": it["claim_id"]}
        ws.append([no, hid, it["claim"], it["as_of"], it["label"], it["kutipan"], it["alasan"],
                   _bukti(it), None, None, None])
        r = ws.max_row
        for c in ws[r]:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for col in (9, 10, 11):
            ws.cell(r, col).fill = isi

    n = len(items) + 1
    dv_nilai = DataValidation(type="list", formula1='"' + ",".join(NILAI) + '"', allow_blank=True)
    dv_kat = DataValidation(type="list", formula1="=Kategori!$A$1:$A$%d" % len(KATEGORI), allow_blank=True)
    ws.add_data_validation(dv_nilai)
    ws.add_data_validation(dv_kat)
    dv_nilai.add(f"I2:I{n}")
    dv_kat.add(f"J2:J{n}")
    ws.freeze_panes = "C2"

    wk = wb.create_sheet("Kategori")
    for k in KATEGORI:
        wk.append([k])

    wp = wb.create_sheet("Petunjuk")
    for baris in (__doc__ or "").strip().splitlines():
        wp.append([baris])
    wp.column_dimensions["A"].width = 120
    wb.move_sheet("Petunjuk", offset=-2)
    wb.active = 1

    wb.save(XLSX)
    KUNCI.write_text(json.dumps({"seed_urutan": SEED, "kunci": kunci}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    print(f"{XLSX.relative_to(ROOT)}: {len(items)} butir; kunci di {KUNCI.relative_to(ROOT)}")


def skor(penilai: str, file: Path = XLSX) -> None:
    kunci = json.loads(KUNCI.read_text(encoding="utf-8"))["kunci"]
    gold = {}
    for l in GOLD.read_text(encoding="utf-8").splitlines():
        if l.strip():
            g = json.loads(l)
            gold[g["claim_id"]] = g["label"]
    ws = load_workbook(file, data_only=True)["Audit"]

    rows, kosong = [], []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r[1]:
            continue
        hid, label, nilai, kat, cat = r[1], r[4], (r[8] or "").strip(), (r[9] or "").strip(), r[10] or ""
        if nilai not in NILAI:
            kosong.append(hid)
            continue
        k = kunci[hid]
        rows.append({"id": hid, **k, "label": label, "label_benar": label == gold.get(k["claim_id"]),
                     "nilai": nilai, "kategori": kat, "catatan": cat})
    if kosong:
        sys.exit(f"Belum dinilai / nilai tidak valid: {', '.join(kosong)}")

    def ringkas(rs):
        c = Counter(x["nilai"] for x in rs)
        out = {"n": len(rs), **{v: c.get(v, 0) for v in NILAI}}
        out["proporsi_didukung"] = round(out["didukung"] / len(rs), 3) if rs else None
        out["tidak_didukung_padahal_label_benar"] = sum(
            1 for x in rs if x["nilai"] == "tidak didukung" and x["label_benar"])
        return out

    hasil = {
        "meta": {"lembar": file.name, "sampel": "25 jawaban SUPPORTED/REFUTED acak (seed 2026) dari run seed 1 B5 dan B6 test",
                 "penilai": penilai, "buta_sistem": True, "label_emas_ditampilkan": False,
                 "kriteria": {"didukung": "label dan kutipan sesuai isi bukti",
                              "sebagian": "sebagian sesuai (kutipan tidak persis / sebagian klaim)",
                              "tidak didukung": "atribut tidak dibahas, entitas salah, atau bukti bertentangan"}},
        "ringkasan": {s: ringkas([x for x in rows if x["stage"] == s]) for s in ("b5", "b6")},
        "kategori_tidak_didukung": dict(Counter(x["kategori"] or "(kosong)"
                                                for x in rows if x["nilai"] == "tidak didukung")),
        "items": rows,
    }
    hasil["ringkasan"]["semua"] = ringkas(rows)
    HASIL.write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    for s, v in hasil["ringkasan"].items():
        print(f"{s:6s} n={v['n']:2d}  didukung {v['didukung']:2d}  sebagian {v['sebagian']:2d}  "
              f"tidak {v['tidak didukung']:2d}  (tidak didukung tapi label benar: "
              f"{v['tidak_didukung_padahal_label_benar']})")
    print("kategori:", hasil["kategori_tidak_didukung"])
    print(f"-> {HASIL.relative_to(ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("buat")
    p = sub.add_parser("skor")
    p.add_argument("--penilai", default="Annotator A", help="nama samaran penilai untuk laporan")
    p.add_argument("--file", type=Path, default=XLSX, help="lembar yang sudah diisi")
    a = ap.parse_args()
    buat() if a.cmd == "buat" else skor(a.penilai, a.file)
