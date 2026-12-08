"""The knowledge base as the preparation writes it from the real documents and the rules file.

Every prepared document has one title, headings without gaps and no two siblings with the same
name; the only sections over the token limit are the articles of the TICA that are kept whole.
"""

import os
from pathlib import Path

import pytest

from services.assistant.kb.prepare import prepare_knowledge_base
from services.assistant.kb.scope import load_scope

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base"
"""The folder of the knowledge base files of the repository."""

HEADING_CODES = {"SKIPPED_LEVEL", "NO_H1", "DUPLICATE_SIBLING"}
"""The warnings about the headings, none of which a prepared document may have."""

ACCEPTED_LARGE_SECTIONS = {
    ("04_ARERA-ARG-elt-99-08_TICA-Allegato-A.md", "Articolo 1"),
    ("04_ARERA-ARG-elt-99-08_TICA-Allegato-A.md", "Articolo 7"),
    ("04_ARERA-ARG-elt-99-08_TICA-Allegato-A.md", "Articolo 10"),
    ("04_ARERA-ARG-elt-99-08_TICA-Allegato-A.md", "Articolo 13bis"),
}
"""The sections over the token limit that are kept whole, by file name and heading text."""


def _folder(variable: str) -> Path | None:
    """The folder of the original documents the environment variable names, None when missing."""
    folder = os.environ.get(variable)
    return Path(folder) / "ingestion" if folder and Path(folder).is_dir() else None


@pytest.fixture(scope="module")
def prepared(tmp_path_factory: pytest.TempPathFactory):
    source = _folder("KB_SOURCE_DIR")
    if source is None:
        pytest.skip("KB_SOURCE_DIR not set: original documents not available")
    added = [folder for folder in [_folder("KB_ADDED_SOURCE_DIR")] if folder is not None]
    target = tmp_path_factory.mktemp("kb")
    scopes = load_scope(KNOWLEDGE_BASE / "kb_scope.yaml")
    return target, prepare_knowledge_base(source, target, scopes, added)


def test_no_prepared_document_has_a_heading_warning(prepared):
    _, report = prepared

    found = [
        (document.name, issue.code, issue.line)
        for document in report.documents
        for issue in document.warnings
        if issue.code in HEADING_CODES
    ]

    assert found == []


def test_only_the_accepted_sections_are_too_large(prepared):
    target, report = prepared

    found = set()
    for document in report.documents:
        lines = (target / document.name).read_text(encoding="utf-8").splitlines()
        for issue in document.warnings:
            if issue.code == "LARGE_SECTION":
                found.add((document.name, lines[issue.line - 1].lstrip("#").strip()))

    assert found == ACCEPTED_LARGE_SECTIONS


def test_no_prepared_document_has_a_blocking_issue(prepared):
    _, report = prepared

    assert [
        (document.name, document.blocking) for document in report.documents if document.blocking
    ] == []
