#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Antarmuka interaktif Bahasa Indonesia Plan A.

Menyediakan panduan berbahasa Indonesia, manajemen alias akun, penjadwalan tiap tahap, pemeriksaan lingkungan, uji mandiri offline, dan pembersihan Frida secara terpadu.

Penggunaan:
  python plan_a_launcher.py --stage menu
  python plan_a_launcher.py --stage envcheck
  python plan_a_launcher.py --stage inspect | auto | initial | add-ultra | strip-base
  python plan_a_launcher.py --stage selftest
  python plan_a_launcher.py --stage cleanup
  python plan_a_launcher.py --stage docs
"""

import argparse
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPORT = BASE / "multiline-ultra-report"
MAIN = BASE / "multiline_ultra.py"
MENU = BASE / "plan_a_menu.py"
ENVCHECK = BASE / "plan_a_envcheck.py"
MODULE_APK = BASE / "modules" / "module_910.apk"
GUIDE = BASE / "PANDUAN.md"

ALIAS_RULE = r"[A-Za-z0-9_-]+"
DEFAULT_ALIAS = "acc1"


def console():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def rule(char="=", width=64):
    print(char * width)


def banner(title, lines=()):
    rule()
    print("  " + title)
    if lines:
        rule("-", 64)
        for line in lines:
            print("  " + line)
    rule()


def existing_states():
    if not REPORT.is_dir():
        return []
    return sorted(path.name for path in REPORT.glob("*.json"))


def run_py(args):
    # Subproses menulis ke stdout-nya sendiri; flush buffer proses ini dulu agar urutan output tetap rapi
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except (AttributeError, ValueError):
        pass
    rc = subprocess.call([sys.executable] + [str(item) for item in args], cwd=str(BASE))
    try:
        sys.stdout.flush()
    except (AttributeError, ValueError):
        pass
    return rc


def ask_alias(require_existing=False):
    """Alias = kode pendek untuk akun Google, hanya digunakan untuk membedakan file status."""
    print("  Apa itu alias: kode pendek untuk akun Google ini, hanya untuk membedakan file status.")
    print("    Contoh: acc1, acc2, work-01 — hanya boleh huruf, angka, garis bawah, tanda hubung.")
    print("    Untuk melanjutkan akun yang sama, gunakan alias yang sama; ganti akun gunakan alias baru.")
    print("    Tekan Enter langsung = gunakan alias default %s." % DEFAULT_ALIAS)
    names = existing_states()
    if names:
        print("  File status yang sudah ada: %s" % ", ".join(names))
    else:
        print("  Belum ada file status apa pun (direktori ini belum pernah menjalankan tahap pemesanan).")
    print()

    for _ in range(3):
        try:
            answer = input("Masukkan alias: ").strip()
        except EOFError:
            answer = ""
        if not answer:
            answer = DEFAULT_ALIAS
            print("  (Enter -> menggunakan alias default %s)" % answer)
        if re.fullmatch(ALIAS_RULE, answer):
            state = REPORT / (answer + ".json")
            if require_existing and not state.is_file():
                print("  [X] %s tidak ditemukan; alias ini belum menyelesaikan tahap sebelumnya, atau salah ketik." % state.name)
                print("      Harap selesaikan tahap sebelumnya dulu, atau gunakan kembali alias dari tahap sebelumnya.")
                return ""
            return answer
        print("  [!] Alias hanya boleh berisi huruf, angka, garis bawah, tanda hubung, dan tidak boleh kosong. Silakan masukkan lagi.")
    print("  [X] Terlalu banyak kesalahan input, keluar.")
    return ""


# --------------------------------------------------------------------------- Daftar Tahap

def stage_envcheck():
    banner("01 Pemeriksaan Lingkungan & Perbaikan", [
        "Memeriksa Python / frida / adb / perangkat / ROOT / Google Play Store / Google One / modul Billing",
        "Yang bisa diperbaiki otomatis akan langsung diperbaiki: versi frida, ADB_PATH, unduh awal frida-server, direktori status",
    ])
    rc = run_py([ENVCHECK, "--fix", "--prefetch-frida-server"])
    print()
    if rc == 0:
        print("  [OK] Lingkungan siap. Langkah berikutnya: jalankan 02 pemeriksaan baca-saja untuk memastikan Offer dan langganan terbaca.")
    else:
        print("  [!] Masih ada item yang belum lolos. Ikuti petunjuk pada tiap baris [X] di atas, lalu jalankan ulang file ini.")
    return rc


def stage_selftest():
    banner("07 Uji Mandiri Offline (tanpa menyentuh ponsel)", [
        "Unit test + kompilasi sintaks + integritas APK modul Billing",
        "Jalankan ini dulu saat pindah komputer, mengubah file py, atau curiga arsip unduhan tidak lengkap",
    ])
    print("[1/3] Unit test")
    rc = run_py(["-m", "unittest", "discover", "-s", "tests", "-v"])
    if rc != 0:
        print("\n  [X] Unit test gagal, artinya file kode telah berubah atau rusak.")
        return rc

    print("\n[2/3] Kompilasi sintaks")
    rc = run_py(["-m", "py_compile", "multiline_ultra.py", "plan_a_device.py",
                 "plan_a_menu.py", "plan_a_envcheck.py", "plan_a_launcher.py"])
    if rc != 0:
        print("\n  [X] Kompilasi sintaks gagal, lihat nama file dan nomor baris di atas.")
        return rc
    print("      [OK] Kelima file py berhasil dikompilasi")

    print("\n[3/3] Integritas APK modul Billing")
    if not MODULE_APK.is_file():
        print("  [X] %s tidak ditemukan" % MODULE_APK)
        return 1
    try:
        with zipfile.ZipFile(MODULE_APK) as archive:
            broken = archive.testzip()
    except Exception as exc:  # noqa: BLE001
        print("  [X] APK tidak dapat dibaca: %s" % exc)
        return 1
    if broken:
        print("  [X] Entri internal APK rusak: %s" % broken)
        return 1
    print("      [OK] modules/module_910.apk utuh (%d byte)" % MODULE_APK.stat().st_size)

    print()
    print("  [OK] Semua uji mandiri offline lolos. Untuk masalah sisi perangkat, jalankan python plan_a_launcher.py --stage envcheck.")
    return 0


def stage_cleanup():
    banner("99 Pembersihan & Penutupan", [
        "Hentikan proses frida di perangkat, hapus library.db sementara di /data/local/tmp, bersihkan cache lokal",
        "Tidak akan menghapus file status (multiline-ultra-report\\*.json tetap disimpan)",
        "Kapan digunakan: skrip sebelumnya dihentikan paksa, error frida-server gagal dijalankan, atau ingin memulai alur baru yang bersih",
    ])
    import plan_a_envcheck as env

    adb = env.find_adb()
    if adb:
        env.ADB = adb
        env.SERIAL = None
        code, out, _err = env.run([adb, "devices"], timeout=30)
        serials = []
        if code == 0:
            for line in out.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 2 and parts[1] == "device":
                    serials.append(parts[0])
        if not serials:
            print("  [!] Tidak ada perangkat online yang terdeteksi, melewati pembersihan sisi perangkat.")
        for serial in serials:
            print("  Perangkat %s" % serial)
            env.run([adb, "-s", serial, "shell",
                     "ps -A | grep frida | awk '{print $2}' | xargs -r kill -9"], timeout=30)
            env.run([adb, "-s", serial, "shell",
                     "rm -f /data/local/tmp/plan_a_library_live.db"], timeout=30)
            print("      [OK] Proses frida telah dihentikan dan library.db sementara dihapus")
    else:
        print("  [!] adb tidak ditemukan, hanya membersihkan cache lokal.")

    print()
    print("  Pembersihan cache lokal:")
    import shutil as _shutil
    for path in (BASE / "__pycache__", BASE / "tests" / "__pycache__"):
        _shutil.rmtree(path, ignore_errors=True)
    for name in ("library-live.db",):
        target = REPORT / name
        if target.exists():
            target.unlink()
    print("      [OK] __pycache__ dan library-live.db lokal telah dibersihkan (cache .runtime tetap disimpan)")
    print()
    names = existing_states()
    print("  File status yang tetap disimpan: %s" % (", ".join(names) if names else "(tidak ada)"))
    print()
    print("  [OK] Pembersihan selesai.")
    return 0


def stage_docs():
    if not GUIDE.is_file():
        print("  [X] PANDUAN.md tidak ditemukan, pastikan seluruh folder sudah diekstrak dengan lengkap.")
        return 1
    try:
        os.startfile(str(GUIDE))  # type: ignore[attr-defined]
    except Exception as exc:  # noqa: BLE001
        print("  [!] Gagal membuka otomatis (%s), silakan buka file ini secara manual: %s" % (exc, GUIDE))
        return 1
    print("  PANDUAN.md telah dibuka dengan aplikasi default")
    return 0


def stage_menu(base_sku=""):
    banner("Menu Utama Plan A", [
        "Penyimpanan dasar + Gmail → Penyimpanan dasar + AI Ultra → AI Ultra",
        "Tahap 1 akan memeriksa paket dasar yang tersedia untuk dipilih; hanya membuka halaman pembayaran Google Play, tidak otomatis mengklik berlangganan",
    ])
    cmd = [MENU]
    if base_sku:
        cmd.extend(["--base-sku", base_sku])
    return run_py(cmd)


def stage_inspect(base_sku=""):
    banner("02 Pemeriksaan Baca-Saja: Daftar Offer + Langganan Saat Ini", [
        "Tidak memesan dan tidak membuka halaman pembayaran; hanya melihat paket penyimpanan dasar, Offer Gmail, dan Offer Ultra yang tersedia untuk akun ini",
        "Jika daftar Offer tampil, artinya perangkat, ROOT, frida, dan modul Billing sudah berfungsi penuh",
    ])
    cmd = [MAIN, "--stage", "inspect", "--state", REPORT / "_inspect.json"]
    if base_sku:
        cmd.extend(["--base-sku", base_sku])
    rc = run_py(cmd)
    print()
    if rc == 0:
        print("  [OK] Pemeriksaan selesai. Untuk mulai memesan: akun baru ikuti 04 → 05 → 06, atau langsung gunakan 03.")
    else:
        print("  [!] Pemeriksaan gagal. Penyebab umum:")
        print("      - Emulator belum terinstal Google One, atau belum login ke akun tujuan")
        print("      - MuMu belum mengaktifkan ROOT / frida-server diblokir antivirus")
        print("      - Versi Google Play Store terlalu lama sehingga tidak mendapat Offer Billing 9.1.0")
        print("      Jalankan python plan_a_launcher.py --stage envcheck dulu untuk melihat bagian mana yang belum lolos.")
    return rc


STAGE_TEXT = {
    "initial": {
        "title": "04 Tahap 1: Pesan Penyimpanan Dasar + Gmail Add On",
        "lines": [
            "Skrip akan memeriksa paket penyimpanan dasar yang tersedia (misal g1.30gb / g1.100gb / g1.200gb / g1.2tb) untuk Anda pilih secara interaktif",
            "Halaman pembayaran Google Play akan memuat: paket penyimpanan dasar terpilih + g1.workspace_addon",
            "Poin verifikasi: total bayar hari ini, promo, dan total harga berikutnya masing-masing untuk penyimpanan dasar & Gmail Add On",
            "Setelah mengonfirmasi dan membeli, kembali ke jendela ini dan ketik y agar skrip memverifikasi pesanan dan menulis status",
            "Gunakan tahap ini hanya pada \"akun baru yang belum memiliki langganan Google One apa pun\"",
        ],
        "prompt": "Masukkan alias untuk akun ini (beri nama pertama kali, misalnya acc1):",
    },
    "add-ultra": {
        "title": "05 Tahap 2: Pertahankan Penyimpanan Dasar, Ganti Gmail Menjadi AI Ultra",
        "lines": [
            "Halaman pembayaran Google Play akan memuat: pertahankan penyimpanan dasar dari Tahap 1 + ganti g1.workspace_addon dengan g1.ai.pro",
            "Mode penggantian WITHOUT_PRORATION (penggantian tingkat Item, tanpa prorata)",
            "Poin verifikasi: penyimpanan dasar tetap dipertahankan, Gmail digantikan, waktu aktif Ultra, total bayar hari ini, total harga berikutnya",
            "Syarat: alias yang sama sudah menyelesaikan 04 dan status menyimpan purchaseToken Penyimpanan Dasar+Gmail",
        ],
        "prompt": "Masukkan alias (harus sama persis dengan yang dipakai di 04):",
    },
    "strip-base": {
        "title": "06 Tahap 3: Hapus Penyimpanan Dasar, Sisakan AI Ultra Saja",
        "lines": [
            "Halaman pembayaran Google Play hanya memuat g1.ai.pro (penyimpanan dasar yang dibeli di Tahap 1 dihapus dengan WITHOUT_PRORATION)",
            "Poin verifikasi: penyimpanan dasar dihapus, total bayar hari ini, harga berikutnya, tanggal berlaku",
            "Setelah selesai, buka halaman Langganan Google Play untuk memastikan \"jumlah pembayaran berikutnya hanya mencakup Ultra\"",
            "Syarat: alias yang sama sudah menyelesaikan 05 dan status berisi Penyimpanan Dasar+Ultra",
        ],
        "prompt": "Masukkan alias (harus sama persis dengan yang dipakai di 05):",
    },
    "auto": {
        "title": "03 Tiga Tahap Lengkap: Penyimpanan Dasar+Gmail → Penyimpanan Dasar+Ultra → Ultra Saja",
        "lines": [
            "Menjalankan initial → add-ultra → strip-base secara berurutan",
            "Tahap 1 akan memeriksa paket penyimpanan dasar yang tersedia untuk Anda pilih, tahap berikutnya otomatis memakai paket yang sama",
            "Setiap tahap akan membuka halaman pembayaran Google Play dan menunggu Anda memeriksa, membeli, lalu menekan y untuk verifikasi pesanan (berhenti dua kali di antara tiga tahap)",
            "Skrip tidak mengklik berlangganan otomatis; syaratnya akun saat ini belum memiliki langganan Google One apa pun",
        ],
        "prompt": "Masukkan alias untuk akun ini (tahap awal, misalnya acc1):",
    },
}


def _recorded_base_sku(state_path):
    try:
        import multiline_ultra as mu
        return mu.resolve_base_sku_from_state(mu.StateStore(state_path).load())
    except Exception:
        return ""


def run_stage(stage, base_sku=""):
    text = STAGE_TEXT[stage]
    banner(text["title"], text["lines"])
    print()
    print(text["prompt"])

    need_exist = stage in ("add-ultra", "strip-base")
    alias = ask_alias(require_existing=False)
    if not alias:
        return 1
    state = REPORT / (alias + ".json")
    if stage == "initial" and state.is_file():
        print("  [!] Alias ini sudah memiliki file status; menjalankan ulang initial akan menimpa token terbaru: %s" % state.name)
    print("  File status: multiline-ultra-report\\%s.json" % alias)
    if need_exist:
        recorded = _recorded_base_sku(state)
        if recorded:
            print("  Paket dasar tercatat: %s" % recorded)
        elif not state.is_file():
            print("  [i] Belum ada file status lokal, status tahap sebelumnya akan dipulihkan otomatis dari langganan aktif perangkat.")
    print()

    cmd = [MAIN, "--stage", stage, "--state", state]
    if base_sku:
        cmd.extend(["--base-sku", base_sku])
    rc = run_py(cmd)
    print()
    if rc == 0:
        if stage == "auto":
            print("  [OK] Ketiga tahap telah diverifikasi dan disimpan.")
            print("       Terakhir, cek halaman Langganan Google Play: jumlah pembayaran berikutnya hanya mencakup Ultra.")
        elif stage == "initial":
            print("  [OK] Tahap 1 selesai. Langkah berikutnya: python plan_a_launcher.py --stage add-ultra, dengan alias yang sama %s." % alias)
        elif stage == "add-ultra":
            print("  [OK] Tahap 2 selesai. Langkah berikutnya: python plan_a_launcher.py --stage strip-base, dengan alias yang sama %s." % alias)
        elif stage == "strip-base":
            print("  [OK] Tahap 3 selesai, seluruh alur Plan A untuk akun ini telah tuntas.")
    elif rc == 2:
        print("  [!] Anda tidak memasukkan y di halaman pembayaran Google Play (atau membatalkan pemilihan paket), proses dihentikan.")
        print("      Bagian yang sudah dibeli telah tercatat; Anda dapat melanjutkan dengan 05 / 06 menggunakan alias yang sama %s." % alias)
    else:
        print("  [!] Kode keluar %d, tidak ditemukan pesanan baru yang sesuai dengan tahap ini, tidak melanjutkan ke tahap berikutnya." % rc)
        if stage == "strip-base":
            print("      Penghapusan paket penyimpanan dasar mungkin baru berlaku saat jatuh tempo: ambil tangkapan layar halaman Langganan Google Play sebagai arsip, lalu jalankan ulang file ini setelah berlaku.")
        else:
            print("      Jika status tidak cocok dengan tahap, berarti tahap sebelumnya belum selesai atau alias berubah; kembali ke tahap sebelumnya dengan alias yang sama.")
    return rc


STAGES = {
    "menu": lambda base_sku="": stage_menu(base_sku),
    "envcheck": lambda base_sku="": stage_envcheck(),
    "inspect": lambda base_sku="": stage_inspect(base_sku),
    "auto": lambda base_sku="": run_stage("auto", base_sku),
    "initial": lambda base_sku="": run_stage("initial", base_sku),
    "add-ultra": lambda base_sku="": run_stage("add-ultra", base_sku),
    "strip-base": lambda base_sku="": run_stage("strip-base", base_sku),
    "selftest": lambda base_sku="": stage_selftest(),
    "cleanup": lambda base_sku="": stage_cleanup(),
    "docs": lambda base_sku="": stage_docs(),
}


def main(argv=None):
    console()
    parser = argparse.ArgumentParser(description="Antarmuka interaktif Plan A")
    parser.add_argument("--stage", required=True, choices=sorted(STAGES))
    parser.add_argument("--base-sku", default="",
                        help="Opsional: tentukan SKU penyimpanan dasar secara langsung (misal g1.100gb), kosongkan untuk memilih secara interaktif")
    args = parser.parse_args(argv)
    try:
        return STAGES[args.stage](args.base_sku.strip())
    except KeyboardInterrupt:
        print("\n  Dihentikan.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
