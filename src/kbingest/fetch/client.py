"""Polite HTTP fetching for harvesters (docs/04 §4.8, docs/10 M5-2).

- Conditional requests: the last ETag / Last-Modified per URL is kept in the state DB, and a 304
  returns the cached body (304s don't count against GitHub's rate limit).
- Per-host spacing between requests; retries with `Retry-After` on 429 and 5xx.
- robots.txt is honoured for pages. APIs meant for programs (`api=True`) skip it.
- A generic User-Agent; a contact URL is added only when `KB_INGEST_CONTACT` is set.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
import urllib.robotparser
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

import httpx

from kbcore import __version__
from kbingest.state import utcnow

MAX_BYTES = 50 * 1024 * 1024
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_WAIT = 60.0


def user_agent(contact: str | None = None) -> str:
    contact = contact if contact is not None else os.environ.get("KB_INGEST_CONTACT", "")
    base = f"system-design-kb-ingest/{__version__}"
    return f"{base} (+{contact})" if contact else base


class FetchError(Exception):
    def __init__(self, url: str, message: str, status: int | None = None) -> None:
        super().__init__(f"{url}: {message}")
        self.url = url
        self.status = status


class RobotsDisallowed(FetchError):
    pass


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int  # 200, or 304 when the cached body was reused
    body: bytes
    content_type: str | None
    changed: bool  # body differs from the previous fetch (True on the first fetch)

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


@dataclass
class Fetcher:
    con: sqlite3.Connection
    agent: str = field(default_factory=user_agent)
    min_interval: float = 1.0  # seconds between requests to one host
    host_intervals: Mapping[str, float] = field(default_factory=dict)
    transport: httpx.BaseTransport | None = None
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    max_bytes: int = MAX_BYTES
    max_retries: int = 2
    timeout: float = 30.0

    def __post_init__(self) -> None:
        self._client = httpx.Client(
            transport=self.transport,
            timeout=self.timeout,
            follow_redirects=True,
            headers={"user-agent": self.agent},
        )
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | bool] = {}

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Fetcher:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------------------ internals

    def _space(self, host: str) -> None:
        interval = self.host_intervals.get(host, self.min_interval)
        last = self._last.get(host)
        if last is not None:
            wait = interval - (self.clock() - last)
            if wait > 0:
                self.sleep(wait)
        self._last[host] = self.clock()

    def _send(
        self, method: str, url: str, headers: Mapping[str, str], json: object = None
    ) -> tuple[int, bytes, httpx.Headers]:
        host = urlsplit(url).netloc
        for attempt in range(self.max_retries + 1):
            self._space(host)
            try:
                with self._client.stream(method, url, headers=headers, json=json) as r:
                    if r.status_code in RETRY_STATUSES and attempt < self.max_retries:
                        wait = _retry_after(r.headers.get("retry-after"), attempt)
                        self.sleep(wait)
                        continue
                    chunks, size = [], 0
                    for chunk in r.iter_bytes():
                        size += len(chunk)
                        if size > self.max_bytes:
                            raise FetchError(url, f"response larger than {self.max_bytes} bytes")
                        chunks.append(chunk)
                    return r.status_code, b"".join(chunks), r.headers
            except httpx.HTTPError as exc:
                if attempt >= self.max_retries:
                    raise FetchError(url, f"{type(exc).__name__}: {exc}") from exc
                self.sleep(_retry_after(None, attempt))
        raise FetchError(url, "retries exhausted")  # pragma: no cover - loop always returns

    def allowed(self, url: str) -> bool:
        """robots.txt check for the URL's host (fetched once per Fetcher)."""
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        rules = self._robots.get(origin)
        if rules is None:
            try:
                status, body, _ = self._send("GET", origin + "/robots.txt", {})
            except FetchError:
                status, body = 503, b""
            if status in (401, 403) or status >= 500:
                rules = False  # forbidden or unreachable: assume no access
            elif status >= 400:
                rules = True  # no robots.txt: no restrictions
            else:
                rules = urllib.robotparser.RobotFileParser()
                rules.parse(body.decode("utf-8", errors="replace").splitlines())
            self._robots[origin] = rules
        return rules if isinstance(rules, bool) else rules.can_fetch(self.agent, url)

    # --------------------------------------------------------------------------------- public

    def get(
        self, url: str, *, api: bool = False, headers: Mapping[str, str] | None = None
    ) -> FetchResult:
        """GET with conditional-request caching. Raises FetchError on non-200/304 answers."""
        if not api and not self.allowed(url):
            raise RobotsDisallowed(url, "disallowed by robots.txt")
        row = self.con.execute(
            "SELECT etag, last_modified, body, content_type, content_hash FROM fetch_cache "
            "WHERE url = ?",
            (url,),
        ).fetchone()
        h = dict(headers or {})
        if row and row[0]:
            h["if-none-match"] = row[0]
        if row and row[1]:
            h["if-modified-since"] = row[1]
        status, body, resp_headers = self._send("GET", url, h)
        now = utcnow()
        if status == 304 and row:
            self.con.execute("UPDATE fetch_cache SET fetched_at = ? WHERE url = ?", (now, url))
            return FetchResult(url, 304, bytes(row[2]), row[3], changed=False)
        if status != 200:
            raise FetchError(url, f"HTTP {status}", status)
        digest = hashlib.sha256(body).hexdigest()
        changed = row is None or row[4] != digest
        self.con.execute(
            "INSERT INTO fetch_cache (url, status, etag, last_modified, content_type, body, "
            "content_hash, fetched_at, changed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(url) DO UPDATE SET status=excluded.status, etag=excluded.etag, "
            "last_modified=excluded.last_modified, content_type=excluded.content_type, "
            "body=excluded.body, content_hash=excluded.content_hash, "
            "fetched_at=excluded.fetched_at, "
            "changed_at=CASE WHEN fetch_cache.content_hash = excluded.content_hash "
            "THEN fetch_cache.changed_at ELSE excluded.changed_at END",
            (
                url,
                status,
                resp_headers.get("etag"),
                resp_headers.get("last-modified"),
                resp_headers.get("content-type"),
                body,
                digest,
                now,
                now,
            ),
        )
        return FetchResult(url, 200, body, resp_headers.get("content-type"), changed=changed)

    def post_json(
        self, url: str, payload: object, headers: Mapping[str, str] | None = None
    ) -> FetchResult:
        """POST a JSON body to an API (e.g. GraphQL). Not cached; not subject to robots.txt."""
        status, body, resp_headers = self._send("POST", url, dict(headers or {}), json=payload)
        if status != 200:
            raise FetchError(url, f"HTTP {status}", status)
        return FetchResult(url, status, body, resp_headers.get("content-type"), changed=True)

    def request_json(
        self, method: str, url: str, payload: object, headers: Mapping[str, str]
    ) -> tuple[int, Any]:
        """(status, parsed JSON or None) of an authenticated API call, whatever the status. Never
        cached: the answer may depend on the token. A write can be sent twice (a retry after a
        timeout), so callers must handle "already exists"."""
        status, body, _ = self._send(method, url, headers, json=payload)
        try:
            return status, json.loads(body)
        except ValueError:
            return status, None


def _retry_after(value: str | None, attempt: int) -> float:
    if value is not None:
        try:
            return min(MAX_RETRY_WAIT, max(0.0, float(value)))
        except ValueError:
            pass
    return min(MAX_RETRY_WAIT, 2.0 ** (attempt + 1))
