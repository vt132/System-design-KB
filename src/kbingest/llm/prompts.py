"""Versioned prompts (docs/10 M6-2): `prompts/<id>.md` with a `version` header and two sections.

    ---
    id: triage
    version: 1
    ---
    ## System
    ...
    ## User
    ... $scope ... $candidate ...

The recorded version is `<id>@<version>+<sha8>`, where sha8 hashes the whole file: an edit that
forgets to bump `version` still changes what is recorded with every output. Placeholders use
`$name` (string.Template), so JSON braces in a prompt need no escaping; a missing value raises.

`$boundary` is filled in here with a new random code for every render. Prompts put it in the
markers around untrusted data (docs/08 L1): these files are public, so with fixed markers a README
could close its own data block and carry on as if it were the prompt.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass
from importlib import resources
from string import Template

import yaml

_FILE = re.compile(r"\A---\n(.*?)\n---\n+## System\n(.*?)\n## User\n(.*)\Z", re.S)


class PromptError(ValueError):
    pass


@dataclass(frozen=True)
class Prompt:
    id: str
    version: str  # id@version+sha8
    system: str
    user: Template

    def render(self, **values: str) -> str:
        try:
            return self.user.substitute(values, boundary=secrets.token_hex(8))
        except KeyError as exc:
            raise PromptError(f"prompt {self.id}: no value for ${exc.args[0]}") from None


def parse_prompt(text: str) -> Prompt:
    text = text.replace("\r\n", "\n")
    m = _FILE.match(text)
    if not m:
        raise PromptError("expected front matter, then '## System' and '## User' sections")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict) or "id" not in meta or "version" not in meta:
        raise PromptError("front matter needs `id` and `version`")
    sha8 = hashlib.sha256(text.encode()).hexdigest()[:8]
    return Prompt(
        id=str(meta["id"]),
        version=f"{meta['id']}@{meta['version']}+{sha8}",
        system=m.group(2).strip(),
        user=Template(m.group(3).strip()),
    )


def load_prompt(prompt_id: str) -> Prompt:
    files = resources.files("kbingest.llm").joinpath("prompts")
    prompt = parse_prompt(files.joinpath(f"{prompt_id}.md").read_text(encoding="utf-8"))
    if prompt.id != prompt_id:
        raise PromptError(f"{prompt_id}.md declares id {prompt.id!r}")
    return prompt
