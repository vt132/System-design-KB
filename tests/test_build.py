"""Index building, generated files, CLI, and the real KB in this repository."""

import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from kbcli.main import app
from kbcore.build import BuildError, build_all
from kbcore.index import compute_build_id
from kbcore.validate import validate_kb
from tests.conftest import REPO_ROOT, Editor

runner = CliRunner()


def test_build_writes_index(mini_kb: Path, tmp_path: Path) -> None:
    result = build_all(mini_kb, tmp_path / "out")
    con = sqlite3.connect(result.index_path)
    q = con.execute
    assert q("SELECT value FROM meta WHERE key='build_id'").fetchone() == (result.build_id,)
    assert q("SELECT count(*) FROM entries").fetchone() == (5,)
    assert q("SELECT entry_id FROM aliases WHERE term='lazy loading cache'").fetchall() == [
        ("cache-aside",)
    ]
    # "idempotency key" is an alias tag on cachey -> resolved to the concept id
    assert ("cachey", "idempotency", "tag") in q("SELECT src, dst, relation FROM edges").fetchall()
    assert q(
        "SELECT value FROM facets WHERE entry_id='cachey' AND name='persistence'"
    ).fetchall() == [("snapshot",)]
    hits = q("SELECT entry_id FROM entries_fts WHERE entries_fts MATCH 'snapshots'").fetchall()
    assert ("cachey",) in hits
    con.close()


def test_build_id_is_stable_and_content_based(mini_kb: Path, edit: Editor) -> None:
    first = compute_build_id(mini_kb)
    assert compute_build_id(mini_kb) == first
    path = mini_kb / "components" / "data" / "kv" / "cachey.md"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert compute_build_id(mini_kb) == first, "line endings must not change the build id"
    edit("components/data/kv/storey.md", "durable", "persistent")
    assert compute_build_id(mini_kb) != first


def test_generated_index_and_llms_txt(mini_kb: Path, tmp_path: Path) -> None:
    result = build_all(mini_kb, tmp_path / "out")
    kv_index = (mini_kb / "components" / "data" / "kv" / "_index.md").read_text(encoding="utf-8")
    assert "- [cachey](cachey.md)" in kv_index
    assert "_(stub, unreviewed)_" in kv_index  # storey
    root = (mini_kb / "components" / "_index.md").read_text(encoding="utf-8")
    assert "[Data stores](data/_index.md)" in root
    llms = result.llms_txt_path.read_text(encoding="utf-8")
    assert "- [cache-aside](concepts/pattern/cache-aside.md):" in llms
    assert result.build_id in llms
    # generated files never break the next validation
    assert validate_kb(mini_kb).errors == []


def test_build_refuses_invalid_kb(mini_kb: Path, tmp_path: Path, edit: Editor) -> None:
    edit("components/data/kv/cachey.md", "tags: [cache-aside,", "tags: [nope,")
    with pytest.raises(BuildError):
        build_all(mini_kb, tmp_path / "out")
    assert not (tmp_path / "out" / "kb.sqlite").exists()


def test_cli_validate_and_build(mini_kb: Path, tmp_path: Path, edit: Editor) -> None:
    ok = runner.invoke(
        app, ["validate", "--kb", str(mini_kb), "--evals", str(tmp_path / "none.yaml")]
    )
    assert ok.exit_code == 0, ok.output
    assert "5 entries: 0 errors, 1 warnings" in ok.output
    no_evals = ["--evals", str(tmp_path / "none.yaml")]
    strict = runner.invoke(app, ["validate", "--kb", str(mini_kb), "--strict", *no_evals])
    assert strict.exit_code == 1
    built = runner.invoke(
        app, ["build", "--kb", str(mini_kb), "--out", str(tmp_path / "out"), *no_evals]
    )
    assert built.exit_code == 0, built.output
    assert (tmp_path / "out" / "kb.sqlite").is_file()
    edit("components/data/kv/cachey.md", "persistence: [snapshot]", "persistence: [tape]")
    bad = runner.invoke(
        app, ["build", "--kb", str(mini_kb), "--out", str(tmp_path / "out2"), *no_evals]
    )
    assert bad.exit_code == 1


def test_cli_vocab_error_exit_code(mini_kb: Path) -> None:
    (mini_kb / "vocab" / "taxonomy.yaml").unlink()
    result = runner.invoke(app, ["validate", "--kb", str(mini_kb)])
    assert result.exit_code == 2


@pytest.mark.skipif(not (REPO_ROOT / "kb").is_dir(), reason="no kb/ in this checkout")
def test_repository_kb_is_valid() -> None:
    """The real KB and golden queries must always validate cleanly (also runs in CI)."""
    report = validate_kb(REPO_ROOT / "kb", REPO_ROOT / "evals" / "queries.yaml")
    assert [i.format() for i in report.errors] == []
