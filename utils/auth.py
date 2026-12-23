"""Secure authentication helpers using PBKDF2-HMAC-SHA256 password hashing (stdlib only)."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hash a password with a per-user random salt using PBKDF2-HMAC-SHA256."""
    actual_salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        200_000,
    )
    return dk.hex(), actual_salt


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    """Verify a plaintext password in constant time without storing or logging secrets."""
    if not password or not salt or not expected_hash:
        return False
    computed, _ = hash_password(password, salt=salt)
    return hmac.compare_digest(computed, expected_hash)


def validate_registration(username: str, password: str, name: str) -> tuple[bool, str]:
    """Validate registration username, password strength, and display name."""
    uname = (username or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{3,30}", uname):
        return False, "Username must be 3–30 characters using letters, numbers, '-' or '_'."
    if uname in {"admin", "root", "system"}:
        return False, "That username is reserved. Please choose another."
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if not name or len(name.strip()) < 2:
        return False, "Please enter your full name (at least 2 characters)."
    return True, ""
