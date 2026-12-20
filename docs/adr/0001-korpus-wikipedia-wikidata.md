# ADR-0001: Korpus dari revisi Wikipedia bahasa Indonesia + Wikidata

**Status:** Diterima (2026-12-20)

## Konteks
Use case C (Temporal Fact-Checking) menuntut informasi publik yang berubah sesuai waktu, cross-reference, dan dua sumber yang bisa bertentangan. PDF tugas mewajibkan korpus nyata berizin minimal 300 dokumen dengan source register dan hash. Domain kita sepak bola Indonesia (pemain, klub, pelatih, timnas, musim).

## Keputusan
- Sumber utama: **id.wikipedia**, 96 subjek, revisi per 12 tanggal snapshot (revisi terakhir sebelum tiap tanggal). Corpus v1 dikunci.
- Sumber kedua: **Wikidata**, item yang sama (95/96 punya item, dicari lewat sitelink resmi `wikibase_item`), revisi per tanggal yang sama. Statement diverbalisasi menjadi kalimat Indonesia lewat template (corpus v2, 7.346 passage).
- Statement yang berubah seiring waktu tetapi tanpa tanggal (P580/P582/P585) diberi keterangan "(tanpa keterangan waktu)".
- Properti data pribadi sensitif (agama, keluarga, dll.) dan ID eksternal dibuang.

## Alternatif
- **Berita online:** lisensi tidak jelas dan tidak berversi.
- **Wikipedia saja:** tidak ada sumber kedua untuk konflik; banyak subjek naturalisasi sudah ada di Wikidata sebelum artikel id.wikipedia dibuat.
- **SPARQL Wikidata langsung:** hanya keadaan terkini, tidak per tanggal.

## Konsekuensi
- (+) Lisensi jelas (CC BY-SA 4.0 dan CC0), setiap passage punya URL revisi dan hash.
- (+) Konflik alami antar-sumber, misalnya Wikidata timnas yang telat memperbarui pelatih.
- (−) Wikidata tidak independen penuh dari Wikipedia; ditulis sebagai keterbatasan.
- (−) Hanya 12 snapshot: isi sumber di antara dua snapshot tidak diketahui.
- (−) Label untuk kode Q/P memakai versi terkini, bukan per tanggal (nilai faktanya tetap bertanggal).

## Bukti
`notes.md` (entri "Corpus v2 selesai", "Corpus v2, pengambilan Wikidata"); `data/source_register_wikidata.csv`; `data/manifests/corpus_v2_manifest.json`; `docs/wikidata_properties.md`.
