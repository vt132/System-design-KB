"""Server configuration from environment variables (docs/03 §3.5). Secrets come only from the
environment; `.env.example` documents every variable."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

LOCAL_HOSTS = ("127.0.0.1:*", "localhost:*", "[::1]:*")


class SettingsError(ValueError):
    """An environment variable has an invalid value. The message names it."""


def _api_keys(raw: str) -> dict[str, str]:
    """`id:sha256hex,id2:sha256hex` -> {sha256hex: id}."""
    keys: dict[str, str] = {}
    for item in filter(None, (p.strip() for p in raw.split(","))):
        key_id, sep, digest = item.partition(":")
        digest = digest.strip().lower()
        if not sep or not key_id.strip() or len(digest) != 64:
            raise SettingsError(
                "KB_API_KEYS entries must be '<id>:<sha256 hex of the key>' (see `kb keygen`)"
            )
        try:
            int(digest, 16)
        except ValueError:
            raise SettingsError("KB_API_KEYS: the hash must be hexadecimal") from None
        keys[digest] = key_id.strip()
    return keys


@dataclass(frozen=True)
class Settings:
    index_path: Path = Path("build/kb.sqlite")
    revision: str = "dev"  # code revision baked into the image (git sha)
    api_keys: dict[str, str] = field(default_factory=dict)  # sha256(key) -> key id
    rate_limit_per_minute: int = 120  # per client; 0 disables
    allowed_hosts: tuple[str, ...] = LOCAL_HOSTS  # empty = no Host check

    @property
    def auth_required(self) -> bool:
        return bool(self.api_keys)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        try:
            rate = int(env.get("KB_RATE_LIMIT", "120"))
        except ValueError:
            raise SettingsError("KB_RATE_LIMIT must be a whole number (requests/minute)") from None
        if rate < 0:
            raise SettingsError("KB_RATE_LIMIT must be 0 (off) or more")
        hosts_raw = env.get("KB_ALLOWED_HOSTS", ",".join(LOCAL_HOSTS)).strip()
        hosts = () if hosts_raw == "*" else tuple(h.strip() for h in hosts_raw.split(",") if h)
        return cls(
            index_path=Path(env.get("KB_INDEX", "build/kb.sqlite")),
            revision=env.get("KB_REVISION", "dev"),
            api_keys=_api_keys(env.get("KB_API_KEYS", "")),
            rate_limit_per_minute=rate,
            allowed_hosts=hosts,
        )
