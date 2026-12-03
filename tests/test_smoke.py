"""Smoke tests for the M0 skeleton."""

import importlib
import sqlite3

import pytest
from typer.testing import CliRunner

from kbcli.main import app
from kbcore import __version__


@pytest.mark.parametrize("package", ["kbcore", "kbserver", "kbingest", "kbcli"])
def test_packages_import(package: str) -> None:
    assert importlib.import_module(package) is not None


def test_cli_version() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_sqlite_has_fts5() -> None:
    """The index (docs/03 §3.3) needs FTS5 in the stdlib sqlite3 build (task M2-0)."""
    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE VIRTUAL TABLE t USING fts5(body, tokenize='unicode61 remove_diacritics 2')"
    )
    con.execute("INSERT INTO t(body) VALUES ('Thanh toán qua cổng thanh toán')")
    rows = con.execute("SELECT count(*) FROM t WHERE t MATCH 'thanh toan'").fetchone()
    assert rows == (1,)
