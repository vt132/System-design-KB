"""`.env` loading for the `kb` command."""

import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from kbcli.dotenv import load_dotenv, parse_dotenv
from kbcli.main import app


def test_parse_dotenv() -> None:
    text = (
        "# comment\n\nexport A=1\nB = 'two words'\nC=\"x # not a comment\"\n"
        "D=plain # trailing comment\nE=\nnot a line\n"
    )
    assert parse_dotenv(text) == {
        "A": "1", "B": "two words", "C": "x # not a comment", "D": "plain", "E": ""
    }  # fmt: skip
    commented = "A=\"abc\" # paid\nB= # put it here\nC='it' # don't\nD=a#b\nE=#fff\n"
    assert parse_dotenv(commented) == {"A": "abc", "B": "", "C": "it", "D": "a#b", "E": "#fff"}


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_files_saved_by_windows_tools(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, encoding: str
) -> None:
    env_file = tmp_path / "test.env"
    env_file.write_text("KB_T_FIRST=1\nKB_T_SECOND=2\n", encoding=encoding)
    monkeypatch.setenv("KB_DOTENV", str(env_file))
    for name in ("KB_T_FIRST", "KB_T_SECOND"):
        monkeypatch.setenv(name, "")  # restored after the test
        monkeypatch.delenv(name)
    assert load_dotenv() == ["KB_T_FIRST", "KB_T_SECOND"]


def test_an_unreadable_file_does_not_stop_the_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / "test.env"
    env_file.write_bytes(b"KB_T_KEY=\xff\xe9\n")
    monkeypatch.setenv("KB_DOTENV", str(env_file))
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0 and "not UTF-8 text" in result.output


def test_environment_wins_and_empty_path_disables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / "test.env"
    env_file.write_text("KB_T_SET=from-file\nKB_T_NEW=from-file\n", encoding="utf-8")
    monkeypatch.setenv("KB_T_SET", "from-env")
    monkeypatch.delenv("KB_T_NEW", raising=False)
    monkeypatch.setenv("KB_DOTENV", str(env_file))
    assert load_dotenv() == ["KB_T_NEW"]
    assert (os.environ["KB_T_SET"], os.environ["KB_T_NEW"]) == ("from-env", "from-file")
    monkeypatch.delenv("KB_T_NEW")
    monkeypatch.setenv("KB_DOTENV", "")
    assert load_dotenv() == [] and "KB_T_NEW" not in os.environ
