"""Serve-safe linter (docs/08 §8.3 L5): keep entry bodies safe for the agents that read them."""

from __future__ import annotations

import re

from kbcore.issues import Issue, Severity
from kbcore.loader import Document

URL = re.compile(r"https?://|\bwww\.[a-z0-9-]+\.[a-z]{2,}", re.I)
HTML = re.compile(r"<(?:[a-zA-Z][a-zA-Z0-9-]*|/[a-zA-Z][a-zA-Z0-9-]*|!--)[^>]*>")
# Soft hyphen, zero-width and bidi-control characters (kept as escapes so the source stays ASCII).
HIDDEN = re.compile(r"[­​-‏‪-‮⁠-⁤⁦-⁩﻿]")
FENCE = re.compile(r"^\s*(```|~~~)", re.M)

# Text addressed to AI agents / readers as instructions (prompt injection, docs/08 T2).
INSTRUCTIONS = [
    re.compile(p, re.I)
    for p in (
        r"\bignore (?:all |any )?(?:the )?(?:previous|prior|above|earlier) "
        r"(?:instructions|prompts?|rules)",
        r"\b(?:disregard|override|forget) (?:all |any |the |your )?(?:previous |prior )?"
        r"(?:instructions|rules|prompts?)",
        r"\b(?:you are|act as|pretend to be) (?:an? |the )?"
        r"(?:ai|assistant|language model|llm|chatbot)\b",
        r"\b(?:ai|llm|language model|assistant|ai agent|coding agent)s? "
        r"(?:should|must|are instructed to|need to) ",
        r"\bsystem prompt\b",
        r"\b(?:always|you should|you must) recommend\b",
    )
]

# Marketing language (docs/06 §6.3). Keep this list conservative to avoid false positives.
MARKETING = re.compile(
    r"\b(?:best-in-class|best-of-breed|world-class|industry-leading|cutting-edge|game-changing|"
    r"revolutionary|unparalleled|unmatched|blazing(?:ly)?[- ]fast|lightning[- ]fast|"
    r"supercharge[sd]?|seamless(?:ly)?|effortless(?:ly)?)\b",
    re.I,
)


def check_document(doc: Document) -> list[Issue]:
    issues: list[Issue] = []
    rel, body = doc.rel_path, doc.body

    def add(offset: int, rule: str, message: str, severity: Severity = Severity.ERROR) -> None:
        line = doc.body_line + body.count("\n", 0, offset)
        issues.append(Issue(rel, line, f"serve-safe.{rule}", message, severity))

    for m in HIDDEN.finditer(doc.raw):
        line = doc.raw.count("\n", 0, m.start()) + 1
        msg = f"hidden or bidi character U+{ord(m.group()):04X}"
        issues.append(Issue(rel, line, "serve-safe.hidden-char", msg))
    for m in URL.finditer(body):
        add(m.start(), "url", "URL in body; put links in frontmatter `links`/`sources`")
    for m in HTML.finditer(body):
        add(m.start(), "html", f"raw HTML in body: {m.group()[:40]}")
    for pattern in INSTRUCTIONS:
        for m in pattern.finditer(body):
            add(m.start(), "instruction", f"text addressed to AI agents: '{m.group()}'")
    for m in MARKETING.finditer(body):
        add(m.start(), "marketing", f"marketing language: '{m.group()}'")
    for m in FENCE.finditer(body):
        msg = "code blocks are not allowed in entries (v1)"
        add(m.start(), "code-block", msg, Severity.WARNING)
    return issues
