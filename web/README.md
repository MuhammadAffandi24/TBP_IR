# Halaman web BolaCek

React + Vite. Hasil build masuk ke `serving/static/` dan ikut di-push, jadi mesin GPU tidak perlu Node.js.

## Mengubah tampilan

```
cd web
npm ci
npm run dev      # http://localhost:5173, /check dan /health diteruskan ke port 8000
npm run build    # menulis ulang serving/static/
```

## Demo dan Live

| | Demo | Live |
| --- | --- | --- |
| Klaim | 213 klaim dev + test | bebas |
| Jawaban | tersimpan dari `runs/` (seed 1) | model dijalankan di GPU |
| Slider digeser | data berubah, putusan tetap untuk tanggal klaim | data berubah, klaim diperiksa ulang saat slider dilepas |

## Musik

1. Taruh lagu di `web/public/music/` dengan nama `Artis - Judul.mp3`. Urutan putar mengikuti abjad nama file.
2. Jalankan `npm run build`. Daftar lagunya (`list.json`) dibuat otomatis.

Folder lagu tidak ikut di-push karena lagunya berhak cipta. Untuk mesin GPU, upload folder `serving/static/music/` (termasuk `list.json`) secara manual. Tanpa folder itu, pemutar musik tidak tampil.

## Membuat ulang data dan foto

Jalankan dari folder proyek, berurutan, di venv terpisah dari `.venv` proyek. Lakukan hanya jika data, hasil run, atau foto berubah.

```
pip install -r web/tools/requirements.txt
python web/tools/fetch_media.py <folder_unduhan>      # unduh foto berlisensi bebas dari Wikimedia Commons
python web/tools/build_data.py                        # corpus + runs -> web/public/data/ (folder ini dihapus dulu)
python web/tools/process_media.py <folder_unduhan>    # potong latar, tulis web/public/media/ dan media.json
cd web && npm run build
```

Corpus terkunci tidak diubah. Foto baru wajib punya sumber, pembuat, dan lisensi di `media_sources.json`.
