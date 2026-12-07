"""Log in a Google account on the emulator, retry-tolerant.

Drives the Settings > Add account > Google flow with the toolkit's own
UI primitives, retrying the fragile transitions instead of the toolkit's
one-shot add_account(): the email page's Next tap is retried until the
password page actually appears, the password step is retried the same
way, and every phase logs the visible screen text (credentials redacted)
so a blocking screen is identifiable from the CI log.

The whole flow is wrapped in attempt_login() and retried up to 3 times
from the top: the sign-in WebView is flaky at every transition (it has
bounced back to the "Add an account" chooser, to the home screen, and
to blank screens on different runs), so a bounce anywhere restarts the
flow instead of failing the run.

No concurrent UI dumping: all captures are sequential, so dumps cannot
kill each other. Nothing here touches checkout: this only logs an account
in so --list can read offers; checkout still needs the user's explicit
confirmation and is never executed in CI.
"""
import os, sys, time, re, json, urllib.request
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

def notify_telegram(text):
    """Send text to Sir on Telegram the moment it happens.

    Used for the Google Prompt number: it must reach Sir in seconds,
    not after the run ends. Best-effort, never breaks the login flow.
    Credentials come from the workflow env (GitHub Secrets); the token
    is never printed or stored here.
    """
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return
    try:
        data = json.dumps({"chat_id": chat, "text": text}).encode()
        req = urllib.request.Request(
            "https://api.telegram.org/bot" + token + "/sendMessage",
            data=data, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:
        print(f"telegram notify failed: {e}", flush=True)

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

def tap_agree_button():
    """Tap the 'I Agree' button on the Play Terms Welcome screen.

    tap_text() is unreliable here: the agreement prose itself contains
    "I Agree" ("By clicking 'I Agree,'..."), so a substring tap lands on
    static text instead of the button. Parse the UI XML directly, find the
    node whose text is exactly 'I Agree' (fallback 'Agree') with real
    bounds, tap its center. Logs the candidates so the next log shows
    what the screen really held.
    """
    try:
        xml = ultra0.ui_xml()
    except Exception as e:
        print(f"agree-button: ui capture failed: {e}", flush=True)
        return False
    cands = []
    targets = {}
    for m in re.finditer(r"<node[^>]*>", xml):
        s = m.group(0)
        t = re.search(r'text="([^"]*)"', s)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', s)
        c = re.search(r'clickable="(true|false)"', s)
        text = t.group(1) if t else ""
        if "Agree" in text or "agree" in text:
            cands.append((text[:40],
                          b.group(0) if b else "no-bounds",
                          c.group(1) if c else "no-clickable"))
        if t and b and text in ("I Agree", "Agree"):
            x1, y1, x2, y2 = (int(v) for v in b.groups())
            if x2 > x1 and y2 > y1 and text not in targets:
                targets[text] = ((x1 + x2) // 2, (y1 + y2) // 2)
    print(f"agree-button: candidates: {cands}", flush=True)
    for label in ("I Agree", "Agree"):
        if label in targets:
            ultra0.tap(*targets[label])
            print(f"agree-button: tapped {label!r} at {targets[label]}",
                  flush=True)
            return True
    return False

def wait_phone_approval(timeout=300):
    """Wait for the account after the owner approves the Google Prompt.

    The flow often lands on the Play Terms "Welcome" screen first, where
    the account is only added after tapping "I Agree" — so watch for that
    screen and tap it instead of waiting blindly for the account.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if account_added():
            return True
        t = screen_text()
        if "I Agree" in t and "Terms of Service" in t:
            tap_agree_button()
            time.sleep(3)
            continue
        if ultra0.tap_text("\u4ee5\u540e\u518d\u8bf4", "Not now"):
            time.sleep(3)
            continue
        if ultra0.tap_text("\u53d6\u6d88", "Skip", "\u8df3\u8fc7"):
            time.sleep(2)
            continue
        time.sleep(5)
    return account_added()

def on_email_page():
    t = screen_text()
    return "Forgot email" in t and "Forgot password" not in t

def on_password_page():
    return "Forgot password" in screen_text()

def on_2step_page():
    t = screen_text()
    return ("2-Step" in t or "Enter verification code" in t
            or "\u4e24\u6b65\u9a8c\u8bc1" in t or "\u8f93\u5165\u9a8c\u8bc1\u7801" in t)

def extract_prompt_number(text):
    """The challenge number on the Google Prompt screen.

    The screen also mentions "iPhone 11", so the first 2-digit number is
    not necessarily the challenge number. The real number appears either
    as its own UI node ("... | 74 | Open the Gmail app ...") or in the
    phrase "then tap 74 on your phone". Prefer those; fall back to the
    first 2-digit number.
    """
    for seg in text.split(" | "):
        if re.fullmatch(r"\d{2}", seg.strip()):
            return seg.strip()
    m = re.search(r"tap (\d{2}) on your phone", text)
    if m:
        return m.group(1)
    m = re.search(r"\b(\d{2})\b", text)
    return m.group(1) if m else "?"

def on_phone_prompt_page():
    """Google Prompt 2FA: 'Verify it's you' + notification sent to a phone.
    Waitable: the account owner taps Yes + the shown number on their phone.
    """
    t = screen_text()
    return "Verify it" in t and (
        "sent a notification" in t or "Open the Gmail app" in t
        or "tap Yes on the prompt" in t)

def on_playstore_signin_page():
    """Play Store sign-in landing: 'Sign in to find the latest Android
    apps...' — the Add Account flow sometimes lands here instead of the
    Google sign-in WebView. Its "Sign in" button leads to the email page.
    """
    return "Sign in to find the latest Android apps" in screen_text()

def on_signin_with_ease_page():
    """Google's phone-number account discovery screen ('Sign in with
    ease | We can search for accounts connected to this phone number
    ... | SKIP | NEXT') — it has no email field, so typing the email
    silently fails here. Tapping SKIP reaches the real email page.
    (First seen in run #17 attempt 3: all 3 email attempts stuck on it.)
    """
    return "Sign in with ease" in screen_text()

def on_captcha_page():
    t = screen_text()
    return any(k in t for k in (
        "prove you are not a robot", "Verify it's you", "Verify your identity",
        "Confirm it's you", "enter your phone number",
        "\u8bc1\u660e\u60a8\u4e0d\u662f\u81ea\u52a8\u7a0b\u5e8f",
        "\u9a8c\u8bc1\u8eab\u4efd", "\u8bf7\u8f93\u5165\u7535\u8bdd\u53f7\u7801",
        "\u65e0\u6cd5\u9a8c\u8bc1", "\u786e\u8ba4\u662f\u60a8\u672c\u4eba"))

def tap_next():
    return ultra0.tap_text("\u4e0b\u4e00\u6b65", "Next")

def clear_and_type(text):
    pos = ultra0.find_edit()
    if not pos:
        return False
    ultra0.tap(*pos)
    time.sleep(0.8)
    ultra0.sh("shell", "input keyevent 123")  # move cursor to end
    for _ in range(60):
        ultra0.sh("shell", "input keyevent 67")  # backspace
    ultra0.type_text(text)
    time.sleep(2)
    return True

before = len(ultra0.accounts_on_device())
account_added = lambda: len(ultra0.accounts_on_device()) > before

def attempt_login():
    """One full pass through Add account > Google > email > password >
    2FA/consent. Returns True once the account is on the device."""
    ultra0.sh("shell", "am start -a android.settings.ADD_ACCOUNT_SETTINGS")
    time.sleep(3)
    ultra0.tap_text("Google", exact=True) or ultra0.tap_text("Google")
    time.sleep(5)
    log_screen("after-open-google-signin")

    # The Add Account flow sometimes lands on the Play Store sign-in landing
    # instead of the Google sign-in WebView. Tap its "Sign in" button once
    # here so the email phase starts on the real email page.
    if on_playstore_signin_page():
        ultra0.tap_text("Sign in", exact=True) or ultra0.tap_text("Sign in")
        time.sleep(5)
        log_screen("after-playstore-signin-tap")

    # ---- email phase: retry Next until the password page appears ----
    email_done = False
    for attempt in range(3):
        if account_added():
            email_done = True
            break
        if on_password_page():
            email_done = True
            break
        if on_playstore_signin_page():
            ultra0.tap_text("Sign in", exact=True) or ultra0.tap_text("Sign in")
            time.sleep(5)
            if wait_for(lambda: on_email_page() or on_password_page()
                        or account_added(), timeout=20):
                continue
            log_screen(f"email-attempt-{attempt + 1}-playstore-signin-stuck")
            continue
        if on_signin_with_ease_page():
            ultra0.tap_text("SKIP", exact=True) or ultra0.tap_text("SKIP")
            time.sleep(5)
            if wait_for(lambda: on_email_page() or on_password_page()
                        or account_added(), timeout=20):
                continue
            log_screen(f"email-attempt-{attempt + 1}-signin-ease-stuck")
            continue
        clear_and_type(EMAIL)
        tap_next()
        time.sleep(3)
        if wait_for(lambda: on_password_page() or account_added(), timeout=20):
            email_done = True
            break
        # Next may have been swallowed (WebView tap / slow load): focus the
        # field and press Enter as a fallback, then try Next once more.
        pos = ultra0.find_edit()
        if pos:
            ultra0.tap(*pos)
            time.sleep(1)
            ultra0.sh("shell", "input keyevent 66")  # Enter
            time.sleep(3)
            if wait_for(lambda: on_password_page() or account_added(), timeout=15):
                email_done = True
                break
        log_screen(f"email-attempt-{attempt + 1}-stuck")
    if not email_done:
        log_screen("email-phase-failed")
        return False

    # ---- password phase: retry until the account is added or 2FA appears ----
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
        # advance through post-login consent screens
        unknown_rounds = 0
        for _ in range(30):
            if account_added():
                login_done = True
                break
            if on_phone_prompt_page():
                num = extract_prompt_number(screen_text())
                print(f"PHONE_APPROVAL_WAIT: Google meminta persetujuan di ponsel "
                      f"(ketuk Yes lalu angka {num}). Menunggu hingga 5 menit...",
                      flush=True)
                notify_telegram(
                    "Verifikasi Google Prompt: buka Gmail di HP, ketuk Yes, "
                    f"lalu ketuk angka {num}.")
                if wait_phone_approval(timeout=300):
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
            if ultra0.tap_text("\u4ee5\u540e\u518d\u8bf4", "Not now"):
                time.sleep(3)
                continue
            if ultra0.tap_text("\u6211\u540c\u610f", "I agree"):
                time.sleep(5)
                continue
            if ultra0.tap_text("\u53d6\u6d88", "Skip", "\u8df3\u8fc7"):
                time.sleep(2)
                continue
            # Unknown screen: do NOT give up at once — the sign-in WebView
            # often sits on a transient "Checking info..." screen while the
            # real next screen loads. Only fail after it stays unknown.
            unknown_rounds += 1
            if unknown_rounds >= 10:
                log_screen("post-login-unknown-screen")
                break
            time.sleep(5)
            continue
        else:
            login_done = account_added()
    return login_done

# ---- outer retry: a bounce anywhere restarts the whole flow ----
login_ok = False
for outer in range(3):
    if attempt_login():
        login_ok = True
        break
    print(f"LOGIN attempt {outer + 1} failed; retrying from the start...",
          flush=True)
    time.sleep(5)

if account_added():
    notify_telegram("Login Google di emulator BERHASIL. Lanjut cek penawaran.")
    print("LOGIN_OK")
    sys.exit(0)
log_screen("final")
notify_telegram("Login Google di emulator GAGAL. Cek log run untuk penyebabnya.")
print("LOGIN_FAILED")
sys.exit(1)
