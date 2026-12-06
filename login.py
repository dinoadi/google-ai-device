"""Log in a Google account on the emulator, retry-tolerant.

Drives the Settings > Add account > Google flow with the toolkit's own
UI primitives, retrying the fragile transitions instead of the toolkit's
one-shot add_account(): the email page's Next tap is retried until the
password page actually appears, the password step is retried the same
way, and every phase logs the visible screen text (credentials redacted)
so a blocking screen is identifiable from the CI log.

No concurrent UI dumping: all captures are sequential, so dumps cannot
kill each other. Nothing here touches checkout: this only logs an account
in so --list can read offers; checkout still needs the user's explicit
confirmation and is never executed in CI.
"""
import os, sys, time, re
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

def screen_text():
    try:
        xml = ultra0.ui_xml()
        return " | ".join(n["text"] for n in ultra0.nodes(xml) if n["text"])
    except Exception as e:
        return f"<ui capture failed: {e}>"

def log_screen(tag):
    print(f"SCREEN [{tag}]: {redact(screen_text()[:800])}", flush=True)

def wait_for(cond, timeout=30, interval=2):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if cond():
                return True
        except Exception:
            pass
        time.sleep(interval)
    return False

def on_email_page():
    t = screen_text()
    return "Forgot email" in t and "Forgot password" not in t

def on_password_page():
    return "Forgot password" in screen_text()

def on_2step_page():
    t = screen_text()
    return ("2-Step" in t or "Enter verification code" in t
            or "二步验证" in t or "输入验证码" in t)

def on_phone_prompt_page():
    """Google Prompt 2FA: 'Verify it's you' + notification sent to a phone.
    Waitable: the account owner taps Yes + the shown number on their phone.
    """
    t = screen_text()
    return "Verify it" in t and (
        "sent a notification" in t or "Open the Gmail app" in t
        or "tap Yes on the prompt" in t)

def on_captcha_page():
    t = screen_text()
    return any(k in t for k in (
        "prove you are not a robot", "Verify it's you", "Verify your identity",
        "Confirm it's you", "enter your phone number",
        "证明您不是自动程序",
        "验证身份", "请输入电话号码",
        "无法验证", "确认是您本人"))

def tap_next():
    return ultra0.tap_text("下一步", "Next")

def clear_and_type(text):
    pos = ultra0.find_edit()
    if not pos:
        return False
    ultra0.tap(*pos)
    time.sleep(0.8)
    ultra0.sh("shell", "input keyevent 123")
    for _ in range(60):
        ultra0.sh("shell", "input keyevent 67")
    ultra0.type_text(text)
    time.sleep(2)
    return True

before = len(ultra0.accounts_on_device())
account_added = lambda: len(ultra0.accounts_on_device()) > before

ultra0.sh("shell", "am start -a android.settings.ADD_ACCOUNT_SETTINGS")
time.sleep(3)
ultra0.tap_text("Google", exact=True) or ultra0.tap_text("Google")
time.sleep(5)
log_screen("after-open-google-signin")

email_done = False
for attempt in range(3):
    if account_added():
        email_done = True
        break
    if on_password_page():
        email_done = True
        break
    clear_and_type(EMAIL)
    tap_next()
    time.sleep(3)
    if wait_for(lambda: on_password_page() or account_added(), timeout=20):
        email_done = True
        break
    pos = ultra0.find_edit()
    if pos:
        ultra0.tap(*pos)
        time.sleep(1)
        ultra0.sh("shell", "input keyevent 66")
        time.sleep(3)
        if wait_for(lambda: on_password_page() or account_added(), timeout=15):
            email_done = True
            break
    log_screen(f"email-attempt-{attempt + 1}-stuck")
if not email_done:
    log_screen("email-phase-failed")
    print("LOGIN_FAILED")
    sys.exit(1)

login_done = False
for attempt in range(3):
    if account_added():
        login_done = True
        break
    if not on_password_page():
        log_screen(f"password-attempt-{attempt + 1}-not-on-password-page")
        break
    clear_and_type(PASSWORD)
    tap_next()
    time.sleep(3)
    if wait_for(lambda: account_added() or on_2step_page()
                or on_captcha_page() or not on_password_page(),
                timeout=25):
        if account_added():
            login_done = True
        break
    log_screen(f"password-attempt-{attempt + 1}-stuck")
if not login_done and not account_added():
    if on_2step_page() and TOTP_SECRET and ultra0.find_edit():
        code = ultra0.totp(TOTP_SECRET)
        ultra0.tap(*ultra0.find_edit())
        ultra0.type_text(code)
        time.sleep(1)
        tap_next()
        time.sleep(8)
    unknown_rounds = 0
    for _ in range(30):
        if account_added():
            login_done = True
            break
        if on_phone_prompt_page():
            m = re.search(r"\b(\d{2})\b", screen_text())
            num = m.group(1) if m else "?"
            print(f"PHONE_APPROVAL_WAIT: Google meminta persetujuan di ponsel "
                  f"(ketuk Yes lalu angka {num}). Menunggu hingga 5 menit...",
                  flush=True)
            if wait_for(account_added, timeout=300, interval=5):
                login_done = True
                break
            log_screen("phone-approval-timeout")
            break
        if on_captcha_page():
            log_screen("captcha-or-identity-verification")
            break
        if on_2step_page():
            log_screen("two-step-verification-unresolved")
            break
        if ultra0.tap_text("以后再说", "Not now"):
            time.sleep(3)
            continue
        if ultra0.tap_text("我同意", "I agree"):
            time.sleep(5)
            continue
        if ultra0.tap_text("取消", "Skip", "跳过"):
            time.sleep(2)
            continue
        unknown_rounds += 1
        if unknown_rounds >= 10:
            log_screen("post-login-unknown-screen")
            break
        time.sleep(5)
        continue
    else:
        login_done = account_added()

if account_added():
    print("LOGIN_OK")
    sys.exit(0)
log_screen("final")
print("LOGIN_FAILED")
sys.exit(1)
