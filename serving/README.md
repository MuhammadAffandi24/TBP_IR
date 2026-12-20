# API BolaCek

Melayani UI dan demo. Kode B yang dipakai sama dengan `evaluation/run_eval.py`, tetapi angka laporan tetap diambil dari `evaluation/run_eval.py`.

| Endpoint | Guna |
| --- | --- |
| `GET /health` | Status API dan model |
| `GET /stages` | B yang sudah tersedia |
| `POST /check` | Cek satu klaim dengan satu B |
| `POST /compare` | Cek klaim yang sama dengan beberapa B |
| `GET /traces/{request_id}` | Versi prompt dan output mentah satu permintaan |
| `GET /results/{dev atau test}` | Ringkasan eksperimen dari `runs/` |

## Menjalankan

Di mesin GPU, dari folder proyek:

```
uv pip install --python .venv/bin/python -r serving/requirements.txt   # atau pip biasa
HF_HUB_OFFLINE=1 python -m serving.api
```

Dari laptop lain, buka terowongan SSH, lalu akses `http://127.0.0.1:8000/docs`:

```
ssh -N -L 8000:127.0.0.1:8000 root@<alamat-mesin-gpu>
```

Contoh:

```
curl -X POST http://127.0.0.1:8000/check -H "Content-Type: application/json" \
  -d '{"claim": "Shin Tae-yong adalah pelatih tim nasional Indonesia.", "as_of": "2024-01-01", "stage": "b1"}'
```

## Perilaku

- Model dimuat sekali dan klaim diproses satu per satu. Permintaan lain mengantre paling lama 120 detik.
- Jika model gagal, API memakai jawaban tersimpan untuk permintaan yang persis sama (`from_cache: true`). Jika tidak ada, jawabannya 503.
- Semua permintaan dicatat di `logs/api_traces.jsonl` (tidak ikut di-push).
- API tidak punya login, jadi hanya mendengarkan `127.0.0.1`. Jangan dibuka ke internet.
- B baru otomatis tersedia setelah didaftarkan di `pipeline/registry.py`.
