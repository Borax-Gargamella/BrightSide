"""The `kb` command group of the assistant's knowledge base."""

import uuid
from dataclasses import replace

import yaml

import kb_cli
from app import create_app
from config import TestConfig
from dao.assistant_dao import AssistantDAO
from errors import ExternalServiceError
from external.llm_client import LlmClient
from external.llm_client_interface import LlmClientInterface
from external.reranker_client import RerankerClient
from services.assistant.content_retriever import Evidence, RetrievalResult
from services.assistant.kb.manifest import Manifest, dump_manifest
from services.assistant.retrieval_log import RetrievalLog
from tests.services.assistant.kb.test_indexer import (
    ALPHA,
    BETA,
    BROKEN,
    MODEL,
    ROOT,
    SET_A,
    written_kb,
    written_summaries,
)
from tests.services.assistant.kb.test_indexer import FakeLlm as IndexerLlm

PNG = b"\x89PNG\r\n\x1a\nfake"
"""The bytes of a fake image file."""

DOCUMENT = "# Guida\n\nTesto con ![fig](imgs/guida/fig.png).\n"
"""A document with an image the copy has to bring along."""

ADDED_DOCUMENT = "# Appendice\n\nTesto con ![fig](imgs/appendice/fig.png).\n"
"""A document of one of the folders added to the source one, with its own image."""

ANOTHER_ADDED = "# Allegato\n\nTesto con ![fig](imgs/allegato/fig.png).\n"
"""A document of the second folder added to the source one, with its own image."""

JPEG = b"\xff\xd8\xff\xe0fake"
"""The bytes of another fake image file."""


def test_kb_cli_group_is_registered():
    app = create_app(TestConfig)

    assert "kb" in app.cli.commands

    runner = app.test_cli_runner()
    result = runner.invoke(args=["kb", "--help"])

    assert result.exit_code == 0, result.output
    assert "kb" in result.output


def test_kb_validate_exit_code(app, tmp_path):
    (tmp_path / "valido.md").write_text("# Titolo\n\nTesto.\n", encoding="utf-8")

    runner = app.test_cli_runner()
    result = runner.invoke(args=["kb", "validate", str(tmp_path)])

    assert result.exit_code == 0, result.output

    (tmp_path / "vuoto.md").write_text("# \n\nTesto.\n", encoding="utf-8")

    result = runner.invoke(args=["kb", "validate", str(tmp_path)])

    assert result.exit_code == 1, result.output
    assert "vuoto.md" in result.output
    assert "EMPTY_HEADING" in result.output


def test_kb_prepare_command_writes_target_and_report(app, tmp_path):
    source = tmp_path / "src"
    (source / "imgs" / "guida").mkdir(parents=True)
    (source / "guida.md").write_bytes(DOCUMENT.encode("utf-8"))
    (source / "imgs" / "guida" / "fig.png").write_bytes(PNG)
    (source / "escluso.md").write_bytes(b"# Escluso\n\nTesto.\n")
    scope = tmp_path / "kb_scope.yaml"
    scope.write_text(
        'documents:\n  escluso.md:\n    exclude: "decisione 01/12/2026: fuori base"\n',
        encoding="utf-8",
    )
    target = tmp_path / "target"
    report = tmp_path / "report.md"

    result = app.test_cli_runner().invoke(
        args=[
            "kb",
            "prepare",
            str(source),
            str(target),
            "--scope",
            str(scope),
            "--report",
            str(report),
        ]
    )

    assert result.exit_code == 0, result.output
    assert (target / "guida.md").read_text(encoding="utf-8") == DOCUMENT
    assert (target / "imgs" / "guida" / "fig.png").read_bytes() == PNG
    assert not (target / "escluso.md").exists()
    assert "guida.md: 17 -> 17, 0 blocking, 0 warnings, 0 unmatched" in result.output
    assert "escluso.md: escluso, decisione 01/12/2026: fuori base" in result.output
    assert "totale:" in result.output
    assert report.read_text(encoding="utf-8").startswith("# Report della preparazione")


def test_kb_prepare_command_exits_1_when_not_ok(app, tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "guida.md").write_bytes(DOCUMENT.encode("utf-8"))
    scope = tmp_path / "kb_scope.yaml"
    scope.write_text(
        "documents:\n"
        "  guida.md:\n"
        "    keep:\n"
        '      - ref: "nessuna parte"\n'
        '        heading: ["9."]\n',
        encoding="utf-8",
    )

    result = app.test_cli_runner().invoke(
        args=["kb", "prepare", str(source), str(tmp_path / "target"), "--scope", str(scope)]
    )

    assert result.exit_code == 1, result.output
    assert "guida.md: 17 -> 0, 0 blocking, 0 warnings, 1 unmatched" in result.output
    assert "totale:" in result.output


def test_kb_prepare_command_reads_added_sources(app, tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "guida.md").write_bytes(DOCUMENT.encode("utf-8"))
    (source / "imgs" / "guida").mkdir(parents=True)
    (source / "imgs" / "guida" / "fig.png").write_bytes(PNG)
    added = tmp_path / "added"
    (added / "imgs" / "appendice").mkdir(parents=True)
    (added / "appendice.md").write_bytes(ADDED_DOCUMENT.encode("utf-8"))
    (added / "imgs" / "appendice" / "fig.png").write_bytes(JPEG)
    second = tmp_path / "second"
    (second / "imgs" / "allegato").mkdir(parents=True)
    (second / "allegato.md").write_bytes(ANOTHER_ADDED.encode("utf-8"))
    (second / "imgs" / "allegato" / "fig.png").write_bytes(PNG)
    scope = tmp_path / "kb_scope.yaml"
    scope.write_text("documents: {}\n", encoding="utf-8")
    target = tmp_path / "target"

    result = app.test_cli_runner().invoke(
        args=[
            "kb",
            "prepare",
            str(source),
            str(target),
            "--add-source",
            str(added),
            "--add-source",
            str(second),
            "--scope",
            str(scope),
        ]
    )

    assert result.exit_code == 0, result.output
    assert (target / "guida.md").read_text(encoding="utf-8") == DOCUMENT
    assert (target / "appendice.md").read_text(encoding="utf-8") == ADDED_DOCUMENT
    assert (target / "allegato.md").read_text(encoding="utf-8") == ANOTHER_ADDED
    assert (target / "imgs" / "guida" / "fig.png").read_bytes() == PNG
    assert (target / "imgs" / "appendice" / "fig.png").read_bytes() == JPEG
    assert (target / "imgs" / "allegato" / "fig.png").read_bytes() == PNG
    assert "allegato.md: " in result.output
    assert "appendice.md: " in result.output
    assert "totale: 3 documenti, 0 esclusi" in result.output


MANIFEST_SOURCES = {
    "A": ["01_alpha.md", "02_beta.md"],
    "B": ["03_gamma.md"],
    "C": ["04_delta.md"],
    "D": ["05_epsilon.md"],
    "E": ["06_zeta.md"],
    "F": ["07_eta.md"],
    "G": ["08_theta.md"],
}
"""The sources of the manifest tests: one or two documents for every set of the manifest."""

MANIFEST_NODES = 1 + len(MANIFEST_SOURCES) + sum(len(files) for files in MANIFEST_SOURCES.values())
"""The nodes the manifest of the test sources has: the root, the sets, the documents."""

MANIFEST_DOCUMENTS = sum(len(files) for files in MANIFEST_SOURCES.values())
"""The documents of the manifest the test sources make."""


def manifest_tree(tmp_path):
    """The knowledge base the manifest command is run on: the sources, the documents, the output.

    Args:
        tmp_path: The temporary folder of the test.

    Returns:
        tuple: The sources file, the folder of the documents, the file the manifest goes into.
    """
    kb = tmp_path / "kb"
    kb.mkdir()
    for files in MANIFEST_SOURCES.values():
        for name in files:
            (kb / name).write_text("# Documento\n\nTesto.\n", encoding="utf-8")
    sources = tmp_path / "kb_sources.yaml"
    sources.write_text(
        yaml.dump(
            {
                "documents": [
                    {
                        "file": name,
                        "number": name.split("_")[0],
                        "area": area,
                        "title": f"Titolo {name}",
                        "url": "https://example.it",
                        "parts_to_index": "tutto",
                        "requirements": "RF_AI_2",
                        "status": "In vigore",
                        "licence": "Atto ufficiale",
                        "review": "Stabile",
                    }
                    for area, files in MANIFEST_SOURCES.items()
                    for name in files
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return sources, kb, tmp_path / "kb_manifest.yaml"


def manifest_args(sources, kb, out):
    """The arguments of the manifest command, on the tree of the test."""
    return ["kb", "manifest", "--sources", str(sources), "--kb-dir", str(kb), "--out", str(out)]


def test_kb_manifest_command_writes_the_manifest(app, tmp_path):
    sources, kb, out = manifest_tree(tmp_path)

    result = app.test_cli_runner().invoke(args=manifest_args(sources, kb, out))

    assert result.exit_code == 0, result.output
    assert (
        result.output.strip()
        == f"manifest: {MANIFEST_NODES} nodi ({len(MANIFEST_SOURCES)} insiemi, "
        f"{MANIFEST_DOCUMENTS} documenti), 0 id conservati, {MANIFEST_NODES} nuovi"
    )
    written = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert written["version"] == 1
    assert len(written["nodes"]) == MANIFEST_NODES
    assert written["nodes"][0]["path"] == "root"
    assert written["nodes"][0]["title"] == "Base di conoscenza BrightSide"
    assert written["nodes"][1]["path"] == "root.a_installare"
    assert written["nodes"][2]["file"] == "01_alpha.md"


def test_kb_manifest_command_keeps_ids_on_second_run(app, tmp_path):
    sources, kb, out = manifest_tree(tmp_path)
    runner = app.test_cli_runner()
    runner.invoke(args=manifest_args(sources, kb, out))
    first = out.read_bytes()

    result = runner.invoke(args=manifest_args(sources, kb, out))

    assert result.exit_code == 0, result.output
    assert out.read_bytes() == first
    assert f"{MANIFEST_NODES} id conservati, 0 nuovi" in result.output


def test_kb_manifest_command_exits_1_on_error(app, tmp_path):
    sources, kb, out = manifest_tree(tmp_path)
    (kb / "09_stray.md").write_text("# Documento\n\nTesto.\n", encoding="utf-8")

    result = app.test_cli_runner().invoke(args=manifest_args(sources, kb, out))

    assert result.exit_code == 1, result.output
    assert "09_stray.md" in result.output
    assert not out.exists()


class FakeLlm(LlmClientInterface):
    """The connector the tests use: it counts the calls and answers with the number it got."""

    def __init__(self):
        self.calls = 0

    def complete(self, question, contents):
        raise NotImplementedError

    def complete_json(self, system, user, *, schema, max_tokens, model=None):
        self.calls += 1
        return {"description": f"descrizione {self.calls}"}

    def embed(self, texts, *, role, titles=None):
        raise NotImplementedError


class FailingLlm(FakeLlm):
    """`FakeLlm`, but the first call it gets fails the way the service does."""

    def complete_json(self, system, user, *, schema, max_tokens, model=None):
        if not self.calls:
            self.calls += 1
            raise ExternalServiceError("llm")
        return super().complete_json(system, user, schema=schema, max_tokens=max_tokens)


def describe_args(out, kb, *only):
    """The arguments of the describe command, on the manifest the manifest command has written."""
    args = ["kb", "describe", "--manifest", str(out), "--kb-dir", str(kb)]
    for path in only:
        args += ["--only", path]
    return args


def test_kb_describe_command_writes_descriptions(app, tmp_path, monkeypatch):
    sources, kb, out = manifest_tree(tmp_path)
    app.test_cli_runner().invoke(args=manifest_args(sources, kb, out))
    monkeypatch.setattr(kb_cli, "LlmClient", FakeLlm)

    result = app.test_cli_runner().invoke(args=describe_args(out, kb))

    assert result.exit_code == 0, result.output
    assert f"descrizioni: {MANIFEST_NODES} scritte, 0 problemi, 0 già presenti" in result.output
    assert "root.a_installare.d_01: descrizione 1" in result.output
    assert f"root: descrizione {MANIFEST_NODES}" in result.output
    written = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert all(node["description"] for node in written["nodes"])
    assert all(node["description_origin"] == "generated" for node in written["nodes"])


def test_kb_describe_command_writes_only_what_it_is_asked(app, tmp_path, monkeypatch):
    sources, kb, out = manifest_tree(tmp_path)
    app.test_cli_runner().invoke(args=manifest_args(sources, kb, out))
    monkeypatch.setattr(kb_cli, "LlmClient", FakeLlm)

    result = app.test_cli_runner().invoke(args=describe_args(out, kb, "root.b_vendere.d_03"))

    assert result.exit_code == 0, result.output
    assert "descrizioni: 1 scritte, 0 problemi, 0 già presenti" in result.output
    assert "root.b_vendere.d_03: descrizione 1" in result.output
    written = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert [node["description"] for node in written["nodes"] if node["description"]] == [
        "descrizione 1"
    ]


def test_kb_describe_command_exits_1_on_problems(app, tmp_path, monkeypatch):
    sources, kb, out = manifest_tree(tmp_path)
    app.test_cli_runner().invoke(args=manifest_args(sources, kb, out))
    monkeypatch.setattr(kb_cli, "LlmClient", FailingLlm)

    result = app.test_cli_runner().invoke(args=describe_args(out, kb))

    assert result.exit_code == 1, result.output
    assert f"descrizioni: {MANIFEST_NODES - 1} scritte, 1 problemi, 0 già presenti" in result.output
    assert "root.a_installare.d_01:" in result.output
    assert "Servizio esterno non disponibile" in result.output
    written = yaml.safe_load(out.read_text(encoding="utf-8"))
    failed = [node for node in written["nodes"] if node["path"] == "root.a_installare.d_01"][0]
    assert failed["description"] == ""
    assert failed["description_origin"] is None
    assert sum(1 for node in written["nodes"] if node["description"]) == MANIFEST_NODES - 1


def small_kb(tmp_path, *, broken=False):
    """The knowledge base of the indexer tests, written as the build command reads it.

    Args:
        tmp_path: The folder of the test.
        broken: Whether the document the validation blocks is added too.

    Returns:
        tuple: The manifest file, the documents folder and the summaries folder.
    """
    documents = (ALPHA, BETA, BROKEN) if broken else (ALPHA, BETA)
    written_kb(tmp_path, documents)
    # kb_node.description_origin is NOT NULL: the root of a real manifest is always described.
    root = replace(ROOT, description="The root of the tests.", description_origin="manual")
    manifest = Manifest(nodes=(root, SET_A, *documents))
    kb = tmp_path / "kb"
    summaries = written_summaries(tmp_path, Manifest(nodes=(ROOT, SET_A, ALPHA, BETA)), kb)
    out = tmp_path / "kb_manifest.yaml"
    dump_manifest(manifest, out)
    return out, kb, summaries


def build_args(manifest, kb, summaries):
    """The arguments of the build command, on the knowledge base of the test."""
    return [
        "kb",
        "build",
        "--manifest",
        str(manifest),
        "--kb-dir",
        str(kb),
        "--summaries-dir",
        str(summaries),
    ]


def test_kb_build_command_builds_the_index(app, database, tmp_path, monkeypatch):
    manifest, kb, summaries = small_kb(tmp_path)
    monkeypatch.setattr(kb_cli, "LlmClient", IndexerLlm)
    app.config["EMBEDDING_MODEL"] = MODEL

    result = app.test_cli_runner().invoke(args=build_args(manifest, kb, summaries))

    assert result.exit_code == 0, result.output
    assert "root.a_test.d_alpha: " in result.output
    assert "indice costruito: 2 documenti" in result.output
    assert f"modello {MODEL} ({app.config['EMBEDDING_DIM']})" in result.output
    latest = AssistantDAO().get_latest_index_build()
    assert latest.embedding_model == MODEL
    assert latest.counts["documents"] == 2
    assert latest.counts["summaries"] == latest.counts["structured"]


def test_kb_build_command_exits_1_without_embedding_model(app, database, tmp_path, monkeypatch):
    manifest, kb, summaries = small_kb(tmp_path)
    monkeypatch.setattr(kb_cli, "LlmClient", IndexerLlm)
    app.config["EMBEDDING_MODEL"] = None

    result = app.test_cli_runner().invoke(args=build_args(manifest, kb, summaries))

    assert result.exit_code == 1
    assert "EMBEDDING_MODEL non impostato" in result.output
    assert AssistantDAO().get_latest_index_build() is None


def test_kb_build_command_exits_1_on_missing_summaries(app, database, tmp_path, monkeypatch):
    manifest, kb, _ = small_kb(tmp_path)
    monkeypatch.setattr(kb_cli, "LlmClient", IndexerLlm)
    app.config["EMBEDDING_MODEL"] = MODEL

    result = app.test_cli_runner().invoke(args=build_args(manifest, kb, tmp_path / "nowhere"))

    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert AssistantDAO().get_latest_index_build() is None


def test_kb_build_command_exits_1_on_blocking_issue(app, database, tmp_path, monkeypatch):
    manifest, kb, summaries = small_kb(tmp_path, broken=True)
    monkeypatch.setattr(kb_cli, "LlmClient", IndexerLlm)
    app.config["EMBEDDING_MODEL"] = MODEL

    result = app.test_cli_runner().invoke(args=build_args(manifest, kb, summaries))

    assert result.exit_code == 1
    assert "broken.md" in result.output
    assert AssistantDAO().get_latest_index_build() is None


EVIDENCE = [
    Evidence(
        label="S1",
        content_id=1,
        document_id=uuid.uuid4(),
        document_title="Guida fotovoltaico",
        heading_path=["Detrazioni", "Fotovoltaico"],
        text="Testo della prima prova.\nSu due righe.",
    ),
    Evidence(
        label="S2",
        content_id=2,
        document_id=uuid.uuid4(),
        document_title="Guida fotovoltaico",
        heading_path=[],
        text="t" * 200,
    ),
]
"""The two evidences the fake retriever hands over, the second text longer than the preview."""


def fake_retriever(monkeypatch, result, *, raises=None):
    """Replace `ContentRetriever` in `kb_cli` with a fake that answers with `result`.

    Args:
        monkeypatch: The pytest monkeypatch the retriever of the command is replaced with.
        result: What `retrieve` answers with, None when the constructor is meant to raise.
        raises: The error the constructor raises, when it must raise one.

    Returns:
        dict: Filled while the command runs, with the options it built the retriever with
            (`options`), the connectors it was given (`connectors`) and the arguments the
            `retrieve` call was given (`asked`).
    """
    record: dict = {"options": None, "connectors": None, "asked": None}

    class FakeRetriever:
        def __init__(self, dao, llm, reranker, **options):
            record["options"] = options
            record["connectors"] = (dao, llm, reranker)
            if raises is not None:
                raise raises

        def retrieve(self, question, screen, field, previous_turn=None):
            record["asked"] = (question, screen, field, previous_turn)
            return result

    monkeypatch.setattr(kb_cli, "ContentRetriever", FakeRetriever)
    return record


def test_kb_search_prints_ranked_evidence(app, monkeypatch):
    log = RetrievalLog(profile="structured", question_length=18)
    log.reranked = [(1, 0.8123), (2, 0.5)]
    log.evidence = [1, 2]
    log.threshold = 0.3
    log.best_score = 0.8123
    log.latencies_ms = {"embed": 12.0, "search": 40.0}
    log.channels = {"primary": [(1, 0.9), (2, 0.8)], "lexical": [(2, 0.7)]}
    fake_retriever(monkeypatch, RetrievalResult(evidence=list(EVIDENCE), degraded=False, log=log))

    result = app.test_cli_runner().invoke(args=["kb", "search", "detrazione pannelli"])

    assert result.exit_code == 0, result.output
    assert "S1  0.812  Guida fotovoltaico › Detrazioni › Fotovoltaico" in result.output
    assert "  Testo della prima prova. Su due righe." in result.output
    assert "S2  0.500  Guida fotovoltaico" in result.output
    assert f"  {'t' * 160}" in result.output
    assert "t" * 161 not in result.output
    assert "latenze: embed 12 ms, search 40 ms" in result.output
    assert "candidati: primary 2, lexical 1" in result.output
    assert "nessuna prova" not in result.output
    assert "reranker non configurato" not in result.output


def test_kb_search_reports_empty_below_threshold(app, monkeypatch):
    log = RetrievalLog(profile="b0", question_length=7)
    log.reranked = [(1, 0.21)]
    log.best_score = 0.21
    log.threshold = 0.35
    log.channels = {"primary": [(1, 0.9)]}
    log.latencies_ms = {"embed": 1.0, "search": 2.0}
    fake_retriever(monkeypatch, RetrievalResult(evidence=[], degraded=False, log=log))

    result = app.test_cli_runner().invoke(args=["kb", "search", "domanda", "--profile", "b0"])

    assert result.exit_code == 0, result.output
    assert "nessuna prova sopra la soglia (miglior punteggio 0.210, soglia 0.350)" in result.output
    assert "S1" not in result.output
    assert "latenze: embed 1 ms, search 2 ms" in result.output
    assert "candidati: primary 1" in result.output


def test_kb_search_reports_degraded(app, monkeypatch):
    log = RetrievalLog(profile="structured", question_length=7)
    log.evidence = [1]
    log.channels = {"primary": [(1, 0.9)]}
    log.latencies_ms = {"embed": 1.0}
    fake_retriever(monkeypatch, RetrievalResult(evidence=[EVIDENCE[0]], degraded=True, log=log))

    result = app.test_cli_runner().invoke(args=["kb", "search", "domanda"])

    assert result.exit_code == 0, result.output
    assert "reranker non configurato: ordine della fusione" in result.output
    assert "S1  -  Guida fotovoltaico › Detrazioni › Fotovoltaico" in result.output
    assert "nessuna prova" not in result.output


def test_kb_search_unknown_channel_exits_1(app, monkeypatch):
    fake_retriever(monkeypatch, None, raises=ValueError("unknown channels: nope"))

    result = app.test_cli_runner().invoke(args=["kb", "search", "domanda", "--channels", "nope"])

    assert result.exit_code == 1
    assert result.output.strip() == "unknown channels: nope"
    assert "Traceback" not in result.output


def test_kb_search_service_error_exits_1(app, monkeypatch):
    fake_retriever(monkeypatch, None, raises=ExternalServiceError("reranker"))

    result = app.test_cli_runner().invoke(args=["kb", "search", "domanda"])

    assert result.exit_code == 1
    assert result.output.strip() == "servizio non disponibile: reranker"
    assert "Traceback" not in result.output


def empty_result(log):
    """The result of a retrieval that kept nothing, the log being the one the test fills."""
    return RetrievalResult(evidence=[], degraded=False, log=log)


def test_kb_search_passes_options_to_the_retriever(app, monkeypatch):
    record = fake_retriever(monkeypatch, empty_result(RetrievalLog(profile="structured")))
    app.config["ASSISTANT_RELEVANCE_THRESHOLD"] = 0.4

    result = app.test_cli_runner().invoke(
        args=[
            "kb",
            "search",
            "domanda",
            "--profile",
            "b0",
            "--scope",
            "root.a_set",
            "--channels",
            "lexical,summary",
            "--screen",
            "schermo",
            "--field",
            "campo",
            "--previous",
            "la domanda di prima",
            "--k",
            "3",
        ]
    )

    assert result.exit_code == 0, result.output
    assert record["options"] == {
        "profile": "b0",
        "scope_path": "root.a_set",
        "channels": ["lexical", "summary"],
        "k_final": 3,
        "threshold": 0.4,
    }
    assert record["asked"] == ("domanda", "schermo", "campo", "la domanda di prima")
    assert isinstance(record["connectors"][0], AssistantDAO)
    assert isinstance(record["connectors"][1], LlmClient)
    assert isinstance(record["connectors"][2], RerankerClient)

    result = app.test_cli_runner().invoke(args=["kb", "search", "domanda", "--threshold", "0.7"])

    assert result.exit_code == 0, result.output
    assert record["options"]["profile"] == "structured"
    assert record["options"]["scope_path"] == "root"
    assert record["options"]["channels"] is None
    assert record["options"]["k_final"] == 15
    assert record["options"]["threshold"] == 0.7
    assert record["asked"] == ("domanda", None, None, None)
