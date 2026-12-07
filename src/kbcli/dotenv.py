"""Load `.env` (KEY=VALUE lines) into the process environment for the `kb` command.

Variables already set in the environment win. `KB_DOTENV` names another file, or turns loading
off when empty (the test suite does that, so tests never see a developer's real keys). Values are
never printed.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

_LINE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")


def parse_dotenv(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _LINE.match(line)
        if not m:
            continue
        key, value = m.group(1), m.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        values[key] = value
    return values


def load_dotenv() -> list[str]:
    """Apply the file's variables that aren't set yet; returns their names (not values)."""
    path = os.environ.get("KB_DOTENV", ".env")
    if not path or not Path(path).is_file():
        return []
    applied = []
    for key, value in parse_dotenv(Path(path).read_text(encoding="utf-8")).items():
        if key not in os.environ:
            os.environ[key] = value
            applied.append(key)
    return applied
