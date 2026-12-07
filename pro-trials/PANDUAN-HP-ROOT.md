# Jalankan Pro Trial Stacking di HP Root (bukan emulator)

Bundle `pro-trials/` memang dirancang untuk perangkat Android yang sudah root —
bisa emulator (MuMu/LDPlayer/BlueStacks) atau HP fisik yang sudah root.
HP tidak perlu di-root ulang; yang dicek adalah root yang sudah ada.

## Syarat

- HP Android sudah root (Sir bilang sudah — env check di bawah yang memastikan).
- Laptop Windows + Python 3.9+ + kabel USB.
- HP sudah login akun Google, Play Store + Google One terpasang.
- Akun Google itu belum punya langganan Google One aktif.

## Langkah

1. **Di laptop:** download repo ini
   (https://github.com/dinoadi/google-ai-device/archive/refs/heads/main.zip)
   atau `git clone https://github.com/dinoadi/google-ai-device.git`,
   lalu buka folder `pro-trials/`.
2. **Install Python 3.9+** (saat install, centang "Add python.exe to PATH").
   adb: biarkan script yang mencari/mengunduh platform-tools sendiri.
3. **Di HP:** Settings → About phone → ketuk "Build number" 7x →
   Developer options → nyalakan **USB debugging** → colok USB ke laptop →
   izinkan "Allow USB debugging" (centang "Always allow").
4. **Cek cepat root (opsional):** di laptop jalankan
   `adb devices` (HP harus muncul), lalu `adb shell su -c id`.
   Harus muncul `uid=0(root)`. Kalau "Permission denied" / tidak ada `su`,
   berarti HP belum root.
5. **Env check:** klik dua kali `00_环境自检与修复.bat`.
   Tunggu sampai muncul `[OK] 环境自检通过`. Kalau gagal di root, berhenti —
   jalur HP tidak bisa, kembali ke emulator/Actions.
6. **Scan dulu (tanpa checkout):** klik dua kali `只扫描_不开单.bat`.
   Ini hanya menampilkan trial gratis yang tersedia.
7. **Lanjut buka checkout:** klik dua kali `开通Pro试用叠加.bat`.
   Periksa lembar checkout: hari ini harus **US$0.00**.
   Lalu tap **[Subscribe] 2x manual** (dua kali, ada halaman konfirmasi di antaranya).
   Saat "processing" ±15 detik, jangan putus USB maupun internet.

## Yang perlu diingat

- Tiap trial punya tanggal kedaluwarsa sendiri-sendiri. Kalau tidak mau
  ditagih (umumnya $19.99/bulan per trial setelah masa gratis habis),
  batalkan masing-masing sebelum tanggalnya di Play → Pembayaran & langganan.
- HP harus tetap tersambung USB selama proses berjalan.
- Kalau env check bilang tidak root padahal Sir yakin sudah root:
  cek lagi Magisk/SuperSU-nya aktif atau tidak, dan USB debugging sudah
  diizinkan untuk laptop itu.
