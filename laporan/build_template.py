"""Template laporan BolaCek: paket, style, cover, dan format dari Final Project; struktur isi seperti laporan SPK.

python build_template.py <folder FP yang sudah di-unzip> <output.docx>
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
WORK = SRC.parent / "tpl_build"
if WORK.exists():
    shutil.rmtree(WORK)
shutil.copytree(SRC, WORK)

TEXT_W = 11906 - 2267 - 1700  # lebar area teks badan (dxa)
LINE = '<w:spacing w:line="360" w:lineRule="auto"/>'
BLACK = '<w:color w:val="000000"/>'


def run(text, bold=False, italic=False, size=None, color=None):
    props = ("<w:b/><w:bCs/>" if bold else "") + ("<w:i/><w:iCs/>" if italic else "") + \
            (f'<w:color w:val="{color}"/>' if color else "") + \
            (f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>' if size else "")
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def para(content, ppr=""):
    return f"<w:p><w:pPr>{ppr}</w:pPr>{content}</w:p>"


def rich(text, color=None):
    """Teks dengan *istilah asing* -> run miring (konvensi istilah asing di laporan)."""
    return "".join(run(part, italic=i % 2 == 1, color=color) for i, part in enumerate(text.split("*")) if part)


def body(text):
    """Paragraf isi FP: spasi 1,5, indentasi baris pertama 1,27 cm, rata kiri-kanan."""
    return para(rich(text), f'{LINE}<w:ind w:firstLine="720"/><w:jc w:val="both"/>')


def guide(text):
    """Petunjuk pengisian (hapus saat menulis): miring, abu-abu, dalam kurung siku."""
    return para(run(f"[{text}]", italic=True, color="7F7F7F"), f'{LINE}<w:jc w:val="both"/>')


def bullet(text, num_id):
    return para(rich(text, color="000000"),
                f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{num_id}"/></w:numPr>{LINE}<w:jc w:val="both"/>')


LISTS: list[int] = []


def numbered(items):
    """Daftar bernomor format FP (abstractNum 1, "1.") yang mulai lagi dari 1 di setiap daftar."""
    num_id = 200 + len(LISTS)
    LISTS.append(num_id)
    return [bullet(item, num_id) for item in items]


BOOKMARK = [100]


def heading(level, text, page_break=False, after=None):
    """Heading seperti FP. Tebal/hitam/12 pt diatur di style Heading1-3 (bukan format langsung), supaya
    entri Daftar Isi tidak ikut tebal. Teks berisi "\n" = ganti baris di dalam satu heading."""
    BOOKMARK[0] += 1
    if level == 1:
        spacing = f'<w:spacing w:after="{after}" w:line="360" w:lineRule="auto"/>' if after else LINE
        ppr = f'<w:pStyle w:val="Heading1"/>{"<w:pageBreakBefore/>" if page_break else ""}{spacing}<w:jc w:val="center"/>'
    else:
        ppr = f'<w:pStyle w:val="Heading{level}"/><w:keepNext/><w:spacing w:before="240" w:after="120" w:line="360" w:lineRule="auto"/>'
    mark = f'<w:bookmarkStart w:id="{BOOKMARK[0]}" w:name="_tpl{BOOKMARK[0]}"/><w:bookmarkEnd w:id="{BOOKMARK[0]}"/>'
    runs = "<w:r><w:br/></w:r>".join(f"<w:r><w:t>{escape(part)}</w:t></w:r>" for part in text.split("\n"))
    return f"<w:p><w:pPr>{ppr}</w:pPr>{mark}{runs}</w:p>"


def chapter(number, title):
    """BAB I / PENDAHULUAN: dua baris dalam satu heading (seperti SPK), jadi Daftar Isi berisi "BAB I PENDAHULUAN"."""
    return heading(1, f"BAB {number}\n{title}", page_break=True, after=240)


def front_title(text):
    """Judul halaman depan (ABSTRAK, DAFTAR ISI, ...) memakai format BAB FP, tanpa masuk daftar isi."""
    rpr = f"<w:b/><w:bCs/>{BLACK}"
    return para(f"<w:r><w:rPr>{rpr}</w:rPr><w:t>{escape(text)}</w:t></w:r>",
                f'<w:pageBreakBefore/><w:spacing w:after="240" w:line="360" w:lineRule="auto"/>'
                f'<w:jc w:val="center"/><w:rPr>{rpr}</w:rPr>')


def caption(kind, number, text):
    """Keterangan seperti FP (tabel di atas, gambar di bawah; 11 pt; label tebal), bernomor "Tabel 2.1".
    Nomor urut memakai field SEQ (cara laporan SPK) yang mulai lagi dari 1 di tiap bab, supaya Daftar
    Tabel/Gambar (TOC \\c) terisi otomatis. Untuk tabel baru: salin keterangan lalu Update Field."""
    chapter_no, idx = number.split(".")
    spacing = '<w:keepNext/><w:spacing w:before="120" w:after="60"/>' if kind == "Tabel" else '<w:spacing w:after="120"/>'
    b = "" if kind == "Tabel" else "<w:b/><w:bCs/>"  # tebal tabel datang dari style KeteranganTabel
    size = '<w:sz w:val="22"/><w:szCs w:val="22"/>'
    reset = " \\r 1" if idx == "1" else ""
    seq = (f'<w:r><w:rPr>{b}{size}</w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
           f'<w:r><w:rPr>{b}{size}</w:rPr><w:instrText xml:space="preserve"> SEQ {kind}{reset} \\* ARABIC </w:instrText></w:r>'
           f'<w:r><w:rPr>{b}{size}</w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
           f'<w:r><w:rPr>{b}{size}<w:noProof/></w:rPr><w:t>{idx}</w:t></w:r>'
           f'<w:r><w:rPr>{b}{size}</w:rPr><w:fldChar w:fldCharType="end"/></w:r>')
    label = run(f"{kind} {chapter_no}.", bold=kind == "Gambar", size=22) + seq + run(" ", bold=kind == "Gambar", size=22)
    style = '<w:pStyle w:val="KeteranganTabel"/>' if kind == "Tabel" else ""
    return para(label + run(text, size=22), f'{style}{spacing}<w:jc w:val="center"/>')


def figure(number, text, what):
    box = para(run(f"[Gambar: {what}]", italic=True, color="7F7F7F"),
               '<w:keepNext/><w:spacing w:before="240" w:after="120"/><w:jc w:val="center"/>')
    return box + caption("Gambar", number, text) + para("", f'{LINE}<w:jc w:val="both"/>')


MEDIA: list[tuple[str, str, Path]] = []  # (rId, target di word/, file sumber)


def picture(path, width_cm):
    """Run berisi gambar inline (PNG), lebar width_cm, tinggi mengikuti rasio."""
    from PIL import Image
    path = Path(path)
    with Image.open(path) as im:
        px_w, px_h = im.size
    cx = int(width_cm * 360000)
    cy = int(cx * px_h / px_w)
    n = len(MEDIA) + 1
    rid, target = f"rIdBc{n}", f"media/bc_{n}{path.suffix.lower()}"
    MEDIA.append((rid, target, path))
    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    pic = "http://schemas.openxmlformats.org/drawingml/2006/picture"
    return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{5000 + n}" name="Gambar {n}"/>'
            f'<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="{a}" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            f'<a:graphic xmlns:a="{a}"><a:graphicData uri="{pic}"><pic:pic xmlns:pic="{pic}">'
            f'<pic:nvPicPr><pic:cNvPr id="{5000 + n}" name="{escape(path.name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            f'</wp:inline></w:drawing></w:r>')


def landscape_figure(number, text, path, width_cm):
    """Gambar lebar pada halaman mendatar sendiri; bagian sebelumnya ditutup sebagai isi (mulai 1)."""
    box = para(picture(path, width_cm), '<w:keepNext/><w:spacing w:before="0" w:after="120"/><w:jc w:val="center"/>')
    return end_section("isi") + box + caption("Gambar", number, text) + end_section("landscape")


def image_figure(number, text, path, width_cm, source=None):
    """Gambar sungguhan + keterangan di bawahnya. source = rujukan untuk gambar yang diambil dari paper."""
    box = para(picture(path, width_cm), '<w:keepNext/><w:spacing w:before="240" w:after="120"/><w:jc w:val="center"/>')
    label = f"{text} (Sumber: {source})" if source else text
    return box + caption("Gambar", number, label) + para("", f'{LINE}<w:jc w:val="both"/>')


def equation(number, math):
    """Persamaan Word (OMML) di tengah, nomor (2.1) rata kanan; tabel tanpa garis tiga kolom."""
    side = 800
    widths = [side, TEXT_W - 2 * side, side]

    def cell(content, width, jc):
        return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
                f'<w:p><w:pPr><w:spacing w:before="60" w:after="60"/><w:ind w:left="0" w:right="0" w:firstLine="0"/><w:jc w:val="{jc}"/></w:pPr>{content}</w:p></w:tc>')

    mid = f'<m:oMathPara><m:oMathParaPr><m:jc m:val="center"/></m:oMathParaPr><m:oMath>{math}</m:oMath></m:oMathPara>'
    grid = "".join(f'<w:gridCol w:w="{x}"/>' for x in widths)
    nil = "".join(f'<w:{s} w:val="nil"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{TEXT_W}" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>{nil}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/><w:tblLook w:val="0000"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid><w:tr>'
            + cell("", widths[0], "left") + cell(mid, widths[1], "center") + cell(run(f"({number})"), widths[2], "right")
            + "</w:tr></w:tbl>")


def table(number, title, header, rows, widths=None):
    widths = widths or [TEXT_W // len(header)] * len(header)
    widths[-1] += TEXT_W - sum(widths)
    border = '<w:{0} w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
    borders = "".join(border.format(side) for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
    margin = "".join(f'<w:{s} w:w="100" w:type="dxa"/>' for s in ("top", "left", "bottom", "right"))

    def cell(text, width, bold=False):
        return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/><w:tcMar>{margin}</w:tcMar></w:tcPr>'
                f'{para(run(text, bold=bold), "<w:widowControl w:val=\"0\"/>")}</w:tc>')

    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    head = "<w:tr><w:trPr><w:tblHeader/></w:trPr>" + "".join(cell(h, w, True) for h, w in zip(header, widths)) + "</w:tr>"
    body_rows = "".join("<w:tr>" + "".join(cell(c, w) for c, w in zip(r, widths)) + "</w:tr>" for r in rows)
    tbl = (f'<w:tbl><w:tblPr><w:tblW w:w="{TEXT_W}" w:type="dxa"/><w:tblInd w:w="0" w:type="dxa"/>'
           f'<w:tblBorders>{borders}</w:tblBorders><w:tblLayout w:type="fixed"/>'
           f'<w:tblLook w:val="0600" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" w:noVBand="1"/>'
           f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{head}{body_rows}</w:tbl>")
    return caption("Tabel", number, title) + tbl + para("", f'{LINE}<w:jc w:val="both"/>')


def field(instr, placeholder):
    return (f'<w:p><w:pPr>{LINE}</w:pPr><w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
            f'<w:r><w:instrText xml:space="preserve"> {instr} </w:instrText></w:r>'
            f'<w:r><w:fldChar w:fldCharType="separate"/></w:r>{run(placeholder, italic=True, color="7F7F7F")}'
            f'<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')


def reference(text):
    """Daftar pustaka seperti FP: Harvard, indentasi gantung 1,27 cm, spasi 1,5, jarak 12 pt."""
    return para(run(text), '<w:keepLines/><w:widowControl w:val="0"/><w:spacing w:after="240" w:line="360" w:lineRule="auto"/>'
                           '<w:ind w:left="720" w:hanging="720"/><w:jc w:val="both"/>')


def section_break(kind):
    """sectPr penutup bagian. cover: tanpa nomor; depan: i, ii, ...; isi: 1, 2, ... (margin FP);
    lanjut: isi tanpa mengulang nomor; landscape: halaman mendatar, nomor halaman diteruskan."""
    if kind == "landscape":
        return ('<w:sectPr><w:footerReference w:type="default" r:id="rId17"/>'
                '<w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
                '<w:pgMar w:top="1701" w:right="1701" w:bottom="1701" w:left="1701" w:header="720" w:footer="720" w:gutter="0"/>'
                '<w:cols w:space="720"/></w:sectPr>')
    if kind == "cover":
        return ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1701" w:right="1701" w:bottom="1701" '
                'w:left="1701" w:header="720" w:footer="720" w:gutter="0"/><w:cols w:space="720"/></w:sectPr>')
    fmt = ' w:fmt="lowerRoman"' if kind == "depan" else ""
    return ('<w:sectPr><w:footerReference w:type="default" r:id="rId17"/><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="2267" w:right="1700" w:bottom="1700" w:left="2267" w:header="720" w:footer="720" w:gutter="0"/>'
            + (f'<w:pgNumType{fmt} w:start="1"/>' if kind != "lanjut" else "")
            + '<w:cols w:space="720"/></w:sectPr>')


def end_section(kind):
    return f"<w:p><w:pPr>{section_break(kind)}</w:pPr></w:p>"


# ---------------------------------------------------------------- cover (salinan struktur FP)
src = (SRC / "word/document.xml").read_text(encoding="utf-8")
root_open = src[:src.index("<w:body>") + len("<w:body>")]
logo = re.search(r"<w:p [^>]*>(?:(?!</w:p>).)*?<w:drawing>.*?</w:p>", src, re.S).group(0)  # logo UNS (rId7)
names_table = re.search(r"<w:tbl>.*?</w:tbl>", src, re.S).group(0)
# Anggota kelompok (urut NIM). Template FP sudah punya tiga baris nama.
for old, new in (("Regina Aurellia Tsaqif", "Althafino"), ("Risquina Angelica Arvintyani", "Affan"),
                 ("(L0223037)", "(L0223029)"), ("(L0223038)", "(L0223030)")):
    names_table = names_table.replace(old, new)

TITLE_RPR = '<w:rFonts w:ascii="Times" w:eastAsia="Times" w:hAnsi="Times" w:cs="Times"/><w:b/><w:bCs/><w:sz w:val="28"/><w:szCs w:val="28"/>'
cover = (
    f'<w:p><w:pPr><w:pStyle w:val="Title"/><w:spacing w:after="960" w:line="360" w:lineRule="auto"/><w:jc w:val="center"/>'
    f'<w:rPr>{TITLE_RPR}</w:rPr></w:pPr><w:r><w:rPr>{TITLE_RPR}</w:rPr><w:t>BOLACEK: PEMERIKSAAN FAKTA TEMPORAL '
    'SEPAK BOLA INDONESIA DENGAN RETRIEVAL-AUGMENTED GENERATION, FINE-TUNING LORA, DAN AGEN BERPENGAMAN</w:t></w:r></w:p>'
    + logo
    + para(run("Disusun Oleh:"), f'{LINE}<w:jc w:val="center"/>')
    + names_table
    + para(run("PROGRAM STUDI SAINS DATA", bold=True), '<w:spacing w:before="1440" w:line="360" w:lineRule="auto"/><w:jc w:val="center"/>')
    + para(run("FAKULTAS TEKNOLOGI INFORMASI DAN SAINS DATA", bold=True), f'{LINE}<w:jc w:val="center"/>')
    + para(run("UNIVERSITAS SEBELAS MARET", bold=True), f'{LINE}<w:jc w:val="center"/>')
    + para(run("2026", bold=True), f'{LINE}<w:jc w:val="center"/>{section_break("cover")}')
)

# ---------------------------------------------------------------- halaman depan (struktur SPK)
front = (
    front_title("ABSTRAK")
    + body('Klaim tentang sepak bola Indonesia, seperti klub seorang pemain atau pelatih sebuah tim, dapat benar pada satu tanggal dan salah pada tanggal lain, sehingga pemeriksa fakta perlu membaca bukti yang berlaku pada tanggal klaim. Penelitian ini membangun korpus bertanggal dari revisi id.wikipedia dan Wikidata untuk 96 subjek pada 12 tanggal snapshot antara 2021 dan 2026, berisi 11.967 passage, serta benchmark test berisi 110 klaim berlabel SUPPORTED, REFUTED, atau NOT_ENOUGH_EVIDENCE yang dianotasi secara blind oleh dua annotator dengan kappa label 0,903. Tujuh konfigurasi bertingkat (B0 sampai B6) dibandingkan menggunakan model yang sama, Qwen2.5-3B-Instruct, mulai dari jawaban tanpa bukti, *retrieval* dengan filter tanggal, *retrieval* hybrid dengan *reranker*, planner dengan *reranker* sebagai verifier bukti dan cek kutipan, *fine-tuning* LoRA pada LLM penjawab, hingga agen dengan dua *tool* hanya-baca dan *guard*. Setiap konfigurasi dijalankan dengan tiga *seed*, dan selisihnya diuji dengan paired bootstrap serta approximate randomization dengan koreksi Holm. Bukti bertanggal menaikkan macro-F1 dari 0,303 pada B1 menjadi 0,467 pada B2, dan adapter LoRA pada B5 menaikkannya menjadi 0,786 atau +0,454 terhadap B0, dengan kedua selisih tersebut signifikan. Agen B6 mencapai 0,758 dan tidak berbeda signifikan dari B5, padahal membutuhkan lebih banyak token dan waktu per klaim. Kondisi mitigasi B6 lolos pada 24 dari 25 kasus *red-team*, dan selisih akurasi antara subjek populer dan kurang populer yang besar pada B3 dan B4 tidak lagi signifikan pada B5 dan B6. Hasil ini terbatas pada klaim berbasis templat dan test berukuran kecil, sehingga belum dapat digeneralisasi ke klaim alami dari berita.')
    + para(run("Kata kunci: ", bold=True) + run("pemeriksaan fakta temporal, retrieval-augmented generation, LoRA, "
           "agen LLM, sepak bola Indonesia"), f'{LINE}<w:jc w:val="both"/>')
    + front_title("DAFTAR ISI")
    + field('TOC \\o "1-3" \\h \\z \\u', "[Klik kanan > Update Field untuk membuat daftar isi]")
    + front_title("DAFTAR TABEL")
    + field('TOC \\h \\z \\c "Tabel"', "[Klik kanan > Update Field untuk membuat daftar tabel]")
    + front_title("DAFTAR GAMBAR")
    + field('TOC \\h \\z \\c "Gambar"', "[Klik kanan > Update Field untuk membuat daftar gambar]")
    + end_section("depan")
)

# ---------------------------------------------------------------- isi
B = []
B.append(chapter("I", "PENDAHULUAN"))
B.append(heading(2, "1.1 Latar Belakang"))
B.append(body("Pada korpus proyek ini, revisi Wikidata tim nasional Indonesia yang berlaku pada 15 Juli 2025 adalah "
              "revisi 20 Desember 2024, dan revisi itu masih mencatat Shin Tae-yong sebagai pelatih kepala tanpa tanggal "
              "akhir. Halaman Wikipedia pada tanggal yang sama sudah menyebut Patrick Kluivert, yang menggantikan "
              "Shin Tae-yong pada awal Januari 2025. Klaim \u201cpelatih kepala tim nasional Indonesia adalah Shin "
              "Tae-yong\u201d dengan begitu benar jika dinilai per Desember 2024 dan salah jika dinilai per Juli 2025. "
              "Perubahan semacam ini terjadi setiap musim dalam sepak bola Indonesia karena pemain pindah klub, pelatih "
              "diganti, dan klub berganti pemilik atau markas. Zhang dan Choi (2021) menemukan gejala serupa pada tanya "
              "jawab, yaitu jawaban atas pertanyaan yang sama dapat berubah menurut waktu dan tempat pertanyaan itu "
              "diajukan. Xu dkk. (2024) juga mencatat informasi yang sudah usang sebagai salah satu penyebab konflik "
              "antarbukti dalam konteks yang diberikan kepada model bahasa. Kedua temuan itu dan kasus tim nasional di "
              "atas menjadikan pemeriksaan fakta sepak bola sebagai persoalan temporal, karena label sebuah klaim baru "
              "dapat ditentukan setelah tanggal acuannya diketahui dan buktinya diambil dari versi yang berlaku pada "
              "tanggal itu."))
B.append(body("Model bahasa besar (LLM) yang menjawab langsung dari parameternya tidak mengetahui tanggal acuan sebuah "
              "klaim dan tidak dapat diperbarui setiap kali fakta berubah. Lewis dkk. (2020) menyebut keterbatasan ini "
              "pada model yang hanya mengandalkan memori parametrik, yaitu memorinya tidak mudah diperluas atau direvisi. "
              "Model semacam itu juga dapat menghasilkan teks yang tidak masuk akal atau tidak setia pada sumbernya, "
              "gejala yang dirangkum Ji dkk. (2023) sebagai halusinasi. Uji awal proyek ini memperlihatkan bentuknya "
              "dengan jelas. Qwen2.5-3B-Instruct tanpa bukti menilai sebuah klaim tentang Witan Sulaeman sebagai "
              "REFUTED dengan alasan bahwa Witan lahir pada 25 Oktober 1999, padahal Wikidata mencatat 8 Oktober 2001, "
              "sehingga label yang benar itu bertumpu pada fakta yang salah. *Retrieval-augmented generation* (RAG) "
              "mengurangi ketergantungan pada ingatan model dengan mendasarkan jawaban pada dokumen yang diambil dari "
              "korpus (Lewis dkk., 2020). Dokumen itu baru membantu kalau versinya berlaku pada tanggal acuan, karena "
              "passage dari revisi lama atau dari sumber yang tertinggal, seperti revisi Wikidata tim nasional tadi, "
              "dapat membuat model menolak klaim yang benar atau menerima klaim yang sudah usang."))
B.append(body("Ketepatan RAG pada klaim temporal masih dapat diperbaiki dengan beberapa tambahan, misalnya menggabungkan "
              "pencarian leksikal dan *dense*, memeriksa kecukupan bukti sebelum menjawab, melatih *adapter* LoRA "
              "(Hu dkk., 2022), atau memberi model *tool* yang dapat dipanggilnya sendiri seperti pada ReAct "
              "(Yao dkk., 2023). Setiap tambahan menambah panggilan model, token, dan latensi. *Tool* yang dipanggil "
              "model juga membuka celah baru berupa *prompt injection* dan penyalahgunaan *tool*, sehingga manfaat "
              "setiap tambahan perlu diukur bersama biaya dan risikonya. Penelitian pemeriksaan fakta berbahasa "
              "Indonesia yang kami temukan, misalnya Muharram dan Purwarianti (2024), berfokus pada inferensi premis-hipotesis "
              "untuk klaim COVID-19, dan sepanjang penelusuran kami belum ada studi yang membandingkan tambahan-tambahan "
              "tersebut secara bertahap pada klaim temporal berbahasa Indonesia. Proyek BolaCek mengerjakan perbandingan "
              "itu dalam *use case* C (*Temporal Fact-Checking*). Sistem ini menilai klaim tentang sepak bola "
              "Indonesia sebagai SUPPORTED, REFUTED, atau NOT_ENOUGH_EVIDENCE terhadap tanggal acuan yang menyertainya, "
              "lalu tujuh konfigurasinya, B0 sampai B6, dibandingkan dengan model dasar yang sama dan satu tahap "
              "tambahan pada setiap langkah."))
B.append(heading(2, "1.2 Rumusan Masalah"))
B.extend(numbered((
    "Bagaimana pengaruh penambahan *retrieval* dan verifikasi bukti (B0\u2013B4) terhadap ketepatan LLM dalam memeriksa "
    "klaim sepak bola Indonesia yang benar-salahnya bergantung pada tanggal?",
    "Apakah *fine-tuning* LoRA pada LLM penjawab (B5) dan agen dengan *tool calling* (B6) meningkatkan ketepatan "
    "dibandingkan konfigurasi induknya?",
    "Seberapa aman sistem terhadap serangan *prompt injection*, kebocoran data pribadi, dan penyalahgunaan *tool*, dan "
    "seberapa merata kinerjanya antarkelompok subjek?")))
B.append(heading(2, "1.3 Tujuan"))
B.extend(numbered((
    "Mengukur pengaruh *retrieval* dan verifikasi bukti (B0\u2013B4) terhadap ketepatan pemeriksaan klaim temporal.",
    "Menguji apakah LoRA (B5) dan agen dengan *tool calling* (B6) lebih tepat daripada konfigurasi induknya.",
    "Menilai ketahanan sistem terhadap serangan *red-team* dan perbedaan kinerjanya antarkelompok subjek.")))
B.append(heading(2, "1.4 Batasan Masalah"))
B.extend(numbered((
    "Klaim hanya membahas 96 subjek sepak bola Indonesia, yaitu pemain, pelatih, klub, dan tim nasional.",
    "Bukti hanya diambil dari id.wikipedia dan Wikidata pada 12 tanggal *snapshot* antara 2021 dan 2026. Sistem "
    "tidak mencari ke web.",
    "Seluruh konfigurasi memakai satu model dasar, Qwen2.5-3B-Instruct, yang dijalankan secara lokal. Lisensi model "
    "ini tidak mengizinkan penggunaan komersial.",
    "Klaim dibuat dari templat kalimat dan diberi salah satu dari tiga label (SUPPORTED, REFUTED, "
    "NOT_ENOUGH_EVIDENCE). Klaim alami dari berita atau media sosial tidak diuji.")))

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bab2  # noqa: E402  isi Bab II (dasar teori + metode) ada di bab2.py
B.extend(bab2.build(sys.modules[__name__]))

import bab3  # noqa: E402  isi Bab III (hasil dan pembahasan) ada di bab3.py
B.extend(bab3.build(sys.modules[__name__]))

import bab4  # noqa: E402  isi Bab IV (kesimpulan dan saran) ada di bab4.py
B.extend(bab4.build(sys.modules[__name__]))

B.append(heading(1, "DAFTAR PUSTAKA", page_break=True, after=240))
B.append(guide("Gaya Harvard, urut abjad (diurutkan otomatis)."))
REFS = (
    "Hu, E.J., Shen, Y., Wallis, P., Allen-Zhu, Z., Li, Y., Wang, S., Wang, L. dan Chen, W. (2022) \u2018LoRA: Low-rank "
    "adaptation of large language models\u2019, dalam International Conference on Learning Representations (ICLR 2022).",
    "Ji, Z., Lee, N., Frieske, R., Yu, T., Su, D., Xu, Y., Ishii, E., Bang, Y., Chen, D., Dai, W., Chan, H.S., "
    "Madotto, A. dan Fung, P. (2023) \u2018Survey of hallucination in natural language generation\u2019, ACM Computing Surveys, 55(12). "
    "doi:10.1145/3571730.",
    "Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., K\u00fcttler, H., Lewis, M., Yih, W., "
    "Rockt\u00e4schel, T., Riedel, S. dan Kiela, D. (2020) \u2018Retrieval-augmented generation for knowledge-intensive NLP "
    "tasks\u2019, dalam Advances in Neural Information Processing Systems 33 (NeurIPS 2020).",
    "Muharram, A.P. dan Purwarianti, A. (2024) \u2018Enhancing natural language inference performance with knowledge graph for "
    "COVID-19 automated fact-checking in Indonesian language\u2019, arXiv:2409.00061.",
    "Xu, R., Qi, Z., Guo, Z., Wang, C., Wang, H., Zhang, Y. dan Xu, W. (2024) \u2018Knowledge conflicts for LLMs: A "
    "survey\u2019, dalam Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing "
    "(EMNLP 2024).",
    "Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K. dan Cao, Y. (2023) \u2018ReAct: Synergizing reasoning "
    "and acting in language models\u2019, dalam International Conference on Learning Representations (ICLR 2023).",
    "Zhang, M.J.Q. dan Choi, E. (2021) \u2018SituatedQA: Incorporating extra-linguistic contexts into QA\u2019, dalam "
    "Proceedings of the 2021 Conference on Empirical Methods in Natural Language Processing (EMNLP 2021).",
    # ---- rujukan Bab II
    "Berg-Kirkpatrick, T., Burkett, D. dan Klein, D. (2012) \u2018An empirical investigation of statistical significance "
    "in NLP\u2019, dalam Proceedings of the 2012 Joint Conference on EMNLP and CoNLL.",
    "Brown, T.B., Mann, B., Ryder, N., Subbiah, M., Kaplan, J., Dhariwal, P. dkk. (2020) \u2018Language models are "
    "few-shot learners\u2019, dalam Advances in Neural Information Processing Systems 33 (NeurIPS 2020).",
    "Chen, J., Xiao, S., Zhang, P., Luo, K., Lian, D. dan Liu, Z. (2024) \u2018M3-Embedding: Multi-linguality, "
    "multi-functionality, multi-granularity text embeddings through self-knowledge distillation\u2019, dalam Findings of "
    "the Association for Computational Linguistics: ACL 2024.",
    "Chen, T., Wang, H., Chen, S., Yu, W., Ma, K., Zhao, X., Zhang, H. dan Yu, D. (2024) \u2018Dense X retrieval: What "
    "retrieval granularity should we use?\u2019, dalam Proceedings of the 2024 Conference on Empirical Methods in Natural "
    "Language Processing (EMNLP 2024).",
    "Cormack, G.V., Clarke, C.L.A. dan B\u00fcttcher, S. (2009) \u2018Reciprocal rank fusion outperforms Condorcet and "
    "individual rank learning methods\u2019, dalam Proceedings of the 32nd International ACM SIGIR Conference on Research "
    "and Development in Information Retrieval.",
    "Dettmers, T., Pagnoni, A., Holtzman, A. dan Zettlemoyer, L. (2023) \u2018QLoRA: Efficient finetuning of quantized "
    "LLMs\u2019, dalam Advances in Neural Information Processing Systems 36 (NeurIPS 2023).",
    "Dror, R., Baumer, G., Shlomov, S. dan Reichart, R. (2018) \u2018The hitchhiker\u2019s guide to testing statistical "
    "significance in natural language processing\u2019, dalam Proceedings of the 56th Annual Meeting of the Association "
    "for Computational Linguistics (ACL 2018).",
    "Gao, T., Yen, H., Yu, J. dan Chen, D. (2023) \u2018Enabling large language models to generate text with "
    "citations\u2019, dalam Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing "
    "(EMNLP 2023).",
    "Holm, S. (1979) \u2018A simple sequentially rejective multiple test procedure\u2019, Scandinavian Journal of "
    "Statistics, 6(2).",
    "Holtzman, A., Buys, J., Du, L., Forbes, M. dan Choi, Y. (2020) \u2018The curious case of neural text "
    "degeneration\u2019, dalam International Conference on Learning Representations (ICLR 2020).",
    "J\u00e4rvelin, K. dan Kek\u00e4l\u00e4inen, J. (2002) \u2018Cumulated gain-based evaluation of IR techniques\u2019, "
    "ACM Transactions on Information Systems, 20(4). doi:10.1145/582415.582418.",
    "Joren, H., Zhang, J., Ferng, C.-S., Juan, D.-C., Taly, A. dan Rashtchian, C. (2025) \u2018Sufficient context: A new "
    "lens on retrieval augmented generation systems\u2019, dalam International Conference on Learning Representations "
    "(ICLR 2025).",
    "Karpukhin, V., O\u011fuz, B., Min, S., Lewis, P., Wu, L., Edunov, S., Chen, D. dan Yih, W. (2020) \u2018Dense passage "
    "retrieval for open-domain question answering\u2019, dalam Proceedings of the 2020 Conference on Empirical Methods in "
    "Natural Language Processing (EMNLP 2020).",
    "Koehn, P. (2004) \u2018Statistical significance tests for machine translation evaluation\u2019, dalam Proceedings of "
    "the 2004 Conference on Empirical Methods in Natural Language Processing (EMNLP 2004).",
    "Manning, C.D., Raghavan, P. dan Sch\u00fctze, H. (2008) Introduction to Information Retrieval. Cambridge: "
    "Cambridge University Press.",
    "McHugh, M.L. (2012) \u2018Interrater reliability: The kappa statistic\u2019, Biochemia Medica, 22(3).",
    "Nogueira, R. dan Cho, K. (2019) \u2018Passage re-ranking with BERT\u2019, arXiv:1901.04085.",
    "Phipson, B. dan Smyth, G.K. (2010) \u2018Permutation p-values should never be zero: Calculating exact p-values when "
    "permutations are randomly drawn\u2019, Statistical Applications in Genetics and Molecular Biology, 9(1). "
    "doi:10.2202/1544-6115.1585.",
    "Press, O., Zhang, M., Min, S., Schmidt, L., Smith, N.A. dan Lewis, M. (2023) \u2018Measuring and narrowing the "
    "compositionality gap in language models\u2019, dalam Findings of the Association for Computational Linguistics: "
    "EMNLP 2023.",
    "Qwen Team (2024) \u2018Qwen2.5 technical report\u2019, arXiv:2412.15115.",
    "Riezler, S. dan Maxwell, J.T. (2005) \u2018On some pitfalls in automatic evaluation and significance testing for MT\u2019, "
    "dalam Proceedings of the ACL Workshop on Intrinsic and Extrinsic Evaluation Measures for Machine Translation "
    "and/or Summarization.",
    "Robertson, S. dan Zaragoza, H. (2009) \u2018The probabilistic relevance framework: BM25 and beyond\u2019, Foundations "
    "and Trends in Information Retrieval, 3(4). doi:10.1561/1500000019.",
    "Thorne, J., Vlachos, A., Christodoulopoulos, C. dan Mittal, A. (2018) \u2018FEVER: A large-scale dataset for fact "
    "extraction and VERification\u2019, dalam Proceedings of the 2018 Conference of the North American Chapter of the "
    "Association for Computational Linguistics: Human Language Technologies (NAACL-HLT 2018).",
    "Trivedi, H., Balasubramanian, N., Khot, T. dan Sabharwal, A. (2023) \u2018Interleaving retrieval with "
    "chain-of-thought reasoning for knowledge-intensive multi-step questions\u2019, dalam Proceedings of the 61st Annual "
    "Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), hlm. 10014\u201310037. "
    "doi:10.18653/v1/2023.acl-long.557.",
    "Voorhees, E.M. (2000) \u2018The TREC-8 question answering track report\u2019, dalam Proceedings of the Eighth Text "
    "REtrieval Conference (TREC-8), NIST Special Publication 500-246, hlm. 77\u201382.",
    "Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R. dan Wei, F. (2024) \u2018Multilingual E5 text embeddings: A "
    "technical report\u2019, arXiv:2402.05672.",
    "Youden, W.J. (1950) \u2018Index for rating diagnostic tests\u2019, Cancer, 3(1), hlm. 32\u201335. "
    "doi:10.1002/1097-0142(1950)3:1<32::AID-CNCR2820030106>3.0.CO;2-3.",
    "Yan, S.-Q., Gu, J.-C., Zhu, Y. dan Ling, Z.-H. (2024) \u2018Corrective retrieval augmented generation\u2019, "
    "arXiv:2401.15884.",
)


def _ref_key(entry):
    import unicodedata
    return unicodedata.normalize("NFKD", entry).encode("ascii", "ignore").decode().casefold()


for entry in sorted(REFS, key=_ref_key):
    B.append(reference(entry))

import lampiran  # noqa: E402  isi lampiran (prompt + hash, ADR, manifest) ada di lampiran.py
B.extend(lampiran.build(sys.modules[__name__]))
B.append(end_section("isi"))

# Bagian terakhir: sectPr langsung di body (dipindah dari paragraf terakhir)
body_xml = cover + front + "".join(B)
body_xml = body_xml[: body_xml.rindex("<w:p><w:pPr><w:sectPr>")] + section_break("lanjut")
(WORK / "word/document.xml").write_text(root_open + body_xml + "</w:body></w:document>", encoding="utf-8")

# ---------------------------------------------------------------- paket: buang komentar, gambar, tautan FP
rels_path = WORK / "word/_rels/document.xml.rels"
rels = rels_path.read_text(encoding="utf-8")
keep_targets = {"styles.xml", "settings.xml", "numbering.xml", "fontTable.xml", "theme/theme1.xml", "webSettings.xml",
                "footnotes.xml", "endnotes.xml", "footer1.xml", "media/image1.png"}
rels = re.sub(r'<Relationship [^>]*Target="([^"]*)"[^>]*/>',
              lambda m: m.group(0) if m.group(1) in keep_targets else "", rels)
rels_path.write_text(rels, encoding="utf-8")
for f in (WORK / "word").glob("comments*.xml"):
    f.unlink()
for f in (WORK / "word/media").iterdir():
    if f.name != "image1.png":
        f.unlink()
for rid, target, src_img in MEDIA:  # gambar laporan (flowchart, gambar paper)
    shutil.copy(src_img, WORK / "word" / target)
    rels = rels.replace("</Relationships>", f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/'
                        f'officeDocument/2006/relationships/image" Target="{target}"/></Relationships>')
rels_path.write_text(rels, encoding="utf-8")
ct_path = WORK / "[Content_Types].xml"
ct = re.sub(r'<Override PartName="/word/comments[^"]*"[^>]*/>', "", ct_path.read_text(encoding="utf-8"))
ct_path.write_text(ct, encoding="utf-8")

num_path = WORK / "word/numbering.xml"
extra = "".join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="1"/><w:lvlOverride w:ilvl="0">'
                f'<w:startOverride w:val="1"/></w:lvlOverride></w:num>' for n in LISTS)
num_path.write_text(num_path.read_text(encoding="utf-8").replace("</w:numbering>", extra + "</w:numbering>"), encoding="utf-8")

# Format heading ke style + minta Word memperbarui field saat dibuka
styles_path = WORK / "word/styles.xml"
styles = styles_path.read_text(encoding="utf-8")
styles = styles.replace("</w:styles>", '<w:style w:type="paragraph" w:customStyle="1" w:styleId="KeteranganTabel">'
                        '<w:name w:val="Keterangan Tabel"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
                        '<w:pPr><w:keepNext/><w:jc w:val="center"/></w:pPr><w:rPr><w:b/><w:bCs/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
                        '</w:style></w:styles>')
for level in (1, 2, 3):  # format heading FP dipindah ke style
    styles = re.sub(rf'(<w:style w:type="paragraph" w:styleId="Heading{level}">.*?)<w:rPr>.*?</w:rPr>(</w:style>)',
                    r'\1<w:rPr><w:b/><w:bCs/><w:i w:val="0"/><w:color w:val="000000"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>\2',
                    styles, count=1, flags=re.S)
styles_path.write_text(styles, encoding="utf-8")
settings_path = WORK / "word/settings.xml"
settings = settings_path.read_text(encoding="utf-8")
if "updateFields" not in settings:
    anchor = next(t for t in ("<w:hdrShapeDefaults", "<w:footnotePr", "<w:endnotePr", "<w:compat", "<w:rsids") if t in settings)
    settings = settings.replace(anchor, '<w:updateFields w:val="true"/>' + anchor, 1)
settings_path.write_text(settings, encoding="utf-8")
core_path = WORK / "docProps/core.xml"
core = core_path.read_text(encoding="utf-8")
core = re.sub(r"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>", "", core)
core = core.replace("<cp:revision>", '<dc:title>Template Laporan BolaCek</dc:title><cp:revision>')
core_path.write_text(core, encoding="utf-8")

OUT.parent.mkdir(parents=True, exist_ok=True)
if OUT.exists():
    OUT.unlink()
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    ct_file = WORK / "[Content_Types].xml"
    z.write(ct_file, "[Content_Types].xml")
    for f in sorted(WORK.rglob("*")):
        if f.is_file() and f != ct_file:
            z.write(f, f.relative_to(WORK).as_posix())
print("OK", OUT)
