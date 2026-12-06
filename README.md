# OUTSTEP - Find Your Way. Move Your Way.

Website rekomendasi rute jalan, jogging, dan lari di sekitar President University, berdasarkan profil user dan target kalori.

## Cara menjalankan (Windows)

1. Ekstrak zip ke folder dengan nama sederhana (misalnya `D:\outstep`), lalu buka foldernya di VS Code (folder yang langsung berisi `app.py`).
2. Buka terminal (Terminal > New Terminal), lalu jalankan:
   ```
   py -m pip install -r requirements.txt
   py app.py
   ```
3. Buka http://127.0.0.1:5000 di browser. Berhenti dengan Ctrl + C.

Model kalori sudah dilatih (`model/kalori_model.pkl`). Kalau mau melatih ulang: `py train_model.py`.

## Struktur folder

```
outstep/
├── app.py            program utama website
├── train_model.py    melatih model kalori dari data/calories.csv
├── model_utils.py    kelas model (dibuat otomatis oleh train_model.py)
├── requirements.txt  daftar library
├── data/
│   ├── rute.csv      15 rute (1 sampai 8 km) dari President University
│   ├── calories.csv  data latih model kalori (15.000 baris)
│   └── jalur/        file GPX per rute (1.gpx, 2.gpx, ...) untuk peta
├── model/            kalori_model.pkl (hasil latihan)
├── templates/        halaman HTML (form, hasil, detail)
└── static/style.css  tampilan
```

## Di mana AI-nya

Satu bagian: **model prediksi kalori** (regresi linear).

- `train_model.py` melatih model dari `calories.csv`. Model memprediksi **kalori per menit** dari jenis kelamin, umur, tinggi, dan berat, lalu dikali durasi dan disesuaikan dengan MET aktivitas.
- `app.py` (fungsi `hitung_rute`) memakai model itu untuk menghitung kalori tiap rute.
- Yang bukan AI: rumus MET (pembanding), urutan rekomendasi (aturan sortir), dan pembacaan rute.

## Peta (halaman detail rute)

- Titik mulai semua rute adalah **President University**: `KAMPUS` di bagian atas `app.py` (lat -6.2850, lon 107.1706, dari Wikipedia). Kalau pin kurang pas, ubah dua angka itu (cari kampus di openstreetmap.org, klik kanan, "Show address" untuk melihat koordinatnya).
- **Paling mudah:** buka `http://127.0.0.1:5000/atur-jalur` (atau link "Atur jalur peta" di bawah halaman), klik titik akhir rute terpanjang di peta, lalu tekan Simpan jalur. Jalur dari kampus dibuat otomatis lewat layanan rute OpenStreetMap (butuh internet) dan disimpan sebagai `data/jalur/jalur_utama.gpx`. Jalur yang dihasilkan adalah rute jalan kaki terpendek, jadi bisa berbeda dari jalan yang kalian ukur. Cocokkan panjangnya dengan jarak di `rute.csv`.
- **Cara manual:** semua rute di `rute.csv` berada di satu jalan yang sama (dari kampus makin jauh). Cukup buat **satu file** `data/jalur/jalur_utama.gpx` di gpx.studio: mulai dari kampus, ikuti jalan sampai sekitar 4 km. Setiap rute bolak-balik otomatis dipotong sesuai `jarak_diukur_km`, sehingga peta menampilkan titik mulai (kampus), garis jalur, dan titik balik (penanda kuning).
- Kalau satu rute punya jalur sendiri, simpan sebagai `data/jalur/<id>.gpx` (dipakai lebih dulu daripada jalur utama).
- Program otomatis membalik jalur kalau ujung akhirnya yang dekat kampus, dan menampilkan peringatan kalau awal jalur lebih dari 300 m dari kampus atau jalur utama lebih pendek dari jarak rute.
- Tanpa file GPX, peta hanya menampilkan pin kampus.

## Isi data rute

`data/rute.csv` kolomnya: `id, nama_rute, tipe (Bolak-balik atau Loop), jarak_diukur_km, aktivitas (pisahkan dengan titik koma), catatan`. Bolak-balik: isi jarak SEKALI JALAN (program mengali 2). Jangan pakai tanda koma di `nama_rute` dan `catatan`. Kalau `data/rute.xlsx` (sheet bernama Rute, kolom sama) ada, file itu dipakai lebih dulu.

## Batasan yang perlu ditulis di laporan

- `calories.csv` adalah dataset Calories Burnt (15.000 baris). Durasinya hanya 1 sampai 30 menit, sedangkan rute bisa sampai 60 menit atau lebih. Untuk rute yang lebih lama, hasilnya ekstrapolasi.
- R2 untuk total kalori sekitar 0,85, tapi sebagian besar karena durasi. Profil saja (gender, umur, tinggi, berat) hanya menjelaskan sekitar 17 persen variasi kalori per menit.
- Dataset tidak punya kolom jenis aktivitas, dan heart rate serta body temp tidak dipakai karena belum tersedia saat user memilih rute. Karena itu hasil model disesuaikan dengan MET aktivitas (`SESUAIKAN_AKTIVITAS` di `app.py`). Nilai MET dan kecepatan adalah asumsi yang perlu diverifikasi ke Compendium of Physical Activities.
- Koordinat kampus berasal dari Wikipedia (dibulatkan), akurasinya sekitar puluhan sampai ratusan meter.
- Atribusi peta: (c) OpenStreetMap contributors (ODbL).
