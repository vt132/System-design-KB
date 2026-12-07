"""Shared harvester pieces: the Mention record, identity normalisation, run bookkeeping.

A harvester turns one source into Mentions: facts and names only. Descriptions are never stored,
because registries are for discovery only (docs/06 §6.1 rule 5).
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Iterable
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, field_validator

from kbingest.state import utcnow

_GITHUB = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?(?:[#?/].*)?$"
)
_QID = re.compile(r"^Q[1-9][0-9]*$")


def github_repo(url: str | None) -> str | None:
    """`https://github.com/Owner/Repo(.git)/...` -> `https://github.com/owner/repo`, else None."""
    if not url:
        return None
    m = _GITHUB.match(url.strip())
    if not m or m.group(2) in (".", ".."):
        return None
    return f"https://github.com/{m.group(1).lower()}/{m.group(2).lower()}"


def homepage_id(url: str | None) -> str | None:
    """Host without `www.` plus path without trailing slash, lowercased: an exact-identity key
    (deliberately not the bare domain, which many products share, e.g. apache.org)."""
    if not url:
        return None
    parts = urlsplit(url.strip() if "://" in url else "https://" + url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    host = parts.hostname.lower().removeprefix("www.")
    path = parts.path.rstrip("/").lower()
    return host + path


class Mention(BaseModel):
    """What one source says about one thing."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str
    source_key: str
    name: str
    repo_url: str | None = None
    homepage: str | None = None
    wikidata_qid: str | None = None
    category_hint: str | None = None
    kb_category: str | None = None
    license: str | None = None
    stars: int | None = None
    created_at: str | None = None
    pushed_at: str | None = None
    last_release: str | None = None
    archived: bool | None = None
    fork: bool | None = None
    maturity: str | None = None

    @field_validator("repo_url", mode="before")
    @classmethod
    def _norm_repo(cls, value: object) -> object:
        return github_repo(value) if isinstance(value, str) else value

    @field_validator("homepage", mode="before")
    @classmethod
    def _norm_homepage(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            return value if homepage_id(value) else None
        return value

    @field_validator("wikidata_qid")
    @classmethod
    def _qid(cls, value: str | None) -> str | None:
        if value is not None and not _QID.match(value):
            raise ValueError(f"not a Wikidata QID: {value!r}")
        return value

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = re.sub(r"\s+", " ", value).strip()
        if not value:
            raise ValueError("empty name")
        return value[:200]


_COLUMNS = list(Mention.model_fields)


def record_run(
    con: sqlite3.Connection, source: str, harvest: Callable[[], Iterable[Mention]]
) -> int:
    """Run one harvester and store its mentions; returns how many. A failed run is recorded and
    re-raised; mentions from earlier runs of the source are kept."""
    run_id = con.execute(
        "INSERT INTO harvest_runs (source, started_at, status) VALUES (?, ?, 'running')",
        (source, utcnow()),
    ).lastrowid
    count = 0
    try:
        con.execute("BEGIN")
        for m in harvest():
            values = [getattr(m, c) for c in _COLUMNS]
            placeholders = ", ".join("?" * (len(_COLUMNS) + 2))
            updates = ", ".join(f"{c}=excluded.{c}" for c in [*_COLUMNS[2:], "run_id", "seen_at"])
            con.execute(
                f"INSERT INTO mentions ({', '.join(_COLUMNS)}, run_id, seen_at) "
                f"VALUES ({placeholders}) "
                f"ON CONFLICT(source, source_key) DO UPDATE SET {updates}",
                [*values, run_id, utcnow()],
            )
            count += 1
        con.execute("COMMIT")
    except Exception as exc:
        con.execute("ROLLBACK")
        con.execute(
            "UPDATE harvest_runs SET status='failed', finished_at=?, error=? WHERE id=?",
            (utcnow(), f"{type(exc).__name__}: {exc}"[:500], run_id),
        )
        raise
    con.execute(
        "UPDATE harvest_runs SET status='ok', finished_at=?, mentions=? WHERE id=?",
        (utcnow(), count, run_id),
    )
    return count
