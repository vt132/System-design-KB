"""Shared harvester pieces: identity normalisation, the Mention record, and the Harvester base
class that stores items and records every run.

A harvester turns one source into items: facts and names only. Descriptions are never stored,
because registries are for discovery only (docs/06 §6.1 rule 5).
"""

from __future__ import annotations

import re
import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, field_validator

from kbingest.fetch.client import Fetcher, FetchError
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


# raw.githubusercontent.com is case-sensitive, and not every README is Markdown.
MARKDOWN_READMES = ("README.md", "readme.md", "Readme.md")
README_NAMES = (
    *MARKDOWN_READMES,
    "README.rst",
    "README.adoc",
    "README.asciidoc",
    "README.markdown",
    "README.txt",
    "README",
)


def readme_urls(repo_url: str | None, names: Iterable[str] = README_NAMES) -> list[str]:
    """Raw README URLs to try, in order, for a GitHub repo ([] for anything else)."""
    repo = github_repo(repo_url)
    if not repo:
        return []
    base = f"https://raw.githubusercontent.com/{repo.removeprefix('https://github.com/')}/HEAD/"
    return [base + name for name in names]


def fetch_readme(
    fetcher: Fetcher, repo_url: str | None, names: Iterable[str] = README_NAMES
) -> str | None:
    """The repo's README text, or None if it has none; a 404 moves on to the next spelling.
    Raw README files are data files, so robots.txt does not apply (`api=True`)."""
    for url in readme_urls(repo_url, names):
        try:
            return fetcher.get(url, api=True).text
        except FetchError as exc:
            if exc.status != 404:
                raise
    return None


def host_of(url: str | None) -> str:
    """Lowercased host without `www.` ("" when there is none)."""
    host = urlsplit(url or "").hostname or ""
    return host.lower().removeprefix("www.")


def repo_key(url: str | None) -> str | None:
    """Identity key for a GitHub repo: `gh:owner/repo`."""
    repo = github_repo(url)
    return "gh:" + repo.removeprefix("https://github.com/") if repo else None


def web_key(url: str | None) -> str | None:
    """Identity key for an exact homepage: `web:host/path` (see `homepage_id`)."""
    home = homepage_id(url)
    return "web:" + home if home else None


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


class Harvester[T](ABC):
    """One source. Subclasses say what to fetch and parse (`items`) and how to keep an item
    (`store`); `run` does the rest: one transaction per run, recorded in `harvest_runs`.

    A failed run is rolled back and recorded as `failed`, then re-raised: the items from the
    source's last good run stay in place.
    """

    source: str

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher

    @abstractmethod
    def items(self) -> Iterator[T]:
        """Fetch and parse the source."""

    @abstractmethod
    def store(self, con: sqlite3.Connection, item: T, run_id: int, now: str) -> None:
        """Insert or update one item (inside the run's transaction)."""

    def run(self, con: sqlite3.Connection) -> int:
        """Harvest, store and record one run; returns the number of items stored."""
        cur = con.execute(
            "INSERT INTO harvest_runs (source, started_at, status) VALUES (?, ?, 'running')",
            (self.source, utcnow()),
        )
        run_id = int(cur.lastrowid or 0)
        now, count = utcnow(), 0
        try:
            con.execute("BEGIN")
            for item in self.items():
                self.store(con, item, run_id, now)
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


class MentionHarvester(Harvester[Mention]):
    """A candidate source: its items are Mentions, kept in the `mentions` table."""

    _UPSERT = (
        f"INSERT INTO mentions ({', '.join(_COLUMNS)}, run_id, seen_at) "
        f"VALUES ({', '.join('?' * (len(_COLUMNS) + 2))}) "
        "ON CONFLICT(source, source_key) DO UPDATE SET "
        + ", ".join(f"{c}=excluded.{c}" for c in [*_COLUMNS[2:], "run_id", "seen_at"])
    )

    def store(self, con: sqlite3.Connection, item: Mention, run_id: int, now: str) -> None:
        con.execute(self._UPSERT, [*(getattr(item, c) for c in _COLUMNS), run_id, now])
