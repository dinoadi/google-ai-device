"""Log in a Google account on the emulator, with screen diagnostics.

Wraps the toolkit's own add_account(). If it hits an unrecognized screen,
a background watcher has been snapshotting the visible screen text every
few seconds; on failure the last snapshots are printed so the blocking
screen can be identified from the CI log. No credentials are ever printed:
email and password are redacted from all diagnostic output.
"""
import os, sys, threading, time
sys.path.insert(0, "toolkit")
import ultra0
ultra0.ADB = ultra0.find_adb()
ultra0.pick_device("emulator-5554")

EMAIL = os.environ["GOOGLE_EMAIL"]
PASSWORD = os.environ["GOOGLE_PASSWORD"]
TOTP_SECRET = os.environ.get("GOOGLE_TOTP_SECRET", "")

def redact(s):
    for secret in (EMAIL, PASSWORD):
        if secret:
            s = s.replace(secret, "***")
    return s

snapshots = []
stop = threading.Event()

def watcher():
    while not stop.is_set():
        try:
            xml = ultra0.ui_xml()
            text = " | ".join(
                n["text"] for n in ultra0.nodes(xml) if n["text"]
            )
            try:
                act = ultra0.sh(
                    "shell",
                    "dumpsys activity activities | grep -m1 'ResumedActivity'",
                ).strip()
            except Exception:
                act = ""
            snapshots.append((time.strftime("%H:%M:%S"), act, text[:600]))
            if len(snapshots) > 120:
                snapshots.pop(0)
        except Exception as e:
            snapshots.append((time.strftime("%H:%M:%S"), "watcher-error", str(e)[:200]))
        stop.wait(6)

t = threading.Thread(target=watcher, daemon=True)
t.start()
ok = ultra0.add_account(EMAIL, PASSWORD, TOTP_SECRET)
stop.set()
if not ok:
    print("=== DIAG: last screen snapshots (oldest first) ===")
    for ts, act, text in snapshots[-12:]:
        print(f"[{ts}] activity: {redact(act)}")
        print(f"[{ts}] screen text: {redact(text)}")
    try:
        print("=== DIAG: accounts on device ===")
        print(redact("\n".join(ultra0.accounts_on_device()) or "(none)"))
    except Exception as e:
        print(f"=== DIAG: accounts check failed: {e}")
    print("=== DIAG end ===")
print("LOGIN_OK" if ok else "LOGIN_FAILED")
sys.exit(0 if ok else 1)
