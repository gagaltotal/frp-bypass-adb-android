# FRP Bypass dengan ADB

Skrip baris perintah untuk membantu pemilik perangkat Android memulihkan akses
setelah reset pabrik (Factory Reset Protection / FRP) dengan bantuan ADB
(Android Debug Bridge). Skrip ini merupakan versi Python dari skrip batch asli
dengan fitur dan urutan perintah dasar yang sama persis, ditambah dukungan
lintas platform serta strategi perintah yang menyesuaikan versi Android dari
perangkat yang terhubung.

Skrip ini hanya dapat berjalan pada perangkat yang mengizinkan USB debugging.
Gunakan hanya pada perangkat milik Anda sendiri, misalnya untuk pemulihan
akses setelah reset pabrik.

## Daftar Isi

1. Fitur Utama
2. Kompatibilitas
3. Persyaratan
4. Instalasi
5. Cara Penggunaan
6. Cara Kerja
7. Keterangan Status Output
8. Penyelesaian Masalah
9. Struktur Kode
10. Batasan dan Catatan Penting
11. Riwayat Versi

## 1. Fitur Utama

- Berjalan di Windows, Linux, dan macOS tanpa perubahan apa pun.
- Deteksi ADB otomatis: dari PATH sistem, lalu dari lokasi instalasi umum
  (Android Studio SDK, Homebrew, dan manajer paket Linux).
- Deteksi perangkat: model, pabrikan, versi Android, tingkat SDK, dan jenis
  chipset (MediaTek, Qualcomm Snapdragon, atau Exynos).
- Strategi perintah versi-aware: perintah tambahan disusun sesuai tingkat SDK
  perangkat sehingga mencakup Android 4.x hingga Android 17, termasuk
  Android 16 (SDK 36) dan Android 17 (SDK 37) yang dijalankan dengan
  strategi metode utama tersendiri.
- Verifikasi hasil: membaca kembali nilai flag user_setup_complete dan
  device_provisioned sebelum dan sesudah proses, dilengkapi ringkasan jumlah
  perintah yang berhasil dan yang dilewati.
- Penanganan error menyeluruh tanpa traceback: ADB tidak ada, perangkat tidak
  terhubung, perangkat belum diizinkan (unauthorized), perintah gagal, batas
  waktu habis, dan Ctrl+C semuanya ditangani dengan pesan yang jelas.
- Tanpa dependensi pihak ketiga: hanya memakai pustaka standar Python.

## 2. Kompatibilitas

### Sistem Operasi Host

| Sistem Operasi | Status | Lokasi adb yang dicari |
| --- | --- | --- |
| Windows 10 / 11 | Didukung penuh | PATH, %LOCALAPPDATA%\Android\Sdk\platform-tools, C:\platform-tools |
| Linux | Didukung penuh | PATH, /usr/bin, /usr/local/bin, /snap/bin |
| macOS | Didukung penuh | PATH, /opt/homebrew/bin, /usr/local/bin, ~/Library/Android/sdk/platform-tools |

### Versi Android Perangkat

| Rentang Versi | Tingkat SDK | Perintah yang Dijalankan |
| --- | --- | --- |
| Android 4.0 - 4.4 | 14 - 19 | GSF Login, content insert, settings put (6 perintah) |
| Android 5.0 - 11 | 21 - 30 | GSF Login, content insert, content insert --user 0, settings put (7 perintah) |
| Android 12 - 15 | 31 - 35 | GSF Login (umumnya ditolak sistem dan dilewati), content insert, content insert --user 0, settings put sebagai metode utama (7 perintah) |
| Android 16 - 17 | 36 - 37 | GSF Login (umumnya ditolak sistem dan dilewati), content insert dan content insert --user 0 sebagai cadangan, settings put dijalankan lebih dulu sebagai metode utama (7 perintah) |

Catatan penting:

- Perintah am start ke aplikasi GSF Login umumnya hanya berhasil pada Android
  5 hingga 9. Pada versi yang lebih baru, perintah ini biasanya ditolak sistem
  dan dilaporkan sebagai peringatan tanpa menghentikan proses.
- Metode paling andal di Android 12 hingga 17 adalah perintah settings put
  secure user_setup_complete 1, yang selalu dijalankan sebagai bagian dari
  perintah tambahan. Pada Android 16 dan 17 (SDK 36/37), perintah ini
  dijalankan lebih dulu sebelum varian content karena menjadi metode utama
  versi terbaru, dan skrip menampilkan pemberitahuan dukungan Android 16/17.
- Untuk versi Android yang lebih baru dari 17, skrip tetap bekerja dengan
  strategi yang sama tanpa perubahan (penanganan SDK tinggi bersifat umum).
- Semua perintah dijalankan berurutan pada semua versi. Kesalahan satu
  perintah tidak menghentikan perintah berikutnya; perilaku ini sama dengan
  skrip batch asli.
- Perintah settings tersedia sejak Android 4.2. Bila perintah tidak tersedia
  pada perangkat, hasilnya hanya dilaporkan sebagai peringatan.

## 3. Persyaratan

1. Python 3.7 atau lebih baru pada komputer (tanpa pip install).
2. ADB (SDK Platform-Tools) yang terinstal di komputer.
3. Kabel USB yang baik untuk menghubungkan perangkat ke komputer.
4. Perangkat Android dengan USB debugging aktif dan izin debugging yang sudah
   diberikan (pop-up di layar perangkat diterima).

## 4. Instalasi

### Python

- Windows: unduh dari python.org, centang opsi "Add Python to PATH" saat
  instalasi.
- Linux: sudo apt install python3 (Debian/Ubuntu) atau paket setara pada
  distro lain.
- macOS: python3 sudah tersedia bawaan, atau brew install python.

### ADB di Windows

1. Unduh SDK Platform-Tools dari situs resmi Android Developers.
2. Ekstrak ke folder, misalnya C:\platform-tools.
3. Tambahkan folder tersebut ke PATH, atau taruh frp_bypass_adb.py di folder
   yang sama dengan adb.exe.

### ADB di Linux

- Debian/Ubuntu: sudo apt install adb
- Fedora: sudo dnf install android-tools
- Arch Linux: sudo pacman -S android-tools

### ADB di macOS

- Homebrew: brew install --cask android-platform-tools
- Atau unduh SDK Platform-Tools dari situs resmi Android Developers.

### Verifikasi Instalasi

Jalankan perintah berikut; bila nomor versi adb tampil, instalasi berhasil:

```
adb version
```

## 5. Cara Penggunaan

1. Aktifkan USB debugging pada perangkat melalui menu Opsi Pengembang. Cara
   membuka Opsi Pengembang: ketuk "Nomor build" (atau "Versi MIUI") tujuh
   kali pada menu Tentang Ponsel.
2. Sambungkan perangkat ke komputer dengan kabel USB.
3. Terima pop-up izin USB debugging pada layar perangkat bila muncul.
4. Jalankan skrip:
   - Windows: klik dua kali frp_bypass_adb.py, atau jalankan
     `python frp_bypass_adb.py` dari terminal.
   - Linux / macOS: `python3 frp_bypass_adb.py`
5. Skrip akan memeriksa ADB, menghubungkan perangkat (maksimal 3 percobaan
   dengan jeda 2 detik), menampilkan info perangkat, menjalankan perintah
   bypass, memverifikasi nilai flag, lalu menampilkan ringkasan.
6. Bila lebih dari satu perangkat terhubung, skrip meminta Anda memilih
   nomor perangkat agar tidak salah target.

Contoh keluaran:

```
================================
  FRP Bypass dengan ADB
================================

[i]   Memeriksa ketersediaan ADB...
[OK]  ADB ditemukan: /usr/bin/adb
[i]   Menghubungkan ke perangkat Android...
[OK]  Perangkat terhubung: R58N1234ABC
[i]   Info perangkat:
      Model        : Xiaomi Redmi Note 8 Pro
      Versi Android: 12 (SDK 31)
      Chipset      : MediaTek (MTK)
[i]   Menjalankan perintah untuk bypass FRP (7 perintah)...

      Nilai awal   : user_setup_complete=0, device_provisioned=0

[OK]  Membuka aplikasi GSF Login
[OK]  Membuka LoginActivity
[OK]  Menandai user_setup_complete=1 (perangkat MTK)
[OK]  Menandai user_setup_complete=1 (perangkat Snapdragon)
[OK]  user_setup_complete=1 via content --user 0 (Android 5 ke atas)
[OK]  user_setup_complete=1 via settings put (andal di Android 12+)
[OK]  device_provisioned=1 via settings put

[i]   Verifikasi nilai flag pada perangkat:
      user_setup_complete : 1
      device_provisioned  : 1
[OK]  user_setup_complete sudah bernilai 1 di perangkat.
[i]   Ringkasan: 7 perintah berhasil, 0 dilewati/gagal.

================================
  Proses Bypass Selesai
================================
```

## 6. Cara Kerja

Urutan proses dari awal sampai akhir:

1. Memeriksa ketersediaan ADB di sistem.
2. Mendeteksi perangkat lewat adb devices, maksimal 3 percobaan.
3. Membaca identitas perangkat lewat getprop: versi Android, tingkat SDK,
   pabrikan, model, dan chipset.
4. Membangunkan layar perangkat (input keyevent KEYCODE_WAKEUP) agar
   aktivitas yang dibuka langsung terlihat.
5. Menjalankan perintah dasar, urutan dan isinya identik dengan skrip batch
   asli.
6. Menjalankan perintah tambahan versi-aware sesuai tingkat SDK.
7. Membaca kembali nilai flag lewat settings get, memverifikasi hasil, dan
   menampilkan ringkasan.

### Daftar Perintah yang Dijalankan

Nomor 1 sampai 4 adalah perintah dasar (identik skrip batch asli). Nomor 5
sampai 7 adalah perintah tambahan untuk menjangkau semua versi Android.

1. `adb shell am start -n com.google.android.gsf.login/`
   Membuka aplikasi GSF Login. Berlaku umumnya pada Android 5 - 9.

2. `adb shell am start -n com.google.android.gsf.login.LoginActivity`
   Membuka LoginActivity untuk masuk akun Google. Berlaku umumnya pada
   Android 5 - 9.

3. `adb shell content insert --uri content://settings/secure --bind name:s:user_setup_complete --bind value:s:1`
   Menandai proses setup awal selesai. Berlaku pada Android 4.x ke atas.

4. Perintah nomor 3 diulang sekali.
   Perintah cadangan dari skrip asli untuk varian perangkat MTK dan
   Snapdragon. Berlaku pada semua versi.

5. `adb shell content insert --uri content://settings/secure --user 0 --bind name:s:user_setup_complete --bind value:s:1`
   Varian untuk perangkat multi-user atau profil kerja, menargetkan user 0.
   Dijalankan hanya bila tingkat SDK 21 ke atas (Android 5+). Sintaks
   mengikuti dokumentasi AOSP: content insert --uri URI [--user USER].

6. `adb shell settings put secure user_setup_complete 1`
   Metode penandaan setup selesai yang paling andal, terutama di Android 12
   hingga 17 bila content insert ditolak sistem. Pada Android 16/17
   perintah ini dijalankan lebih dulu di antara perintah tambahan.

7. `adb shell settings put global device_provisioned 1`
   Flag pendamping agar perangkat dianggap sudah terprovision sehingga
   setup wizard tidak dimunculkan ulang.

### Penjelasan Flag

- user_setup_complete (namespace secure): bernilai 1 berarti sistem
  menganggap proses setup awal sudah selesai, sehingga setup wizard dan
  verifikasi FRP tidak dimunculkan ulang setelah restart.
- device_provisioned (namespace global): bernilai 1 berarti perangkat sudah
  terprovision; flag pendamping untuk langkah sebelumnya.

## 7. Keterangan Status Output

| Tanda | Warna | Arti |
| --- | --- | --- |
| [OK] | hijau | Perintah berhasil dijalankan. |
| [!] | kuning | Peringatan: perintah dilewati atau nilai flag belum sesuai; proses tetap berjalan. |
| [X] | merah | Galat yang menghentikan proses (misalnya ADB tidak ada atau tidak ada perangkat). |
| [i] | cyan | Informasi progres. |

## 8. Penyelesaian Masalah

| Gejala | Kemungkinan Penyebab | Solusi |
| --- | --- | --- |
| ADB tidak ditemukan | ADB belum terinstal atau belum ada di PATH | Instal SDK Platform-Tools, tambahkan folder ke PATH, atau taruh skrip di folder yang sama dengan adb |
| Tidak ada perangkat terhubung | Kabel USB longgar, USB debugging mati, atau driver belum terpasang | Coba kabel dan port USB lain, aktifkan USB debugging, pasang driver pabrikan di Windows |
| Perangkat unauthorized | Pop-up izin USB debugging belum diterima | Buka pop-up di layar perangkat lalu pilih Izinkan |
| Lebih dari satu perangkat | Beberapa perangkat tersambung bersamaan | Pilih nomor perangkat yang benar saat diminta skrip |
| am start gagal di Android 10 ke atas | Aplikasi GSF Login dibatasi di versi Android baru | Wajar dan tidak berbahaya; skrip otomatis melanjutkan ke metode settings put |
| user_setup_complete belum bernilai 1 | Sistem menolak perubahan flag | Periksa pesan [!] di atas, jalankan ulang skrip, atau selesaikan setup wizard secara manual |
| Skrip tertutup cepat di Windows | Dijalankan dengan pythonw tanpa jendela | Jalankan dengan python frp_bypass_adb.py dari Command Prompt, atau klik dua kali file .py |

## 9. Struktur Kode

| Bagian | Fungsi |
| --- | --- |
| cari_adb | Mencari executable adb di PATH dan lokasi instalasi umum per OS |
| daftar_perangkat | Mengurai output adb devices menjadi daftar serial dan status |
| tunggu_perangkat | Mencoba koneksi hingga 3 kali; meminta pilihan bila banyak perangkat |
| pilih_perangkat | Menu pemilihan perangkat saat lebih dari satu perangkat terhubung |
| baca_info_perangkat | Membaca properti getprop: versi, SDK, pabrikan, model, chipset |
| deteksi_chipset | Mengenali MediaTek, Qualcomm Snapdragon, atau Exynos |
| bangun_perintah_tambahan | Menyusun perintah tambahan sesuai tingkat SDK |
| baca_flag | Membaca nilai user_setup_complete dan device_provisioned |
| jalankan_bypass | Menjalankan semua perintah, verifikasi flag, dan ringkasan hasil |
| jalankan | Eksekusi subprocess dengan decode UTF-8 aman dan batas waktu |
| Warna | Pewarna terminal ANSI dengan fallback otomatis di semua OS |

## 10. Batasan dan Catatan Penting

- Gunakan hanya pada perangkat milik Anda sendiri. Penggunaan pada perangkat
  yang bukan milik Anda dapat melanggar hukum dan peraturan setempat.
- Skrip memerlukan USB debugging yang sudah aktif dan diizinkan di perangkat.
  Tanpa izin tersebut, skrip tidak dapat bekerja karena ADB tidak menerima
  koneksi.
- Keberhasilan bergantung pada merek, model, dan ROM perangkat. Pada sebagian
  perangkat Android 12 hingga 17, proteksi FRP tidak dapat dilewati hanya
  dengan ADB dan memerlukan metode lain.
- Skrip tidak menghapus akun Google dan tidak menembus keamanan secara
  paksa; ia hanya menjalankan perintah ADB standar, membaca status flag, dan
  melaporkan hasilnya apa adanya.
- Nilai flag yang berhasil diubah perlu diuji dengan me-restart perangkat
  untuk memastikan setup wizard tidak dimunculkan ulang.

## 11. Riwayat Versi

| Versi | Perubahan |
| --- | --- |
| 1.0 | Skrip batch asli: cek ADB, adb devices, 4 perintah bypass, jeda di akhir |
| 2.0 | Porting ke Python; lintas platform (Windows/Linux/macOS); penanganan error menyeluruh; deteksi status perangkat; pilihan multi-perangkat |
| 2.1 | Dukungan seluas mungkin versi Android (4.x - 15): deteksi versi, SDK, dan chipset; perintah tambahan versi-aware (content --user 0 dan settings put); verifikasi flag sebelum dan sesudah proses; ringkasan hasil; dokumentasi README |
| 2.2 | Dukungan Android 16 dan 17 (SDK 36 - 37): settings put dijalankan lebih dulu sebagai metode utama versi terbaru; pemberitahuan dukungan saat perangkat Android 16/17 terdeteksi; tabel kompatibilitas diperbarui; strategi tetap berlaku untuk versi lebih baru |
