"""Sign in and out with the app's password (see backend/api/auth.py).

Guessing is limited (audit B6): 5 wrong passwords from one client lock that client out for 15 minutes,
and 50 wrong passwords in an hour from anywhere lock sign-in for everyone for the rest of that hour.
While locked, even the right password is refused (429), or guessing would simply go on. The counts are
kept in memory, so each running instance counts its own and a restart clears them.
"""
import os
import threading
import time

from fastapi import APIRouter, HTTPException, Request, Response

from backend.api import auth
from backend.api.schemas import LoginIn

router = APIRouter(prefix="/api", tags=["sign-in"])
WRONG_PASSWORD_DELAY_SECONDS = 1.0  # slows down guessing
MAX_FAILS_PER_CLIENT, CLIENT_WINDOW_SECONDS = 5, 15 * 60
MAX_FAILS_TOTAL, TOTAL_WINDOW_SECONDS = 50, 60 * 60
_ALL = "*"                                   # the key that counts every client's failures
_failures: dict[str, list[float]] = {}       # client -> times of its recent wrong passwords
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


def _seconds_locked(client: str, now: float) -> int:
    """0 if this client may try now; otherwise how many seconds until it may."""
    with _lock:
        for key in list(_failures):            # drop old failures; forget clients with none left
            window = TOTAL_WINDOW_SECONDS if key == _ALL else CLIENT_WINDOW_SECONDS
            _failures[key] = [t for t in _failures[key] if now - t < window]
            if not _failures[key]:
                del _failures[key]
        mine, everyone = _failures.get(client, []), _failures.get(_ALL, [])
        waits = []
        if len(mine) >= MAX_FAILS_PER_CLIENT:
            waits.append(CLIENT_WINDOW_SECONDS - (now - mine[-MAX_FAILS_PER_CLIENT]))
        if len(everyone) >= MAX_FAILS_TOTAL:
            waits.append(TOTAL_WINDOW_SECONDS - (now - everyone[-MAX_FAILS_TOTAL]))
        return max((int(w) + 1 for w in waits), default=0)


def _record_failure(client: str, now: float) -> None:
    with _lock:
        for key in (client, _ALL):
            _failures.setdefault(key, []).append(now)


def _cookie_args() -> dict:
    # Secure cookies still work on http://localhost in current browsers.
    return {"httponly": True, "secure": True, "samesite": "strict", "path": "/"}


@router.post("/login", status_code=204)
def login(body: LoginIn, request: Request, response: Response) -> None:
    """Checks the password and sets the session cookie. With no password set there is nothing to do.
    429 (with Retry-After) after too many wrong passwords."""
    if not auth.required():
        return
    client, now = _client(request), _now()
    wait = _seconds_locked(client, now)
    if wait:
        minutes = max(1, round(wait / 60))
        raise HTTPException(429, f"Too many wrong passwords. Try again in about {minutes} minute(s).",
                            headers={"Retry-After": str(wait)})
    if not auth.password_ok(body.password):
        _record_failure(client, now)
        time.sleep(WRONG_PASSWORD_DELAY_SECONDS)
        raise HTTPException(401, "That password is not right.")
    with _lock:
        _failures.pop(client, None)
    response.set_cookie(auth.COOKIE, auth.new_token(), max_age=auth.MAX_AGE_SECONDS, **_cookie_args())
    return


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(auth.COOKIE, **_cookie_args())
