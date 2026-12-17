# Toko Alat Tulis Kampus

Proyek MKU321419 — Universitas Nurul Jadid  
Reza Pahlefi (2421400073) dan Mohammad Ilham Ashari (2421400063)

Satu gateway meneruskan request ke tiga proses HTTP. Katalog menyimpan nama dan harga produk, Pesanan menyimpan transaksi beserta harga saat dipesan, dan Pembayaran mencatat nominal serta status pembayaran simulasi.

## Menjalankan di Windows

Siapkan Python 3.12 dan curl. Ekstrak seluruh ZIP. Buka folder yang berisi file README.md dan run.py di VS Code, lalu buka Terminal → New Terminal (PowerShell). Jalankan perintah berikut satu per satu.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Tunggu tulisan **Siap. Dasbor**. Biarkan terminal ini terbuka. Instalasi paket memerlukan internet. Setelah semua paket terpasang, demo berjalan lokal.

Buka terminal kedua pada folder yang sama. Jalankan:

```powershell
.\.venv\Scripts\python.exe uji.py
```

Output yang dicari ialah delapan baris harapan/aktual dan **8/8 lulus**. Hasil terbaru tersimpan di `bukti/hasil-uji.json`. Setiap pengulangan membuat data uji baru. Skrip mengambil ID dari respons, sehingga aman diulang dalam basis data demo yang sama. Hentikan server dengan Ctrl+C pada terminal pertama.

## Menjalankan di Linux atau macOS

Gunakan Python 3.12 dan curl. Dari folder proyek:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

Pada terminal kedua jalankan `.venv/bin/python uji.py`.

## Cara mendemonstrasikan hasil

1. Buka `http://127.0.0.1:8000/dashboard` setelah menjalankan pengujian. Pada pemakaian pertama, dasbor mencatat delapan request, empat respons 2xx, empat respons 4xx dan nol respons 5xx. Latensi ditampilkan dalam ms dan bergantung pada komputer.
2. Pilih **POST /pembayaran · 201**, klik **Tampilkan**. Baca tabel dari gateway ke pembayaran lalu ke pesanan. Ketiganya memakai satu trace ID. Pilih **POST /pesanan · 201** untuk menunjukkan jalur menuju Katalog Produk.
3. Buka `bukti/hasil-uji.json` untuk menunjukkan isi respons, termasuk dua penyebab 401 yang berbeda. File `bukti/dasbor.html` menyimpan tampilan hasil eksekusi yang disertakan dan dapat dibuka tanpa server. File JSON metrik dan trace merupakan arsip eksekusi tersebut. Untuk melihat pengukuran terbaru, gunakan dasbor atau URL `/telemetri`.
4. Kontrak `openapi.yaml` memakai OpenAPI 3.0.3 dan memuat skema JSON, contoh body, keamanan, serta kode respons untuk 15 operasi. File ini juga bisa diimpor ke Postman. Di Postman pilih Environment/base URL lokal sesuai server pada kontrak. Untuk operasi terproteksi pilih Bearer Token, lalu tempel token yang dihasilkan oleh perintah di bawah.
5. Untuk mencoba satu request terproteksi secara manual dari PowerShell:

```powershell
$token = .\.venv\Scripts\python.exe token_demo.py
curl.exe -i -H "Authorization: Bearer $token" http://127.0.0.1:8000/pesanan
```

Untuk menghasilkan token kedaluwarsa gunakan `.\.venv\Scripts\python.exe token_demo.py --expired`. Kunci dibuat saat server pertama menyala. Gunakan token hanya di mesin demo. Gateway dan service mendengarkan pada localhost; port internal 8101–8103 memerlukan kunci antarservice. Seluruh request klien dikirim ke port 8000.

## Alur bisnis dan keputusan desain

Satu pesanan berisi satu jenis produk dan kuantitas. Harga transaksi disalin dari katalog ketika pesanan dibuat. Setiap pesanan memiliki maksimal satu pembayaran. Nominal pembayaran berasal dari total pesanan milik pengguna yang sedang masuk. Status awal pembayaran adalah `menunggu`. Dalam simulasi, pemilik dapat memperbarui status; tidak ada pemrosesan uang atau konfirmasi bank. Katalog dibuka untuk keperluan uji tugas. Pesanan dan Pembayaran memverifikasi JWT sebelum menjalankan operasi bisnis.

## Peta file

| File | Kegunaan |
|---|---|
| run.py, requirements.txt | Menyalakan empat proses dan memasang dependensi |
| gateway.py, dashboard.html | Routing, dasbor, dan pembacaan metrik |
| services.py | Implementasi tiga service dan model data |
| common.py | Koneksi SQLite, verifikasi JWT, panggilan HTTP, pencatatan span |
| token_demo.py, uji.py | Token lokal dan delapan pengujian dengan curl |
| openapi.yaml | Kontrak yang dibaca manusia dan aplikasi |
| bukti/ | Respons aktual, metrik, trace, dan salinan dasbor |

## Pengumpulan ke LMS UNUJA

Buat repositori kelompok di GitHub atau GitLab. Unggah isi folder ini, termasuk `openapi.yaml`, `bukti/`, dan `.gitignore`. Folder lokal `.venv/`, `.runtime/`, dan `__pycache__/` tidak perlu diunggah. Kunci JWT berada di dalam `.runtime/`. Pastikan dosen memiliki akses baca. Kumpulkan **PDF laporan dan URL repositori** melalui LMS UNUJA. Bila panduan tugas di kelas menetapkan nama file, sesuaikan nama sebelum mengunggah.
