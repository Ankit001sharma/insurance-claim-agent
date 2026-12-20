"""Sign-in for the web app: one shared password (APP_PASSWORD) and a signed session cookie.

Every /api route answers only a signed-in browser, except /api/health, /api/login and /api/logout, and
/api/reminders/run, which checks its own token (Cloud Scheduler has no cookie).
The cookie holds an expiry time and an HMAC-SHA256 signature made with SESSION_SECRET, so no session
store is needed. Changing SESSION_SECRET or APP_PASSWORD signs everyone out.
With no APP_PASSWORD the app refuses to start unless ALLOW_NO_PASSWORD=1 (local development only).
Settings are read when asked, so tests can change them.
"""
import hashlib
import hmac
import os
import time

from backend.core.config import flag

COOKIE = "cf_session"
MAX_AGE_SECONDS = 7 * 24 * 3600
OPEN_PATHS = {"/api/health", "/api/login", "/api/logout", "/api/reminders/run"}
MIN_SECRET_LENGTH = 32


def password() -> str:
    return os.getenv("APP_PASSWORD", "")


def required() -> bool:
    """True when a password is set: the API then answers only signed-in browsers."""
    return bool(password())


def check_settings() -> None:
    """Called at start-up. Raises RuntimeError rather than run unprotected or unable to sign sessions."""
    if not required():
        if flag("ALLOW_NO_PASSWORD"):
            return
        raise RuntimeError("APP_PASSWORD is not set. Set APP_PASSWORD and SESSION_SECRET, or set "
                           "ALLOW_NO_PASSWORD=1 for local development only.")
    if len(os.getenv("SESSION_SECRET", "")) < MIN_SECRET_LENGTH:
        raise RuntimeError(f"SESSION_SECRET must be at least {MIN_SECRET_LENGTH} random characters when "
                           "APP_PASSWORD is set, e.g. python -c \"import secrets; print(secrets.token_hex(32))\"")


def _sign(expires: str) -> bytes:
    # The password is part of what is signed, so changing it ends every session.
    text = f"{expires}|{password()}".encode()
    return hmac.new(os.getenv("SESSION_SECRET", "").encode(), text, hashlib.sha256).hexdigest().encode()


def password_ok(given: str) -> bool:
    return required() and hmac.compare_digest(given.encode(), password().encode())


def new_token(now: float | None = None) -> str:
    expires = str(int((now if now is not None else time.time()) + MAX_AGE_SECONDS))
    return f"{expires}.{_sign(expires).decode()}"


def token_ok(token: str | None, now: float | None = None) -> bool:
    """A cookie value we signed, not yet expired."""
    expires, _, signature = (token or "").partition(".")
    if not expires.isdigit() or not hmac.compare_digest(signature.encode(), _sign(expires)):
        return False
    return int(expires) > (now if now is not None else time.time())


def allowed(path: str, cookies: dict) -> bool:
    """May this request go through? Only /api routes are protected; the web app's files are not."""
    if not required() or not path.startswith("/api/") or path in OPEN_PATHS:
        return True
    return token_ok(cookies.get(COOKIE))


def signed_in(cookies: dict) -> bool:
    return not required() or token_ok(cookies.get(COOKIE))
