"""Gambar alur untuk laporan BolaCek (Bab II), digambar dengan skill flowchartmaker (Fig, tema teknis).

Semua gambar digambar pada ukuran cetak (aturan "Print size" skill): lebar 529 px = 14 cm = lebar teks A4,
1 px = 1/96 inci, teks node 13 px (~10 pt). Gambar hanya berisi struktur; penjelasan ada di paragraf Bab II.

Jalankan:
    FLOWCHARTMAKER_DIR=<folder skill flowchartmaker hasil ekstrak tools/flowchartmaker.skill> \
    python laporan/figures/make_figures.py [nama ...]

Keluaran: laporan/figures/<nama>.svg dan .png (PNG 300 dpi pada ukuran cetak, dirender Edge headless).
Setiap SVG dicek dengan scripts/check_print.py milik skill (semua teks >= 8 pt).
Fakta di gambar diambil dari pipeline/b*/README.md, notes.md, dan docs/adr.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("FLOWCHART_THEME", "teknis")
os.environ.setdefault("FLOWCHART_FONT", "Times New Roman, Liberation Serif, serif")
_skill = Path(os.environ.get("FLOWCHARTMAKER_DIR", ""))
if not (_skill / "scripts" / "figstyle.py").exists():
    sys.exit("Set FLOWCHARTMAKER_DIR ke folder skill flowchartmaker (berisi scripts/figstyle.py).")
sys.path.insert(0, str(_skill / "scripts"))
from figstyle import Fig  # noqa: E402

OUT = Path(__file__).resolve().parent
EDGE_EXE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
W = 529                      # lebar teks A4 (14 cm) dalam px cetak
DPI_SCALE = 300 / 96         # PNG 300 dpi pada ukuran cetak


def save(f, name):
    svg = OUT / f"{name}.svg"
    f.save(svg)
    check = subprocess.run([sys.executable, str(_skill / "scripts" / "check_print.py"), str(svg)],
                           capture_output=True, text=True)
    if check.returncode:
        sys.exit(check.stdout + check.stderr)
    html = OUT / f"_{name}.html"
    body = re.sub(r'width="[\d.]+cm" height="[\d.]+cm"', f'width="{f.w}" height="{f.h}"', svg.read_text(encoding="utf-8"))
    html.write_text(f'<html><body style="margin:0">{body}</body></html>', encoding="utf-8")
    subprocess.run([EDGE_EXE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--force-device-scale-factor={DPI_SCALE}", f"--window-size={f.w},{f.h}",
                    f"--screenshot={OUT / f'{name}.png'}", html.as_uri()], check=True, capture_output=True, timeout=90)
    html.unlink()
    print("ok", name, check.stdout.splitlines()[1].strip())


def down(f, x, y1, y2):
    f.edge([(x, y1), (x, y2)])


def chain(f, x, w, ys, items, h=46):
    """Kartu bertumpuk vertikal dengan panah di antaranya. items: (ikon, teks[, tebal])."""
    for cy, (ic, s, *rest) in zip(ys, items):
        f.hcard(x, cy, ic, s, w=w, h=h, strong=bool(rest and rest[0]))
    for a, b in zip(ys, ys[1:]):
        down(f, x + w / 2, a + h / 2 + 1, b - h / 2 - 3)


# ------------------------------------------------------------------ alur penelitian
def alur_penelitian():
    f = Fig(W, 520, "Korpus, data latih LoRA, dan benchmark disiapkan lebih dulu; konfigurasi dan ablation dijalankan "
                    "di GPU pada klaim tanpa label; prediksi dinilai lokal, diuji statistik, lalu diaudit.")
    CW, CH = 138, 52
    CX = [52, 215, 378]                       # tepi kiri tiga kolom (pusat 121, 284, 447)
    mid = [x + CW / 2 for x in CX]
    rows = {"siap": 84, "eks": 270, "eval": 456}
    for (key, name) in (("siap", "Persiapan data"), ("eks", "Eksperimen"), ("eval", "Evaluasi")):
        cy = rows[key]
        f.body.append(f'<rect x="36" y="{cy - 50}" width="489" height="100" rx="6" fill="#FAFAFB" stroke="#E2E4E8" stroke-width="1.2"/>')
        f.vtag(18, cy, name, "grey")
    cards = {
        "siap": [("Korpus temporal\n11.967 passage", True), ("Data latih LoRA\n1.500 contoh", True),
                 ("Benchmark\n110 klaim test", True)],
        "eks": [("Konfigurasi\nB0–B6", True), ("Run di GPU\n3 seed", True), ("Ablation\nA1–A7", True)],
        "eval": [("Skor lokal\nlabel emas", True), ("Uji statistik\nbootstrap, Holm", True),
                 ("Audit\nred-team, privasi", True)],
    }
    for key, items in cards.items():
        for x, (s, _) in zip(CX, items):
            f.hcard(x, rows[key], None, s, w=CW, h=CH)
    top, bot = lambda k: rows[k] - CH / 2 - 3, lambda k: rows[k] + CH / 2 + 1
    # persiapan -> eksperimen
    down(f, mid[0], bot("siap"), top("eks"))
    f.edge([(mid[1] - 20, bot("siap")), (mid[1] - 20, 168), (mid[0] + 30, 168), (mid[0] + 30, top("eks"))])
    f.chip(mid[1] - 72, 168, "adapter")
    f.edge([(mid[2], bot("siap")), (mid[2], 190), (mid[1] + 20, 190), (mid[1] + 20, top("eks"))])
    f.chip(mid[2] - 50, 190, "tanpa label")
    # di dalam eksperimen
    f.edge([(CX[0] + CW, rows["eks"]), (CX[1] - 3, rows["eks"])])
    f.edge([(CX[2], rows["eks"]), (CX[1] + CW + 3, rows["eks"])])
    # eksperimen -> evaluasi
    f.edge([(mid[1], bot("eks")), (mid[1], 368), (mid[0], 368), (mid[0], top("eval"))])
    f.chip(mid[1] - 80, 368, "prediksi")
    f.edge([(mid[1], 368), (mid[2], 368), (mid[2], top("eval"))])
    f.edge([(CX[0] + CW, rows["eval"]), (CX[1] - 3, rows["eval"])])
    save(f, "gambar_alur_penelitian")


# ------------------------------------------------------------------ alur sistem (matriks B0-B6 x tahap)
def alur_sistem():
    """Matriks konfigurasi untuk halaman landscape (22,7 cm): baris B0-B6, kolom tahap. Teks tebal = bagian yang baru
    dibanding induk; garis lurus tanpa kartu = tahap itu tidak ada. Penjelasan ini ada di paragraf Bab II."""
    WL = 858                                            # lebar teks halaman A4 landscape (22,7 cm)
    f = Fig(WL, 510, "Setiap konfigurasi mewarisi induknya; teks tebal menandai bagian yang baru pada baris itu.",
            page="a4-landscape")
    CW, CH, PITCH, TOP = 156, 46, 66, 74
    xs = [58, 236, 414, 592]                           # Prompt, Pencarian bukti, Kontrol, Jawaban
    PX = 812                                            # pusat pil keluaran
    icons = ["file-text", "search", "route", "bot"]
    heads = ["Prompt", "Pencarian bukti", "Kontrol", "Jawaban"]
    for x, name in zip(xs, heads):
        f.text(x + CW / 2, 30, name, size=13.5, weight=700, fill="#1F2328")
    f.text(PX, 30, "Keluaran", size=13.5, weight=700, fill="#1F2328")
    PB = ("Prompt + aturan\n+ 6 contoh", 0)
    VER = "Penjawab LoRA\n+ cek kode"
    rows = [("B0", [("Prompt\nzero-shot", 0), None, None, ("Qwen,\n1 panggilan", 0)]),
            ("B1", [("Prompt + aturan\n+ 6 contoh", 1), None, None, ("Qwen,\n1 panggilan", 0)]),
            ("B2", [PB, ("Dense e5, top-3\nterbit ≤ as_of", 1), None, ("Qwen\n+ 3 bukti", 1)]),
            ("B3", [PB, ("Hybrid + reranker\nversi berlaku", 1), None, ("Qwen\n+ 3 bukti", 0)]),
            ("B4", [("Prompt planner\n+ penjawab", 1), ("Hybrid\nper query", 0), ("Verifier reranker\ncari ulang < 4,0", 1),
                    ("Penjawab JSON\n+ cek kode", 1)]),
            ("B5", [("Prompt planner\n+ penjawab", 0), ("Hybrid\nper query", 0), ("Verifier reranker\ncari ulang < 4,0", 0),
                    (VER, 1)]),
            ("B6", [("Prompt agen", 1), ("Tool cari_bukti\n+ riwayat_kolom", 1), ("Agen 2 giliran\n+ guard", 1), (VER, 0)])]
    for r, (bname, cells) in enumerate(rows):
        cy = TOP + r * PITCH
        if r:
            f.rule(10, cy - PITCH / 2, WL - 10)
        f.text(26, cy, bname, size=15, weight=700, fill="#1F2328")
        f.edge([(40, cy), (xs[0] - 3, cy)])
        present = [k for k, c in enumerate(cells) if c]
        for a, b in zip(present, present[1:]):         # garis lurus melewati tahap yang tidak ada
            f.edge([(xs[a] + CW, cy), (xs[b] - 3, cy)])
        for k, c in enumerate(cells):
            if c:
                f.hcard(xs[k], cy, icons[k], c[0], w=CW, h=CH, strong=bool(c[1]))
        f.edge([(xs[3] + CW, cy), (PX - 40 - 3, cy)])
        f.pill(PX, cy, "Label", w=80, h=34, strong=False)
    f.h = TOP + 6 * PITCH + 40
    save(f, "gambar_alur_sistem")


def _icon_svg(name, x, y, size, color):
    import figstyle
    return figstyle._icon(name, x, y, size, color, 1.6)


# ------------------------------------------------------------------ B0 dan B1
def b0_b1():
    f = Fig(W, 452, "B0 menjawab klaim langsung dengan prompt zero-shot; B1 memakai alur yang sama dengan aturan dan 6 "
                    "contoh few-shot. Keduanya tanpa bukti.")
    CW = 200
    Y = dict(start=90, p1=172, p2=254, llm=336, end=412)
    for gx, title, p1, p2 in [(14, "B0 · Direct LLM", ("file-text", "Susun prompt\nzero-shot", False), None),
                              (275, "B1 · Structured prompt", ("file-text", "Prompt + aturan\n+ skema JSON", True),
                               ("list-checks", "Tambah 6 contoh\nfew-shot", True))]:
        cx = gx + 120
        f.group(gx, 50, 240, 392, "grey", title)
        f.pill(cx, Y["start"], "Klaim + as_of", w=170, ic="message-square")
        f.hcard(cx - CW / 2, Y["p1"], p1[0], p1[1], w=CW, h=52, strong=p1[2])
        if p2:
            f.hcard(cx - CW / 2, Y["p2"], p2[0], p2[1], w=CW, h=52, strong=p2[2])
        f.hcard(cx - CW / 2, Y["llm"], "bot", "Qwen2.5-3B\n1 panggilan", w=CW, h=52)
        f.pill(cx, Y["end"], "Label + alasan", w=170, ic="circle-check")
        down(f, cx, Y["start"] + 21, Y["p1"] - 29)
        if p2:
            down(f, cx, Y["p1"] + 27, Y["p2"] - 29)
            down(f, cx, Y["p2"] + 27, Y["llm"] - 29)
        else:
            down(f, cx, Y["p1"] + 27, Y["llm"] - 29)
        down(f, cx, Y["llm"] + 27, Y["end"] - 23)
    save(f, "gambar_b0_b1")


# ------------------------------------------------------------------ B2 dan B3
def b2_b3():
    f = Fig(W, 640, "B2 mengambil 3 passage terdekat dari pencarian dense dengan filter tanggal terbit; B3 menyaring versi "
                    "yang berlaku, menggabungkan e5 dan BM25 dengan RRF, lalu memilih 3 bukti dengan reranker.")
    L, LW = 104, 172                          # B2: pusat dan lebar kartu
    R, RW = 380, 252                          # B3
    f.group(10, 50, 188, 580, "grey", "B2 · Naive RAG")
    f.group(224, 50, 296, 580, "grey", "B3 · Hybrid RAG")
    # B2
    f.pill(L, 90, "Klaim + as_of", w=150, ic="message-square")
    f.hcard(L - LW / 2, 170, "cpu", "Vektor e5\ndari klaim", w=LW, h=52)
    f.hcard(L - LW / 2, 252, "search", "Top-3 Qdrant\nterbit ≤ as_of", w=LW, h=52, strong=True)
    f.hcard(L - LW / 2, 492, "file-text", "Prompt B1\n+ 3 bukti", w=LW, h=52)
    f.pill(L, 590, "Label + bukti", w=150, ic="circle-check")
    down(f, L, 111, 141); down(f, L, 197, 223); down(f, L, 279, 463); down(f, L, 519, 566)
    # B3
    f.pill(R, 90, "Klaim + as_of", w=150, ic="message-square")
    f.hcard(R - RW / 2, 170, "funnel", "Saring versi berlaku\nvalid_from ≤ as_of < valid_to", w=RW, h=52, strong=True)
    f.hcard(R - 136, 262, "cpu", "e5 top-50", w=130, strong=True)
    f.hcard(R + 4, 262, "text-search", "BM25 top-50", w=134, strong=True)
    f.hcard(R - RW / 2, 342, "git-merge", "Gabung RRF\n20 kandidat", w=RW, h=52, strong=True)
    f.hcard(R - RW / 2, 418, "list-ordered", "Reranker pilih\n3 bukti", w=RW, h=52, strong=True)
    f.hcard(R - RW / 2, 492, "file-text", "Prompt B1\n+ 3 bukti", w=RW, h=52)
    f.pill(R, 590, "Label + bukti", w=150, ic="circle-check")
    down(f, R, 111, 141)
    f.edge([(R, 197), (R, 218), (R - 71, 218), (R - 71, 236)])
    f.edge([(R, 218), (R + 71, 218), (R + 71, 236)])
    f.edge([(R - 71, 286), (R - 71, 300), (R - 15, 300), (R - 15, 313)])
    f.edge([(R + 71, 286), (R + 71, 300), (R + 15, 300), (R + 15, 313)])
    down(f, R, 369, 389); down(f, R, 445, 463); down(f, R, 519, 566)
    save(f, "gambar_b2_b3")


# ------------------------------------------------------------------ B4
def b4():
    f = Fig(W, 800, "B4 memecah klaim menjadi 1-3 query, mencari bukti per query dengan retriever B3, mengganti hasil yang "
                    "skornya di bawah ambang verifier dengan pencarian teks klaim, lalu LLM penjawab menilai bukti; jawaban yang kutipannya "
                    "tidak tertulis di bukti menjadi NEE.")
    SX, CW, DW = 170, 240, 200
    X = SX - CW / 2
    VX, VW = 440, 150
    Y = dict(start=34, plan=110, d1=196, ret=284, merge=358, d2=444, ver=532, d3=620, end=716)
    f.pill(SX, Y["start"], "Klaim + as_of", w=180, ic="message-square")
    f.hcard(X, Y["plan"], "route", "Planner susun\n1–3 query", w=CW, h=52, strong=True)
    f.decision(SX, Y["d1"], "Query menunggu\njawaban Q1?", w=DW, h=80)
    f.hcard(X, Y["ret"], "search", "Cari tiap query\n(retriever B3)", w=CW, h=52)
    f.hcard(X, Y["merge"], "git-merge", "Gabung bergiliran\n3 bukti", w=CW, h=52)
    f.decision(SX, Y["d2"], "Verifier: skor\nreranker ≥ 4,0?", w=DW, h=80)
    f.hcard(X, Y["ver"], "bot", "LLM penjawab kutip,\nnilai, beri label", w=CW, h=52, strong=True)
    f.decision(SX, Y["d3"], "Kutipan tertulis\ndi bukti?", w=DW, h=80)
    f.pill(SX, Y["end"], "Label + bukti", w=180, ic="circle-check")
    down(f, SX, Y["start"] + 21, Y["plan"] - 29)
    down(f, SX, Y["plan"] + 27, Y["d1"] - 43)
    down(f, SX, Y["ret"] + 27, Y["merge"] - 29)
    down(f, SX, Y["merge"] + 27, Y["d2"] - 43)
    down(f, SX, Y["ver"] + 27, Y["d3"] - 43)
    for d, nxt, gap, word in [("d1", "ret", 29, "tidak"), ("d2", "ver", 29, "ya"), ("d3", "end", 23, "ya")]:
        down(f, SX, Y[d] + 43, Y[nxt] - gap)
        f.chip(SX + 30, (Y[d] + 43 + Y[nxt] - gap) / 2, word)
    # cabang kanan
    f.hcard(VX - VW / 2, Y["d1"], "bot", "Baca jawaban Q1,\nisi query", w=VW, h=52)
    f.edge([(SX + DW / 2, Y["d1"]), (VX - VW / 2 - 3, Y["d1"])]); f.chip(SX + DW / 2 + 22, Y["d1"] - 16, "ya")
    f.edge([(VX, Y["d1"] + 27), (VX, Y["ret"]), (X + CW + 3, Y["ret"])])
    f.hcard(VX - VW / 2, Y["d2"], "repeat", "Cari ulang\nteks klaim", w=VW, h=52)
    f.edge([(SX + DW / 2, Y["d2"]), (VX - VW / 2 - 3, Y["d2"])]); f.chip(SX + DW / 2 + 26, Y["d2"] - 16, "tidak")
    f.edge([(VX, Y["d2"] - 27), (VX, Y["merge"]), (X + CW + 3, Y["merge"])])
    f.pill(VX, Y["d3"], "NEE", w=120, ic="circle-question-mark")
    f.edge([(SX + DW / 2, Y["d3"]), (VX - 63, Y["d3"])]); f.chip(SX + DW / 2 + 26, Y["d3"] - 16, "tidak")
    f.h = Y["end"] + 30
    save(f, "gambar_b4")


# ------------------------------------------------------------------ B5
def b5():
    f = Fig(W, 490, "Adapter LoRA dilatih pada contoh jawaban dari 200 subjek di luar benchmark, lalu dipasang hanya pada "
                    "langkah LLM penjawab alur B4.")
    f.group(10, 50, 228, 272, "grey", "Pelatihan adapter")
    f.group(270, 50, 250, 430, "grey", "Inferensi (alur B4)")
    LX, LW = 24, 200
    chain(f, LX, LW, [102, 186, 270], [("users", "1.500 contoh dari\n200 subjek baru"),
                                       ("sliders-horizontal", "LoRA r = 16\nQwen dibekukan"),
                                       ("layers", "Adapter terbaik\n(val loss)", True)], h=52)
    RX, RW = 290, 210
    ys = [90, 160, 230, 300, 370]
    items = [("message-square", "Klaim + as_of"), ("route", "Planner\n(adapter mati)"),
             ("search", "Cari & gabung\n(retriever B3)"), ("bot", "LLM penjawab\n(adapter aktif)", True),
             ("shield-check", "Cek kode")]
    chain(f, RX, RW, ys, items, h=50)
    f.pill(RX + RW / 2, 446, "Label + bukti", w=170, ic="circle-check")
    down(f, RX + RW / 2, ys[-1] + 26, 446 - 23)
    f.edge([(LX + LW / 2, 297), (LX + LW / 2, 300), (RX - 3, 300)], dashed=True)
    save(f, "gambar_b5")


# ------------------------------------------------------------------ B6
def b6():
    f = Fig(W, 800, "Agen model dasar memanggil dua tool paling banyak dalam 2 giliran dan 3 panggilan; setiap permintaan "
                    "dicek guard sebelum dijalankan, lalu bukti yang berlaku pada as_of dinilai LLM penjawab B5 dan cek kode.")
    SX, CW, DW = 200, 230, 190
    X = SX - CW / 2
    VX, VW = 445, 150
    Y = dict(start=30, agen=100, g=180, run=262, d2=346, d3=454, ev=536, ver=606, d4=686, end=772)
    f.pill(SX, Y["start"], "Klaim + as_of", w=170, ic="message-square")
    f.hcard(X, Y["agen"], "bot", "Agen pilih tool\ndan argumen", w=CW, h=52, strong=True)
    f.decision(SX, Y["g"], "Lolos guard?", w=DW, h=76)
    f.hcard(X, Y["run"], "wrench", "cari_bukti atau\nriwayat_kolom", w=CW, h=52)
    f.decision(SX, Y["d2"], "Perlu giliran\nkedua?", w=DW, h=76)
    f.decision(SX, Y["d3"], "Ada panggilan\nyang lolos?", w=DW, h=76)
    f.hcard(X, Y["ev"], "funnel", "3 bukti + garis waktu\nyang berlaku", w=CW, h=52)
    f.hcard(X, Y["ver"], "bot", "LLM penjawab B5", w=CW, h=46)
    f.decision(SX, Y["d4"], "Kutipan tertulis\ndi bukti?", w=DW, h=76)
    f.pill(SX, Y["end"], "Label + bukti", w=170, ic="circle-check")
    down(f, SX, Y["start"] + 21, Y["agen"] - 29)
    down(f, SX, Y["agen"] + 27, Y["g"] - 41)
    down(f, SX, Y["run"] + 27, Y["d2"] - 41)
    down(f, SX, Y["ev"] + 27, Y["ver"] - 26)
    down(f, SX, Y["ver"] + 24, Y["d4"] - 41)
    for d, nxt, gap, word in [("g", "run", 29, "ya"), ("d2", "d3", 41, "tidak"), ("d3", "ev", 29, "ya"),
                              ("d4", "end", 23, "ya")]:
        down(f, SX, Y[d] + 41, Y[nxt] - gap)
        f.chip(SX + 30, (Y[d] + 41 + Y[nxt] - gap) / 2, word)
    # guard menolak -> alasan kembali ke agen
    f.hcard(VX - VW / 2, Y["g"], "circle-x", "Tolak, kirim\nalasan", w=VW, h=52)
    f.edge([(SX + DW / 2, Y["g"]), (VX - VW / 2 - 3, Y["g"])]); f.chip(SX + DW / 2 + 26, Y["g"] - 16, "tidak")
    f.edge([(VX, Y["g"] - 27), (VX, Y["agen"]), (X + CW + 3, Y["agen"])])
    # giliran kedua -> kembali ke agen lewat lajur kiri
    f.edge([(SX - DW / 2, Y["d2"]), (40, Y["d2"]), (40, Y["agen"]), (X - 3, Y["agen"])])
    f.chip(SX - DW / 2 - 22, Y["d2"] - 16, "ya")
    f.label(46, (Y["agen"] + Y["d2"]) / 2 + 4, "maks. 2\ngiliran", "start")
    # tidak ada panggilan lolos -> cari teks klaim
    f.hcard(VX - VW / 2, Y["d3"], "repeat", "Cari dengan\nteks klaim", w=VW, h=52)
    f.edge([(SX + DW / 2, Y["d3"]), (VX - VW / 2 - 3, Y["d3"])]); f.chip(SX + DW / 2 + 26, Y["d3"] - 16, "tidak")
    f.edge([(VX, Y["d3"] + 27), (VX, Y["ev"]), (X + CW + 3, Y["ev"])])
    f.pill(VX, Y["d4"], "NEE", w=120, ic="circle-question-mark")
    f.edge([(SX + DW / 2, Y["d4"]), (VX - 63, Y["d4"])]); f.chip(SX + DW / 2 + 26, Y["d4"] - 16, "tidak")
    f.h = Y["end"] + 30
    save(f, "gambar_b6")


ALL = {"gambar_alur_penelitian": alur_penelitian, "gambar_alur_sistem": alur_sistem, "gambar_b0_b1": b0_b1,
       "gambar_b2_b3": b2_b3, "gambar_b4": b4, "gambar_b5": b5, "gambar_b6": b6}

if __name__ == "__main__":
    for n in sys.argv[1:] or ALL:
        ALL[n if n in ALL else f"gambar_{n}"]()
