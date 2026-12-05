import sys, time
sys.path.insert(0, "toolkit")
import ultra0
ultra0.ADB = ultra0.find_adb()
ultra0.pick_device("emulator-5554")
PKG_ONE = "com.google.android.apps.subscriptions.red"
if ultra0.sh("shell", "pm path " + PKG_ONE).strip():
    print("GOOGLE_ONE_ALREADY_INSTALLED")
    sys.exit(0)
ultra0.sh("shell", "am start -a android.intent.action.VIEW -d 'https://play.google.com/store/apps/details?id=" + PKG_ONE + "' -p com.android.vending")
time.sleep(8)
for _ in range(3):
    if ultra0.tap_text("Not now", "Skip"):
        time.sleep(2)
if not ultra0.tap_text("Install"):
    print("INSTALL_BUTTON_NOT_FOUND")
    sys.exit(1)
for _ in range(90):
    time.sleep(2)
    if ultra0.sh("shell", "pm path " + PKG_ONE).strip():
        print("GOOGLE_ONE_INSTALLED")
        sys.exit(0)
print("GOOGLE_ONE_INSTALL_TIMEOUT")
sys.exit(1)
