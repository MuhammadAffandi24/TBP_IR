# B3: Hybrid RAG

- **Induk:** B2. Prompt, contoh, model, dan jumlah bukti (3) sama; yang berubah hanya pencariannya.
- **Status:** setelan dikunci dari dev. Selesai. Macro-F1 dev 0,654 (B2 0,657), test 0,572 (B2 0,467).

## Alur

```
klaim + as_of -> vektor e5 (50) + BM25 (50), hanya versi yang berlaku
              -> RRF -> 20 kandidat -> reranker -> 3 bukti
              -> prompt B2 -> Qwen (1 panggilan) -> label + alasan + nomor bukti
```

1. Filter versi yang berlaku pada `as_of`: `valid_from <= as_of < valid_to`. `as_of` adalah input, tidak diambil dari kalimat klaim.
2. Cari 50 teratas dengan vektor e5 dan 50 teratas dengan BM25 (k1=1,5; b=0,75).
3. Gabungkan dengan RRF (k=60), ambil 20 teratas.
4. `BAAI/bge-reranker-v2-m3` menilai ulang 20 kandidat itu; 3 teratas masuk ke LLM.

Nama kolom infobox berbahasa Inggris diberi padanan Indonesia (`Coach` menjadi `Coach (pelatih kepala)`, lihat `fields.py`). Ini hanya untuk pencarian dan reranker; LLM membaca teks yang sama dengan B2.

## Pemilihan setelan (ablation A2, dev, 72 klaim berbukti)

`python ablation_a2.py run --split dev`, lalu `score`. Hasil: `runs/retrieval/a2/`.

| | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 |
| --- | --- | --- | --- | --- | --- |
| Vektor | 0,660 | 0,778 | 0,838 | 0,637 | 0,671 |
| BM25 | 0,664 | 0,699 | 0,780 | 0,644 | 0,643 |
| Hybrid | 0,699 | 0,769 | 0,817 | 0,664 | 0,671 |
| Hybrid + reranker (20) | 0,769 | 0,870 | 0,933 | 0,624 | 0,677 |
| BM25 + nama kolom | 0,769 | 0,803 | 0,884 | 0,753 | 0,750 |
| Hybrid + nama kolom | 0,782 | 0,824 | 0,859 | 0,718 | 0,727 |
| Hybrid + reranker (10) + nama kolom | 0,831 | 0,845 | 0,859 | 0,677 | 0,694 |
| **Hybrid + reranker (20) + nama kolom** | **0,845** | 0,884 | 0,933 | 0,689 | 0,727 |
| Hybrid + reranker (30) + nama kolom | 0,845 | 0,891 | 0,926 | 0,685 | 0,724 |
| Hybrid + reranker (50) + nama kolom | 0,845 | 0,877 | 0,926 | 0,659 | 0,704 |

Semua baris sudah memakai filter versi berlaku, termasuk "Vektor", jadi baris itu bukan B2.

Aturan, ditetapkan sebelum uji: Recall@3 tertinggi; jika bedanya di bawah 0,01, pilih yang lebih sederhana. Selisih Recall@3, selang 95%:

- pilihan akhir dikurangi vektor: +0,185 (+0,102 s.d. +0,271)
- dengan dikurangi tanpa nama kolom: +0,076 (+0,021 s.d. +0,139)
- dengan dikurangi tanpa reranker: +0,062 (+0,007 s.d. +0,125)
- 20 dikurangi 10 kandidat: +0,014 (-0,014 s.d. +0,049), hanya 3 klaim yang berbeda. 20 dipilih karena aturan, bukan karena terbukti lebih baik.

## Hasil

| Test resmi (110 klaim, 3 seed) | B2 | B3 |
| --- | --- | --- |
| Macro-F1 | 0,467 | **0,572** |
| Akurasi | 0,470 | 0,570 |
| Salah tapi yakin | 0,318 | 0,270 |
| Recall@3 (85 klaim berbukti) | 0,265 | 0,800 |
| Akurasi temporal (33) | 0,394 | 0,687 |
| Akurasi konflik (12) | 0,083 | 0,556 |
| Akurasi multi-hop (15) | 0,133 | 0,244 |
| Akurasi numerik (12) | 0,833 | 0,583 |
| Akurasi tanpa bukti (25) | 0,813 | 0,747 |
| Detik/klaim | 2,32 | 2,74 |

Selisih macro-F1 test B3 - B2, selang 95%: -0,002 s.d. +0,210. Arahnya naik, tetapi selangnya masih menyentuh nol, jadi belum bisa ditulis "terbukti lebih baik". Saat semua bukti sudah masuk, jawaban B3 di test benar 96/159 (0,60).

| Dev (103 klaim, 3 seed) | B2 | B3 |
| --- | --- | --- |
| Macro-F1 | 0,657 | 0,654 |
| Akurasi | 0,663 | 0,657 |
| Salah tapi yakin | 0,139 | 0,178 |
| Akurasi multi-hop (16) | 0,417 | 0,583 |
| Akurasi tanpa bukti (31) | 0,957 | 0,860 |
| Detik/klaim | 2,28 | 2,72 |

Selisih macro-F1 B3 - B2, selang 95%: -0,111 s.d. +0,111, jadi tidak terbukti beda.

Ketepatan jawaban menurut bukti yang masuk ke LLM (jawaban benar / jawaban, 3 seed):

| Bukti asal di 3 teratas | B2 | B3 |
| --- | --- | --- |
| Lengkap | 60/87 (0,69) | 89/159 (0,56) |
| Sebagian | 11/15 (0,73) | 28/48 (0,58) |
| Tidak ada | 45/114 (0,39) | 6/9 (0,67) |
| Klaim memang tanpa bukti | 89/93 (0,96) | 80/93 (0,86) |

Bukti lengkap naik hampir dua kali, tetapi model sering salah membacanya. Contoh DEV-0082: "lahir pada 16 Maret 1986, bukan 1989", padahal klaimnya 1986. Baris antar-kolom tidak berisi klaim yang sama, jadi 0,69 dan 0,56 tidak bisa dibandingkan langsung. Pada klaim tanpa bukti, potongan yang lebih mirip klaim juga lebih sering membuat model menjawab padahal seharusnya NEE.

## A2 dan A1 di test (setelah setelan dikunci)

A2 dengan chunking fixed: dense R@3 0,596, BM25 0,600, hybrid 0,602, hybrid+kolom 0,692, setelan B3 0,800. Urutannya sama dengan dev.

A1 (setelan B3, tiap varian dengan qrels-nya sendiri, 85 klaim; `python ablation_a2.py compare --split test`):

| | fixed | heading | hierarchical |
|---|---|---|---|
| potongan / ukuran index | 11.967 / 83,5 MB | 15.449 / 105,7 MB | 24.538 / 163,9 MB |
| Recall@3 | 0,800 | 0,806 | 0,745 |
| Recall@5 | 0,896 | 0,898 | 0,837 |
| kata di 3 bukti | 512 | 330 | 224 (anak) |

Heading setara dengan fixed (R@3 +0,006, -0,041 s.d. +0,055) dengan konteks lebih pendek. Hierarchical lebih buruk (R@5 -0,059, -0,100 s.d. -0,022). Varian B3 dengan index lain (`chunking.py`, stage `b3_heading`, `b3_hierarchical`, hanya untuk ablation), test 3 seed (`ablation_a1.py`): macro-F1 fixed 0,572, heading 0,623, hierarchical 0,654; groundedness 0,914 / 0,913 / 0,869. Selisih dari fixed tidak signifikan (p 0,33 dan 0,14). Setelan tetap fixed.

## Batasan

- Padanan nama kolom dibuat setelah melihat kegagalan di dev (DEV-0103), jadi angka dev bisa terlalu bagus. Ukuran yang adil adalah test.
- Reranker menurunkan MRR@10 (0,718 menjadi 0,689): lebih banyak bukti benar masuk 3 besar, tetapi tidak selalu di urutan pertama.
- Multi-hop masih lemah (Recall@3 0,49; vektor 0,12), karena bukti kedua tidak menyebut subjek klaim.
- Reranker lain belum dibandingkan. Alasan memilih model ini: multibahasa dan ringan.
