# Sistem Pakar Diagnosis Kerusakan Printer Berbasis Web (Forward Chaining)

Aplikasi web untuk mendiagnosis kemungkinan kerusakan printer dari gejala yang dipilih pengguna. Penalaran memakai metode **Forward Chaining**: gejala menjadi fakta awal, aturan IF-THEN dicocokkan berulang kali, dan aturan yang seluruh premisnya terpenuhi diaktifkan sampai tidak ada fakta baru yang dapat diturunkan. Dibangun dengan **Python** dan **Streamlit**.

> Hasil diagnosis adalah **indikasi awal**, bukan pengganti pemeriksaan teknisi. Aturan pada prototipe ini disusun dari pengetahuan umum tentang printer dan **belum divalidasi oleh teknisi atau pakar**.

## Fitur

| Halaman | Fungsi |
| --- | --- |
| Dashboard | Judul, deskripsi, kartu statistik (gejala, aturan, jenis kerusakan, skenario uji), cara penggunaan |
| Mulai Diagnosis | Form gejala per kelompok, penghitung gejala terpilih, validasi minimal satu gejala |
| Proses Diagnosis | Jejak inferensi: fakta awal, setiap iterasi, status tiap aturan, fakta baru, fakta akhir |
| Hasil Diagnosis | Kemungkinan utama, gejala yang cocok, aturan aktif, saran pemeriksaan, kemungkinan lain, unduh ringkasan |
| Basis Pengetahuan | Tabel gejala, aturan produksi, dan jenis kerusakan |
| Pengujian Sistem | 8 skenario yang dapat dijalankan langsung, dibandingkan dengan hasil yang diharapkan |
| Tentang Aplikasi | Penjelasan Forward Chaining dan cara kerja aplikasi |

Jika tidak ada aturan yang cocok, aplikasi menampilkan pesan bahwa sistem belum dapat menentukan kemungkinan kerusakan.

## Metode: Forward Chaining

1. Gejala yang dipilih pengguna menjadi **fakta awal**.
2. Pada setiap iterasi, semua aturan yang belum aktif diperiksa terhadap fakta yang ada di awal iterasi.
3. Aturan **aktif** jika seluruh premisnya (dihubungkan DAN) ada di fakta.
4. Kesimpulan aturan aktif ditambahkan sebagai **fakta baru** di akhir iterasi, sehingga bisa dipakai aturan lain pada iterasi berikutnya (rantai penalaran).
5. Proses berhenti jika satu iterasi penuh tidak mengaktifkan aturan apa pun.
6. Kemungkinan kerusakan diurutkan menurut **jumlah aturan pendukung** (termasuk aturan yang menurunkan fakta antara). Jumlah ini bukan peluang atau akurasi. Jika dukungannya sama, semua ditampilkan sebagai setara.

Contoh rantai: G04 dan G12 mengaktifkan R09 (menurunkan fakta antara H1) pada iterasi 1, lalu H1 mengaktifkan R10 (menyimpulkan K5) pada iterasi 2.

## Basis pengetahuan

**Gejala (12)**

| Kode | Gejala | Kode | Gejala |
| --- | --- | --- | --- |
| G01 | Printer tidak menyala | G07 | Printer menarik kertas lebih dari satu |
| G02 | Kertas tersangkut | G08 | Hasil cetak buram |
| G03 | Hasil cetak bergaris | G09 | Tinta tidak keluar |
| G04 | Printer tidak terdeteksi komputer | G10 | Printer mengeluarkan pesan error |
| G05 | Hasil cetak kosong | G11 | Printer tidak menarik kertas |
| G06 | Lampu indikator berkedip | G12 | Dokumen tertahan di antrean cetak |

**Jenis kerusakan (5):** K1 catu daya, K2 jalur kertas atau roller, K3 kepala cetak tersumbat, K4 cartridge atau tinta, K5 koneksi atau driver.

**Aturan produksi (10)**

| Aturan | JIKA | MAKA |
| --- | --- | --- |
| R01 | G01 | K1 |
| R02 | G02 DAN G06 | K2 |
| R03 | G07 | K2 |
| R04 | G11 DAN G10 | K2 |
| R05 | G03 DAN G08 | K3 |
| R06 | G03 DAN G09 | K3 |
| R07 | G05 DAN G09 | K4 |
| R08 | G06 DAN G09 | K4 |
| R09 | G04 DAN G12 | H1 (fakta antara: komputer tidak dapat berkomunikasi dengan printer) |
| R10 | H1 | K5 |

## Struktur file

```
sistem_pakar_printer/
├── app.py                  # basis pengetahuan, mesin inferensi, skenario uji, antarmuka
├── requirements.txt        # dependensi
├── README.md               # dokumen ini
├── .gitignore              # mengabaikan .venv, __pycache__, dll.
└── .streamlit/
    └── config.toml         # tema warna (opsional)
```

Isi `app.py` dibagi menjadi empat bagian bertanda komentar: (1) basis pengetahuan `GEJALA`, `FAKTA_ANTARA`, `KERUSAKAN`, `ATURAN`; (2) mesin inferensi `forward_chain()`; (3) skenario pengujian `SKENARIO`; (4) antarmuka, satu fungsi per halaman.

## Instalasi dan menjalankan

Syarat: **Python 3.10 atau lebih baru** (diuji pada 3.12) dan pip.

### Dengan terminal

```bash
cd sistem_pakar_printer

# 1. Buat lingkungan virtual (disarankan)
python -m venv .venv

# 2. Aktifkan
#    Windows (PowerShell): .venv\Scripts\Activate.ps1
#    Windows (CMD)       : .venv\Scripts\activate.bat
#    macOS / Linux       : source .venv/bin/activate

# 3. Pasang dependensi
pip install -r requirements.txt

# 4. Jalankan aplikasi
streamlit run app.py
```

Aplikasi terbuka otomatis di browser pada `http://localhost:8501`. Hentikan dengan `Ctrl + C` di terminal. Jika PowerShell menolak mengaktifkan lingkungan virtual, jalankan `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` sekali, atau pakai CMD.

### Dengan VS Code

1. Ekstrak ZIP, lalu **File > Open Folder** dan pilih folder `sistem_pakar_printer`.
2. Buka terminal: **Terminal > New Terminal**.
3. Jalankan langkah 1 sampai 4 di atas. Jika VS Code menawarkan memakai lingkungan virtual baru, pilih **Yes**.
4. Jika interpreter belum benar: `Ctrl + Shift + P`, ketik **Python: Select Interpreter**, lalu pilih yang berada di `.venv`.

## Pengujian

Buka halaman **Pengujian Sistem** lalu klik **Jalankan semua skenario**. Hasil yang diharapkan (kesimpulan, aturan aktif, dan kemungkinan utama) ditulis manual dari aturan, bukan dihitung oleh mesin inferensi.

| Skenario | Gejala | Hasil yang diharapkan |
| --- | --- | --- |
| S1 | G01 | K1 lewat R01 |
| S2 | G02, G06 | K2 lewat R02 |
| S3 | G07 | K2 lewat R03 |
| S4 | G03, G08 | K3 lewat R05 |
| S5 | G05, G09 | K4 lewat R07 |
| S6 | G04, G12 | K5 lewat R09 dan R10 (3 iterasi, rantai) |
| S7 | G09 | Belum dapat ditentukan |
| S8 | G03, G05, G08, G09 | K3 (R05, R06) dan K4 (R07), utama K3 |

Ini pengujian fungsional atas konsistensi mesin inferensi dengan aturan, bukan ukuran akurasi diagnosis di dunia nyata.

## Batasan

- Aturan belum divalidasi teknisi atau pakar dan belum bersumber dari buku panduan produsen tertentu.
- Tidak ada nilai kepastian. Hasil berupa kemungkinan menurut aturan yang aktif.
- Gejala tunggal tertentu (misalnya hanya G09) belum cukup untuk mengaktifkan aturan.
- Aplikasi tidak menyimpan riwayat diagnosis.
- Jenis printer (inkjet, laser, thermal) tidak dibedakan.

## Mengembangkan sendiri

Semua pengetahuan ada di `app.py` bagian 1. Untuk menambah gejala, tambahkan `Symptom(...)` pada `GEJALA`. Untuk menambah aturan, tambahkan `Rule(...)` pada `ATURAN` (premis dan kesimpulan harus sudah terdaftar). Fungsi `validate_knowledge_base()` berjalan saat aplikasi dimuat dan akan menghentikan aplikasi dengan pesan jelas jika ada aturan yang merujuk ke kode yang tidak ada. Setelah menambah aturan, tambahkan skenario baru pada `SKENARIO` agar tercakup di halaman pengujian.

## Status verifikasi

Diuji pada Python 3.12 (Linux) dengan Streamlit 1.67.0 dan Pandas 3.0.6, lalu diulang dari ZIP pada lingkungan virtual bersih yang dipasang dari `requirements.txt` (Streamlit 1.67.0, Pandas 3.1.1):
- Mesin inferensi dibandingkan dengan implementasi pembanding independen pada seluruh 4.096 kombinasi gejala, tanpa selisih.
- Delapan skenario pengujian sesuai harapan.
- Semua halaman dan alur utama dijalankan lewat pengujian otomatis Streamlit (`streamlit.testing`) tanpa error, dan tampilan diperiksa di browser Chromium pada lebar desktop dan ponsel.

Belum diuji: Streamlit 1.32 (batas bawah di `requirements.txt`, nilainya perkiraan), Windows dan macOS, serta peramban selain Chromium. Aturan belum divalidasi pakar.
