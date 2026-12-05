import os, sys
sys.path.insert(0, "toolkit")
import ultra0
ultra0.ADB = ultra0.find_adb()
ultra0.pick_device("emulator-5554")
ok = ultra0.add_account(
    os.environ["GOOGLE_EMAIL"],
    os.environ["GOOGLE_PASSWORD"],
    os.environ.get("GOOGLE_TOTP_SECRET", ""),
)
print("LOGIN_OK" if ok else "LOGIN_FAILED")
sys.exit(0 if ok else 1)
