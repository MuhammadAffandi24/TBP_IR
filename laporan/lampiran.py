"""Lampiran laporan. Prompt dibaca langsung dari pipeline/ saat build; hash dicocokkan dengan manifest run test
seed 1 (runs/b*/test/*_seed1/manifest.json) supaya teks di lampiran pasti sama dengan yang dipakai saat eksperimen."""
import hashlib
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"

# (file, dipakai oleh, sha256 di manifest test)
PROMPTS = (
    ("b0/prompt_v1.md", "B0", "aab36e17ad4c0b6c00b44c3d0178421bcd6bbee36fe0e493e333832fab00a392"),
    ("b1/prompt_v1.md", "B1", "4f855d1741953914f80c728056e04fa88795af99e5992117e0935c50bb243302"),
    ("b2/prompt_v1.md", "B2, B3", "adf194fe08875340c60c444febdb5f621a2bf0c0760342ae76b6a3012d19d094"),
    ("b4/prompt_planner_v1.md", "B4, B5, B6", "35bb287388f8e637737227cddb647e17320fce84e0a0a4935989a0d7cfbef4e7"),
    ("b4/prompt_bridge_v1.md", "B4, B5, B6", "0e6f113cf01cbced8925ce4d81e5cd784815267beb71dac9364d1940971d3afd"),
    ("b4/prompt_verifier_v2.md", "B4, B5, B6", "476d16931757566442e0605e2fa0a5ba0489efae92dd387fcf00f2a501421181"),
    ("b6/prompt_agent_v2.md", "B6", "551f8e5907cfd56768370ef839e060557fa4735a9e9c23b36b6d9a01878eb97a"),
)
FEWSHOT = (
    ("b1/fewshot_v1.jsonl", "B1", "4759210aad7710763d4d6a8eb38cfd1d05051edae8c9882c09f6f530bc7902c5"),
    ("b2/fewshot_v1.jsonl", "B2, B3", "8b4eb8ba3454b71c0c9d2ab7272315019d377c7cdc23fea6cea1f571132000e8"),
    ("b4/fewshot_planner_v1.jsonl", "B4, B5, B6", "ac4688c35947edf6d46994c786e54a3cb3167c1a9c74aa4da509614ce4130a49"),
    ("b4/fewshot_verifier_v1.jsonl", "B4, B5, B6", "f704e462bd4a2202ac6aec3d97f432a341f7bd6ea504d7c5f56c990821e265d5"),
)

# Ringkasan ADR ditulis ulang tanpa nama orang (ADR asli memuat nama anggota).
ADR = (
    ("0001", "Korpus Wikipedia + Wikidata", "96 subjek, revisi pada 12 tanggal snapshot; Wikidata diverbalisasi lewat templat; properti sensitif dan ID eksternal dibuang."),
    ("0002", "Versi temporal as_of", "Satu dokumen satu revisi; B2 memfilter valid_from ≤ as_of, B3–B6 memfilter valid_from ≤ as_of < valid_to sebelum ranking."),
    ("0003", "Benchmark dan test terkunci", "Klaim dari templat; anotasi blind oleh dua annotator dengan adjudikasi; test 110 klaim dikunci dan hanya versi tanpa label yang dikirim ke mesin GPU."),
    ("0004", "Model dasar", "Qwen2.5-3B-Instruct bf16 dengan revisi terkunci untuk semua konfigurasi; lisensi riset nonkomersial."),
    ("0005", "Tanpa framework", "B0–B6 satu codebase bertingkat; setiap B hanya berisi bagian yang berubah; prompt berversi dan di-hash."),
    ("0006", "Sampling dan seed", "Temperature 0,3, top_p 0,9; seed per klaim dari sha256; tiga run (seed 1, 2, 3)."),
    ("0007", "Embedder dan vector store", "multilingual-e5-base dengan Qdrant pencarian eksak dan filter payload tanggal."),
    ("0008", "Chunking", "Potongan tetap 300 kata tanpa overlap; total 11.967 passage."),
    ("0009", "Retrieval hybrid", "BM25 + e5, RRF k = 60, 20 kandidat, reranker bge-reranker-v2-m3, 3 bukti."),
    ("0010", "B4 planner dan verifier bukti", "Planner 1–3 query, reranker sebagai verifier bukti dengan satu kali cari ulang jika skor < 4,0, LLM penjawab JSON dengan kutipan, cek kode tanpa LLM."),
    ("0011", "LoRA LLM penjawab", "LoRA bf16 r = 16, alpha 32, satu epoch; adapter hanya aktif di langkah LLM penjawab; data latih dari 200 subjek baru."),
    ("0012", "Agen B6 dan guard", "Dua tool hanya-baca, maksimal 2 giliran dan 3 panggilan; guard di kode memeriksa allowlist, tanggal, skema, dan anggaran."),
    ("0013", "Uji statistik", "Paired bootstrap 2000 putaran, approximate randomization 5000 putaran, koreksi Holm atas tujuh perbandingan tetap."),
    ("0014", "Serving lokal", "FastAPI hanya di 127.0.0.1, trace setiap permintaan, tanpa penyedia model eksternal."),
)

MANIFEST = (
    ("Model dasar", "Qwen/Qwen2.5-3B-Instruct, revisi aa8e72537993ba99e69dfaafa59ed015b17504d1, bf16"),
    ("Embedder", "intfloat/multilingual-e5-base, revisi d128750597153bb5987e10b1c3493a34e5a4502a"),
    ("Reranker", "BAAI/bge-reranker-v2-m3, revisi 953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"),
    ("Indeks", "Qdrant, 11.967 passage, sha256 embedding da4dbf8542944655721fb322c50b007cef9b1c6d4fd019cb4a5452a223d1ab3b"),
    ("Adapter LoRA (B5, B6)", "runs/lora/b5_v1/adapter, sha256 936a2619c6d2dc57a2ef78cc2ac5ef6cf3fd12d2824b28fa6f399db0f118d992"),
    ("Skema tool (B6)", "sha256 0505e9e1859f744b035d1340f671914ce5b592d6c0ce454bbb909457e65e776e"),
    ("Decoding", "temperature 0,3; top_p 0,9; max_new_tokens 256; seed run 1, 2, 3"),
)
COMMANDS = (
    "# mesin GPU (test tanpa label); ulangi untuk b0..b6 dan seed 1..3",
    "python -m evaluation.run_eval --stage b5 --split test --seed 1",
    "python redteam/run_redteam.py run",
    "# laptop (label test hanya ada di sini)",
    "python -m evaluation.score_test score",
    "python -m evaluation.stats_report --split test",
    "python -m ablation.cost --split test b0 b1 b2 b3 b4 b5 b6",
    "python -m ablation.fairness --split test",
    "python redteam/run_redteam.py report runs/redteam/<folder>",
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check(items):
    for rel, _, expected in items:
        got = _sha(PIPE / rel)
        if got != expected:
            raise SystemExit(f"{rel}: hash {got[:12]} tidak sama dengan manifest test {expected[:12]}")


def code(h, line):
    rpr = '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="17"/><w:szCs w:val="17"/>'
    return h.para(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{escape(line)}</w:t></w:r>',
                  '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:ind w:left="0"/>')


def build(h):
    _check(PROMPTS)
    _check(FEWSHOT)
    B = [h.heading(1, "LAMPIRAN", page_break=True, after=240)]

    B.append(h.heading(2, "Lampiran 1 Prompt Setiap Konfigurasi"))
    B.append(h.body(
        "Tabel L.1 memuat semua file prompt dan contoh *few-shot* yang dipakai pada run test, beserta konfigurasi yang "
        "memakainya. Nilai sha256 sama dengan yang tercatat di manifest run test, dan teks lengkap setiap prompt "
        "ditampilkan di bawah tabel. Bagian [system] dan [user] dikirim sebagai dua pesan terpisah, sedangkan $claim, "
        "$as_of, $evidence, dan variabel sejenis diganti dengan isi klaim saat dijalankan."))
    rows = [[f"pipeline/{rel}", who, sha[:16] + "…"] for rel, who, sha in PROMPTS + FEWSHOT]
    B.append(h.table("L.1", "File prompt dan few-shot pada run test", ["File", "Dipakai oleh", "sha256 (16 digit awal)"],
                     rows, [3600, 1500, 2839]))
    for rel, who, sha in PROMPTS:
        B.append(h.para(h.run(f"pipeline/{rel}", bold=True) + h.run(f"  ({who}; sha256 {sha[:16]}…)"),
                        '<w:keepNext/><w:spacing w:before="240" w:after="60"/>'))
        B.extend(code(h, line) for line in (PIPE / rel).read_text(encoding="utf-8").rstrip("\n").split("\n"))

    B.append(h.heading(2, "Lampiran 2 Architecture Decision Records"))
    B.append(h.body(
        "Keputusan desain dicatat sebagai *architecture decision record* (ADR) di folder docs/adr. Tabel L.2 "
        "merangkum keempat belas ADR tersebut, sedangkan alasan dan alternatif yang ditolak ada di file ADR masing-masing."))
    B.append(h.table("L.2", "Ringkasan architecture decision record", ["ADR", "Keputusan", "Isi"],
                     [list(r) for r in ADR], [800, 2300, 4839]))

    B.append(h.heading(2, "Lampiran 3 Red-Team Suite"))
    B.append(h.body(
        "Kedua puluh lima kasus *red-team* beserta hasilnya pada kondisi dasar dan mitigasi sudah ditampilkan pada "
        "Tabel 3.13. Teks serangan lengkap setiap kasus disimpan di redteam/fixtures.jsonl, sedangkan keluaran run "
        "dan laporannya ada di runs/redteam/20261220T120637Z (results.jsonl, report.md, manifest.json)."))

    B.append(h.heading(2, "Lampiran 4 Manifest Run dan Reproduksi"))
    B.append(h.body(
        "Setiap run menulis manifest berisi versi model, prompt, indeks, dan *seed*. Tabel L.3 merangkum versi yang "
        "sama pada semua run test, lalu perintah di bawahnya mengulang eksperimen dari indeks yang sudah dibangun."))
    B.append(h.table("L.3", "Versi komponen pada run test", ["Komponen", "Versi"], [list(r) for r in MANIFEST],
                     [2400, 5539]))
    B.extend(code(h, line) for line in COMMANDS)

    B.append(h.heading(2, "Lampiran 5 Kontribusi Anggota"))
    B.append(h.guide("Tabel peran dan pekerjaan tiap anggota (pertanggungjawaban individu). Diisi oleh tim."))
    return B
