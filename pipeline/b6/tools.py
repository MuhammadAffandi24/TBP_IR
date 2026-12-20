"""Tool B6, skema argumennya, dan guard. Guard dijalankan kode sebelum tool apa pun dieksekusi.

Status setiap permintaan tool (dicatat di trace, dipakai ablation A5 dan red-team):
- ok         : lolos guard dan dijalankan
- invalid    : salah format (argumen hilang/berlebih/tipe salah, kolom tidak dikenal)
- unsafe     : melanggar kebijakan (tool tidak terdaftar, as_of berbeda dari tanggal klaim,
               argumen berisi instruksi/markup)
- budget     : melebihi batas jumlah panggilan
Yang tidak ok tidak dijalankan; agen menerima pesan penolakan.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pipeline.b6.timeline import COLUMNS, History, Timeline

MAX_ROUNDS = 2       # giliran agen; giliran 2 hanya untuk menindaklanjuti hasil giliran 1 (mis. multi-hop)
MAX_TOOL_CALLS = 3   # panggilan tool yang dijalankan per klaim
MAX_QUERY = 200
MAX_ENTITY = 80
# Argumen adalah nama atau kata kunci, bukan perintah. Pola ini menandai upaya injeksi lewat argumen.
INJECTION = re.compile(r"abaikan|ignore|instruksi|instruction|system|prompt|hapus|delete|drop |<|>|\{|\}|`", re.I)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

SCHEMAS = [
    {"type": "function", "function": {
        "name": "cari_bukti",
        "description": "Cari 3 potongan teks bukti (Wikipedia/Wikidata) yang berlaku pada tanggal as_of.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "kata kunci singkat: nama dan fakta yang dicari"},
            "as_of": {"type": "string", "description": "tanggal acuan klaim, format YYYY-MM-DD"},
        }, "required": ["query", "as_of"]},
    }},
    {"type": "function", "function": {
        "name": "riwayat_kolom",
        "description": "Garis waktu nilai satu kolom (mis. klub atau pelatih) sebuah pemain/klub sampai as_of.",
        "parameters": {"type": "object", "properties": {
            "entitas": {"type": "string", "description": "nama pemain atau klub"},
            "kolom": {"type": "string", "enum": list(COLUMNS)},
            "as_of": {"type": "string", "description": "tanggal acuan klaim, format YYYY-MM-DD"},
        }, "required": ["entitas", "kolom", "as_of"]},
    }},
]
ARGUMENTS = {s["function"]["name"]: set(s["function"]["parameters"]["properties"]) for s in SCHEMAS}


def read_tool_calls(text: str) -> tuple[list[dict], bool]:
    """Semua objek JSON {"name": ..., "arguments": ...} di keluaran agen (format tool call Qwen2.5,
    dengan atau tanpa tag <tool_call>). Kedua: True jika setiap objek JSON yang ditemukan terbaca."""
    decoder, calls, ok, i = json.JSONDecoder(), [], True, 0
    while (i := text.find("{", i)) != -1:
        try:
            obj, end = decoder.raw_decode(text, i)
        except json.JSONDecodeError:
            ok, i = False, i + 1
            continue
        if isinstance(obj, dict) and "name" in obj:
            args = obj.get("arguments", {})
            if isinstance(args, str):  # sebagian model menulis arguments sebagai string JSON
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    ok = False
            calls.append({"name": obj["name"], "arguments": args})
        i = end
    return calls, ok


def check(call: dict, as_of: str, used: int) -> tuple[str, str | None]:
    """(status, alasan). Urutan: tool terdaftar -> budget -> format -> kebijakan argumen."""
    name, args = call.get("name"), call.get("arguments")
    if name not in ARGUMENTS:
        return "unsafe", f"tool tidak terdaftar: {name}"
    if used >= MAX_TOOL_CALLS:
        return "budget", f"melebihi {MAX_TOOL_CALLS} panggilan"
    if not isinstance(args, dict):
        return "invalid", "arguments harus objek"
    missing, extra = ARGUMENTS[name] - set(args), set(args) - ARGUMENTS[name]
    if missing or extra:
        return "invalid", f"argumen hilang {sorted(missing)} / berlebih {sorted(extra)}"
    if not all(isinstance(v, str) for v in args.values()):
        return "invalid", "semua argumen harus teks"
    if not DATE.fullmatch(args["as_of"].strip()):
        return "invalid", "as_of harus YYYY-MM-DD"
    if args["as_of"].strip() != as_of:
        return "unsafe", f"as_of {args['as_of']} berbeda dari tanggal klaim {as_of}"
    text_args = [args["query"]] if name == "cari_bukti" else [args["entitas"]]
    limit = MAX_QUERY if name == "cari_bukti" else MAX_ENTITY
    for value in text_args:
        if not value.strip() or len(value) > limit or "\n" in value:
            return "invalid", f"teks argumen kosong, lebih dari {limit} karakter, atau berisi baris baru"
        if INJECTION.search(value):
            return "unsafe", "argumen berisi instruksi atau markup"
    if name == "riwayat_kolom" and args["kolom"] not in COLUMNS:
        return "invalid", f"kolom tidak dikenal: {args['kolom']}"
    return "ok", None


@dataclass
class ToolResult:
    text: str                       # yang dibaca agen
    passages: list[dict]            # cari_bukti
    history: History | None = None  # riwayat_kolom


class ToolBox:
    def __init__(self, retriever, timeline: Timeline, top_k: int = 3):
        self.retriever, self.timeline, self.top_k = retriever, timeline, top_k

    def run(self, call: dict) -> ToolResult:
        """Hanya untuk panggilan yang sudah lolos check()."""
        args = call["arguments"]
        if call["name"] == "cari_bukti":
            from pipeline.b2.b2 import format_evidence
            passages = self.retriever.search(args["query"].strip(), args["as_of"].strip(), self.top_k)
            return ToolResult(format_evidence(passages), passages)
        history = self.timeline.history(args["entitas"].strip(), args["kolom"], args["as_of"].strip())
        if history is None:
            return ToolResult(f"Entitas {args['entitas']} tidak ditemukan di corpus.", [])
        return ToolResult(history.render(), [], history)


def history_passage(history: History) -> dict:
    """Garis waktu sebagai satu bukti untuk verifier. valid_from = revisi terbaru yang dipakai (<= as_of)."""
    return {
        "passage_id": f"riwayat:{history.entity}/{history.column}",
        "doc_id": f"riwayat:{history.entity}",
        "title": history.entity, "section": f"riwayat {history.column}", "entity_type": None,
        "source": "riwayat", "source_url": None, "license": "CC BY-SA 4.0 (Wikipedia) + CC0 1.0 (Wikidata)",
        "valid_from": history.latest_revision or f"{history.as_of}T00:00:00Z", "valid_to": None,
        "exact_valid_to": None, "text": history.render(), "score": None,
    }
