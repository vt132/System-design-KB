"""The ingestion state DB: SQLite with numbered SQL migrations (docs/10 M5-1).

Migrations live in `migrations/NNN_name.sql` and are applied in order, each in one transaction;
`PRAGMA user_version` records the last one applied. Never edit an applied migration: add a new one.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from importlib import resources
from pathlib import Path

DEFAULT_PATH = Path(".cache/ingest/state.sqlite")
_MIGRATION = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")


class MigrationError(Exception):
    """The DB is newer than this code, or the migration files are inconsistent."""


def utcnow() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def available_migrations() -> list[tuple[int, str, str]]:
    """(version, file name, SQL), sorted; versions must be 1, 2, 3, ... without gaps."""
    found = []
    for f in resources.files("kbingest.state.migrations").iterdir():
        m = _MIGRATION.match(f.name)
        if m:
            found.append((int(m.group(1)), f.name, f.read_text(encoding="utf-8")))
    found.sort()
    if [v for v, _, _ in found] != list(range(1, len(found) + 1)):
        raise MigrationError(f"migration numbers must run 1..n: {[n for _, n, _ in found]}")
    return found


def migrate(con: sqlite3.Connection) -> int:
    """Apply pending migrations; return the resulting schema version."""
    current = con.execute("PRAGMA user_version").fetchone()[0]
    available = available_migrations()
    if current > len(available):
        raise MigrationError(f"state DB is at version {current}; this code knows {len(available)}")
    for version, _, sql in available[current:]:
        try:
            con.execute("BEGIN")
            for statement in _statements(sql):
                con.execute(statement)
            con.execute(f"PRAGMA user_version = {version}")
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    return len(available)


def _statements(sql: str) -> list[str]:
    """Split a migration into statements; SQLite decides where each one ends (comments and
    string literals may contain semicolons)."""
    out, buf = [], ""
    for line in sql.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            out.append(buf.strip())
            buf = ""
    if buf.strip() and not all(
        ln.strip().startswith("--") or not ln.strip() for ln in buf.splitlines()
    ):
        raise MigrationError(f"unterminated statement: {buf.strip()[:60]}")
    return out


@contextmanager
def transaction(con: sqlite3.Connection) -> Iterator[None]:
    """All writes in the block or none, also on Ctrl-C. Takes the write lock at the start, so a
    check made inside the block still holds when it commits."""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def connect(path: Path = DEFAULT_PATH) -> sqlite3.Connection:
    """Open (creating if needed) and migrate the state DB."""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, isolation_level=None)  # explicit transactions only
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    migrate(con)
    return con
