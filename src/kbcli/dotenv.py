"""Load `.env` (KEY=VALUE lines) into the process environment for the `kb` command.

Variables already set in the environment win. `KB_DOTENV` names another file, or turns loading
off when empty (the test suite does that, so tests never see a developer's real keys). Values are
never printed. Quotes and comments work as in a shell: ` #` starts a comment, except in quotes.
"""

from __future__ import annotations

import codecs
import os
import re
from pathlib import Path

_LINE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
_QUOTED = re.compile(r"^\s*(['\"])(.*?)\1\s*(?:#.*)?$")


class DotenvError(ValueError):
    """The file isn't readable text."""


def parse_dotenv(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _LINE.match(line)
        if not m:
            continue
        key, value = m.group(1), m.group(2)
        quoted = _QUOTED.match(value)
        values[key] = quoted.group(2) if quoted else re.split(r"\s#", value, maxsplit=1)[0].strip()
    return values


def _read(path: Path) -> str:
    """The file's text. Windows tools write UTF-8 with a byte-order mark, or UTF-16 (`>` in
    PowerShell 5.1)."""
    raw = path.read_bytes()
    encoding = (
        "utf-16" if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) else "utf-8-sig"
    )
    try:
        return raw.decode(encoding)
    except UnicodeDecodeError:
        raise DotenvError(
            f"{path} is not UTF-8 text, so it was ignored; save it as UTF-8"
        ) from None


def load_dotenv() -> list[str]:
    """Apply the file's variables that aren't set yet; returns their names (not values)."""
    path = os.environ.get("KB_DOTENV", ".env")
    if not path or not Path(path).is_file():
        return []
    applied = []
    for key, value in parse_dotenv(_read(Path(path))).items():
        if key not in os.environ:
            os.environ[key] = value
            applied.append(key)
    return applied
