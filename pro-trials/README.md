# Pro Trial Stacking — bundle update (Des 2026)

Alat penumpuk trial Google AI Pro dari zip update Sir (sipalingsatset.zip,
Des 2026). Bukan pengganti toolkit upstream — ini bundle mandiri.

## Isi

- `pro_trials.py` — env check + scan trial gratis (harga 0, 15 bulan dikecualikan)
  + buka SATU lembar checkout Play berisi semua trial. **Subscribe tetap
  ditekan manual 2x oleh pengguna** — tidak ada pembelian otomatis.
- `setup_env.py` — setup lingkungan (Python + frida + adb + emulator).
- `_plan_a_lib/` — modul billing Plan A (multiline_ultra, plan_a_device,
  plan_a_envcheck) + `modules/module_910.apk` (Billing 9.1.0).
- `*.bat` — launcher Windows (MuMu / emulator lokal).

## Pakai

- Windows (MuMu): klik `00_环境自检与修复.bat` dulu, lalu
  `开通Pro试用叠加.bat`. Atau `只扫描_不开单.bat` untuk scan saja.
- CLI: `python pro_trials.py --scan` (scan saja) atau
  `python pro_trials.py` (scan + buka checkout).

## Catatan penting

- Bundle ini TIDAK menimpa toolkit upstream yang dipakai workflow CI
  (`git clone hoangsvit/google-ai` tiap run). Workflow `--check` / `--list`
  tidak berubah.
- `multiline_ultra.py` di sini adalah versi Plan A lama (pra-ePlus):
  tidak ada verifikasi akun/perangkat ala ePlus, SKU Ultra berbeda
  (`g1.2tb.ai.annual`), dan preferensi offer tahunan (P1Y). Karena itu
  tidak cocok sebagai pengganti file upstream — dipakai di dalam bundle ini
  saja.
- `module_910.apk` identik dengan yang sudah ada di upstream
  (md5 93b738fbd7d39682adcbc123decc4aad).
- Quirk bawaan: mode check di `一键安装环境.bat` memanggil `pro0.py`
  yang tidak ada di bundle ini.
