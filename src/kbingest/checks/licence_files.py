"""What a project's own licence files say (docs/08 §8.3 L3). Registries are often incomplete:
in the first quarantine review Meilisearch was listed as MIT but is partly BUSL-1.1, and n8n was
listed as Apache-2.0.

`fetch` reads the licence files of many repositories with a few GitHub GraphQL queries;
`assess` decides offline. Only a plain, fully recognised result counts as verified. Anything
split, restricted, contradictory or unrecognised is a problem for a person to look at.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from kbingest.checks.licences import OSI_APPROVED, family
from kbingest.fetch.client import Fetcher
from kbingest.state import utcnow

ENDPOINT = "https://api.github.com/graphql"
REPOS_PER_QUERY = 25
_LICENCE_NAME = re.compile(r"^(un)?licen[cs]e|^copying|^eula", re.I)
_NOT_THE_LICENCE = re.compile(
    r"third.?party|3rd.?party|dependenc|header|compliance|report|binary|\.(csv|png|svg|json|toml|ya?ml)$",
    re.I,
)
_MAIN_FILE = re.compile(r"^(?:licen[cs]e|copying)(?:\.\w+)?$", re.I)  # what GitHub looks at
_EDITION_DIR = re.compile(r"^(ee|enterprise|x-pack|commercial)$", re.I)
_DIR_FILES = ("LICENSE", "LICENSE.md", "LICENSE.txt")

# Titles and phrases that identify a licence. Order doesn't matter: the earliest match in a file
# is its main licence, because texts of bundled third-party code come after it.
_SIGNATURES: list[tuple[str, re.Pattern[str]]] = [
    (licence, re.compile(pattern, re.I))
    for licence, pattern in (
        ("Apache-2.0", r"Apache License,?\s+(?:\(?Version )?2\.0"),
        ("MIT", r"Permission is hereby granted, free of charge, to any person obtaining a copy\s+of"
                r"|\bMIT License\b"),
        ("ISC", r"Permission to use, copy, modify, and(?:/or)? distribute this software"),
        ("BSD", r"Redistribution and use in source and binary forms|\bBSD-[23]-Clause\b"),
        ("AGPL-3.0", r"GNU AFFERO GENERAL PUBLIC LICENSE,?\s+(?:Version |v)3|\bAGPL-?v?3"),
        ("LGPL-3.0", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 3"),
        ("LGPL-2.1", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 2\.1"),
        ("GPL-3.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 3"),
        ("GPL-2.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 2"),
        ("MPL-2.0", r"Mozilla Public License,?\s+(?:Version |v\. ?)2\.0"),
        ("EPL-2.0", r"Eclipse Public License\s+-?\s*v(?:ersion)?\s*2\.0"),
        ("EUPL-1.2", r"European Union Public Licen[cs]e,?\s+v(?:ersion|\.)?\s*1\.2"),
        ("PostgreSQL", r"Permission to use, copy, modify, and distribute this software and its\s+"
                       r"documentation for any purpose, without fee"),
        ("Unlicense", r"This is free and unencumbered software released into the public domain"),
        ("BUSL-1.1", r"Business Source License"),
        ("SSPL-1.0", r"Server Side Public License"),
        ("Elastic-2.0", r"Elastic License 2\.0"),
        ("Elastic License", r"Elastic License(?! 2\.0)"),
        ("Commons-Clause", r"Commons Clause"),
        ("Sustainable Use License", r"Sustainable Use License"),
        ("EULA", r"End User License Agreement"),
        ("Functional Source License", r"Functional Source License|\bFSL-1\.1"),
        ("commercial licence", r"(?:enterprise|commercial) licen[cs]e"),
    )
]  # fmt: skip
_BSD_THIRD_CLAUSE = re.compile(r"Neither the names?\b|BSD-3-Clause", re.I)
_EXACT_GNU = re.compile(r"\b((?:A|L)?GPL-\d\.\d)-(only|or-later)\b")


# Source-available licences the vocabulary knows. Their texts and notices usually mention buying a
# commercial licence, which adds no further terms.
_PLAIN_RESTRICTED = frozenset({"BUSL-1.1", "SSPL-1.0", "Elastic-2.0"})


def licences_in(text: str) -> list[str]:
    """Every licence named in a file, in order of first appearance."""
    text = re.sub(r"[\s*#/]+", " ", text)
    hits = sorted((m.start(), lic) for lic, p in _SIGNATURES if (m := p.search(text)))
    out = []
    for start, licence in hits:
        if licence == "BSD":
            clause = _BSD_THIRD_CLAUSE.search(text, start, start + 1500)
            licence = "BSD-3-Clause" if clause else "BSD-2-Clause"
        out.append(licence)
    return out


@dataclass(frozen=True)
class LicenceFiles:
    github_spdx: str | None
    files: Mapping[str, str]  # path -> text


@dataclass(frozen=True)
class Assessment:
    licences: list[str] = field(default_factory=list)  # empty unless verified
    problems: list[str] = field(default_factory=list)  # each one quarantines the draft

    @property
    def verified(self) -> bool:
        return bool(self.licences) and not self.problems


def assess(found: LicenceFiles, readme: str = "") -> Assessment:
    if not found.files:
        return Assessment(problems=["the repository has no licence file at its top level"])
    main: list[str] = []
    problems: list[str] = []
    for path, text in sorted(found.files.items()):
        named = licences_in(text)
        spdx = found.github_spdx
        if named and spdx and family(spdx) == named[0] and _MAIN_FILE.match(path):
            named = named[:1]  # GitHub matched this whole file to that licence
        plain = [x for x in named if x != "commercial licence"]
        if len(plain) == 1 and plain[0] in _PLAIN_RESTRICTED:
            main.append(plain[0])
            continue
        restricted = [x for x in named if x not in OSI_APPROVED]
        if not named:
            problems.append(f"licence not recognised in {path}")
        elif restricted:
            problems.append(f"{path} also has restricted terms: {', '.join(restricted)}")
        else:
            main.append(named[0])
    if problems:
        return Assessment(problems=problems)
    licences = list(dict.fromkeys(main))
    if len(licences) > 1 and any(x in _PLAIN_RESTRICTED for x in licences):
        # E.g. LICENSE (MIT) + LICENSE-EE (BUSL): which code is under which needs a person.
        return Assessment(problems=[f"split licences in separate files: {', '.join(licences)}"])
    if not found.github_spdx and any(x in OSI_APPROVED for x in licences):
        # In the first batch half of these were split licences (Hazelcast, Infisical, Timescale).
        return Assessment(
            problems=[f"files mention {', '.join(licences)}, but GitHub can't identify the licence"]
        )
    if found.github_spdx and family(found.github_spdx) not in licences:
        return Assessment(
            problems=[f"GitHub says {found.github_spdx}, the files say {', '.join(licences)}"]
        )
    exact = {m.group(1): m.group(0) for m in _EXACT_GNU.finditer(readme)}
    return Assessment(licences=[exact.get(x, x) for x in licences])


# ---------------------------------------------------------------------------------- fetching


def _query(repos: list[str], selection: Mapping[str, str]) -> str:
    parts = []
    for i, repo in enumerate(repos):
        owner, name = repo.split("/", 1)
        parts.append(
            f"r{i}: repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) "
            f"{{ {selection[repo]} }}"
        )
    return "query { " + " ".join(parts) + " }"


def _ask(
    fetcher: Fetcher, token: str, repos: list[str], selection: Mapping[str, str]
) -> list[dict[str, object] | None]:
    res = fetcher.post_json(
        ENDPOINT, {"query": _query(repos, selection)}, {"authorization": f"bearer {token}"}
    )
    data = json.loads(res.text).get("data")
    if data is None:
        raise RuntimeError("GitHub GraphQL returned no data")
    return [data.get(f"r{i}") for i in range(len(repos))]  # None: renamed away or deleted


def licence_paths(entries: Iterable[Mapping[str, str]]) -> list[str]:
    """Licence files at the top level, plus those of enterprise-edition folders."""
    paths = []
    for e in entries:
        name = e["name"]
        if e["type"] == "blob" and _LICENCE_NAME.search(name) and not _NOT_THE_LICENCE.search(name):
            paths.append(name)
        elif e["type"] == "tree" and _EDITION_DIR.match(name):
            paths += [f"{name}/{f}" for f in _DIR_FILES]
    return paths


def fetch(con: sqlite3.Connection, fetcher: Fetcher, token: str, repos: Iterable[str]) -> int:
    """Read and store the licence files of `repos` (owner/name). Returns how many were stored;
    a repository GitHub can't find is not stored, so it stays unchecked."""
    todo, stored = list(dict.fromkeys(repos)), 0
    listing = (
        'licenseInfo { spdxId } object(expression: "HEAD:") '
        "{ ... on Tree { entries { name type } } }"
    )
    for start in range(0, len(todo), REPOS_PER_QUERY):
        chunk = todo[start : start + REPOS_PER_QUERY]
        info = {
            repo: answer
            for repo, answer in zip(
                chunk, _ask(fetcher, token, chunk, dict.fromkeys(chunk, listing)), strict=True
            )
            if answer
        }
        paths = {r: licence_paths(_entries(a)) for r, a in info.items()}
        with_files = [r for r in info if paths[r]]
        texts: dict[str, dict[str, str]] = {r: {} for r in info}
        if with_files:
            selection = {
                r: " ".join(
                    f"f{i}: object(expression: {json.dumps('HEAD:' + p)}) "
                    "{ ... on Blob { text } }"
                    for i, p in enumerate(paths[r])
                )
                for r in with_files
            }
            for r, answer in zip(
                with_files, _ask(fetcher, token, with_files, selection), strict=True
            ):
                for i, p in enumerate(paths[r]):
                    blob = (answer or {}).get(f"f{i}")
                    if isinstance(blob, dict) and blob.get("text"):
                        texts[r][p] = str(blob["text"])
        for r, a in info.items():
            licence = a.get("licenseInfo")
            spdx = licence.get("spdxId") if isinstance(licence, dict) else None
            con.execute(
                "INSERT INTO licence_files VALUES (?, ?, ?, ?) ON CONFLICT(repo) DO UPDATE SET "
                "github_spdx=excluded.github_spdx, files=excluded.files, "
                "checked_at=excluded.checked_at",
                (r, None if spdx == "NOASSERTION" else spdx, json.dumps(texts[r]), utcnow()),
            )
            stored += 1
    return stored


def _entries(answer: Mapping[str, object]) -> list[Mapping[str, str]]:
    tree = answer.get("object")
    return list(tree.get("entries") or []) if isinstance(tree, dict) else []


def load(con: sqlite3.Connection, repo: str | None) -> LicenceFiles | None:
    """The stored files for `owner/name`, or None if the repository was never checked."""
    row = con.execute(
        "SELECT github_spdx, files FROM licence_files WHERE repo = ?", (repo,)
    ).fetchone()
    return LicenceFiles(row[0], json.loads(row[1])) if row else None
