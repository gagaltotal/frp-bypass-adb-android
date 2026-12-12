#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FRP Bypass dengan ADB - versi lintas platform dengan dukungan
seluas mungkin versi Android (4.x hingga 17, termasuk Android 16 dan 17).

fitur dan urutan perintah dasar :
  - Penanganan error rapi (tanpa traceback) di semua situasi.
  - Dukungan penuh Windows, Linux, dan macOS.
  - Deteksi versi Android, tingkat SDK, model, dan chipset perangkat.
  - Strategi perintah versi-aware (menyesuaikan tingkat SDK).
  - Verifikasi nilai flag sebelum dan sesudah proses.

Cara menjalankan:
    Windows : klik dua kali file ini, atau: python frp_bypass_adb.py
    Linux   : python3 frp_bypass_adb.py
    macOS   : python3 frp_bypass_adb.py

Syarat    : Python 3.7+ (tanpa library tambahan / pip install).
Catatan   : gunakan hanya pada perangkat milik Anda sendiri, misalnya
            untuk pemulihan akses setelah reset pabrik.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time

IS_WINDOWS = os.name == "nt"
JUDUL_APLIKASI = "FRP Bypass dengan ADB"
JUMLAH_PERCOBAAN_KONEKSI = 3   # berapa kali mencari perangkat sebelum menyerah
JEDA_ANTAR_PERCOBAAN = 2       # jeda antar percobaan (detik)
BATAS_WAKTU_PERINTAH = 60      # batas waktu tiap perintah adb (detik)
BATAS_WAKTU_CEPAT = 15         # batas waktu perintah pembacaan info (detik)

# Properti perangkat yang dibaca lewat 'adb shell getprop'.
PROP_PERANGKAT = (
    "ro.build.version.release",    # contoh: 13
    "ro.build.version.sdk",        # contoh: 33
    "ro.product.manufacturer",     # contoh: Xiaomi
    "ro.product.model",            # contoh: Redmi Note 8 Pro
    "ro.board.platform",           # contoh: mt6785 / sdm660
    "ro.hardware",                 # contoh: mt6785 / qcom
)

# ---------------------------------------------------------------------------
# Perintah bypass dasar - urutan.
# Format setiap entri: (keterangan, [argumen adb...])
# ---------------------------------------------------------------------------
PERINTAH_BYPASS_DASAR: list[tuple[str, list[str]]] = [
    (
        "Membuka aplikasi GSF Login",
        ["shell", "am", "start", "-n", "com.google.android.gsf.login/"],
    ),
    (
        "Membuka LoginActivity",
        ["shell", "am", "start", "-n", "com.google.android.gsf.login.LoginActivity"],
    ),
    (
        "Menandai user_setup_complete=1 (perangkat MTK)",
        [
            "shell",
            "content",
            "insert",
            "--uri",
            "content://settings/secure",
            "--bind",
            "name:s:user_setup_complete",
            "--bind",
            "value:s:1",
        ],
    ),
    (
        "Menandai user_setup_complete=1 (perangkat Snapdragon)",
        [
            "shell",
            "content",
            "insert",
            "--uri",
            "content://settings/secure",
            "--bind",
            "name:s:user_setup_complete",
            "--bind",
            "value:s:1",
        ],
    ),
]

# Persiapan sebelum proses: bangunkan layar agar aktivitas yang dibuka
# langsung terlihat di perangkat (dilewati diam-diam bila gagal).
PERINTAH_PENYIAPAN = ["shell", "input", "keyevent", "KEYCODE_WAKEUP"]


# ---------------------------------------------------------------------------
# Tampilan: warna & judul konsol
# ---------------------------------------------------------------------------
class Warna:
    """Pewarna teks terminal (ANSI) dengan fallback otomatis di semua OS."""

    AKTIF = False
    RESET = "\033[0m"
    MERAH = "\033[91m"
    HIJAU = "\033[92m"
    KUNING = "\033[93m"
    CYAN = "\033[96m"
    TEBAL = "\033[1m"

    @classmethod
    def siapkan(cls) -> None:
        """Aktifkan warna bila terminal mendukung, matikan bila tidak."""
        if not sys.stdout.isatty():
            return  # output diarahkan ke file/pipe -> tanpa warna agar aman
        cls.AKTIF = _aktifkan_ansi_windows() if IS_WINDOWS else True

    @classmethod
    def warnai(cls, teks: str, kode: str) -> str:
        if cls.AKTIF:
            return f"{kode}{teks}{cls.RESET}"
        return teks


def _aktifkan_ansi_windows() -> bool:
    """Coba aktifkan dukungan ANSI pada konsol Windows 10+."""
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def atur_judul_konsol() -> None:
    """Setel judul jendela konsol (pengganti perintah 'title' pada .bat)."""
    if not IS_WINDOWS:
        return
    try:
        import ctypes

        ctypes.windll.kernel32.SetConsoleTitleW(JUDUL_APLIKASI)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Pembantu pesan
# ---------------------------------------------------------------------------
def sukses(pesan: str) -> None:
    print(f"[OK]  {Warna.warnai(pesan, Warna.HIJAU)}")


def peringatan(pesan: str) -> None:
    print(f"[!]   {Warna.warnai(pesan, Warna.KUNING)}")


def galat(pesan: str) -> None:
    print(f"[X]   {Warna.warnai(pesan, Warna.MERAH)}")


def info(pesan: str) -> None:
    print(f"[i]   {Warna.warnai(pesan, Warna.CYAN)}")


def tampilkan_banner() -> None:
    garis = Warna.warnai("================================", Warna.CYAN + Warna.TEBAL)
    judul = Warna.warnai("  FRP Bypass dengan ADB", Warna.CYAN + Warna.TEBAL)
    print()
    print(garis)
    print(judul)
    print(garis)
    print()


# ---------------------------------------------------------------------------
# Eksekusi perintah
# ---------------------------------------------------------------------------
def jalankan(
    args: list[str], batas_waktu: int = BATAS_WAKTU_PERINTAH
) -> tuple[int, str, str]:
    """
    Jalankan perintah dan kembalikan (kode_keluar, stdout, stderr).

    Output didekode sebagai UTF-8 dengan errors="replace" supaya aman di
    terminal dengan encoding apa pun (termasuk Windows cp1252/cp936).
    """
    selesai = subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=batas_waktu,
    )
    keluaran = selesai.stdout.decode("utf-8", errors="replace").strip()
    kesalahan = selesai.stderr.decode("utf-8", errors="replace").strip()
    return selesai.returncode, keluaran, kesalahan


# ---------------------------------------------------------------------------
# Pemeriksaan ADB & perangkat
# ---------------------------------------------------------------------------
def cari_adb() -> str | None:
    """
    Cari executable adb:
      1. Dari PATH sistem (berlaku untuk semua OS).
      2. Dari lokasi instalasi umum per sistem operasi.
    """
    path = shutil.which("adb")
    if path:
        return path

    kandidat: list[str] = []
    if IS_WINDOWS:
        local_appdata = os.environ.get("LOCALAPPDATA")
        if local_appdata:
            kandidat.append(
                os.path.join(
                    local_appdata, "Android", "Sdk", "platform-tools", "adb.exe"
                )
            )
        kandidat.append(r"C:\platform-tools\adb.exe")
    elif sys.platform == "darwin":  # macOS
        kandidat = [
            "/opt/homebrew/bin/adb",
            "/usr/local/bin/adb",
            os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
        ]
    else:  # Linux dan OS mirip UNIX lainnya
        kandidat = [
            "/usr/bin/adb",
            "/usr/local/bin/adb",
            "/snap/bin/adb",
        ]

    for path_kandidat in kandidat:
        if path_kandidat and os.path.isfile(path_kandidat):
            return path_kandidat
    return None


def daftar_perangkat(lokasi_adb: str) -> list[tuple[str, str]]:
    """Kembalikan daftar (serial, status) hasil perintah 'adb devices'."""
    try:
        kode, keluaran, _ = jalankan([lokasi_adb, "devices"])
    except (subprocess.TimeoutExpired, OSError):
        return []
    if kode != 0:
        return []

    baris_semua = keluaran.splitlines()
    for indeks, baris in enumerate(baris_semua):
        if baris.strip().lower().startswith("list of devices"):
            baris_semua = baris_semua[indeks + 1 :]
            break

    hasil: list[tuple[str, str]] = []
    for baris in baris_semua:
        baris = baris.strip()
        if "\t" in baris:
            serial, status = baris.split("\t", 1)
            hasil.append((serial.strip(), status.strip()))
    return hasil


def pilih_perangkat(siap: list[tuple[str, str]]) -> str:
    """Minta pengguna memilih perangkat bila lebih dari satu yang terhubung."""
    peringatan("Terdapat lebih dari satu perangkat Android yang terhubung.")
    for nomor, (serial, _) in enumerate(siap, 1):
        print(f"      {nomor}. {serial}")
    while True:
        try:
            pilihan = input("      Pilih nomor perangkat: ").strip()
        except EOFError:
            return siap[0][0]  # tanpa input interaktif -> pakai perangkat pertama
        if pilihan.isdigit() and 1 <= int(pilihan) <= len(siap):
            return siap[int(pilihan) - 1][0]
        galat(f"Masukkan angka 1 sampai {len(siap)}.")


def tunggu_perangkat(lokasi_adb: str) -> str | None:
    """Tunggu hingga ada perangkat Android yang siap; None bila gagal."""
    info("Menghubungkan ke perangkat Android...")
    for percobaan in range(1, JUMLAH_PERCOBAAN_KONEKSI + 1):
        perangkat = daftar_perangkat(lokasi_adb)
        siap = [p for p in perangkat if p[1] == "device"]
        belum_izin = [p for p in perangkat if p[1] == "unauthorized"]

        if len(siap) == 1:
            sukses(f"Perangkat terhubung: {siap[0][0]}")
            return siap[0][0]
        if len(siap) > 1:
            serial = pilih_perangkat(siap)
            sukses(f"Perangkat dipilih: {serial}")
            return serial
        if belum_izin:
            peringatan("Perangkat terdeteksi tetapi belum diizinkan (unauthorized).")
            info("Izinkan 'USB debugging' pada pop-up di layar ponsel Anda.")
        else:
            peringatan(
                f"Tidak ada perangkat Android yang terhubung "
                f"(percobaan {percobaan}/{JUMLAH_PERCOBAAN_KONEKSI})."
            )
            info("Sambungkan ponsel lewat USB dan pastikan 'USB debugging' aktif.")

        if percobaan < JUMLAH_PERCOBAAN_KONEKSI:
            time.sleep(JEDA_ANTAR_PERCOBAAN)
    return None


# ---------------------------------------------------------------------------
# Informasi perangkat & strategi per versi Android
# ---------------------------------------------------------------------------
def baca_info_perangkat(lokasi_adb: str, serial: str) -> dict[str, str]:
    """Baca properti perangkat lewat 'getprop'; properti gagal dibaca = ''."""
    hasil: dict[str, str] = {}
    for prop in PROP_PERANGKAT:
        try:
            kode, keluaran, _ = jalankan(
                [lokasi_adb, "-s", serial, "shell", "getprop", prop],
                batas_waktu=BATAS_WAKTU_CEPAT,
            )
            hasil[prop] = keluaran if kode == 0 and keluaran else ""
        except (subprocess.TimeoutExpired, OSError):
            hasil[prop] = ""
    return hasil


def sdk_int(info_perangkat: dict[str, str]) -> int | None:
    """Ubah ro.build.version.sdk menjadi angka; None bila tidak valid."""
    nilai = info_perangkat.get("ro.build.version.sdk", "")
    return int(nilai) if nilai.isdigit() else None


def deteksi_chipset(info_perangkat: dict[str, str]) -> str:
    """Kenali jenis chipset dari ro.board.platform / ro.hardware."""
    token = (
        f"{info_perangkat.get('ro.board.platform', '')} "
        f"{info_perangkat.get('ro.hardware', '')}"
    ).lower().split()
    for token_platform in token:
        if token_platform.startswith("mt"):
            return "MediaTek (MTK)"
    for token_platform in token:
        if token_platform.startswith(("qcom", "msm", "apq", "sdm", "sm")):
            return "Qualcomm Snapdragon"
    for token_platform in token:
        if token_platform.startswith(("exynos", "universal")):
            return "Exynos (Samsung)"
    return "Tidak dikenali"


def bangun_perintah_tambahan(sdk: int | None) -> list[tuple[str, list[str]]]:
    """
    Perintah tambahan agar semua versi Android tercakup:

    - Android 5+ (SDK 21+): varian content insert dengan --user 0 untuk
      perangkat multi-user / profil kerja (sintaks sesuai AOSP:
      'content insert --uri <URI> [--user <USER>] --bind ...').
    - Semua versi: 'settings put secure user_setup_complete 1', metode
      paling andal di Android 12+ hingga 17 bila 'content insert' ditolak
      sistem.
    - Semua versi: 'settings put global device_provisioned 1', flag
      pendamping agar setup wizard dianggap selesai.
    - Android 16 dan 17 (SDK 36/37): 'settings put' dijalankan lebih dulu
      sebagai metode utama versi terbaru; varian content tetap dijalankan
      sebagai cadangan. Berlaku juga untuk versi lebih baru dari itu.
    """
    perintah_user0 = (
        "user_setup_complete=1 via content --user 0 (Android 5 ke atas)",
        [
            "shell",
            "content",
            "insert",
            "--uri",
            "content://settings/secure",
            "--user",
            "0",
            "--bind",
            "name:s:user_setup_complete",
            "--bind",
            "value:s:1",
        ],
    )
    perintah_setup = (
        "user_setup_complete=1 via settings put (andal di Android 12+)",
        ["shell", "settings", "put", "secure", "user_setup_complete", "1"],
    )
    perintah_pro = (
        "device_provisioned=1 via settings put",
        ["shell", "settings", "put", "global", "device_provisioned", "1"],
    )

    # Android 16/17 ke atas (SDK 36+): settings put sebagai metode utama.
    if sdk is not None and sdk >= 36:
        return [perintah_setup, perintah_pro, perintah_user0]

    tambahan: list[tuple[str, list[str]]] = []
    if sdk is None or sdk >= 21:
        tambahan.append(perintah_user0)
    tambahan.append(perintah_setup)
    tambahan.append(perintah_pro)
    return tambahan


def baca_flag(lokasi_adb: str, serial: str, namespace: str, nama: str) -> str:
    """Baca nilai flag lewat 'settings get'; 'tidak terbaca' bila gagal."""
    try:
        kode, keluaran, _ = jalankan(
            [lokasi_adb, "-s", serial, "shell", "settings", "get", namespace, nama],
            batas_waktu=BATAS_WAKTU_CEPAT,
        )
    except (subprocess.TimeoutExpired, OSError):
        return "tidak terbaca"
    return keluaran if kode == 0 and keluaran else "tidak terbaca"


def tampilkan_info_perangkat(info_perangkat: dict[str, str]) -> None:
    """Tampilkan ringkasan identitas perangkat yang terhubung."""
    pabrikan = info_perangkat.get("ro.product.manufacturer") or "tidak diketahui"
    model = info_perangkat.get("ro.product.model") or "tidak diketahui"
    rilis = info_perangkat.get("ro.build.version.release") or "tidak diketahui"
    sdk = sdk_int(info_perangkat)
    info("Info perangkat:")
    print(f"      Model        : {pabrikan} {model}")
    print(f"      Versi Android: {rilis}" + (f" (SDK {sdk})" if sdk is not None else ""))
    print(f"      Chipset      : {deteksi_chipset(info_perangkat)}")
    if sdk is not None and sdk >= 36:
        info(
            "Android 16/17 (SDK 36/37) terdeteksi: strategi 'settings put' "
            "dipakai sebagai metode utama."
        )


# ---------------------------------------------------------------------------
# Proses bypass
# ---------------------------------------------------------------------------
def jalankan_bypass(lokasi_adb: str, serial: str, info_perangkat: dict[str, str]) -> None:
    """Jalankan semua perintah bypass berurutan lalu verifikasi hasilnya."""
    dasar = [lokasi_adb, "-s", serial]
    sdk = sdk_int(info_perangkat)
    semua_perintah = list(PERINTAH_BYPASS_DASAR) + bangun_perintah_tambahan(sdk)

    # Persiapan: bangunkan layar (dilewati diam-diam bila gagal).
    try:
        jalankan(dasar + PERINTAH_PENYIAPAN, batas_waktu=BATAS_WAKTU_CEPAT)
    except (subprocess.TimeoutExpired, OSError):
        pass

    info(f"Menjalankan perintah untuk bypass FRP ({len(semua_perintah)} perintah)...")
    print()
    nilai_awal_setup = baca_flag(lokasi_adb, serial, "secure", "user_setup_complete")
    nilai_awal_pro = baca_flag(lokasi_adb, serial, "global", "device_provisioned")
    print(
        f"      Nilai awal   : user_setup_complete={nilai_awal_setup}, "
        f"device_provisioned={nilai_awal_pro}"
    )
    print()

    berhasil = 0
    dilewati = 0
    for keterangan, argumen in semua_perintah:
        try:
            kode, keluaran, kesalahan = jalankan(dasar + argumen)
        except subprocess.TimeoutExpired:
            peringatan(f"{keterangan} - waktu tunggu habis, dilewati.")
            dilewati += 1
            continue
        except OSError as salah:
            peringatan(f"{keterangan} - gagal dijalankan: {salah}")
            dilewati += 1
            continue

        if kode == 0:
            berhasil += 1
            sukses(keterangan)
            if keluaran:
                for baris in keluaran.splitlines():
                    print(f"      {baris}")
        else:
            # Perintah yang gagal pada perangkat tertentu tidak menghentikan
            # proses.
            dilewati += 1
            pesan_galat = kesalahan or keluaran or f"kode keluar {kode}"
            baris_pertama = pesan_galat.splitlines()[0]
            peringatan(f"{keterangan} - dilewati ({baris_pertama})")

    print()

    # Verifikasi nilai flag sesudah proses.
    nilai_akhir_setup = baca_flag(lokasi_adb, serial, "secure", "user_setup_complete")
    nilai_akhir_pro = baca_flag(lokasi_adb, serial, "global", "device_provisioned")
    info("Verifikasi nilai flag pada perangkat:")
    print(f"      user_setup_complete : {nilai_akhir_setup}")
    print(f"      device_provisioned  : {nilai_akhir_pro}")
    if nilai_akhir_setup == "1":
        sukses("user_setup_complete sudah bernilai 1 di perangkat.")
    else:
        peringatan(
            "user_setup_complete belum bernilai 1; periksa pesan [!] di atas "
            "atau selesaikan setup wizard secara manual."
        )
    info(f"Ringkasan: {berhasil} perintah berhasil, {dilewati} dilewati/gagal.")
    print()


# ---------------------------------------------------------------------------
# Pembantu keluar
# ---------------------------------------------------------------------------
def jeda() -> None:
    """Meniru 'pause' pada .bat agar jendela tidak langsung tertutup."""
    try:
        input(Warna.warnai("\nTekan Enter untuk keluar...", Warna.KUNING))
    except (EOFError, KeyboardInterrupt):
        print()


def cara_pasang_adb() -> None:
    """Tunjukkan cara memasang ADB sesuai sistem operasi pengguna."""
    info("Cara memasang ADB:")
    if IS_WINDOWS:
        print("      1. Unduh 'SDK Platform-Tools' dari situs resmi Android Developers.")
        print("      2. Ekstrak, lalu tambahkan folder platform-tools ke PATH,")
        print("         atau taruh file ini di folder yang sama dengan adb.exe.")
    elif sys.platform == "darwin":
        print("      1. brew install --cask android-platform-tools")
        print("      2. Atau unduh 'SDK Platform-Tools' dari situs resmi Android.")
    else:
        print("      - Debian/Ubuntu : sudo apt install adb")
        print("      - Fedora        : sudo dnf install android-tools")
        print("      - Arch Linux    : sudo pacman -S android-tools")
    print()


# ---------------------------------------------------------------------------
# Program utama
# ---------------------------------------------------------------------------
def main() -> int:
    Warna.siapkan()
    atur_judul_konsol()
    tampilkan_banner()

    # 1. Memastikan ADB terinstal (pengganti 'where adb')
    info("Memeriksa ketersediaan ADB...")
    lokasi_adb = cari_adb()
    if lokasi_adb is None:
        galat("ADB tidak ditemukan. Pastikan ADB sudah terinstal dan ada di PATH.")
        cara_pasang_adb()
        jeda()
        return 1
    sukses(f"ADB ditemukan: {lokasi_adb}")

    # 2. Menghubungkan ke perangkat (pengganti 'adb devices')
    serial = tunggu_perangkat(lokasi_adb)
    if serial is None:
        galat("Tidak ada perangkat Android yang siap. Proses dibatalkan.")
        jeda()
        return 1

    # 3. Membaca identitas perangkat untuk strategi versi-aware
    info_perangkat = baca_info_perangkat(lokasi_adb, serial)
    tampilkan_info_perangkat(info_perangkat)

    # 4. Menjalankan perintah untuk bypass FRP + verifikasi
    jalankan_bypass(lokasi_adb, serial, info_perangkat)

    # 5. Selesai
    garis = Warna.warnai("================================", Warna.HIJAU + Warna.TEBAL)
    teks = Warna.warnai("  Proses Bypass Selesai", Warna.HIJAU + Warna.TEBAL)
    print(garis)
    print(teks)
    print(garis)
    jeda()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        peringatan("Dibatalkan oleh pengguna.")
        sys.exit(130)
