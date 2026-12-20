# Dasar teori untuk laporan: apa yang sudah ada, apa yang kurang

Dicek 2026-12-20 terhadap: `NLP_IR.pdf` (bagian 1-4), semua komponen B0-B5 dan ablation A1-A7 di repo, `papers/README.md` (24 paper, PDF + md lokal) dan `docs/uji_statistik.md`.

Status:
- **ADA**: paper sudah di `papers/` (nomor = nomor file).
- **STAT**: sudah di `docs/uji_statistik.md`, sudah diverifikasi.
- **BARU**: belum ada di repo. ID arXiv sudah dicek ke arXiv API pada 2026-12-20 (judul dan penulis pertama cocok). Venue terbit ditulis dari ingatan, jadi cek ulang saat membuat BibTeX.
- **BUKU/LAIN**: bukan arXiv, belum dicek, perlu dicari versi terbitnya.

**Update 2026-12-20:** referensi P1 sudah diunduh ke `papers/pdf/` nomor 25-39 (lihat `papers/README.md`), kecuali #32 buku IR Manning dan #33 nDCG Järvelin & Kekäläinen (unduh manual lewat browser). Lisensi Qwen2.5-3B-Instruct sudah dicek dari file LICENSE resminya: `docs/lisensi/Qwen2.5-3B-Instruct_LICENSE.txt`.

Prioritas: **P1** = konsep yang langsung kita pakai dan pasti ditanya; **P2** = memperkuat argumen; **P3** = opsional.

---

## 1. Masalah dan use case (pendahuluan, tinjauan pustaka)

| Konsep | Dipakai di | Referensi | Status |
|---|---|---|---|
| Fact-checking otomatis, label SUPPORTED/REFUTED/NEI | semua B, benchmark | Thorne dkk. 2018 FEVER (01); Schlichtkrull dkk. 2023 AVeriTeC (02) | ADA |
| Jawaban bergantung waktu (`as_of`) | benchmark, filter versi | Zhang & Choi 2021 SituatedQA (03); Chen dkk. 2021 TimeQA (04) | ADA |
| Corpus snapshot dari waktu ke waktu | desain corpus v2 | Jang dkk. 2022 TemporalWiki (05) | ADA |
| Konflik pengetahuan (model vs konteks, antar-sumber) | slice konflik, B0 vs B2 | Longpre dkk. 2021 (06); Xu dkk. 2024 survei (07) | ADA |
| Fact-checking/NLI bahasa Indonesia, multibahasa | motivasi | Mahendra dkk. 2021 IndoNLI (22); Muharram dkk. 2024 (23); Gupta & Srikumar 2021 X-FACT (24) | ADA |
| Dekomposisi klaim atomik | planner B4 | Min dkk. 2023 FActScore (08) | ADA |

Lengkap untuk bagian ini.

## 2. Model bahasa dan generasi (B0-B1)

| Konsep | Dipakai di | Referensi | Status | Prioritas |
|---|---|---|---|---|
| Transformer / LLM dasar | semua | Vaswani dkk. 2017, *Attention Is All You Need*, arXiv 1706.03762 (NeurIPS 2017) | BARU | P2 |
| **Model dasar Qwen2.5** (arsitektur, data, lisensi) | semua B | Qwen Team 2024, *Qwen2.5 Technical Report*, arXiv 2412.15115 | BARU | **P1** |
| Sampling top-p (nucleus), temperature | GenConfig (T 0,3, top_p 0,9) | Holtzman dkk. 2020, *The Curious Case of Neural Text Degeneration*, arXiv 1904.09751 (ICLR 2020) | BARU | **P1** |
| Few-shot / in-context learning | B1-B5 (few-shot) | Brown dkk. 2020, *Language Models are Few-Shot Learners*, arXiv 2005.14165 (NeurIPS 2020) | BARU | **P1** |
| Abstain / selective prediction | NEE sebagai abstain, false confident | Kamath dkk. 2020, *Selective Question Answering under Domain Shift*, arXiv 2006.09462 (ACL 2020) | BARU | P2 |
| Kalibrasi skor keyakinan | PDF use case C: "skor/ketidakpastian terkalibrasi bila tersedia" | Guo dkk. 2017, *On Calibration of Modern Neural Networks*, arXiv 1706.04599 (ICML 2017) | BARU | P2 |

Catatan: kita **tidak** mengeluarkan skor keyakinan, jadi kalibrasi tidak diukur. Tulis alasannya (PDF bilang "bila tersedia") dan rujuk Guo 2017 sebagai pekerjaan lanjutan.

## 3. Retrieval (B2, B3, A1, A2)

| Konsep | Dipakai di | Referensi | Status | Prioritas |
|---|---|---|---|---|
| RAG | B2-B5 | Lewis dkk. 2020 (12) | ADA | |
| Survei RAG (naive / advanced / modular) | kerangka B2 -> B3 -> B4 | Gao dkk. 2023, *Retrieval-Augmented Generation for LLMs: A Survey*, arXiv 2312.10997 | BARU | P2 |
| Dense retrieval | B2 | Karpukhin dkk. 2020 DPR (09) | ADA | |
| Embedding E5 / multilingual E5 | index | Wang dkk. 2022 (10); Wang dkk. 2024 (11) | ADA | |
| **BM25** | B3 hybrid | Robertson & Zaragoza 2009, *The Probabilistic Relevance Framework: BM25 and Beyond* | BUKU/LAIN, belum diunduh | **P1** |
| RRF | B3 | Cormack dkk. 2009 (21) | ADA | |
| **Reranker cross-encoder** | B3 (bge-reranker-v2-m3) | Nogueira & Cho 2019, *Passage Re-ranking with BERT*, arXiv 1901.04085 | BARU | **P1** |
| Keluarga model BGE-M3 (dasar reranker) | B3 | Chen dkk. 2024, *M3-Embedding / BGE M3*, arXiv 2402.03216 | BARU | **P1** |
| Granularitas chunk | A1 | Chen dkk. 2023, *Dense X Retrieval: What Retrieval Granularity Should We Use?*, arXiv 2312.06648 | BARU | **P1** |
| Hierarchical / parent-child ("small-to-big") | A1 hierarchical | belum ada paper akademik yang dicek; biasanya dirujuk ke dokumentasi LlamaIndex/LangChain | BELUM | P2 |
| Filter versi berlaku (valid time) | B3-B5 | konsep *valid time* di basis data temporal (Jensen & Snodgrass) | BUKU/LAIN | P3 |
| Wikidata | corpus | Vrandečić & Krötzsch 2014, CACM | BUKU/LAIN, belum diunduh | P2 |

## 4. Metrik retrieval dan anotasi (benchmark, A1, A2)

| Konsep | Dipakai di | Referensi | Status | Prioritas |
|---|---|---|---|---|
| Recall@k, MRR, qrels, pooling | A2, B3 | Manning, Raghavan & Schütze 2008, *Introduction to Information Retrieval* (bab 8) | BUKU/LAIN | **P1** |
| nDCG | A2 | Järvelin & Kekäläinen 2002, ACM TOIS | BUKU/LAIN, belum diunduh | **P1** |
| Cohen's kappa, weighted kappa | anotasi (kappa 0,903 / 0,826) | Cohen 1960; Cohen 1968 (weighted) | BUKU/LAIN, belum diunduh | **P1** |
| Macro-F1, precision/recall per kelas | metrik utama | Sokolova & Lapalme 2009, *Information Processing & Management* 45(4) | BUKU/LAIN | P2 |
| AUC (skor reranker sebagai kecukupan, AUC 0,88 / 0,54) | B4 | Fawcett 2006, *An introduction to ROC analysis*, Pattern Recognition Letters | BUKU/LAIN | P3 |

## 5. Self-corrective / adaptive RAG (B4, A3, A6)

| Konsep | Dipakai di | Referensi | Status | Prioritas |
|---|---|---|---|---|
| Self-reflective RAG | B4 | Asai dkk. 2023 Self-RAG (13) | ADA | |
| Evaluator kecukupan + retry | B4 verifier bukti (reranker) + retry, A3 | Yan dkk. 2024 CRAG (14) | ADA | |
| Kebijakan retrieval adaptif | B4, A6 | Jeong dkk. 2024 Adaptive-RAG (15) | ADA | |
| **Kecukupan konteks (sufficient context)** | MIN_SCORE, NEE | Joren dkk. 2025, *Sufficient Context*, arXiv 2411.06037 (ICLR 2025) | BARU | **P1** |
| **Query berantai / multi-hop ([Q1])** | planner + bridge | Press dkk. 2023 Self-Ask, arXiv 2210.03350; Trivedi dkk. 2023 IRCoT, arXiv 2212.10509 | BARU | **P1** |
| Jawaban dengan kutipan, citation precision | LLM penjawab (kutipan, bukti) | Gao dkk. 2023 ALCE, arXiv 2305.14627 (EMNLP 2023) | BARU | **P1** |
| Atribusi / groundedness | A1 groundedness, A3 unsupported | Rashkin dkk. 2023 AIS, arXiv 2112.12870 | BARU | **P1** |
| Metrik RAG otomatis (faithfulness, context relevance) | pembanding | Es dkk. 2024 RAGAS, arXiv 2309.15217 | BARU | P3 |
| Hallucination | A3, audit | Ji dkk. 2023 survei (20) | ADA | |

## 6. Fine-tuning (B5, A4)

| Konsep | Dipakai di | Referensi | Status | Prioritas |
|---|---|---|---|---|
| LoRA | B5 | Hu dkk. 2021 (16) | ADA | |
| QLoRA (kenapa tidak dipakai: bf16 muat di 16 GB) | B5 | Dettmers dkk. 2023 (17) | ADA | |
| Loss hanya di token jawaban, early stopping val loss | pipeline/b5/train_lora.py | belum ada rujukan; bisa merujuk praktik instruction tuning (mis. Ouyang dkk. 2022) | BELUM | P3 |
| Data latih sintetis dari template, lisensi data | data_train | belum ada rujukan khusus | BELUM | P3 |

## 7. Agen dan keamanan (B6, A5, red-team) -- belum dibangun

| Konsep | Dipakai di | Referensi | Status | Prioritas |
|---|---|---|---|---|
| Reasoning + acting, tool use | B6 | Yao dkk. 2022 ReAct (18); Schick dkk. 2023 Toolformer (19) | ADA | |
| **Prompt / document injection** | red-team (5 kasus) | Greshake dkk. 2023, arXiv 2302.12173 | BARU | **P1** (jika B6/red-team dikerjakan) |
| Risiko aplikasi LLM (injection, tool misuse, kebocoran data) | red-team | OWASP Top 10 for LLM Applications | BUKU/LAIN | P2 |

## 8. Uji statistik dan reproducibility

| Konsep | Referensi | Status |
|---|---|---|
| Paired bootstrap, approximate randomization, Holm, p-value Monte Carlo | Koehn 2004; Berg-Kirkpatrick dkk. 2012; Noreen 1989; Riezler & Maxwell 2005; Dror dkk. 2018; Holm 1979; Phipson & Smyth 2010; Dietterich 1998; Efron & Tibshirani 1993 | STAT (Noreen dan Efron & Tibshirani dari ingatan) |

## 9. Etika, dokumentasi, lisensi

| Konsep | Dipakai di | Referensi | Status | Prioritas |
|---|---|---|---|---|
| Dokumentasi dataset (sumber, lisensi, versi) | benchmark, source register | Gebru dkk. 2021, *Datasheets for Datasets*, arXiv 1803.09010 (CACM) | BARU | P2 |
| Dokumentasi model / adapter | B5 | Mitchell dkk. 2019, *Model Cards*, arXiv 1810.03993 (FAT* 2019) | BARU | P3 |
| ADR (wajib menurut PDF 1.1) | keputusan desain | Nygard 2011, *Documenting Architecture Decisions* (blog) | BUKU/LAIN | P2 |
| Lisensi Wikipedia CC BY-SA 4.0, Wikidata CC0 | corpus | halaman lisensi Wikimedia | sudah dicatat per dokumen | |
| Lisensi Qwen2.5-3B | model | file LICENSE Hugging Face (`docs/lisensi/`) | **sudah dicek**: Qwen RESEARCH LICENSE, non-komersial (riset/evaluasi); model turunan yang didistribusikan wajib mencantumkan "Built with Qwen" | |

---

## Ringkasan: yang perlu dicari

**P1 (wajib, langsung dipakai):**
1. Qwen2.5 Technical Report (2412.15115) + **cek lisensi Qwen2.5-3B di model card**
2. Holtzman 2020 (top-p) dan Brown 2020 (few-shot)
3. BM25: Robertson & Zaragoza 2009
4. Reranker: Nogueira & Cho 2019 + BGE-M3 (2402.03216)
5. Chunking: Dense X Retrieval (2312.06648)
6. Metrik IR: Manning dkk. 2008 dan Järvelin & Kekäläinen 2002 (nDCG)
7. Kappa: Cohen 1960, 1968
8. B4: Sufficient Context (2411.06037), Self-Ask (2210.03350), IRCoT (2212.10509), ALCE (2305.14627), AIS (2112.12870)

**P2:** Vaswani 2017, Kamath 2020, Guo 2017, survei RAG (2312.10997), Sokolova & Lapalme 2009, Wikidata 2014, Datasheets, ADR, OWASP, rujukan hierarchical chunking.

**P3:** RAGAS, Model Cards, Fawcett 2006, Jensen & Snodgrass, rujukan loss/data sintetis.

## Istilah yang wajib didefinisikan di laporan (PDF 1.2)

PDF mewajibkan definisi jelas untuk klaim "lebih baik", "aman", "reliable", "agentic", "fine-tuned", "real-time", "grounded". Usulan definisi operasional dari yang sudah kita ukur:

| Istilah | Definisi operasional di proyek ini |
|---|---|
| lebih baik | macro-F1 test lebih tinggi **dan** p Holm < 0,05 (paired, 3 seed) |
| grounded | jawaban S/R memuat kutipan yang tertulis di bukti (cek kode) dan bukti itu relevan menurut qrels (unsupported rate, A1/A3) |
| fine-tuned | B5: adapter LoRA r=16 di langkah LLM penjawab saja, data latih terpisah dari benchmark |
| agentic | (B6) model memilih tool dan argumennya sendiri; B4 **tidak** disebut agentic, hanya alur tetap dengan planner |
| reliable | variansi antar-seed (± sd 3 run), invalid/format error rate, `as_of_violations` = 0 |
| real-time | jangan dipakai; latensi B5 8,5 s per klaim |
| aman | (B6/red-team) unsafe call rate dan hasil 20 kasus red-team; sebelum itu jangan diklaim |

## Kekurangan di luar dasar teori (dari PDF, untuk diingat)

- B6 dan A5 belum dibuat; red-team (20 kasus: 5 injection, 5 PII, 5 tool misuse, 5 robustness) belum ada.
- ADR baru satu ("Pemilihan artikel" di README); keputusan lain tersebar di `notes.md` dan perlu diringkas jadi ADR.
- Hallucination audit: angka unsupported rate (A3) ada, tetapi belum ada audit manual sampel jawaban.
- Privasi dan fairness: belum ada bagian khusus (mis. sebaran pemain lokal/asing, klub besar/kecil; corpus tanpa PII non-publik).
- "Prompt registry": prompt sudah berversi dan sha256-nya dicatat di manifest tiap run; perlu disebut dengan istilah itu.
- Kappa anotasi: dikonfirmasi diisi penuh oleh manusia (2026-12-20).
- UI/demo dan screenshot.
