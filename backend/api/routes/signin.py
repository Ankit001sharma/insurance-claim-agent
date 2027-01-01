"""Sign in and out with an advisor's email and password, who is signed in, and changing your own password (see
backend/api/auth.py).

Guessing is limited (audit B6): 5 wrong passwords from one client, or for one email from anywhere, lock that
client or email out for 15 minutes, and 50 wrong passwords in an hour lock sign-in for everyone for the rest
of that hour. While locked, even the right password is refused (429), or guessing would simply go on. The
counts are kept in memory, so each running instance counts its own and a restart clears them.
An attempt counts as wrong from the moment it arrives until it proves right: otherwise many guesses sent at
once would all be let in before the first one is counted.

An unknown email, a disabled account and a wrong password get the same answer after the same work, and are
counted the same way, so nobody can find out who has an account.
Changing a password asks for the current one, under the same limits: a browser left signed in is not enough.
"""
import os
import threading
import time

from fastapi import APIRouter, HTTPException, Request, Response

from backend import store
from backend.api import auth
from backend.api.schemas import Advisor, LoginIn, PasswordChange
from backend.core import passwords

router = APIRouter(prefix="/api", tags=["sign-in"])
WRONG_PASSWORD_DELAY_SECONDS = 1.0  # slows down guessing
MAX_FAILS_PER_CLIENT, CLIENT_WINDOW_SECONDS = 5, 15 * 60     # and the same for one email
MAX_FAILS_TOTAL, TOTAL_WINDOW_SECONDS = 50, 60 * 60
WRONG = "That email or password is not right."
_ALL = ("all", "")                           # the key that counts everyone's failures
# ("client", address), ("email", email) or _ALL -> its recent wrong attempts, as (time, email)
_failures: dict[tuple[str, str], list[tuple[float, str]]] = {}
_lock = threading.Lock()


def _now() -> float:
    return time.time()


def _client(request: Request) -> str:
    """Who is signing in. On Cloud Run (K_SERVICE is set) Google's front end adds the caller's address as
    the last X-Forwarded-For entry; the entries before it are whatever the caller sent. Elsewhere the
    header could be typed by anyone, so the connection's own address is used."""
    forwarded = request.headers.get("x-forwarded-for")
    if os.getenv("K_SERVICE") and forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def _limits(key: tuple[str, str]) -> tuple[int, int]:
    return (MAX_FAILS_TOTAL, TOTAL_WINDOW_SECONDS) if key == _ALL else (MAX_FAILS_PER_CLIENT, CLIENT_WINDOW_SECONDS)


def _begin_attempt(client: str, email: str, now: float) -> int:
    """0 if this attempt may go on: it then counts as wrong until _was_right or _forget. Otherwise how many
    seconds until the next try."""
    keys = (("client", client), ("email", email), _ALL)
    with _lock:
        for key in list(_failures):            # drop old failures; forget keys with none left
            _failures[key] = [f for f in _failures[key] if now - f[0] < _limits(key)[1]]
            if not _failures[key]:
                del _failures[key]
        waits = []
        for key in keys:
            most, window = _limits(key)
            failed = _failures.get(key, [])
            if len(failed) >= most:
                waits.append(int(window - (now - failed[-most][0])) + 1)
        if not waits:
            for key in keys:
                _failures.setdefault(key, []).append((now, email))
        return max(waits, default=0)


def _forget(client: str, email: str, now: float) -> None:
    """This attempt was not a wrong password."""
    with _lock:
        for key in (("client", client), ("email", email), _ALL):
            if (now, email) in _failures.get(key, []):
                _failures[key].remove((now, email))


def _was_right(client: str, email: str, now: float) -> None:
    """Forgets this attempt and this email's earlier mistakes. Wrong guesses from the same client at other
    emails still count, so an advisor cannot sign in between guesses to keep guessing a colleague's password."""
    _forget(client, email, now)
    with _lock:
        _failures.pop(("email", email), None)
        mine = ("client", client)
        _failures[mine] = [f for f in _failures.get(mine, []) if f[1] != email]


def _begin_or_refuse(client: str, email: str, now: float) -> None:
    """429 (with Retry-After) after too many wrong passwords."""
    wait = _begin_attempt(client, email, now)
    if wait:
        minutes = max(1, round(wait / 60))
        raise HTTPException(429, f"Too many wrong passwords. Try again in about {minutes} minute(s).",
                            headers={"Retry-After": str(wait)})


def _check_password(email: str, password: str) -> dict | None:
    """The active advisor with this email and password, or None. Every path checks one hash."""
    try:
        advisor = store.find_advisor(email)
    except ValueError:                         # not an email address: nobody has it
        advisor = None
    right = passwords.verify(password, store.password_hash_of(advisor["id"]) if advisor else None)
    return advisor if right and advisor["active"] else None


def _cookie_args() -> dict:
    # Secure cookies still work on http://localhost in current browsers.
    return {"httponly": True, "secure": True, "samesite": "strict", "path": "/"}


@router.post("/login", status_code=204)
def login(body: LoginIn, request: Request, response: Response) -> None:
    """Checks the email and password and sets the session cookie. With sign-in off (local development) there is
    nothing to do. 429 (with Retry-After) after too many wrong passwords."""
    if not auth.required():
        return
    client, email, now = _client(request), body.email.strip().lower(), _now()
    _begin_or_refuse(client, email, now)
    try:
        advisor = _check_password(email, body.password)
    except Exception:                          # the database is down: not the user's mistake
        _forget(client, email, now)
        raise
    if advisor is None:
        time.sleep(WRONG_PASSWORD_DELAY_SECONDS)
        raise HTTPException(401, WRONG)
    _was_right(client, email, now)
    store.record_login(advisor["id"])
    response.set_cookie(auth.COOKIE, auth.new_token(advisor), max_age=auth.MAX_AGE_SECONDS, **_cookie_args())


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(auth.COOKIE, **_cookie_args())


@router.get("/me", response_model=Advisor)
def me(advisor: auth.CurrentAdvisor) -> dict:
    """The signed-in advisor."""
    return advisor


@router.post("/me/password", status_code=204)
def change_password(body: PasswordChange, request: Request, response: Response, advisor: auth.CurrentAdvisor) -> None:
    """Changes the caller's own password. 403 if the current one is wrong (not 401: they are signed in). Every other
    browser is signed out; this one gets a new cookie."""
    if not auth.required():
        raise HTTPException(409, "Sign-in is off, so there is no password to change.")
    why_not = passwords.problem(body.new) or (
        "the new password is the same as the current one" if body.new == body.current else None)
    if why_not:
        raise HTTPException(422, why_not[0].upper() + why_not[1:] + ".")
    client, email, now = _client(request), advisor["email"], _now()
    _begin_or_refuse(client, email, now)
    try:
        old_hash = store.password_hash_of(advisor["id"])
        right = passwords.verify(body.current, old_hash)
        changed = store.change_password(advisor["id"], old_hash, passwords.hash_password(body.new)) if right else None
    except Exception:                          # the database is down: not the user's mistake
        _forget(client, email, now)
        raise
    if not right:
        time.sleep(WRONG_PASSWORD_DELAY_SECONDS)
        raise HTTPException(403, "The current password is not right.")
    _was_right(client, email, now)
    if changed is None:
        raise HTTPException(409, "Your account was changed at the same moment. Sign in again.")
    response.set_cookie(auth.COOKIE, auth.new_token(changed), max_age=auth.MAX_AGE_SECONDS, **_cookie_args())
