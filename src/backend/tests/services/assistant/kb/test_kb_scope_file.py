"""The cleanup rules of the knowledge base documents, checked against the sources and the texts.

Every rule cites the «Parti da indicizzare» text of its document, a dated decision of the product
owner, or says it removes noise, so a reviewer sees where it comes from; and every rule selects
something in the real document, once normalized, so a heading renamed by a new version of the
source does not go unnoticed.
"""

import os
import re
from pathlib import Path

import pytest
import yaml

from services.assistant.kb.normalization import normalize
from services.assistant.kb.scope import apply_scope, load_scope
from services.assistant.kb.structure import apply_structure

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base"
"""The folder of the knowledge base files of the repository."""

SCOPE = load_scope(KNOWLEDGE_BASE / "kb_scope.yaml")
"""The cleanup rules, by document file name."""

NOISE_PREFIX = "rumore: "
"""The start of the reference of a rule that removes content-free text."""

DECISION_PREFIX = re.compile(r"decisione \d{2}/\d{2}/\d{4}: \S")
"""The start of the reference of a rule that applies a dated decision of the product owner."""


def _document_path(name: str) -> Path | None:
    """The file of the document `name`, where the original documents are kept.

    Args:
        name: The name of the file the rules are written for.

    Returns:
        Path | None: The file, or None when neither the first copy nor the folder of the documents
            added after it has it.
    """
    for variable in ("KB_SOURCE_DIR", "KB_ADDED_SOURCE_DIR"):
        folder = os.environ.get(variable)
        if not folder or not Path(folder).is_dir():
            continue
        path = Path(folder) / "ingestion" / name
        if path.is_file():
            return path
    return None


def _collapsed(text: str) -> str:
    """The text with its whitespace collapsed to single spaces, casefolded."""
    return " ".join(text.split()).casefold()


def _parts_to_index() -> dict[str, str]:
    """The «Parti da indicizzare» text of each document, by file name."""
    data = yaml.safe_load((KNOWLEDGE_BASE / "kb_sources.yaml").read_text(encoding="utf-8"))
    return {document["file"]: document["parts_to_index"] for document in data["documents"]}


def test_every_rule_cites_the_reference():
    parts = _parts_to_index()

    for name, scope in SCOPE.items():
        assert name in parts, name
        for rule in scope.keep + scope.drop:
            assert (
                rule.ref.startswith(NOISE_PREFIX)
                or DECISION_PREFIX.match(rule.ref)
                or _collapsed(rule.ref) in _collapsed(parts[name])
            ), (name, rule.ref)


def test_every_exclusion_cites_a_decision():
    excluded = {name: scope.exclude for name, scope in SCOPE.items() if scope.exclude}

    assert sorted(excluded) == ["25b_ARERA-Del-204-2025-R-com_Allegato-B.md"]
    for name, reason in excluded.items():
        assert DECISION_PREFIX.match(reason), (name, reason)


def test_scope_file_covers_every_source():
    assert sorted(SCOPE) == sorted(_parts_to_index())


@pytest.mark.parametrize("name", sorted(SCOPE))
def test_every_rule_matches_at_least_one_block(name: str):
    path = _document_path(name)
    if path is None:
        pytest.skip("the document is in neither of the folders of the original documents")

    text, _ = normalize(path.read_text(encoding="utf-8"), path.stem)
    structured = apply_structure(text, SCOPE[name].structure)
    result = apply_scope(structured.text, SCOPE[name])

    assert structured.unmatched == []
    assert result.unmatched_rules == []
    assert result.kept
