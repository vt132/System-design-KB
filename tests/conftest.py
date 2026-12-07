"""Shared fixtures: a writable copy of tests/fixtures/mini_kb for each test."""

import os
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

# Never load a developer's real .env (API keys, budget) into the test process.
os.environ["KB_DOTENV"] = ""

from kbcore.build import build_all
from kbcore.query import KbIndex

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def mini_kb(tmp_path: Path) -> Path:
    """A fresh, valid copy of the mini KB (1 expected warning: reconcile is unapproved)."""
    dst = tmp_path / "kb"
    shutil.copytree(FIXTURES / "mini_kb", dst)
    return dst


@pytest.fixture
def mini_evals(tmp_path: Path) -> Path:
    dst = tmp_path / "queries.yaml"
    shutil.copy(FIXTURES / "mini_evals" / "queries.yaml", dst)
    return dst


Editor = Callable[[str, str, str], None]


@pytest.fixture
def edit(mini_kb: Path) -> Editor:
    """edit(rel_path, old, new): replace text exactly once in a mini KB file."""

    def _edit(rel: str, old: str, new: str) -> None:
        path = mini_kb / rel
        text = path.read_text(encoding="utf-8")
        assert text.count(old) == 1, f"{old!r} not found exactly once in {rel}"
        path.write_text(text.replace(old, new), encoding="utf-8")

    return _edit


@pytest.fixture
def mini_index(mini_kb: Path, tmp_path: Path) -> Iterator[KbIndex]:
    """kb.sqlite built from the mini KB, opened read-only."""
    result = build_all(mini_kb, tmp_path / "out")
    with KbIndex.open(result.index_path) as index:
        yield index
