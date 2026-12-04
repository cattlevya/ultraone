# Panduan Penggunaan

Dokumen ini menjelaskan cara menjalankan alat ini melalui baris perintah macOS / Linux / Windows untuk melakukan pemeriksaan lingkungan, pemeriksaan baca-saja, pemesanan tiga tahap, pelanjutan bertahap, serta pemecahan masalah umum.

> Jika menggunakan `uv` untuk mengelola lingkungan virtual, ganti semua perintah `python` di bawah ini dengan `uv run python`.

---

## 1. Persiapan Lingkungan

Sebelum memulai, pastikan syarat berikut terpenuhi:

1. **Sisi Komputer**:
   - Python 3.9+
   - Dependensi sudah terinstal: `pip install -r requirements.txt` (memerlukan `frida` 16.x)
   - `adb` sudah terinstal dan masuk ke `PATH` (atau atur variabel lingkungan `ADB_PATH` agar mengarah ke berkas eksekusi `adb`)
2. **Sisi Perangkat / Emulator**:
   - **Akses ROOT** dan **ADB debugging** sudah diaktifkan
   - **Google Play Store** (`com.android.vending`) dan **Google One** (`com.google.android.apps.subscriptions.red`) sudah terinstal
   - Sudah login ke akun Google tujuan dan menautkan metode pembayaran yang aktif

### Pemeriksaan Lingkungan Saat Pertama Kali Dijalankan

```bash
python plan_a_envcheck.py --fix --prefetch-frida-server
```

Skrip pemeriksaan lingkungan akan memeriksa secara berurutan Python, Frida 16.x, ADB, koneksi perangkat, akses ROOT, Google Play Store, Google One, serta integritas `modules/module_910.apk`, lalu otomatis mengunduh dan mengirim versi `frida-server` yang sesuai dengan arsitektur CPU perangkat ke `/data/local/tmp/`.

---

## 2. Pemeriksaan Baca-Saja (Disarankan Setiap Kali Ganti Akun)

Sebelum memesan, periksa terlebih dahulu Offer yang terlihat oleh akun saat ini serta langganan yang ada (tanpa membuka halaman pembayaran Google Play dan tanpa melakukan tindakan apa pun):

```bash
python multiline_ultra.py --stage inspect
```

Skrip akan memeriksa produk berikut:
- Kandidat penyimpanan dasar default: `g1.30gb`, `g1.100gb`, `g1.200gb`, `g1.2tb`
- Item tambahan: `g1.workspace_addon` (Gmail Add On)
- Paket target: `g1.ai.pro` (AI Ultra)

Jika daftar Offer dan status langganan dapat ditampilkan dengan normal, artinya jalur perangkat, ROOT, Frida, dan Billing 9.1.0 semuanya berjalan lancar.

---

## 3. Menjalankan Alur Pemesanan

### Cara A: Baris Perintah Langsung (Disarankan)

#### Tiga Tahap Lengkap (Cocok untuk akun yang belum memiliki langganan Google One)

```bash
python multiline_ultra.py --stage auto --state multiline-ultra-report/acc1.json
```

Alur eksekusi:
1. **`initial`**: Memeriksa paket penyimpanan dasar yang tersedia untuk akun saat ini (diurutkan dari harga bulanan termurah ke termahal). Masukkan nomor pilihan di terminal (tekan Enter langsung untuk memilih item ke-1 termurah, atau masukkan SKU kustom lainnya, ketik `q` untuk batal). Setelah itu membuka halaman pembayaran Google Play untuk `paket penyimpanan dasar terpilih + g1.workspace_addon`.
2. **`add-ultra`**: Otomatis memakai paket penyimpanan dasar yang tercatat di Tahap 1 (disetel ke `KEEP_EXISTING`), mengganti `g1.workspace_addon` menjadi `g1.ai.pro` (`WITHOUT_PRORATION`), lalu membuka halaman pembayaran Google Play.
3. **`strip-base`**: Mempertahankan `g1.ai.pro` (`KEEP_EXISTING`), menghapus paket penyimpanan dasar yang dibeli pada Tahap 1, lalu membuka halaman pembayaran Google Play.

Jika ingin melewati pemilihan interaktif di Tahap 1 dan menentukan paket dasar secara langsung:

```bash
python multiline_ultra.py --stage auto --state multiline-ultra-report/acc1.json --base-sku g1.100gb
```

#### Eksekusi Bertahap / Lanjutkan dari Titik Terakhir

```bash
# Tahap 1: Penyimpanan dasar + Gmail Add On
python multiline_ultra.py --stage add-ultra --state multiline-ultra-report/acc1.json

# Tahap 2: Pertahankan penyimpanan dasar, ganti Gmail menjadi Ultra
python multiline_ultra.py --stage add-ultra --state multiline-ultra-report/acc1.json

# Tahap 3: Hapus penyimpanan dasar, sisakan Ultra saja
python multiline_ultra.py --stage strip-base --state multiline-ultra-report/acc1.json
```

#### Mulai Langsung dari Tahap 2 atau Tahap 3 Jika Akun Sudah Memiliki Langganan Gabungan

Meskipun file status lokal belum tersedia, selama perangkat sudah memiliki langganan gabungan prasyarat yang aktif, Anda dapat langsung menjalankan tahap yang sesuai:
- Perangkat sudah memiliki `{penyimpanan dasar, g1.workspace_addon}` → langsung jalankan `--stage add-ultra`, skrip akan memulihkan `purchaseToken` dan paket dasar secara otomatis dari `library.db` perangkat.
- Perangkat sudah memiliki `{penyimpanan dasar, g1.ai.pro}` → langsung jalankan `--stage strip-base`, skrip juga akan memulihkan status prasyarat secara otomatis; jika sebelumnya sudah pernah menjalankan `strip-base` namun paket dasar masih ada, Anda juga dapat menjalankan ulang `strip-base` secara langsung.

### Cara B: Antarmuka Interaktif

```bash
# Buka menu utama interaktif
python plan_a_launcher.py --stage menu

# Atau jalankan langsung tahap antarmuka tertentu (akan dipandu memasukkan alias akun)
python plan_a_launcher.py --stage envcheck
python plan_a_launcher.py --stage inspect
python plan_a_launcher.py --stage auto
python plan_a_launcher.py --stage initial
python plan_a_launcher.py --stage add-ultra
python plan_a_launcher.py --stage strip-base
python plan_a_launcher.py --stage selftest
python plan_a_launcher.py --stage cleanup
```

---

## 4. Manajemen Multi-Akun dan File Status

- Setiap akun Google harus menggunakan file `--state` (atau alias antarmuka) yang terpisah, misalnya:
  - `multiline-ultra-report/acc1.json`
  - `multiline-ultra-report/acc2.json`
- Tahap 1 → 2 → 3 untuk akun yang sama wajib menggunakan file status (atau alias) yang sama.
- **Jangan** menggabungkan `purchaseToken` dari akun yang berbeda secara manual atau mencampur file status.
- Direktori `multiline-ultra-report/` sudah diabaikan oleh `.gitignore` sehingga tidak ikut ter-commit bersama kode.

---

## 5. Poin Pemeriksaan Manual di Setiap Tahap

Skrip **tidak pernah mengklik berlangganan secara otomatis**. Setiap kali halaman pembayaran Google Play terbuka, periksa secara manual lalu klik berlangganan secara manual. Setelah selesai, kembali ke terminal dan ketik `y` untuk verifikasi pesanan (input selain itu akan langsung menghentikan proses):

- **Tahap 1 (`initial`)**: Periksa total bayar hari ini, ketentuan promo, dan total harga perpanjangan berikutnya untuk paket penyimpanan dasar yang dipilih serta Gmail Add On.
- **Tahap 2 (`add-ultra`)**: Periksa bahwa penyimpanan dasar tetap dipertahankan, Gmail Add On diganti menjadi `g1.ai.pro`, tanggal berlaku, total bayar hari ini, tanggal penagihan gabungan pertama, serta total harga berikutnya.
- **Tahap 3 (`strip-base`)**: Periksa bahwa penyimpanan dasar dihapus dan akhirnya hanya menyisakan `g1.ai.pro`, total bayar hari ini, harga berikutnya, dan tanggal berlaku.
- **Konfirmasi Akhir**: Buka **Google Play Store → Pembayaran dan langganan → Langganan**, pastikan **jumlah pembayaran berikutnya hanya mencakup Ultra** (dalam siklus penagihan berjalan mungkin masih menampilkan paket gabungan, yang menjadi acuan adalah penyimpanan dasar tidak diperpanjang lagi saat jatuh tempo), serta periksa status keanggotaan di `one.google.com`.

> Harga, mata uang, dan tanggal penagihan mengacu pada tampilan aktual akun di halaman pembayaran Google Play; skrip tidak melakukan hardcode nominal apa pun.

---

## 6. Pembersihan dan Uji Mandiri Offline

### Membersihkan Sisa Proses Frida dan Cache Lokal

Jika skrip sebelumnya dihentikan paksa atau muncul error `frida-server gagal dijalankan`, jalankan pembersihan terlebih dahulu (tidak akan menghapus file status akun):

```bash
python plan_a_launcher.py --stage cleanup
```

### Uji Mandiri Offline (Tanpa Menghubungkan Perangkat)

Memvalidasi unit test, kompilasi sintaks Python, dan integritas `modules/module_910.apk`:

```bash
python plan_a_launcher.py --stage selftest
```

---

## 7. Pemecahan Masalah Error Umum

| Gejala / Error | Kemungkinan Penyebab | Cara Mengatasi |
| :--- | :--- | :--- |
| `adb tidak ditemukan` | platform-tools belum terinstal atau tidak ada di `PATH` | Instal `adb` dan tambahkan ke `PATH`, atau tentukan melalui `ADB_PATH=/path/to/adb` |
| `Perangkat tidak terdeteksi` | Emulator belum berjalan atau ADB debugging belum aktif | Jalankan perangkat/emulator dan aktifkan ADB debugging, atau jalankan `adb connect <ip:port>` secara manual |
| `Perangkat tidak memiliki akses root` | ROOT belum diaktifkan di perangkat/emulator | Aktifkan ROOT di pengaturan emulator lalu mulai ulang emulator |
| `frida-server gagal dijalankan` | Versi Frida berbeda dengan versi di perangkat, atau proses lama masih memakai port 27042 | Jalankan `python plan_a_launcher.py --stage cleanup` dulu, lalu jalankan `python plan_a_envcheck.py --fix --prefetch-frida-server` |
| `Timeout menunggu event Frida: ready` | Google One dihentikan sistem atau layanan Play belum siap | Buka Google Play Store dan Google One secara manual satu kali di perangkat, lalu jalankan ulang `inspect` |
| `Status tidak cocok dengan ...` | Salah memilih file `--state`, atau tahap sebelumnya belum selesai | Pastikan menggunakan file `--state` yang sama dengan tahap sebelumnya; jika ingin memulihkan dari langganan perangkat yang sudah ada, gunakan path file status kosong yang baru |
| `Tidak ditemukan pesanan baru yang cocok sepenuhnya dengan produk tahap ini` | Pembelian di halaman pembayaran Google Play belum selesai, atau sinkronisasi pesanan tertunda | Periksa status pesanan di halaman Langganan Google Play lalu ulangi tahap saat ini |
