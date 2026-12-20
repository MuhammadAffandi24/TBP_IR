#!/usr/bin/env python3
"""
BolaCek - Lembar anotasi (Excel) dan paket folder untuk annotator.

Perintah:
  pack   -> buat benchmark/untuk_annotator/annotator_B/ dan annotator_C/ berisi:
              BACA_DULU.md, annotation_guideline.md (salinan v terkini),
              contoh_format_lembar.xlsx (format lembar + 1 klaim contoh terisi)

Lembar sungguhan (lembar_B.xlsx, lembar_C.xlsx) dibuat dengan fungsi build_sheet()
yang sama; klaim, pool, dan pemanggilannya ada di data_prep/bolacek_claims.py (langkah sheets).

Potongan di klaim contoh diambil dari corpus v2 (data/processed/v2/passages.jsonl),
dan semuanya berlaku pada as_of contoh (dicek dengan valid_from <= as_of < exact_valid_to).
"""

import json
import shutil
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "benchmark"
V2_PASSAGES = ROOT / "data" / "processed" / "v2" / "passages.jsonl"
OUT = BENCH / "untuk_annotator"
# Peran (disepakati 2026-12-20): A = penulis klaim, B & C = annotator.
PEOPLE = {"A": "Althafino", "B": "Affan", "C": "Tio"}
ANNOTATORS = ("B", "C")
BROWSERS = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")]
PDF_CSS = """
body { font-family: 'Times New Roman', Times, serif; font-size: 12pt; line-height: 1.4; color: #000; background: #fff; margin: 0; }
h1 { font-size: 16pt; text-align: center; margin: 0 0 14pt; }
h2 { font-size: 13pt; margin: 16pt 0 6pt; }
h3 { font-size: 12pt; margin: 12pt 0 4pt; }
h1, h2, h3, h4 { color: #000; font-weight: bold; border: none; }
p, li { text-align: left; }
a { color: #000; text-decoration: none; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 11pt; }
th, td { border: 1px solid #000; padding: 3pt 6pt; vertical-align: top; text-align: left; }
th { font-weight: bold; background: none; }
code, pre { font-family: 'Courier New', Courier, monospace; font-size: 10.5pt; background: none; color: #000; }
pre { white-space: pre-wrap; margin: 6pt 0 6pt 18pt; }
hr { display: none; }
blockquote { margin: 6pt 0 6pt 18pt; border: none; }
tr { page-break-inside: avoid; }
.nw { white-space: nowrap; }
@page { size: A4; margin: 25mm 25mm 25mm 30mm; }
"""

# (nama kolom, lebar, diisi oleh)
COLUMNS = [
    ("claim_id", 12, "sistem"),
    ("klaim", 40, "sistem"),
    ("as_of", 12, "sistem"),
    ("potongan_id", 14, "sistem"),
    ("sumber", 11, "sistem"),
    ("berlaku_sejak", 13, "sistem"),
    ("teks_potongan", 70, "sistem"),
    ("relevance", 11, "annotator"),
    ("stance", 10, "annotator"),
    ("label", 24, "annotator_klaim"),
    ("kutipan_bukti", 45, "annotator_klaim"),
    ("konflik", 9, "annotator_klaim"),
    ("dekomposisi", 35, "annotator_klaim"),
    ("catatan", 30, "annotator"),
]
DROPDOWNS = {
    "relevance": '"2,1,0"',
    "stance": '"for,against"',
    "label": '"SUPPORTED,REFUTED,NOT_ENOUGH_EVIDENCE"',
    "konflik": '"ya,tidak"',
}
FILL_SYSTEM = PatternFill("solid", fgColor="EEEEEE")
FILL_INPUT = PatternFill("solid", fgColor="FFF7D6")
FILL_CLAIM_INPUT = PatternFill("solid", fgColor="FFE699")
FILL_HEADER = PatternFill("solid", fgColor="305496")


def build_sheet(rows, path, max_rows=None, title_note=None):
    """rows: list of dict dengan kunci = nama kolom. Baris pertama tiap claim_id
    mendapat sel isian tingkat klaim (label, kutipan, konflik, dekomposisi)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "lembar"
    start = 1
    if title_note:
        ws.cell(row=1, column=1, value=title_note).font = Font(bold=True, color="C00000")
        start = 3
    hdr = start
    for ci, (name, width, _) in enumerate(COLUMNS, 1):
        c = ws.cell(row=hdr, column=ci, value=name)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = FILL_HEADER
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[c.column_letter].width = width
    ws.freeze_panes = ws.cell(row=hdr + 1, column=3)

    seen = set()
    for ri, r in enumerate(rows, hdr + 1):
        first = r["claim_id"] not in seen
        seen.add(r["claim_id"])
        for ci, (name, _, who) in enumerate(COLUMNS, 1):
            val = r.get(name, "")
            if who == "sistem" and name in ("klaim", "as_of") and not first:
                val = ""
            c = ws.cell(row=ri, column=ci, value=val)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if who == "sistem":
                c.fill = FILL_SYSTEM
            elif who == "annotator":
                c.fill = FILL_INPUT
            elif first:
                c.fill = FILL_CLAIM_INPUT
    last = hdr + len(rows) + (max_rows or 0)
    col_idx = {name: i for i, (name, _, _) in enumerate(COLUMNS, 1)}
    for name, formula in DROPDOWNS.items():
        dv = DataValidation(type="list", formula1=formula, allow_blank=True,
                            showErrorMessage=True, errorTitle="Nilai tidak valid",
                            error="Pilih dari daftar.")
        letter = ws.cell(row=1, column=col_idx[name]).column_letter
        dv.add(f"{letter}{hdr + 1}:{letter}{last}")
        ws.add_data_validation(dv)

    # sheet keterangan warna
    info = wb.create_sheet("keterangan")
    lines = [
        ("Abu-abu", "diisi sistem, jangan diubah", FILL_SYSTEM),
        ("Kuning muda", "diisi untuk SETIAP potongan (relevance, stance, catatan)", FILL_INPUT),
        ("Kuning tua", "diisi SEKALI per klaim, di baris pertama klaim (label, kutipan_bukti, konflik, dekomposisi)", FILL_CLAIM_INPUT),
    ]
    for i, (a, b, f) in enumerate(lines, 1):
        info.cell(row=i, column=1, value=a).fill = f
        info.cell(row=i, column=2, value=b)
    info.cell(row=5, column=1, value="Aturan lengkap: annotation_guideline.md")
    info.column_dimensions["A"].width = 14
    info.column_dimensions["B"].width = 90
    wb.save(path)


def load_passages(ids):
    out = {}
    with open(V2_PASSAGES, encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p["passage_id"] in ids:
                out[p["passage_id"]] = p
    return out


def example_rows():
    as_of = "2025-07-01"
    claim = "Pelatih kepala tim nasional sepak bola Indonesia adalah Shin Tae-yong."
    plan = [  # (passage_id, relevance, stance, catatan)
        ("Tim_nasional_sepak_bola_Indonesia@27447393#s7c0", 2, "against", ""),
        ("Q657451@2338961325#P286c0", 2, "against", ""),
        ("Tim_nasional_sepak_bola_U-23_Indonesia@27454410#s4c0", 0, "",
         "Ini timnas U-23, bukan timnas senior (guideline 4.1)."),
    ]
    P = load_passages({pid for pid, *_ in plan})
    rows = []
    for i, (pid, rel, st, note) in enumerate(plan, 1):
        p = P.get(pid)
        if p is None:
            sys.exit(f"[!] Potongan contoh {pid} tidak ditemukan di {V2_PASSAGES}")
        if not (p["valid_from"][:10] <= as_of and (not p.get("exact_valid_to") or p["exact_valid_to"][:10] > as_of)):
            sys.exit(f"[!] Potongan contoh {pid} tidak pasti berlaku pada {as_of}")
        rows.append({
            "claim_id": "CONTOH-01", "klaim": claim, "as_of": as_of,
            "potongan_id": f"P{i}", "sumber": p["source"], "berlaku_sejak": p["valid_from"][:10],
            "teks_potongan": p["text"], "relevance": rel, "stance": st, "catatan": note,
        })
    rows[0].update({
        "label": "REFUTED",
        "kutipan_bukti": "Pelatih kepala Patrick Kluivert || Pelatih kepala Tim nasional sepak bola "
                         "Indonesia adalah Shin Tae-yong sejak 1 Januari 2020 hingga 6 Januari 2025.",
        "konflik": "tidak",
        "dekomposisi": "",
    })
    return rows


BACA_DULU = """# Untuk {name} (Annotator {who}): BACA DULU

Halo {name}! Kamu adalah **annotator {who}** di proyek BolaCek (cek fakta klaim sepak bola Indonesia).

Pembagian peran: **{name_a} (A)** memeriksa klaim (klaim dibuat script); **{name_b} (B)** dan **{name_c} (C)** menganotasi.
Di guideline, peran ditulis sebagai A, B, dan C.

## Tugasmu secara singkat

Kamu akan menerima daftar **klaim** (kalimat tentang sepak bola Indonesia) beserta **potongan bukti**
dari Wikipedia dan Wikidata. Untuk setiap klaim kamu menilai: benar (SUPPORTED), salah (REFUTED),
atau buktinya tidak cukup (NOT_ENOUGH_EVIDENCE), dan potongan mana yang menjadi buktinya.
Hasil kerjamu menjadi **kunci jawaban** untuk menilai sistem kami.

## Isi folder ini

| File | Untuk apa | Yang perlu kamu lakukan |
| --- | --- | --- |
| `BACA_DULU.pdf` / `.md` | File ini | Baca |
| `annotation_guideline.pdf` / `.md` | Aturan lengkap cara menilai (versi {version}); isi PDF dan MD sama | **Baca seluruhnya** sebelum mengerjakan apa pun |
| `contoh_format_lembar.xlsx` | Contoh bentuk lembar kerja + 1 klaim yang sudah diisi | Lihat saja, **tidak perlu diisi** |
| `lembar_latihan.xlsx` | 10 klaim latihan, tidak masuk penilaian | **Isi dulu**, lalu bahas bersama |
| `lembar_{who}.xlsx` | 110 klaim sungguhan | **Isi setelah** latihan selesai dibahas |

## Aturan penting

- **Kerjakan sendiri (blind).** Jangan melihat lembar {name_other} dan jangan berdiskusi tentang
  jawaban sebelum kedua lembar dikumpulkan. Pertanyaan tentang aturan: tanyakan ke {name_a};
  jawabannya akan dibagikan ke kedua annotator.
- **Jangan melihat bahan klaim** (daftar kandidat, label draf, atau catatan pemeriksaan {name_a})
  sebelum anotasi selesai.
- **Hanya pakai potongan di lembar.** Jangan pakai pengetahuan pribadi, Google, atau berita.
- **Perhatikan tanggal `as_of`.** Klaim dinilai menurut keadaan pada tanggal itu.
- Isi kolom berwarna kuning saja; kolom abu-abu jangan diubah. Pakai dropdown yang tersedia.
- Ragu? Tulis di kolom `catatan`. Tidak apa-apa ragu, itu justru membantu.

## Perkiraan waktu

±2–4 menit per klaim sederhana, ±5–8 menit untuk klaim yang rumit. Lembar sungguhan ±5–7 jam total,
boleh dicicil.

## Mengumpulkan

Setelah selesai, kirim kembali file `lembar_{who}.xlsx` yang sudah kamu isi ke {name_a} (jangan ganti nama file).
"""


def md_to_pdf(md_path, pdf_path, title):
    """Markdown -> HTML (paket `markdown`) -> PDF (Edge/Chrome headless)."""
    import subprocess
    import markdown
    browser = next((b for b in BROWSERS if b.exists()), None)
    if browser is None:
        print(f"[!] Edge/Chrome tidak ditemukan; PDF {pdf_path.name} dilewati")
        return
    body = markdown.markdown(md_path.read_text(encoding="utf-8"),
                             extensions=["tables", "fenced_code", "sane_lists"])
    import re
    body = re.sub(r"(?<![\w-])(\d{4}-\d{2}-\d{2})(?![\w-])", r'<span class="nw">\1</span>', body)
    html = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title>"
            f"<style>{PDF_CSS}</style></head><body>{body}</body></html>")
    html_path = pdf_path.with_suffix(".tmp.html")
    html_path.write_text(html, encoding="utf-8")
    try:
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
                       check=True, capture_output=True, timeout=120)
    finally:
        html_path.unlink(missing_ok=True)


def guideline_version():
    first = (BENCH / "annotation_guideline.md").read_text(encoding="utf-8").splitlines()[0]
    return first.split("(")[-1].rstrip(")") if "(" in first else "?"


def step_pack():
    rows = example_rows()
    ver = guideline_version()
    for who in ANNOTATORS:
        other = "C" if who == "B" else "B"
        d = OUT / f"annotator_{who}_{PEOPLE[who]}"
        d.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BENCH / "annotation_guideline.md", d / "annotation_guideline.md")
        text = BACA_DULU.format(who=who, version=ver, name=PEOPLE[who], name_other=PEOPLE[other],
                                name_a=PEOPLE["A"], name_b=PEOPLE["B"], name_c=PEOPLE["C"])
        (d / "BACA_DULU.md").write_text(text, encoding="utf-8")
        try:
            build_sheet(rows, d / "contoh_format_lembar.xlsx", max_rows=20,
                        title_note="CONTOH FORMAT - tidak perlu diisi.")
        except PermissionError:
            print(f"[!] {d.name}/contoh_format_lembar.xlsx sedang dibuka (Excel?); versi lama dibiarkan")
        md_to_pdf(d / "BACA_DULU.md", d / "BACA_DULU.pdf", f"BACA DULU - {PEOPLE[who]}")
        md_to_pdf(d / "annotation_guideline.md", d / "annotation_guideline.pdf", "Guideline Anotasi BolaCek")
        print(f"[OK] {d.name}: BACA_DULU (.md/.pdf), annotation_guideline {ver} (.md/.pdf), contoh_format_lembar.xlsx")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "pack":
        sys.exit("Pakai: python benchmark/sheets.py pack")
    step_pack()
