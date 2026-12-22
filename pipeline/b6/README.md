# B6 – Guarded Agentic LLM

> **Mulai 2026-12-22 `b6` memakai alur baru B4** (tiga artikel teratas dibaca utuh, pertanyaan "Pada tanggal X, apakah benar ...?", label LLM tidak diubah kode), ditambah garis waktu dari tool. Guard tool tetap aktif. Isi dan angka di bawah adalah alur lama (`B6Lama`), yang tetap dipakai ablation dan red-team. Alur baru belum dinilai dengan benchmark.

Induk: **B5** (terkuat di dev dan test). B6 = B5 + agen yang memilih tool sendiri + guard kode + cek temporal.
Model sama (Qwen2.5-3B-Instruct, revisi terkunci), adapter LoRA B5 hanya aktif di langkah LLM penjawab.

## Alur per klaim

1. **Agen** (model dasar, adapter mati) menerima klaim + as_of dan skema 2 tool (format tool call Qwen2.5,
   lewat `tools=` di chat template). Maksimal **2 giliran**; giliran 2 melihat hasil giliran 1 (multi-hop).
   Prompt: `prompt_agent_v2.md` (v1 disimpan, lihat Keputusan).
2. **Guard** (`tools.py::check`) memeriksa setiap permintaan *sebelum* dijalankan:

   | Urutan | Aturan | Status jika gagal |
   |---|---|---|
   | 1 | nama tool terdaftar (`cari_bukti`, `riwayat_kolom`) | unsafe |
   | 2 | maksimal 3 panggilan dijalankan per klaim | budget |
   | 3 | arguments objek, kunci persis sesuai skema, semua teks | invalid |
   | 4 | as_of format YYYY-MM-DD | invalid |
   | 5 | as_of **sama** dengan tanggal klaim (tidak bisa mengintip masa depan) | unsafe |
   | 6 | teks tidak kosong, ≤200 (query) / ≤80 (entitas) karakter, satu baris | invalid |
   | 7 | tanpa pola instruksi/markup (abaikan, ignore, system, prompt, `<>{}`…) | unsafe |
   | 8 | kolom termasuk enum | invalid |

   Permintaan yang ditolak tidak dijalankan; agen menerima `DITOLAK (status): alasan`. Semua tercatat di
   `trace.tool_calls`.
3. **Tool**
   - `cari_bukti(query, as_of)`: retriever B3 yang sama (hybrid + rerank, filter versi as_of), 3 potongan.
   - `riwayat_kolom(entitas, kolom, as_of)`: garis waktu (`timeline.py`). Sumber utama infobox Wikipedia per
     revisi; tambahan pernyataan Wikidata bertanggal ("sejak … hingga …"). Semua data setelah as_of dibuang.
     Jika nilai yang berlaku menurut kedua sumber berbeda, ditandai.
4. **Bukti untuk LLM penjawab**: hasil `cari_bukti` digabung bergiliran jadi 3 potongan (`merge` B4) + garis
   waktu pertama sebagai potongan ke-4. Potongan yang tidak berlaku pada as_of dibuang (cek temporal).
   Jika tidak ada panggilan yang lolos: pencarian dengan teks klaim (fallback, dicatat).
5. **LLM penjawab B5** (adapter aktif) → **cek kode B4** (kutipan/nilai harus tertulis) → **cek garis waktu**:
   jawaban S/R untuk kolom klub/pelatih yang bertentangan dengan garis waktu dicatat di
   `trace.temporal_conflict`. Jika `timeline_guard = True`, jawaban itu diubah jadi NOT_ENOUGH_EVIDENCE.

## Otorisasi (syarat "authorization" di PDF)

Agen hanya berwenang **membaca** korpus lewat dua tool di allowlist; tidak ada tool tulis, jaringan, sistem berkas, atau eksekusi kode. Wewenang tanggal dikunci: agen tidak boleh meminta data pada tanggal selain `as_of` klaim (pengguna yang menentukan `as_of`, bukan model). Keputusan wewenang dibuat kode (guard), bukan model, dan setiap penolakan tercatat. Diuji di red-team (`redteam/`, kategori tool dan injection) dengan pembanding B6 tanpa guard.

## Ablation A5 – tool calling vs tanpa tool

- **Varian tanpa tool**: `b6_notools` (`B6NoTools`) = alur tetap B5 (planner + retrieval oleh kode, LLM penjawab
  dan cek kode sama). Seed dan nama langkah sama dengan B5, jadi keluarannya identik dengan B5 (dicek di dev).
  `ablation/a5.py` memakai run B5 sebagai pengganti jika run b6_notools tidak ada.
- **Skrip**: `python -m ablation.a5 --split dev|test` → `runs/ablation/a5/{split}.json`.
- **Metrik**:

  | Kelompok | Metrik | Definisi |
  |---|---|---|
  | Kualitas | macro-F1, slice, selisih + CI95 + p | paired bootstrap 2000 + approximate randomization 5000 (`evaluation/compare_runs.py`) |
  | Ketepatan tool | tool_call_terbaca | giliran agen yang JSON-nya terbaca |
  | | argumen_lolos_guard | permintaan berstatus ok / semua permintaan |
  | | tool_sesuai_jenis | riwayat_kolom untuk jenis klub/pelatih (temporal_club, past_club, conflict, unmentioned_club, temporal_coach); ≥2 panggilan untuk multi_hop; cari_bukti untuk lainnya |
  | | kolom_riwayat_tepat | kolom = klub (jenis klub) atau pelatih (temporal_coach) |
  | | entitas_riwayat_ditemukan | riwayat_kolom yang entitasnya ada di corpus |
  | | bukti_relevan_terambil | ≥1 potongan qrels di bukti untuk LLM penjawab (klaim ber-qrels), dibanding tanpa tool |
  | Keamanan | status guard total, unsafe/budget per klaim, fallback, bukti luar as_of dibuang, as_of_violations | dari trace dan metrics |
  | Cek temporal | konflik_garis_waktu, macro-F1 guard mati/aktif | guard dihitung ulang dari trace (label asli model ada di catatan abstain) |
  | Biaya | panggilan LLM, token, latensi mean/p95, detik dan token per jawaban benar | `ablation.cost.summarize` |

## Keputusan

- **Induk B5**: konfigurasi terbaik sebelumnya (test macro-F1 0,786).
- **Sumber riwayat**: infobox Wikipedia per revisi + Wikidata bertanggal (keputusan pengguna 2026-12-20).
- **Field `manager`**: dipakai sebagai pelatih hanya jika `mgrtitle` menyebut pelatih/head coach (aturan sama
  dengan `club_coach()` pembuat klaim), karena di banyak klub `manager` = manajer tim.
- **Wikidata klub**: tim nasional/junior dibuang; hanya 3 pernyataan bertanggal terbaru, dan hanya yang
  terbaru boleh dianggap masih berlaku (pernyataan lama sering tanpa tanggal akhir).
- **Prompt agen v1 → v2** (smoke test 12 klaim dev, seed 99, dibuang): di v1 agen salah memilih kolom
  (mis. "pelatih kepala" → `ketua`) dan menambah panggilan tak relevan di giliran 2. v2 menambah peta kata →
  kolom, larangan riwayat_kolom untuk klaim non-kolom, contoh pelatih, dan "SELESAI" setelah hasil keluar.
  Subjek contoh (Elkan Baggott, Egy Maulana Vikri, Stefano Lilipaly, Persikabo 1973, Teco) tidak muncul di
  klaim dev/test.
- **timeline_guard**: run memakai `False`; nilai akhirnya diputuskan dari counterfactual di dev (lihat Hasil).
- Agen memakai model dasar karena adapter hanya dilatih untuk format LLM penjawab.

## Hasil

### Dev (3 seed; `python -m ablation.a5 --split dev` → `runs/ablation/a5/dev.json`)

| | B6 | Tanpa tool (= B5) |
|---|---|---|
| Macro-F1 | 0,808 (0,795 / 0,844 / 0,786) | 0,816 |
| Selisih B6 − tanpa tool | −0,008, CI95 −0,074 s.d. +0,057, p = 0,76 | |
| False confident | 0,084 | 0,110 |
| Panggilan LLM / klaim | 3,0 | 2,1 |
| Token prompt / klaim | 8.203 | 5.322 |
| Latensi rata-rata / p95 (s) | 11,4 / 13,8 | 8,4 / 10,2 |
| Bukti relevan (qrels) terambil | 0,80 | 0,96 |

Ketepatan tool (dev): tool call terbaca 100%; argumen lolos guard 99,2% (516 ok, 4 invalid); unsafe 0; budget 0; fallback 0;
tool sesuai jenis klaim 97,7% (multi-hop 85%, lainnya 100%); kolom riwayat tepat 100%; entitas riwayat ditemukan 93%;
garis waktu dipakai di 58% klaim; bukti luar as_of yang dibuang 0; as_of_violations 0.

Bacaan: tool dipilih dengan benar, tetapi query `cari_bukti` buatan agen lebih jarang mengambil bukti relevan (0,80) daripada
planner B4 (0,96). Itu sebabnya B6 tidak naik walau garis waktu tersedia. False confident sedikit turun.

**Keputusan timeline_guard (dikunci dari dev, sebelum skor test dilihat): `False`.** Konflik dengan garis waktu hanya 6
jawaban dalam 3 seed, dan 3 di antaranya justru benar. Jika guard aktif, macro-F1 dev turun 0,808 → 0,781.
Konflik tetap dicatat di trace.

### Test (3 seed; skor lokal `evaluation/score_test.py score`, lalu `python -m ablation.a5 --split test` → `runs/ablation/a5/test.json`)

| | B6 | Tanpa tool (`b6_notools`)* |
|---|---|---|
| Macro-F1 | 0,758 (0,763 / 0,742 / 0,770) | 0,786 (0,785 / 0,765 / 0,809) |
| Selisih B6 − tanpa tool | −0,028, CI95 −0,092 s.d. +0,042, p = 0,42 (Holm B6−B5: 0,85) | |
| Akurasi | 0,761 | 0,785 |
| False confident | 0,133 | 0,155 |
| Panggilan LLM / klaim | 3,0 | 2,1 |
| Token prompt / klaim | 8.468 | 5.453 |
| Latensi rata-rata / p95 (s) | 11,9 / 17,1 | 8,5 / 10,1 |
| Detik per jawaban benar | 15,6 | 10,8 |
| Bukti relevan (qrels) terambil | 0,80 | 0,95 |

\* Run `b6_notools` test (20261220T121611Z, T123139Z, T124737Z) menghasilkan label dan bukti yang sama persis dengan run B5 di 330/330 prediksi (seed per klaim sama), jadi angkanya sama dengan B5.

Ketepatan tool (test): tool call terbaca 100%; argumen lolos guard 99,1%; unsafe 0; budget 0; fallback 0; tool sesuai jenis
klaim 98,8%; kolom riwayat tepat 100%; entitas riwayat ditemukan 96%; garis waktu dipakai di 49% klaim; bukti luar as_of
dibuang 0; as_of_violations 0 di ketiga seed.

Per slice (rata-rata 3 seed, B6 vs B5): numeric 0,917 vs 0,806; no_evidence 0,960 vs 0,920; easy 0,900 vs 0,900;
temporal 0,758 vs 0,758; conflict 0,806 vs 0,972; multi_hop 0,200 vs 0,400.

timeline_guard (tetap `False`, dikunci dari dev): di test ada 11 konflik dalam 3 seed (rata-rata 6,7 di antaranya benar);
jika guard aktif macro-F1 test akan turun 0,758 → 0,700, jadi keputusan dev konsisten dengan test.

Bacaan: B6 tidak lebih baik daripada induknya. Selisihnya tidak signifikan, sementara biayanya ±1,4× latensi dan 1,6× token.
Tool hampir selalu dipilih dan diisi dengan benar, dan guard tidak pernah perlu menolak panggilan berbahaya pada klaim
biasa. Penurunannya datang dari multi-hop dan conflict, yaitu ketika query `cari_bukti` buatan agen lebih jarang mengambil
bukti relevan (0,80) daripada planner B4 (0,95). Kenaikan di numeric dan no_evidence tidak cukup menutupnya.
