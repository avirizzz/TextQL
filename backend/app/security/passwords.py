"""Argon2 password hashing with a minimum-length policy."""
from __future__ import annotations

from functools import lru_cache

from pwdlib import PasswordHash

MIN_LENGTH = 10
MAX_LENGTH = 256  # bound hashing cost for hostile inputs

_hasher = PasswordHash.recommended()


def validate_password(password: str) -> None:
    if len(password) < MIN_LENGTH:
        raise ValueError(f"password must be at least {MIN_LENGTH} characters")
    if len(password) > MAX_LENGTH:
        raise ValueError(f"password must be at most {MAX_LENGTH} characters")


def hash_password(password: str) -> str:
    validate_password(password)
    return _hasher.hash(password)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash("dummy-password-for-timing")


def verify_password(password: str, password_hash: str | None) -> bool:
    """Verify; with no stored hash, burn equal time against a dummy hash and return False."""
    if not password_hash:
        _hasher.verify(password[:MAX_LENGTH], _dummy_hash())
        return False
    try:
        return bool(_hasher.verify(password[:MAX_LENGTH], password_hash))
    except Exception:
        return False
