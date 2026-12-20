"""Pembentuk persamaan Word (OMML) kecil untuk build_template.py, supaya rumus di laporan tetap bisa diedit.

Setiap fungsi mengembalikan potongan XML <m:...>. Huruf satu karakter ditulis miring (variabel),
teks lebih panjang yang diberi plain=True ditulis tegak (nama fungsi/metrik).
"""
from xml.sax.saxutils import escape


def t(text, plain=False):
    rpr = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ""
    return f'<m:r>{rpr}<m:t xml:space="preserve">{escape(text)}</m:t></m:r>'


def w(text):
    """Kata/teks tegak (nama metrik, fungsi, label)."""
    return t(text, plain=True)


def cat(*parts):
    return "".join(parts)


def frac(num, den):
    return f"<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>"


def sub(base, s):
    return f"<m:sSub><m:e>{base}</m:e><m:sub>{s}</m:sub></m:sSub>"


def sup(base, s):
    return f"<m:sSup><m:e>{base}</m:e><m:sup>{s}</m:sup></m:sSup>"


def subsup(base, s, p):
    return f"<m:sSubSup><m:e>{base}</m:e><m:sub>{s}</m:sub><m:sup>{p}</m:sup></m:sSubSup>"


def nary(body, lo="", hi="", char="\u2211"):
    hide = ("" if lo else '<m:subHide m:val="1"/>') + ("" if hi else '<m:supHide m:val="1"/>')
    return (f'<m:nary><m:naryPr><m:chr m:val="{char}"/><m:limLoc m:val="undOvr"/>{hide}</m:naryPr>'
            f"<m:sub>{lo}</m:sub><m:sup>{hi}</m:sup><m:e>{body}</m:e></m:nary>")


def paren(body, beg="(", end=")"):
    return f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr><m:e>{body}</m:e></m:d>'


def func_lim(name, lim, body):
    """Fungsi dengan batas di bawah namanya, mis. max dengan j ≤ i."""
    return (f"<m:func><m:fName><m:limLow><m:e>{w(name)}</m:e><m:lim>{lim}</m:lim></m:limLow></m:fName>"
            f"<m:e>{body}</m:e></m:func>")


def accent(body, char="\u0303"):
    return f'<m:acc><m:accPr><m:chr m:val="{char}"/></m:accPr><m:e>{body}</m:e></m:acc>'


def bar(body):
    """Norma ‖x‖."""
    return paren(body, "\u2016", "\u2016")
