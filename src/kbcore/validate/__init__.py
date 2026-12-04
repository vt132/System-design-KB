"""Validate a KB directory: schema, vocab, references, structure, grounding, serve-safety, evals."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from kbcore.issues import Issue, Severity
from kbcore.loader import Document, load_kb
from kbcore.validate.evals_check import check_evals
from kbcore.validate.rules import RULES, Context
from kbcore.validate.serve_safe import check_document
from kbcore.vocab import Vocab, load_vocab

__all__ = ["Report", "validate_kb"]


@dataclass
class Report:
    documents: list[Document]
    vocab: Vocab
    issues: list[Issue]

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == Severity.ERROR]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == Severity.WARNING]


def validate_kb(kb_root: Path, evals_path: Path | None = None) -> Report:
    """Load and validate. Raises kbcore.vocab.VocabError if the vocab itself is unusable."""
    vocab = load_vocab(kb_root)
    loaded = load_kb(kb_root)
    ctx = Context(docs=loaded.documents, vocab=vocab)
    issues = list(loaded.issues)
    for rule in RULES:
        issues += rule(ctx)
    for doc in loaded.documents:
        issues += check_document(doc)
    if evals_path is not None:
        issues += check_evals(evals_path, ctx)
    return Report(documents=loaded.documents, vocab=vocab, issues=sorted(issues))
