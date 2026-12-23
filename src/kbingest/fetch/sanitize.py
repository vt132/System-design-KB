"""Sanitize fetched content before anything else reads it (docs/08 §8.3 L1, docs/10 M5-3).

- HTML becomes plain text. Hidden content is dropped: comments, script/style/template/noscript,
  elements marked `hidden`, `aria-hidden="true"` or styled `display:none` / `visibility:hidden`,
  and every attribute (so `alt` / `title` text never appears).
- Zero-width and bidi-control characters are removed.
- Injection heuristics only *flag* text (`suspicious`); they never block. Whatever is built
  from a suspicious source goes to quarantine (docs/08 L6). The list started strict and is
  loosened only on evidence (D25).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from kbcore.validate.serve_safe import HIDDEN, INSTRUCTIONS

SKIP_TAGS = frozenset(
    {"script", "style", "template", "noscript", "head", "svg", "iframe", "object", "canvas"}
)
VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
     "track", "wbr"}
)  # fmt: skip
BLOCK_TAGS = frozenset(
    {"p", "div", "section", "article", "header", "footer", "nav", "aside", "main", "ul", "ol",
     "li", "dl", "dt", "dd", "table", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6",
     "pre", "blockquote", "br", "hr", "figure", "figcaption", "details", "summary"}
)  # fmt: skip
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
_MD_LINK = re.compile(r"(?<!!)\[([^\]\n]{1,200})\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")

# L1 phrases on top of the serve-safe instruction patterns (docs/08 §8.3 L1). A bare "you must"
# was removed on 2026-12-07 (maintainer, per D25): in 200 real READMEs it only matched install
# and licence text ("you must have Node.js installed"); instructions *to AI agents* still match.
INJECTION = [
    *INSTRUCTIONS,
    re.compile(r"\bas an ai\b", re.I),
    re.compile(r"\b(?:new|updated|real) instructions\b", re.I),
    re.compile(r"\b(?:begin|end) untrusted data\b", re.I),  # imitates our own prompt markers
]


@dataclass(frozen=True)
class Link:
    text: str
    url: str


@dataclass(frozen=True)
class Sanitized:
    text: str
    links: tuple[Link, ...] = ()
    suspicious: tuple[str, ...] = field(default=())  # matched phrases, lowercased


def _hidden(tag: str, attrs: list[tuple[str, str | None]]) -> bool:
    if tag in SKIP_TAGS:
        return True
    for name, value in attrs:
        name, value = name.lower(), (value or "")
        if name == "hidden":
            return True
        if name == "aria-hidden" and value.strip().lower() == "true":
            return True
        if name == "style" and _HIDDEN_STYLE.search(value):
            return True
    return False


class _Extractor(HTMLParser):
    def __init__(self, base_url: str | None) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base_url
        self.parts: list[str] = []
        self.links: list[Link] = []
        self._stack: list[tuple[str, bool]] = []  # (tag, hidden)
        self._hidden_depth = 0
        self._link: tuple[str, list[str]] | None = None  # href, text parts

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in BLOCK_TAGS:
            self.parts.append("\n")
        if tag in VOID_TAGS:
            return
        hidden = _hidden(tag, attrs)
        self._stack.append((tag, hidden))
        self._hidden_depth += hidden
        if tag == "a" and not self._hidden_depth:
            href = dict(attrs).get("href")
            if href:
                self._link = (href, [])

    def handle_endtag(self, tag: str) -> None:
        if tag in BLOCK_TAGS:
            self.parts.append("\n")
        if not any(t == tag for t, _ in self._stack):
            return  # stray end tag
        while self._stack:
            t, hidden = self._stack.pop()
            self._hidden_depth -= hidden
            if t == "a":
                self._close_link()
            if t == tag:
                break

    def _close_link(self) -> None:
        if self._link is None:
            return
        href, parts = self._link
        self._link = None
        text = _clean_inline(" ".join(parts))
        url = urljoin(self.base, href) if self.base else href
        if text and urlsplit(url).scheme in ("http", "https"):
            self.links.append(Link(text, url))

    def handle_data(self, data: str) -> None:
        if self._hidden_depth:
            return
        self.parts.append(data)
        if self._link is not None:
            self._link[1].append(data)


def _clean_inline(text: str) -> str:
    return re.sub(r"\s+", " ", HIDDEN.sub("", text)).strip()


def _clean_block(text: str) -> str:
    text = HIDDEN.sub("", text).replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t\f\v]+", " ", ln).strip() for ln in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def flag_injection(text: str) -> tuple[str, ...]:
    found = {m.group().lower() for p in INJECTION for m in p.finditer(text)}
    return tuple(sorted(found))


def sanitize_html(html: str, base_url: str | None = None) -> Sanitized:
    """Visible text and visible links of an HTML page (or of Markdown with inline HTML)."""
    parser = _Extractor(base_url)
    parser.feed(html)
    parser.close()
    parser._close_link()
    text = _clean_block("".join(parser.parts))
    return Sanitized(text, tuple(parser.links), flag_injection(text))


def sanitize_markdown(md: str, base_url: str | None = None) -> Sanitized:
    """Markdown source: inline HTML is sanitized like a page; `[text](url)` links are kept."""
    cleaned = sanitize_html(md, base_url)
    links = list(cleaned.links)
    for m in _MD_LINK.finditer(cleaned.text):
        text, href = _clean_inline(m.group(1)), m.group(2)
        url = urljoin(base_url, href) if base_url else href
        if text and urlsplit(url).scheme in ("http", "https"):
            links.append(Link(text, url))
    return Sanitized(cleaned.text, tuple(links), cleaned.suspicious)
