# Setup mesin GPU BolaCek (API dan eksperimen)

Tujuan: mesin GPU baru bisa menjalankan dua hal seperti mesin GPU sebelumnya:

1. **Eksperimen**: `python -m evaluation.run_eval` untuk B0–B6 dan varian ablasi, pada split dev dan test.
2. **API dan halaman web**: `python -m serving.api` dengan ketujuh konfigurasi (B0–B6), dibuka dari laptop lewat terowongan SSH.

Setup selesai jika semua pemeriksaan di bagian "Laporan yang diminta dari agent" lolos.

## Aturan

- Jangan ubah kode, versi library, model, atau revisi yang dipin. Jika ada yang tidak bisa dipasang, berhenti dan laporkan.
- API dan Qdrant hanya mendengarkan `127.0.0.1`. Jangan buka port ke internet (`0.0.0.0`, firewall, port forward), karena API tidak punya login.
- Jangan melatih ulang adapter LoRA dan jangan membangun ulang index. Keduanya disalin dari laptop (langkah 4) supaya hasilnya sama dengan laporan.
- **Label test tidak boleh ada di mesin ini.** Hapus file berlabel di langkah 2. Split test dijalankan dengan `benchmark/test_blind.jsonl` (tanpa label), dan skornya dihitung di laptop.
- Jangan menjalankan eksperimen apa pun selain pemeriksaan di langkah 9. Run eksperimen hanya dijalankan atas perintah pemilik proyek.

## Kebutuhan mesin

| Item | Minimum |
| --- | --- |
| GPU | NVIDIA, VRAM ≥ 12 GB. API dengan ketujuh B memakai ±9,7 GB, satu run B6 juga ±9,7 GB. Sudah diuji di RTX A4000 16 GB |
| Driver | Driver NVIDIA + CUDA yang cocok dengan torch 2.15.0 (`nvidia-smi` harus jalan) |
| Python | 3.12 |
| Lainnya | git, Docker (untuk Qdrant), tmux, ruang disk kosong ±30 GB |

## Langkah

### 1. Ambil kode

```bash
git clone https://github.com/MuhammadAffandi24/TBP_IR.git ~/bolacek
cd ~/bolacek
git log -1 --oneline      # catat commit yang dipakai
```

### 2. Hapus label test

Mesin GPU hanya boleh memegang klaim test tanpa label (`benchmark/test_blind.jsonl`). File lain yang memuat label atau anotasi test dihapus:

```bash
cd ~/bolacek
rm -f benchmark/test.jsonl benchmark/claims/test_claims.jsonl benchmark/claims/candidates.jsonl \
      benchmark/claims/pools.jsonl benchmark/adjudication.json benchmark/disagreement_log.csv
rm -rf benchmark/annotations benchmark/qrels
python3 -c "import json; r=[json.loads(l) for l in open('benchmark/test_blind.jsonl')]; print(len(r), sorted(r[0]))"
```

Perintah terakhir harus mencetak `110 ['as_of', 'claim', 'claim_id']`, yaitu tanpa kolom label. Yang tetap dibutuhkan: `benchmark/test_blind.jsonl`, `benchmark/claims/dev_claims.jsonl`, dan `benchmark/claims/latihan_claims.jsonl` (dev dan latihan memang memakai label draf).

### 3. Virtual environment dan library

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
# torch dulu, sesuai versi CUDA di mesin (lihat https://pytorch.org/get-started/locally/)
python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/<cu-versi-mesin>
WITH_EXTENSION=0 python -m pip install -r requirements.txt
python -c "import torch, transformers, peft; print(torch.__version__, transformers.__version__, peft.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

Perintah terakhir harus mencetak torch 2.15.0, transformers 5.27.1, peft 0.22.0, `True`, dan nama GPU. Versi ini sama dengan yang tercatat di manifest run eksperimen.

### 4. Salin dua file besar dari laptop (tidak ada di GitHub)

Pemilik proyek menjalankan ini dari laptop, di folder proyek. Agent cukup menyiapkan foldernya dan memberi tahu alamat SSH mesin ini.

```bash
# di mesin GPU
mkdir -p ~/bolacek/runs/lora/b5_v1/adapter ~/bolacek/data/index_chunking

# di laptop
scp "runs/lora/b5_v1/adapter/adapter_model.safetensors" <user>@<mesin-gpu>:~/bolacek/runs/lora/b5_v1/adapter/
scp -r "data/index_chunking/fixed" <user>@<mesin-gpu>:~/bolacek/data/index_chunking/
```

Setelah disalin, cek hash adapter di mesin GPU:

```bash
sha256sum runs/lora/b5_v1/adapter/adapter_model.safetensors
# harus: 936a2619c6d2dc57a2ef78cc2ac5ef6cf3fd12d2824b28fa6f399db0f118d992
```

Hash index dicek otomatis oleh `bolacek_qdrant load` di langkah 7. Skrip itu berhenti jika file tidak sama dengan manifest.

### 5. Unduh model sekali (revisi dipin)

```bash
python - <<'EOF'
from huggingface_hub import snapshot_download
for repo, rev in [
    ("Qwen/Qwen2.5-3B-Instruct", "aa8e72537993ba99e69dfaafa59ed015b17504d1"),
    ("intfloat/multilingual-e5-base", "d128750597153bb5987e10b1c3493a34e5a4502a"),
    ("BAAI/bge-reranker-v2-m3", "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"),
]:
    print(snapshot_download(repo, revision=rev))
EOF
```

Setelah ini semua perintah dijalankan dengan `HF_HUB_OFFLINE=1`, supaya tidak ada yang diunduh lagi.

### 6. Jalankan Qdrant

```bash
docker run -d --name bolacek-qdrant --restart unless-stopped \
  -p 127.0.0.1:6333:6333 -v ~/bolacek-qdrant:/qdrant/storage \
  qdrant/qdrant:v1.20.4
curl -s http://127.0.0.1:6333/ | head -c 200
```

### 7. Isi koleksi Qdrant

```bash
export HF_HUB_OFFLINE=1
python -m data_prep.bolacek_qdrant load            # koleksi bolacek_fixed (B2)
python -m data_prep.bolacek_qdrant verify          # hasil Qdrant harus sama dengan perhitungan langsung
python -m data_prep.bolacek_qdrant hybrid --fields # koleksi bolacek_fixed_hybrid_fields (B3–B6)
curl -s http://127.0.0.1:6333/collections
```

Hasil yang diharapkan: `bolacek_fixed` berisi 11.967 potongan, dan kedua koleksi muncul di daftar.

### 8. Tes

```bash
HF_HUB_OFFLINE=1 python -m unittest tests.test_api tests.test_b4 tests.test_b6
```

Di mesin GPU sebelumnya, ketiga file ini menghasilkan 32 tes lulus.

### 9. Pemeriksaan eksperimen (dev, 10 klaim)

Run pendek ini memastikan mesin baru menghasilkan jawaban yang sama dengan mesin lama. Hasilnya dibandingkan dengan run B4 dan B5 dev seed 1 yang ada di repo.

```bash
HF_HUB_OFFLINE=1 python -m evaluation.run_eval --stage b4 --split dev --seed 1 --limit 10
HF_HUB_OFFLINE=1 python -m evaluation.run_eval --stage b5 --split dev --seed 1 --limit 10
python - <<'EOF'
import json, glob
for stage in ("b4", "b5"):
    runs = sorted(glob.glob(f"runs/{stage}/dev/*_seed1"))
    old, new = runs[0], runs[-1]
    a = [json.loads(l)["label"] for l in open(f"{old}/predictions.jsonl")][:10]
    b = [json.loads(l)["label"] for l in open(f"{new}/predictions.jsonl")]
    print(stage, "sama:", sum(x == y for x, y in zip(a, b)), "dari", len(b), "| lama:", old, "| baru:", new)
EOF
```

Laporkan jumlah yang sama. Hasil 10/10 berarti mesin baru setara dengan mesin lama. Jika ada yang berbeda, jangan diperbaiki sendiri. Laporkan klaim mana yang berbeda. Setelah dilaporkan, hapus kedua folder run baru ini supaya tidak tercampur dengan hasil resmi.

### 10. Jalankan API

```bash
cd ~/bolacek && source .venv/bin/activate
HF_HUB_OFFLINE=1 nohup python -m serving.api --port 8000 > api.log 2>&1 &
sleep 120; curl -s http://127.0.0.1:8000/health
```

`status` harus `ok`, dan `ready_stages` harus berisi `b0` sampai `b6`. Jika `degraded`, baca `api.log`. Penyebab yang paling sering adalah Qdrant belum jalan atau adapter belum disalin.

Uji satu klaim:

```bash
curl -s -X POST http://127.0.0.1:8000/check -H "Content-Type: application/json" \
  -d '{"claim": "Shin Tae-yong adalah pelatih tim nasional Indonesia.", "as_of": "2024-01-01", "stage": "b5"}'
```

Di mesin sebelumnya, klaim ini dijawab `SUPPORTED`.

API dan eksperimen sama-sama memakai ±9,7 GB VRAM, jadi keduanya tidak bisa jalan bersamaan di GPU 16 GB. **Matikan API sebelum menjalankan eksperimen** (`pkill -f "serving.api"`, hanya proses API ini).

### 11. Akses dari laptop

```bash
ssh -N -L 8000:127.0.0.1:8000 <user>@<mesin-gpu>
```

Lalu buka `http://127.0.0.1:8000/` untuk halaman web atau `http://127.0.0.1:8000/docs` untuk dokumentasi API.

## Cara menjalankan eksperimen nanti (hanya atas perintah pemilik)

Run panjang dijalankan di `tmux` supaya tidak putus saat SSH terputus:

```bash
tmux new -s run
cd ~/bolacek && source .venv/bin/activate
for s in 1 2 3; do HF_HUB_OFFLINE=1 python -m evaluation.run_eval --stage <stage> --split dev --seed $s; done
```

Hasil ada di `runs/<stage>/<split>/<waktu>_seed<n>/` (manifest, prediksi, trace). Folder itu disalin ke laptop dengan `scp -r`. Untuk split test, skor dihitung di laptop dengan `python -m evaluation.score_test score`.

## Laporan yang diminta dari agent

1. Commit yang di-clone (langkah 1) dan output pemeriksaan `test_blind.jsonl` (langkah 2).
2. Output `nvidia-smi` dan cek versi library (langkah 3).
3. Hash adapter (langkah 4).
4. Output `verify` dan daftar koleksi (langkah 7).
5. Ringkasan hasil tes (langkah 8).
6. Hasil perbandingan 10 klaim B4 dan B5 (langkah 9).
7. Output `/health` dan `/check` (langkah 10).
8. Alamat dan user SSH yang dipakai untuk terowongan dan `scp`.
