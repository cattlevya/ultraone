# google-one-multiline

Alat bantu tiga tahap berbasis **Google Play Billing 9.1.0** langganan multi-baris (Multi-line Subscription) dan API penggantian tingkat Item (lintas platform: macOS / Linux / Windows).

> **Batasan Keamanan**: Alat ini **hanya menyusun parameter Billing 9.1.0 dan membuka halaman pembayaran Google Play, tidak pernah mengklik beli secara otomatis**. Di setiap tahap, pengguna wajib memeriksa harga, promo, dan tanggal berlaku secara manual, mengonfirmasi langganan secara manual lalu mengetik `y`, barulah skrip memverifikasi pesanan yang cocok dari `library.db` perangkat sebelum melanjutkan.

## Alur Tiga Tahap (Plan A)

| Tahap | Argumen Perintah | Perubahan Langganan | Keterangan |
| :--- | :--- | :--- | :--- |
| Tahap 1 | `initial` | `Penyimpanan dasar + g1.workspace_addon` | Memeriksa otomatis paket penyimpanan dasar yang tersedia untuk akun (kandidat default `g1.30gb` / `g1.100gb` / `g1.200gb` / `g1.2tb`, mendukung SKU kustom), dipilih secara interaktif oleh pengguna lalu membuka halaman pembayaran Google Play gabungan |
| Tahap 2 | `add-ultra` | `Pertahankan penyimpanan dasar + g1.ai.pro` | Menggunakan API penggantian tingkat Item: penyimpanan dasar disetel ke `KEEP_EXISTING (6)`, `g1.workspace_addon` diganti menjadi `g1.ai.pro` (`WITHOUT_PRORATION (3)`) |
| Tahap 3 | `strip-base` | `Hanya pertahankan g1.ai.pro` | Hanya menyertakan `g1.ai.pro` (`KEEP_EXISTING (6)`) di dalam `items`, dan mengecualikan item penyimpanan dasar untuk memicu penghapusan |

## Fitur Utama

- **Tidak mengunci paket penyimpanan dasar**: Tahap 1 menampilkan paket penyimpanan dasar yang tersedia untuk akun saat ini berdasarkan harga bulanan agar dapat dipilih secara interaktif, serta mendukung penentuan langsung melalui `--base-sku` atau input SKU kustom apa pun.
- **Mendukung kelanjutan langsung dari langganan yang ada**: Meski file status lokal belum ada, selama perangkat sudah memiliki langganan gabungan aktif dari Tahap 1 (`penyimpanan dasar + g1.workspace_addon`) atau Tahap 2 (`penyimpanan dasar + g1.ai.pro`), menjalankan `add-ultra` atau `strip-base` secara langsung akan memulihkan status prasyarat otomatis dari perangkat.
- **Verifikasi pesanan yang stabil**: Mengambil dan mem-parsing `library.db` milik Google Play Store secara langsung untuk menghindari timeout callback Purchase Frida atau konflik class loading.
- **Isolasi status multi-akun**: Melalui `--state` (atau alias antarmuka interaktif), `purchaseToken`, `base_sku`, dan riwayat masing-masing akun disimpan dalam file JSON terpisah.
- **Manajemen lingkungan otomatis**: Menemukan `adb` secara otomatis, memeriksa akses root, mengunduh dan menjalankan `frida-server` dengan versi yang cocok dengan host, mengirim `modules/module_910.apk`, serta membersihkan proses Frida secara otomatis saat keluar.

## Persyaratan Lingkungan

- Python 3.9+ (mendukung `python` bawaan atau `uv`)
- `adb` (Android platform-tools, dapat ditentukan melalui variabel lingkungan `ADB_PATH`)
- Perangkat fisik Android atau emulator (seperti MuMu) yang sudah mengaktifkan **ROOT** dan **ADB debugging**
- Perangkat sudah menginstal **Google Play Store** dan **Google One**, sudah login ke akun Google tujuan, dan memiliki metode pembayaran yang tertaut

Instal dependensi:

```bash
pip install -r requirements.txt
# atau menggunakan uv
uv pip install -r requirements.txt
```

## Mulai Cepat

### 1. Pemeriksaan Lingkungan & Perbaikan

```bash
python plan_a_envcheck.py --fix --prefetch-frida-server
```

### 2. Pemeriksaan Baca-Saja Offer yang Tersedia & Langganan Saat Ini

```bash
python multiline_ultra.py --stage inspect
```

### 3. Jalankan Tiga Tahap Lengkap

```bash
# File status default: multiline-ultra-report/plan-a-state.json
python multiline_ultra.py --stage auto

# Untuk multi-akun disarankan menggunakan file status terpisah
python multiline_ultra.py --stage auto --state multiline-ultra-report/acc1.json

# Lewati pemilihan interaktif dan tentukan langsung SKU penyimpanan dasar
python multiline_ultra.py --stage auto --state multiline-ultra-report/acc1.json --base-sku g1.100gb
```

### 4. Eksekusi Bertahap / Lanjutkan dari Titik Terakhir

```bash
python multiline_ultra.py --stage initial    --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage add-ultra  --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage strip-base --state multiline-ultra-report/acc1.json
```

### 5. Antarmuka Interaktif

Jika tidak ingin menyusun path file status secara manual, Anda dapat menggunakan antarmuka interaktif:

```bash
python plan_a_launcher.py --stage menu
```

Untuk langkah operasional terperinci, daftar periksa, dan pemecahan masalah, lihat [PANDUAN.md](./PANDUAN.md).

## Struktur Proyek

```text
.
├── multiline_ultra.py          # Program utama inti (injeksi Frida, konstruksi parameter Billing 9.1.0, state machine, verifikasi pesanan library.db)
├── plan_a_device.py            # Lapisan manajemen perangkat ADB / ROOT / frida-server / Google One
├── plan_a_envcheck.py          # Skrip pemeriksaan lingkungan & perbaikan otomatis
├── plan_a_launcher.py          # Antarmuka CLI interaktif (alias multi-akun, pembersihan, uji mandiri offline)
├── plan_a_menu.py              # Menu interaktif multi-akun versi ringkas
├── modules/
│   └── module_910.apk          # Modul Billing 9.1.0 lokal
├── tests/
│   └── test_multiline_ultra.py # Unit test offline
├── requirements.txt            # Dependensi Python (frida>=16,<17)
├── README.md
└── PANDUAN.md
```

## Verifikasi Offline

Validasi kode dan integritas modul tanpa menghubungkan perangkat:

```bash
python plan_a_launcher.py --stage selftest
```

Setara dengan:

```bash
python -m unittest discover -s tests -v
python -m py_compile multiline_ultra.py plan_a_device.py plan_a_menu.py plan_a_envcheck.py plan_a_launcher.py
python -m zipfile -t modules/module_910.apk
```
