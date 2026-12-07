"""`.env` loading for the `kb` command."""

import os
from pathlib import Path

import pytest

from kbcli.dotenv import load_dotenv, parse_dotenv


def test_parse_dotenv() -> None:
    text = (
        "# comment\n\nexport A=1\nB = 'two words'\nC=\"x # not a comment\"\n"
        "D=plain # trailing comment\nE=\nnot a line\n"
    )
    assert parse_dotenv(text) == {
        "A": "1", "B": "two words", "C": "x # not a comment", "D": "plain", "E": ""
    }  # fmt: skip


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
