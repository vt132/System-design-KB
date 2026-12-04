"""Build kb.sqlite from validated documents (docs/03 §3.3, docs/05 §5.2)."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from importlib import resources
from pathlib import Path

from kbcore.loader import Document, iter_entry_files
from kbcore.models import Component, Concept, Kind
from kbcore.vocab import Vocab

SCHEMA_VERSION = "3"

__all__ = ["SCHEMA_VERSION", "build_index", "compute_build_id"]


def compute_build_id(kb_root: Path) -> str:
    """Hash of all entry and vocab files (line endings normalised) plus the schema version."""
    h = hashlib.sha256(f"schema:{SCHEMA_VERSION}\n".encode())
    files = iter_entry_files(kb_root) + sorted((kb_root / "vocab").rglob("*.yaml"))
    for path in sorted(files, key=lambda p: p.relative_to(kb_root).as_posix()):
        rel = path.relative_to(kb_root).as_posix()
        data = path.read_bytes().replace(b"\r\n", b"\n")
        h.update(f"{rel}\n{len(data)}\n".encode())
        h.update(data)
    return h.hexdigest()[:16]


def _rows(docs: list[Document], vocab: Vocab) -> dict[str, list[tuple[object, ...]]]:
    rows: dict[str, list[tuple[object, ...]]] = {
        k: []
        for k in (
            "categories",
            "entries",
            "aliases",
            "facets",
            "facet_specs",
            "facet_values",
            "provenance",
            "edges",
            "sections",
            "links",
            "fts",
        )
    }
    for kind, cats in vocab.categories.items():
        for c in cats.values():
            rows["categories"].append((kind.value, c.path, c.parent, c.title, c.abstract))
    for path in sorted(vocab.categories[Kind.COMPONENT]):
        for name, spec in sorted(vocab.facets_for(path).items()):
            rows["facet_specs"].append((path, name, spec.description, int(spec.multi)))
            rows["facet_values"] += [(path, name, v, m) for v, m in spec.values.items()]
    concept_terms: dict[str, str] = {}
    for d in docs:
        if isinstance(d.entry, Concept):
            for term in (d.entry.id, *d.entry.aliases):
                concept_terms.setdefault(term.lower(), d.entry.id)

    for d in sorted(docs, key=lambda x: x.entry.id):
        e = d.entry
        status = e.status if isinstance(e, Component) else None
        dates = [s.retrieved for s in e.sources]
        as_of = status.as_of if status else max(dates, default=None)
        rows["entries"].append(
            (
                e.id,
                e.kind,
                e.category,
                e.level.value,
                int(e.reviewed),
                int(e.grounded) if isinstance(e, Concept) else 1,
                e.concept_type.value if isinstance(e, Concept) else None,
                e.abstract,
                d.rel_path,
                status.latest_version if status else None,
                as_of.isoformat() if as_of else None,
            )
        )
        terms = {e.id.lower(): (1, e.id)}
        for a in e.aliases:
            terms.setdefault(a.lower(), (0, a))
        rows["aliases"] += [(t, e.id, i, shown) for t, (i, shown) in sorted(terms.items())]
        prov: list[tuple[str, str, str | None, str | None]] = [
            ("source", s.url, s.retrieved.isoformat(), None) for s in e.sources
        ]
        if isinstance(e, Concept):
            prov += [
                ("grounding", g.url, None, f"{g.publisher} / {g.item}" if g.item else g.publisher)
                for g in e.grounding
            ]
        rows["provenance"] += [(e.id, i, *p) for i, p in enumerate(prov)]

        edges: set[tuple[str, str, str]] = set()
        for tag in e.tags:
            if tag.lower() in concept_terms:
                edges.add((e.id, concept_terms[tag.lower()], "tag"))
        if isinstance(e, Concept):
            edges |= {(e.id, t, rel) for rel, t in e.related.edges()}
        facet_values: list[str] = []
        if isinstance(e, Component):
            edges |= {(e.id, alt, "alternative") for alt in e.alternatives}
            for name, value in sorted(e.facets.items()):
                for v in value if isinstance(value, list) else [value]:
                    rows["facets"].append((e.id, name, v))
                    facet_values.append(v.replace("_", " "))
        edges |= {(e.id, target, "link") for target, _ in d.wikilinks if target != e.id}
        rows["edges"] += sorted(edges)

        rows["sections"] += [(e.id, i, s.name, s.text) for i, s in enumerate(d.sections)]
        rows["links"] += sorted((e.id, k, v) for k, v in e.links.items())
        keywords = " ".join([*e.tags, *facet_values, e.category.replace("/", " ")])
        body = "\n\n".join(f"{s.name}\n{s.text}" for s in d.sections)
        rows["fts"].append(
            (e.id, e.id.replace("-", " "), " | ".join(e.aliases), e.abstract, keywords, body)
        )
    return rows


def build_index(
    docs: list[Document],
    vocab: Vocab,
    kb_root: Path,
    out_path: Path,
    pages: dict[str, str] | None = None,
) -> str:
    """Write kb.sqlite atomically and return its build id. Docs must already be validated.
    `pages` are extra servable texts (generated `_index.md`, `llms.txt`) keyed by path."""
    build_id = compute_build_id(kb_root)
    all_pages = {d.rel_path: d.raw for d in docs} | dict(pages or {})
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".sqlite.tmp")
    tmp.unlink(missing_ok=True)
    schema = resources.files("kbcore.index").joinpath("schema.sql").read_text(encoding="utf-8")
    rows = _rows(docs, vocab)
    con = sqlite3.connect(tmp)
    try:
        con.executescript(schema)
        con.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [
                ("schema_version", SCHEMA_VERSION),
                ("build_id", build_id),
                ("entry_count", str(len(docs))),
            ],
        )
        con.executemany("INSERT INTO categories VALUES (?, ?, ?, ?, ?)", rows["categories"])
        con.executemany(
            "INSERT INTO entries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows["entries"]
        )
        con.executemany("INSERT INTO aliases VALUES (?, ?, ?, ?)", rows["aliases"])
        con.executemany("INSERT INTO facet_specs VALUES (?, ?, ?, ?)", rows["facet_specs"])
        con.executemany("INSERT INTO facet_values VALUES (?, ?, ?, ?)", rows["facet_values"])
        con.executemany("INSERT INTO provenance VALUES (?, ?, ?, ?, ?, ?)", rows["provenance"])
        con.executemany("INSERT INTO facets VALUES (?, ?, ?)", rows["facets"])
        con.executemany("INSERT INTO edges VALUES (?, ?, ?)", rows["edges"])
        con.executemany("INSERT INTO sections VALUES (?, ?, ?, ?)", rows["sections"])
        con.executemany("INSERT INTO links VALUES (?, ?, ?)", rows["links"])
        con.executemany("INSERT INTO pages VALUES (?, ?)", sorted(all_pages.items()))
        con.executemany("INSERT INTO entries_fts VALUES (?, ?, ?, ?, ?, ?)", rows["fts"])
        con.execute("INSERT INTO entries_fts(entries_fts) VALUES ('optimize')")
        con.commit()
    finally:
        con.close()
    os.replace(tmp, out_path)
    return build_id
