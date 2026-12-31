"""Sign-in for the web app: one account per advisor (backend/store.py) and a signed session cookie.

Every /api route answers only a signed-in advisor, except /api/health, /api/login and /api/logout, and
/api/reminders/run, which checks its own token (Cloud Scheduler has no cookie).
The cookie holds the advisor's id, an expiry time and an HMAC-SHA256 signature made with SESSION_SECRET.
The advisor's session version is part of what is signed, so disabling an account or resetting its password
ends its sessions at once. Changing SESSION_SECRET signs everyone out.

There is no sign-up. The first admin comes from ADMIN_EMAIL and ADMIN_PASSWORD when the app starts without
one; the rest are made with scripts/advisors.py. ALLOW_NO_PASSWORD=1 (local development only, ignored on
Cloud Run) turns sign-in off: every request is then the built-in LOCAL advisor.
Settings are read when asked, so tests can change them.
"""
import hashlib
import hmac
import os
import re
import time
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from backend import store
from backend.core import db, passwords
from backend.core.config import flag

COOKIE = "cf_session"
MAX_AGE_SECONDS = 7 * 24 * 3600
OPEN_PATHS = {"/api/health", "/api/login", "/api/logout", "/api/reminders/run"}
MIN_SECRET_LENGTH = 32
TOKEN = re.compile(r"([0-9a-f]{32})\.([0-9]{1,12})\.([0-9a-f]{64})")
# Not a row in the table: with one, the table would never look new and the first admin would not be made.
LOCAL = {"id": store.LOCAL_ADVISOR_ID, "email": "", "name": "Local user", "firm": "", "irdai_licence": None,
         "role": "admin", "active": True, "created_at": None, "last_login_at": None}


def on_cloud_run() -> bool:
    return bool(os.getenv("K_SERVICE"))


def required() -> bool:
    """True unless sign-in is turned off for local development. Cloud Run always needs it."""
    return on_cloud_run() or not flag("ALLOW_NO_PASSWORD")


def _secret() -> bytes:
    return os.getenv("SESSION_SECRET", "").encode()


def check_settings() -> None:
    """Called at start-up. Makes the first admin if there is none, and gives them the cases nobody owns.
    Raises RuntimeError rather than run unprotected, unable to sign sessions, or with nobody to sign in."""
    if not required():
        return
    if len(_secret()) < MIN_SECRET_LENGTH:
        raise RuntimeError(f"SESSION_SECRET must be at least {MIN_SECRET_LENGTH} random characters, e.g. "
                           "python -c \"import secrets; print(secrets.token_hex(32))\"" + _local_hint())
    admin = store.first_admin() or _make_first_admin()
    store.give_unowned_cases_to(admin["id"])
    if on_cloud_run() and not db.postgres_url():
        print("WARNING: no POSTGRES_URL, so advisor accounts and cases are lost when the app restarts (only "
              "the ADMIN_EMAIL account is made again). See docs/DEPLOY.md, step 7.", flush=True)


def _local_hint() -> str:
    return "" if on_cloud_run() else " Or set ALLOW_NO_PASSWORD=1 for local development only."


def _make_first_admin() -> dict:
    email, password = os.getenv("ADMIN_EMAIL", ""), os.getenv("ADMIN_PASSWORD", "")
    if not email or not password:
        raise RuntimeError("There is no admin account to sign in with. Set ADMIN_EMAIL and ADMIN_PASSWORD: "
                           "the app makes the first admin from them when it starts." + _local_hint())
    try:
        admin = store.create_first_admin(email, passwords.hash_password(password))
    except ValueError as e:
        raise RuntimeError(f"The first admin could not be made from ADMIN_EMAIL and ADMIN_PASSWORD: {e}.") from None
    print("Made the first admin account from ADMIN_EMAIL.", flush=True)
    return admin


def _sign(advisor_id: str, expires: str, session_version: int) -> str:
    return hmac.new(_secret(), f"{advisor_id}|{expires}|{session_version}".encode(), hashlib.sha256).hexdigest()


def new_token(advisor: dict, now: float | None = None) -> str:
    expires = str(int((now if now is not None else time.time()) + MAX_AGE_SECONDS))
    return f"{advisor['id']}.{expires}.{_sign(advisor['id'], expires, advisor['session_version'])}"


def advisor_from_token(token: str | None, now: float | None = None) -> dict | None:
    """The active advisor behind a cookie value that we signed and that has not expired, or None."""
    parts = TOKEN.fullmatch(token or "")
    if parts is None or len(_secret()) < MIN_SECRET_LENGTH:
        return None
    advisor_id, expires, signature = parts.groups()
    if int(expires) <= (now if now is not None else time.time()):
        return None
    advisor = store.get_advisor(advisor_id)
    if advisor is None or not advisor["active"]:
        return None
    return advisor if hmac.compare_digest(signature, _sign(advisor_id, expires, advisor["session_version"])) else None


def advisor_for(cookies: dict) -> dict | None:
    """Who is asking: the signed-in advisor, LOCAL when sign-in is off, or None."""
    return advisor_from_token(cookies.get(COOKIE)) if required() else LOCAL


def needs_sign_in(path: str) -> bool:
    """Only /api routes are protected; the web app's files are not."""
    return path.startswith("/api/") and path not in OPEN_PATHS


def current_advisor(request: Request) -> dict:
    """The advisor that RequireSignIn (backend/api/main.py) found for this request."""
    return request.state.advisor


CurrentAdvisor = Annotated[dict, Depends(current_advisor)]     # a route's `advisor: auth.CurrentAdvisor`


def _current_admin(advisor: CurrentAdvisor) -> dict:
    if advisor["role"] != "admin":
        raise HTTPException(403, "Only an admin can see this.")
    return advisor


CurrentAdmin = Annotated[dict, Depends(_current_admin)]        # the same, for admins only
