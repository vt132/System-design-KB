"""`kb build`: validate, then write kb.sqlite, llms.txt and the _index.md browse files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from kbcore.generate import render_index_files, render_llms_txt, write_index_files
from kbcore.index import build_index, compute_build_id
from kbcore.validate import Report, validate_kb


class BuildError(Exception):
    """Validation failed; nothing was written."""

    def __init__(self, report: Report) -> None:
        super().__init__(f"{len(report.errors)} validation error(s)")
        self.report = report


@dataclass(frozen=True)
class BuildResult:
    build_id: str
    index_path: Path
    llms_txt_path: Path
    index_files: list[Path]
    report: Report


def build_all(kb_root: Path, out_dir: Path, evals_path: Path | None = None) -> BuildResult:
    report = validate_kb(kb_root, evals_path)
    if report.errors:
        raise BuildError(report)
    index_path = out_dir / "kb.sqlite"
    llms_text = render_llms_txt(report.documents, compute_build_id(kb_root))
    pages = render_index_files(report.documents, report.vocab) | {"llms.txt": llms_text}
    build_id = build_index(report.documents, report.vocab, kb_root, index_path, pages)
    llms = out_dir / "llms.txt"
    llms.write_text(llms_text, encoding="utf-8", newline="\n")
    index_files = write_index_files(report.documents, report.vocab, kb_root)
    return BuildResult(build_id, index_path, llms, index_files, report)
