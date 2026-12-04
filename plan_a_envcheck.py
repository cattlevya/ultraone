#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pemeriksaan lingkungan dan perbaikan otomatis Plan A.

Item pemeriksaan:
  Versi Python, frida 16.x, adb, koneksi emulator/perangkat fisik, root, Google Play Store, Google One,
  modul Billing 9.1.0 lokal, frida-server (unduh awal opsional), izin tulis direktori kerja.

Item yang bisa diperbaiki otomatis akan langsung diperbaiki: jika versi frida tidak sesuai akan menginstal 16.x (termasuk fallback mirror),
jika perangkat belum terhubung akan otomatis menjalankan adb connect, jika frida-server tidak ada akan diunduh dan dikirim sesuai ABI perangkat.

Penggunaan:
  python plan_a_envcheck.py            Hanya periksa
  python plan_a_envcheck.py --fix      Periksa dan perbaiki otomatis
  python plan_a_envcheck.py --fix --prefetch-frida-server
"""

import argparse
import lzma
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPORT_DIR = BASE / "multiline-ultra-report"
RUNTIME_DIR = BASE / ".runtime"
MODULE_APK = BASE / "modules" / "module_910.apk"

PKG_ONE = "com.google.android.apps.subscriptions.red"
PKG_PLAY = "com.android.vending"
FRIDA_SPEC = "frida>=16,<17"
FRIDA_MAJOR = 16

EMULATOR_PORTS = ("16384", "7555", "16416", "62001", "21503", "5555")

ADB_CANDIDATES = [
    os.environ.get("ADB_PATH", ""),
    os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"),
    r"E:\MuMu\MuMuPlayer\nx_main\adb.exe",
    r"E:\MuMu\MuMuPlayer\nx_device\12.0\shell\adb.exe",
    r"E:\MuMu\MuMuPlayer\nx_device\15.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMu\emulator\nemu\vmonitor\bin\adb_server.exe",
    r"C:\Program Files\Netease\MuMu\nx_main\adb.exe",
    r"C:\Program Files (x86)\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\LDPlayer\LDPlayer9\adb.exe",
    r"C:\LDPlayer\LDPlayer4.0\adb.exe",
    r"C:\Program Files\Nox\bin\adb.exe",
    r"C:\Program Files (x86)\Nox\bin\adb.exe",
]

ADB = None
SERIAL = None
FAILS = []
WARNS = []


# --------------------------------------------------------------------------- Output

def ok(msg):
    print("   [OK] %s" % msg, flush=True)


def warn(msg):
    print("   [!]  %s" % msg, flush=True)
    WARNS.append(msg)


def bad(msg):
    print("   [X]  %s" % msg, flush=True)
    FAILS.append(msg)


def note(msg):
    print("   ... %s" % msg, flush=True)


def head(msg):
    print("\n== %s ==" % msg, flush=True)


# --------------------------------------------------------------------------- Utilitas

def run(cmd, timeout=120):
    try:
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
        return (
            proc.returncode,
            proc.stdout.decode("utf-8", "ignore").strip(),
            proc.stderr.decode("utf-8", "ignore").strip(),
        )
    except FileNotFoundError:
        return 127, "", "Perintah tidak ditemukan: %s" % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "", "Perintah timeout: %s" % " ".join(cmd)
    except Exception as exc:  # noqa: BLE001
        return 1, "", str(exc)


def sh(*args, timeout=60):
    if not ADB:
        return ""
    cmd = [ADB] + (["-s", SERIAL] if SERIAL else []) + list(args)
    code, out, _err = run(cmd, timeout=timeout)
    return out if code == 0 else ""


# --------------------------------------------------------------------------- Daftar Pemeriksaan

def check_python():
    head("Python")
    version = "%d.%d.%d" % sys.version_info[:3]
    if sys.version_info < (3, 9):
        bad("Versi Python %s terlalu rendah (memerlukan 3.9+): %s" % (version, sys.executable))
        return False
    ok("Python %s (%s)" % (version, sys.executable))
    if "WindowsApps" in sys.executable:
        warn("Saat ini menggunakan placeholder Python Microsoft Store, disarankan ganti ke versi instalasi lokal; jika gagal menginstal frida, ubah urutan PATH")
    return True


def frida_version():
    code, out, _err = run([sys.executable, "-c", "import frida;print(frida.__version__)"], timeout=120)
    if code != 0 or not out:
        return ""
    return out.splitlines()[-1].strip()


def install_frida():
    spec = FRIDA_SPEC
    variants = [
        ([], "sumber default"),
        (["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"], "mirror Tsinghua"),
        (["-i", "https://mirrors.aliyun.com/pypi/simple/"], "mirror Aliyun"),
    ]
    for extra, label in variants:
        note("pip install %s (%s)" % (spec, label))
        code, out, err = run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"] + extra + [spec],
            timeout=1800,
        )
        if code == 0:
            ok("Instalasi frida selesai (%s)" % label)
            return True
        tail = (err or out).splitlines()[-3:]
        warn("Instalasi gagal (%s): %s" % (label, " / ".join(tail)))
    return False


def check_frida(fix):
    head("frida (komputer host)")
    version = frida_version()
    if version and version.split(".")[0] == str(FRIDA_MAJOR):
        ok("frida %s, sesuai requirements (16.x)" % version)
        return version
    if version:
        bad("Versi frida %s saat ini tidak cocok (skrip memerlukan 16.x, versi frida-server harus sama persis dengan komputer host)" % version)

        if fix:
            if install_frida():
                version = frida_version()
                if version and version.split(".")[0] == str(FRIDA_MAJOR):
                    ok("Telah diperbaiki ke frida %s" % version)
                    return version
        return ""
    bad("frida belum terinstal (tidak ditemukan di pip)")
    if fix:
        if install_frida():
            version = frida_version()
            if version and version.split(".")[0] == str(FRIDA_MAJOR):
                ok("frida %s telah terinstal" % version)
                return version
            bad("Sudah terinstal tetapi bukan 16.x: %s" % (version or "tidak diketahui"))
            return ""
    return ""


def find_adb():
    global ADB
    head("adb")
    found = ""
    which = shutil.which("adb")
    if which and Path(which).is_file():
        code, _out, _err = run([which, "version"], timeout=20)
        if code == 0:
            found = which
    if not found:
        for candidate in ADB_CANDIDATES:
            if not candidate:
                continue
            path = Path(candidate)
            if not path.is_file():
                continue
            code, _out, _err = run([str(path), "version"], timeout=20)
            if code == 0:
                found = str(path)
                break
    if not found:
        bad("Tidak dapat menemukan adb.exe yang berfungsi; silakan instal Android platform-tools atau gunakan adb bawaan MuMu")
        return ""
    ADB = found
    ok("adb: %s" % found)
    if "MuMu" in found:
        warn("Saat ini menggunakan adb bawaan MuMu, beberapa mesin dapat mengalami konflik port layanan bawaan; utamakan menggunakan platform-tools jika tersedia")
    run([ADB, "start-server"], timeout=60)
    return found


def pick_device(fix):
    global SERIAL
    head("Koneksi Perangkat")
    out = sh("devices", timeout=30)
    lines = [line for line in out.splitlines()[1:] if "\tdevice" in line]
    if not lines and fix:
        for port in EMULATOR_PORTS:
            note("Mencoba adb connect 127.0.0.1:%s" % port)
            run([ADB, "connect", "127.0.0.1:%s" % port], timeout=15)
        out = sh("devices", timeout=30)
        lines = [line for line in out.splitlines()[1:] if "\tdevice" in line]
    if not lines:
        bad("Perangkat tidak terdeteksi: jalankan MuMu terlebih dahulu, lalu aktifkan \"ADB Debugging\" dan \"ROOT\" di pengaturan")
        return False
    serials = [line.split("\t")[0] for line in lines]
    SERIAL = serials[0]
    ok("Perangkat: %s (total %d: %s)" % (SERIAL, len(serials), ", ".join(serials)))
    if len(serials) > 1:
        warn("Terdeteksi beberapa perangkat, skrip akan memakai perangkat pertama %s; sisakan satu perangkat saja untuk menghindari salah pilih" % SERIAL)
    return True


def check_root():
    head("Akses ROOT")
    uid = sh("shell", "id", timeout=20)
    if "uid=0" not in uid:
        sh("root", timeout=25)
        time.sleep(2)
        uid = sh("shell", "id", timeout=20)
    if "uid=0" not in uid:
        uid = sh("shell", "su -c id", timeout=20)
    if "uid=0" in uid:
        ok("Akses root diperoleh: %s" % uid.split(" ")[0])
        return True
    bad("Perangkat tidak memiliki akses root: Pengaturan MuMu → Pengaturan Lainnya → Aktifkan ROOT, lalu mulai ulang emulator")
    return False


def check_packages():
    head("Google Play Store / Google One")
    have = sh("shell", "pm list packages", timeout=60)
    if PKG_PLAY in have:
        ok("Google Play Store %s terinstal" % PKG_PLAY)
    else:
        bad("Google Play Store %s tidak ditemukan: diperlukan image dengan GMS; image biasa tidak bisa login ke akun Google" % PKG_PLAY)
    if PKG_ONE in have:
        ok("Google One %s terinstal" % PKG_ONE)
    else:
        bad(
            "Google One %s tidak ditemukan — aplikasi inilah yang dijalankan skrip, tanpanya proses akan langsung gagal; "
            "instal \"Google One\" dari Google Play Store di perangkat terlebih dahulu" % PKG_ONE
        )
        return False
    if sh("shell", "pidof %s" % PKG_PLAY, timeout=20):
        ok("Proses Google Play Store sedang berjalan")
    else:
        warn("Google Play Store saat ini tidak berjalan; skrip akan membukanya otomatis, jika gagal silakan buka secara manual sekali")
    return True


def check_module():
    head("Modul Billing 9.1.0")
    if not MODULE_APK.is_file():
        bad("Modul lokal tidak ditemukan: %s" % MODULE_APK)
        return False
    size = MODULE_APK.stat().st_size
    try:
        with zipfile.ZipFile(MODULE_APK) as archive:
            broken = archive.testzip()
        if broken:
            bad("Isi modul APK rusak: %s" % broken)
            return False
    except Exception as exc:  # noqa: BLE001
        bad("Modul APK tidak dapat dibaca: %s" % exc)
        return False
    ok("modules/module_910.apk utuh (%d byte)" % size)
    return True


def device_abi():
    abi = sh("shell", "getprop ro.product.cpu.abi", timeout=20).strip()
    return abi or "arm64-v8a"


def prefetch_frida_server(version):
    head("frida-server (perangkat, unduh awal opsional)")
    if not version or not ADB or not SERIAL:
        warn("Dilewati: versi frida dan koneksi perangkat harus normal")
        return False
    remote = "/data/local/tmp/frida-server-%s" % version
    if sh("shell", "ls %s 2>/dev/null" % remote, timeout=20):
        ok("Perangkat sudah memiliki %s, tidak perlu mengunduh" % remote)
        return True
    abi = device_abi()
    arch = {
        "arm64-v8a": "arm64",
        "armeabi-v7a": "arm",
        "armeabi": "arm",
        "x86_64": "x86_64",
        "x86": "x86",
    }.get(abi, "arm64")
    url = (
        "https://github.com/frida/frida/releases/download/%s/"
        "frida-server-%s-android-%s.xz" % (version, version, arch)
    )
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    packed = RUNTIME_DIR / ("frida-server-%s.xz" % version)
    raw = RUNTIME_DIR / ("frida-server-%s" % version)
    if not raw.is_file():
        note("Mengunduh %s" % url)
        try:
            with urllib.request.urlopen(url, timeout=180) as response, open(packed, "wb") as target:
                target.write(response.read())
            with lzma.open(packed, "rb") as source, open(raw, "wb") as target:
                target.write(source.read())
            packed.unlink(missing_ok=True)
            ok("Berhasil diunduh dan diekstrak (%d byte)" % raw.stat().st_size)
        except Exception as exc:  # noqa: BLE001
            bad("Gagal mengunduh: %s (coba gunakan proxy lalu ulangi, atau letakkan frida-server secara manual di %s)" % (exc, remote))
            return False
    code, out, err = run([ADB, "-s", SERIAL, "push", str(raw), remote], timeout=180)
    if code != 0:
        bad("Gagal mengirim ke perangkat: %s" % (err or out))
        return False
    sh("shell", "chmod 755 %s" % remote, timeout=30)
    ok("Berhasil dikirim %s (%s / %s)" % (remote, abi, arch))
    return True


def check_dirs():
    head("Direktori Kerja")
    try:
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        probe = REPORT_DIR / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        ok("Direktori status dapat ditulis: %s" % REPORT_DIR)
    except Exception as exc:  # noqa: BLE001
        bad("Direktori kerja tidak dapat ditulis (%s): silakan pindahkan seluruh folder ke Desktop atau drive D lalu jalankan ulang" % exc)
        return False
    ok("Direktori program: %s" % BASE)
    return True


def check_pip_health():
    head("Ketersediaan pip")
    code, out, _err = run([sys.executable, "-m", "pip", "--version"], timeout=120)
    if code == 0:
        ok(out.splitlines()[0])
        return True
    warn("pip tidak tersedia; jika gagal menginstal frida, perbaiki pip terlebih dahulu: %s -m ensurepip --upgrade" % sys.executable)
    return False


# --------------------------------------------------------------------------- Alur Utama

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Pemeriksaan lingkungan dan perbaikan Plan A")
    parser.add_argument("--fix", action="store_true", help="Perbaiki item yang dapat diperbaiki secara otomatis")
    parser.add_argument("--prefetch-frida-server", action="store_true", help="Unduh awal dan kirim frida-server ke perangkat")
    parser.add_argument("--skip-device", action="store_true", help="Hanya periksa sisi komputer, tanpa menghubungkan perangkat")
    args = parser.parse_args(argv)

    print("=" * 64)
    print("  Pemeriksaan Lingkungan Plan A%s" % (" (Mode Perbaikan Otomatis)" if args.fix else " (Hanya Periksa)"))
    print("=" * 64)

    check_python()
    check_pip_health()
    version = check_frida(args.fix)
    adb_path = find_adb()
    check_dirs()
    check_module()

    if args.skip_device:
        warn("Pemeriksaan perangkat dilewati (--skip-device)")
    elif adb_path and pick_device(args.fix):
        check_root()
        check_packages()
        if args.prefetch_frida_server:
            prefetch_frida_server(version)
        else:
            if version and not sh("shell", "ls /data/local/tmp/frida-server-%s 2>/dev/null" % version, timeout=20):
                note("Perangkat belum memiliki frida-server (saat skrip dijalankan pertama kali akan diunduh otomatis, sekitar belasan MB)")

    print("\n" + "=" * 64)
    if FAILS:
        print("  %d item tidak lolos:" % len(FAILS))
        for item in FAILS:
            print("   - %s" % item)
        print("\n  Setelah memperbaiki item di atas, jalankan pemeriksaan ini sekali lagi; mulai pemesanan setelah semua [OK].")
        return 1
    if WARNS:
        print("  Lolos, namun ada %d catatan peringatan:" % len(WARNS))
        for item in WARNS:
            print("   - %s" % item)
    print("  Lingkungan siap. Langkah berikutnya: jalankan 02 pemeriksaan baca-saja untuk memastikan Offer dan langganan akun Anda dapat terbaca.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
