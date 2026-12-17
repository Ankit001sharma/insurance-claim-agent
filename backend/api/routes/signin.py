"""Sign in and out with the app's password (see backend/api/auth.py)."""
import time

from fastapi import APIRouter, HTTPException, Response

from backend.api import auth
from backend.api.schemas import LoginIn

router = APIRouter(prefix="/api", tags=["sign-in"])
WRONG_PASSWORD_DELAY_SECONDS = 1.0  # slows down guessing


def _cookie_args() -> dict:
    # Secure cookies still work on http://localhost in current browsers.
    return {"httponly": True, "secure": True, "samesite": "strict", "path": "/"}


@router.post("/login", status_code=204)
def login(body: LoginIn, response: Response) -> None:
    """Checks the password and sets the session cookie. With no password set there is nothing to do."""
    if not auth.required():
        return None
    if not auth.password_ok(body.password):
        time.sleep(WRONG_PASSWORD_DELAY_SECONDS)
        raise HTTPException(401, "That password is not right.")
    response.set_cookie(auth.COOKIE, auth.new_token(), max_age=auth.MAX_AGE_SECONDS, **_cookie_args())
    return None


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(auth.COOKIE, **_cookie_args())
    return None
