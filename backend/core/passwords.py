"""Password hashing for advisor accounts, with the standard library only (hashlib.scrypt).

Each password has its own random salt, and the cost settings are stored inside the hash, so they can be
raised later without breaking old passwords. The hash is one line of text: scrypt$n$r$p$salt$key.

    stored = hash_password("a long password")
    verify("a long password", stored)   -> True
    verify("anything", None)            -> False, after the same work (no account has that email)
"""
import hashlib
import hmac
import os
import threading

# About 32 MB and 0.3 s per check (OWASP's scrypt settings for 32 MB), paid for every guess.
N, R, P = 2 ** 15, 8, 3
MAX_MEMORY = 64 * 1024 * 1024
SALT_BYTES, KEY_BYTES = 16, 32
MIN_LENGTH, MAX_LENGTH = 12, 200       # MAX_LENGTH is also what the sign-in form accepts (schemas.LoginIn)
_NO_ACCOUNT_SALT = os.urandom(SALT_BYTES)
_slots = threading.BoundedSemaphore(2)  # a burst of sign-ins must not use up the server's memory


def problem(password: str) -> str | None:
    """Why this password cannot be used, in plain words, or None."""
    if len(password) < MIN_LENGTH:
        return f"the password must have at least {MIN_LENGTH} characters"
    if len(password) > MAX_LENGTH:
        return f"the password can have at most {MAX_LENGTH} characters"
    return None


def _key(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    with _slots:
        return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p,
                              maxmem=MAX_MEMORY, dklen=KEY_BYTES)


def hash_password(password: str) -> str:
    why_not = problem(password)
    if why_not:
        raise ValueError(why_not)
    salt = os.urandom(SALT_BYTES)
    return f"scrypt${N}${R}${P}${salt.hex()}${_key(password, salt, N, R, P).hex()}"


def verify(password: str, stored: str | None) -> bool:
    """Is this the password behind the stored hash? With no stored hash (unknown email) it does the same
    work and says no, so the time taken does not show whether the account exists."""
    if stored is None:
        _key(password, _NO_ACCOUNT_SALT, N, R, P)
        return False
    _, n, r, p, salt, key = stored.split("$")
    return hmac.compare_digest(_key(password, bytes.fromhex(salt), int(n), int(r), int(p)), bytes.fromhex(key))
