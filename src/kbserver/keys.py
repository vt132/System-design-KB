"""API key helpers (stdlib only, so `kb keygen` works without the server extra)."""

from __future__ import annotations

import hashlib
import secrets

KEY_PREFIX = "kbk_"


def hash_key(key: str) -> str:
    """The server stores and compares only this hash, never the key itself."""
    return hashlib.sha256(key.encode()).hexdigest()


def new_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)
