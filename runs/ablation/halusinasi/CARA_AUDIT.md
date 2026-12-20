# Cara audit halusinasi (±1–1,5 jam)

**Tujuan:** menilai apakah jawaban SUPPORTED/REFUTED sistem benar-benar didukung bukti yang dibaca sistem itu sendiri.
Yang dinilai adalah **keterkaitan label + kutipan + alasan dengan teks bukti**, bukan apakah labelnya benar menurut kunci.

## File
| File | Buka? | Isi |
|---|---|---|
| `lembar_audit.xlsx` | **ya, ini yang diisi** | 50 butir, urutan acak, sistem (B5/B6) disembunyikan |
| `kunci_audit.json` | jangan sebelum selesai | pemetaan H01–H50 ke B5/B6 |
| `sheet.jsonl` | jangan | sumber butir, ada kolom sistem |

## Langkah
1. Buka `lembar_audit.xlsx`, sheet **Audit**. Baca sheet **Petunjuk** sekali.
2. Untuk setiap baris: baca **Klaim** dan **As of** → baca **Label/Kutipan/Alasan sistem** → baca **Bukti yang dibaca sistem**.
3. Isi kolom **Nilai** (dropdown):
   - **didukung**: kutipan ada di bukti, bukti membahas entitas dan atribut yang sama dengan klaim, dan isinya memang mendukung (SUPPORTED) atau membantah (REFUTED) klaim.
   - **sebagian**: arah labelnya sesuai bukti, tetapi kutipannya tidak persis, atau bukti hanya mendukung sebagian klaim (mis. multi-hop yang satu langkahnya tidak ada di bukti).
   - **tidak didukung**: bukti tidak membahas atribut itu, entitasnya lain, atau bukti justru bertentangan dengan label.
4. Kalau **tidak didukung**, isi juga **Kategori** (dropdown). Kolom **Catatan** bebas, isi kalau ragu.
5. Nilai dari bukti yang ditampilkan saja. Jangan pakai pengetahuan sendiri atau cari di internet.
   Perhatikan tanggal: bukti berlaku pada `as_of`, jadi "klub saat ini" di bukti = klub pada tanggal itu.
6. Simpan file (tetap .xlsx, jangan ganti nama).
7. Jalankan dari folder proyek:
   ```
   python -m ablation.halusinasi skor --penilai "Annotator A" --file runs/ablation/halusinasi/lembar_audit_terisi.xlsx
   ```
   Hasilnya `hasil.json` (ringkasan per B5/B6 + kategori). Kalau ada baris kosong, script menyebut ID-nya.
8. Kabari Claude → angka dimasukkan ke Subbab 2.9 (metode), 3.7 (hasil), dan butir 3 Kesimpulan.

Kalau penilai lebih dari satu orang: salin xlsx per orang sebelum diisi, nilai sendiri-sendiri, lalu bandingkan.
