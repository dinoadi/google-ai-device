#!/bin/sh
# Pasang Phonesky (Play Store) sebagai system app. Exit non-zero bila ada yang gagal.
set -e
echo "--- Play Store setup: GMS must already exist on google_apis image ---"
adb shell pm path com.google.android.gms | grep -q package: || { echo GMS_MISSING; exit 1; }
echo "--- Play Store setup: root + disable verity ---"
adb root
adb shell avbctl disable-verification
echo "--- Play Store setup: reboot 1 ---"
adb reboot
adb wait-for-device
for i in $(seq 1 90); do if [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ]; then echo BOOTED; break; fi; sleep 2; done
if [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" != "1" ]; then echo BOOT_TIMEOUT; exit 1; fi
adb root
adb remount
adb shell 'touch /system/.wtest && rm /system/.wtest && echo SYSTEM_RW' | grep -q SYSTEM_RW || { echo SYSTEM_NOT_RW; exit 1; }
echo "--- Play Store setup: push Phonesky + permissions ---"
adb push gapps/Phonesky.apk /system/priv-app/Phonesky.apk
adb shell chmod 644 /system/priv-app/Phonesky.apk
adb push gapps/com.android.vending.xml /system/etc/permissions/com.android.vending.xml
adb shell chmod 644 /system/etc/permissions/com.android.vending.xml
echo "--- Play Store setup: reboot 2 ---"
adb reboot
adb wait-for-device
for i in $(seq 1 90); do if [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ]; then echo BOOTED; break; fi; sleep 2; done
if [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" != "1" ]; then echo BOOT_TIMEOUT; exit 1; fi
adb root
echo "--- Play Store setup: verify ---"
adb shell pm path com.android.vending | grep -q package: || { echo PLAYSTORE_MISSING; exit 1; }
adb shell monkey -p com.android.vending -c android.intent.category.LAUNCHER 1
sleep 5
adb shell pidof com.android.vending
echo PLAYSTORE_OK
