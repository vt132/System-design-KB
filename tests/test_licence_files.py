"""Licence files read from a project's own repository (docs/08 L3). Cases from the first batch."""

from pathlib import Path

import httpx
import pytest

from kbingest.checks.licence_files import (
    LicenceFiles,
    assess,
    edition_folders,
    fetch,
    licence_paths,
    load,
)
from kbingest.fetch.client import Fetcher
from kbingest.state import connect

MIT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy"
APACHE = "Apache License\n                Version 2.0, January 2004"
AGPL = "GNU AFFERO GENERAL PUBLIC LICENSE\n   Version 3, 19 November 2007"
BSD = "Redistribution and use in source and binary forms, with or without modification"


def check(files: dict[str, str], github: str | None = None, readme: str = "") -> list[str]:
    a = assess(LicenceFiles(github, files), readme)
    return a.licences if a.verified else ["PROBLEM", *a.problems]


def test_plain_licences_are_verified() -> None:
    assert check({"LICENSE": APACHE}, "Apache-2.0") == ["Apache-2.0"]
    assert check({"LICENSE-MIT": MIT, "LICENSE-APACHE": APACHE}, "Apache-2.0") == [
        "Apache-2.0",
        "MIT",
    ]
    assert check({"LICENSE": BSD}, "BSD-2-Clause") == ["BSD-2-Clause"]
    assert check({"LICENSE": BSD + " ... Neither the name of X"}, "BSD-3-Clause") == [
        "BSD-3-Clause"
    ]
    assert check({"LICENSE": APACHE + "\nBundled code:\n" + MIT}, "Apache-2.0") == ["Apache-2.0"], (
        "licences of bundled third-party code come later and are not the project's"
    )
    busl = "Business Source License 1.1 ... purchase a commercial license from the Licensor"
    assert check({"LICENSE": busl}) == ["BUSL-1.1"], "one clear source-available licence"


def test_permissive_licences_with_nearly_the_same_text() -> None:
    grant = "Permission to use, copy, modify, and/or distribute this software for any\npurpose with"
    isc = f"{grant} or without fee is hereby granted, provided that the above\ncopyright notice"
    zero_bsd = f"{grant} or without fee is hereby granted.\n\nTHE SOFTWARE IS PROVIDED"
    postgres = ("Permission to use, copy, modify, and distribute this software and its\n"
                "documentation for any purpose, without fee, and without a written agreement is\n"
                "hereby granted, provided that the above copyright notice")  # fmt: skip
    assert check({"LICENSE": isc}, "ISC") == ["ISC"]
    assert check({"LICENSE": isc.replace("and/or", "and")}, "ISC") == ["ISC"], "OpenBSD's wording"
    assert check({"LICENSE": zero_bsd}, "0BSD") == ["0BSD"]
    assert check({"LICENSE": postgres}, "PostgreSQL") == ["PostgreSQL"], "pgvector"


def test_gnu_variant_is_only_stated_when_the_project_states_it() -> None:
    assert check({"LICENSE": AGPL}, "AGPL-3.0") == ["AGPL-3.0"]
    header = "SPDX-License-Identifier: AGPL-3.0-or-later"
    assert check({"LICENSE": AGPL}, "AGPL-3.0", header) == ["AGPL-3.0-or-later"], "SearXNG"


def test_split_or_restricted_licences_need_a_person() -> None:
    cases = {
        "meilisearch": {"LICENSE": MIT, "LICENSE-EE": "Business Source License 1.1. " + MIT},
        "weaviate": {"LICENSE": BSD + " wl/ is available under a separate commercial license"},
        "cosmos": {"LICENCE": "Commons Clause License Condition v1.0\n" + APACHE},
        "n8n": {"LICENSE.md": "Sustainable Use License"},
        "haproxy": {"LICENSE": "See the headers of each file."},
        "firebird": {},
        "sentry": {
            "LICENSE.md": "Functional Source License, Version 1.1, Apache 2.0 Future License"
        },
        "hazelcast": {"LICENSE": "(i) the Apache License 2.0 (ii) the Hazelcast Community License"},
    }
    for name, files in cases.items():
        assert check(files)[0] == "PROBLEM", name
    core = "The core is licensed under the Apache License, Version 2.0. Some features need an "
    split = {"LICENSE": APACHE, "LICENSE-ENTERPRISE": core + "enterprise license."}
    assert check(split, "Apache-2.0")[0] == "PROBLEM", "GreptimeDB: GitHub only saw LICENSE"
    for restricted in ("Business Source License 1.1", "Server Side Public License VERSION 1",
                       "Elastic License 2.0"):  # fmt: skip
        for path in ("LICENSE-EE", "ee/LICENSE"):
            assert check({"LICENSE": MIT, path: restricted}, "MIT")[0] == "PROBLEM", restricted
    assert check({"LICENSE": MIT}, github="Apache-2.0") == [
        "PROBLEM", "GitHub says Apache-2.0, the files say MIT"
    ]  # fmt: skip


def test_which_files_are_read() -> None:
    names = ["LICENSE.txt", "COPYING", "EULA.md", "LICENSE-3RD-PARTY", "COPYING.csv",
             "licenserc.toml", "README.md", "ENTERPRISE-LICENSE.txt", "license_check.go",
             "update-license.sh"]  # fmt: skip
    entries = [{"name": n, "type": "blob"} for n in names]
    entries += [{"name": n, "type": "tree"} for n in ("ee", "licenses", "Enterprise")]
    assert licence_paths(entries) == ["LICENSE.txt", "COPYING", "EULA.md", "ENTERPRISE-LICENSE.txt"]
    assert licence_paths([{"name": "LICENSE_EE.md", "type": "blob"}], "ee/") == ["ee/LICENSE_EE.md"]
    assert edition_folders(entries) == ["ee/", "Enterprise/"]


def tree(**entries: str) -> dict[str, object]:
    return {"entries": [{"name": n.replace("__", "."), "type": t} for n, t in entries.items()]}


def run_fetch(
    tmp_path: Path, answers: list[dict[str, object]], *repos: str
) -> dict[str, LicenceFiles | None]:
    """`fetch` against scripted GraphQL answers; what it stored per repository."""
    replies = iter(answers)

    def server(req: httpx.Request) -> httpx.Response:
        assert req.headers["authorization"] == "bearer t"
        return httpx.Response(200, json=next(replies))

    con = connect(tmp_path / "s.sqlite")
    with Fetcher(con, transport=httpx.MockTransport(server), sleep=lambda s: None) as f:
        count = fetch(con, f, "t", repos)
    assert next(replies, None) is None, "every scripted answer was asked for"
    stored = {r: load(con, r) for r in repos}
    assert count == sum(x is not None for x in stored.values())
    return stored


def test_fetch_reads_the_top_level_and_edition_folders(tmp_path: Path) -> None:
    info = {"spdxId": "NOASSERTION"}
    stored = run_fetch(
        tmp_path,
        [
            {"data": {"r0": {"licenseInfo": info, "object": tree(LICENSE="blob", ee="tree")},
                      "r1": None,
                      "r2": {"licenseInfo": info, "object": tree(LICENSE="blob", ee="tree")}},
             "errors": [{"type": "NOT_FOUND", "path": ["r1"], "message": "Could not resolve"}]},
            {"data": {"r0": {"f0": tree(LICENSE_EE__md="blob", main__go="blob")},
                      "r1": {"f0": tree(main__go="blob")}}},
            {"data": {"r0": {"f0": {"text": MIT}, "f1": {"text": "commercial license"}},
                      "r1": {"f0": {"text": MIT}}}},
        ],
        "o/a", "o/gone", "o/silent",
    )  # fmt: skip
    assert stored["o/a"] == LicenceFiles(
        None, {"LICENSE": MIT, "ee/LICENSE_EE.md": "commercial license"}
    )
    assert stored["o/gone"] is None, "stays unchecked"
    silent = stored["o/silent"]
    assert silent == LicenceFiles(None, {"LICENSE": MIT, "ee/": ""})
    assert assess(LicenceFiles("MIT", silent.files)).problems == [
        "the ee/ folder has no licence file: check which licence covers it"
    ]


def test_half_an_answer_from_github_is_no_answer(tmp_path: Path) -> None:
    """LICENSE (MIT) arrived but LICENSE-EE timed out: that must not read as plain MIT."""
    listing = {"licenseInfo": {"spdxId": "MIT"},
               "object": {"entries": [{"name": "LICENSE", "type": "blob"},
                                      {"name": "LICENSE-EE", "type": "blob"}]}}  # fmt: skip
    stored = run_fetch(
        tmp_path,
        [
            {"data": {"r0": listing, "r1": listing}},
            {"data": {"r0": {"f0": {"text": MIT}, "f1": None},
                      "r1": {"f0": {"text": MIT}, "f1": {"text": None}}},
             "errors": [{"path": ["r0", "f1"], "message": "timeout"}]},
        ],
        "o/cut", "o/binary",
    )  # fmt: skip
    assert stored["o/cut"] is None, "read again next time"
    binary = stored["o/binary"]
    assert binary is not None and assess(binary).problems == [
        "licence not recognised in LICENSE-EE"
    ]
    with pytest.raises(RuntimeError, match="rate limit"):
        run_fetch(tmp_path, [{"data": None, "errors": [{"message": "rate limit"}]}], "o/x")
