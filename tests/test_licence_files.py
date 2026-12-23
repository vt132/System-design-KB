"""Licence files read from a project's own repository (docs/08 L3). Cases from the first batch."""

from pathlib import Path

import httpx

from kbingest.checks.licence_files import LicenceFiles, assess, fetch, licence_paths, load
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
             "licenserc.toml", "README.md"]  # fmt: skip
    entries = [{"name": n, "type": "blob"} for n in names]
    entries += [{"name": "ee", "type": "tree"}, {"name": "licenses", "type": "tree"}]
    assert licence_paths(entries) == [
        "LICENSE.txt", "COPYING", "EULA.md", "ee/LICENSE", "ee/LICENSE.md", "ee/LICENSE.txt"
    ]  # fmt: skip


def test_fetch_stores_texts_and_leaves_missing_repos_unchecked(tmp_path: Path) -> None:
    listing = {
        "licenseInfo": {"spdxId": "NOASSERTION"},
        "object": {
            "entries": [{"name": "LICENSE", "type": "blob"}, {"name": "ee", "type": "tree"}]
        },
    }
    answers = iter([
        {"r0": listing, "r1": None},
        {"r0": {"f0": {"text": MIT}, "f1": {"text": "commercial license"}, "f2": None, "f3": None}},
    ])  # fmt: skip

    def server(req: httpx.Request) -> httpx.Response:
        assert req.headers["authorization"] == "bearer t"
        return httpx.Response(200, json={"data": next(answers)})

    con = connect(tmp_path / "s.sqlite")
    with Fetcher(con, transport=httpx.MockTransport(server), sleep=lambda s: None) as f:
        assert fetch(con, f, "t", ["o/a", "o/gone"]) == 1
    got = load(con, "o/a")
    assert got == LicenceFiles(None, {"LICENSE": MIT, "ee/LICENSE": "commercial license"})
    assert load(con, "o/gone") is None
