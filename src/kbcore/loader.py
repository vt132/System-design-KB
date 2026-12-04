"""Read kb/ into validated documents: frontmatter -> models, body -> H2 sections (docs/02)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from markdown_it import MarkdownIt
from pydantic import ValidationError

from kbcore.issues import Issue
from kbcore.models import ENTRY_ADAPTER, Component, Concept

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
GENERATED_NAMES = {"_index.md"}
ENTRY_DIRS = ("components", "concepts")

_md = MarkdownIt("commonmark")


@dataclass(frozen=True)
class Section:
    name: str
    text: str
    line: int  # 1-based line of the heading in the file


@dataclass(frozen=True)
class Document:
    path: Path
    rel_path: str  # relative to the kb root, forward slashes
    entry: Component | Concept
    body: str
    body_line: int  # 1-based file line where the body starts
    sections: tuple[Section, ...]
    wikilinks: tuple[tuple[str, int], ...]  # (target id, file line)
    raw: str


@dataclass
class LoadResult:
    documents: list[Document]
    issues: list[Issue]


def split_frontmatter(text: str) -> tuple[str, str, int]:
    """Return (frontmatter yaml, body, body start line). Raises ValueError if missing."""
    text = text.replace("\r\n", "\n")
    m = FRONTMATTER.match(text)
    if not m:
        raise ValueError("missing YAML frontmatter (file must start with '---')")
    body_line = m.group(1).count("\n") + 4  # opening ---, yaml lines, closing ---, next line
    return m.group(1), m.group(2), body_line


def split_sections(body: str, body_line: int) -> tuple[Section, ...]:
    """H2 sections in document order; code fences are respected by the Markdown parser."""
    lines = body.split("\n")
    heads: list[tuple[str, int]] = []
    tokens = _md.parse(body)
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open" and tok.tag == "h2" and tok.map:
            heads.append((tokens[i + 1].content.strip(), tok.map[0]))
    sections = []
    for n, (name, start) in enumerate(heads):
        end = heads[n + 1][1] if n + 1 < len(heads) else len(lines)
        text = "\n".join(lines[start + 1 : end]).strip()
        sections.append(Section(name=name, text=text, line=body_line + start))
    return tuple(sections)


def find_wikilinks(body: str, body_line: int) -> tuple[tuple[str, int], ...]:
    found = []
    for n, line in enumerate(body.split("\n")):
        for m in WIKILINK.finditer(line):
            found.append((m.group(1).strip(), body_line + n))
    return tuple(found)


def _validation_issues(rel: str, exc: ValidationError) -> list[Issue]:
    out = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"])
        out.append(Issue(rel, 1, "schema", f"{loc}: {err['msg']}"))
    return out


def load_document(path: Path, kb_root: Path) -> tuple[Document | None, list[Issue]]:
    rel = path.relative_to(kb_root).as_posix()
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    try:
        fm_text, body, body_line = split_frontmatter(raw)
        data = yaml.safe_load(fm_text)
    except (ValueError, yaml.YAMLError) as exc:
        return None, [Issue(rel, 1, "frontmatter", str(exc).splitlines()[0])]
    if not isinstance(data, dict):
        return None, [Issue(rel, 1, "frontmatter", "frontmatter must be a mapping")]
    try:
        entry = ENTRY_ADAPTER.validate_python(data)
    except ValidationError as exc:
        return None, _validation_issues(rel, exc)
    doc = Document(
        path=path,
        rel_path=rel,
        entry=entry,
        body=body,
        body_line=body_line,
        sections=split_sections(body, body_line),
        wikilinks=find_wikilinks(body, body_line),
        raw=raw,
    )
    return doc, []


def iter_entry_files(kb_root: Path) -> list[Path]:
    files: list[Path] = []
    for top in ENTRY_DIRS:
        files += [p for p in (kb_root / top).rglob("*.md") if p.name not in GENERATED_NAMES]
    return sorted(files)


def load_kb(kb_root: Path) -> LoadResult:
    docs: list[Document] = []
    issues: list[Issue] = []
    for path in iter_entry_files(kb_root):
        doc, problems = load_document(path, kb_root)
        issues += problems
        if doc:
            docs.append(doc)
    return LoadResult(documents=docs, issues=issues)
