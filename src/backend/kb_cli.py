"""CLI commands that prepare and index the assistant's knowledge base.

The group is registered on the Flask CLI of the application, as `seed.py` does with the
`seed` command: `flask --app app kb <command>`.
"""

import sys
from pathlib import Path

import click
import yaml
from flask import Flask, current_app
from flask.cli import with_appcontext

from dao.assistant_dao import AssistantDAO
from errors import ExternalServiceError
from extensions import db
from external.llm_client import LlmClient
from external.reranker_client import RerankerClient
from services.assistant.content_retriever import CHANNELS, K_FINAL, ContentRetriever
from services.assistant.kb.descriptions import describe_manifest
from services.assistant.kb.indexer import IndexBuildError, KnowledgeBaseIndexer
from services.assistant.kb.manifest import (
    ROOT_PATH,
    ManifestError,
    build_manifest,
    dump_manifest,
    load_manifest,
)
from services.assistant.kb.prepare import prepare_knowledge_base, write_report
from services.assistant.kb.scope import load_scope
from services.assistant.kb.summaries import SummaryError
from services.assistant.kb.validation import validate_file

KNOWLEDGE_BASE = Path(__file__).resolve().parents[1] / "knowledge_base"
"""The folder of the knowledge base: its sources file, its documents, its manifest."""

PREVIEW_CHARS = 160
"""How many characters of the text of an evidence the `search` command prints."""


@click.group("kb")
def kb_group() -> None:
    """Commands that prepare and index the assistant's knowledge base."""


@kb_group.command("validate")
@click.argument("folder", type=click.Path(exists=True, file_okay=False, path_type=Path))
def validate(folder: Path) -> None:
    """Print what the validation rules find on the Markdown documents of FOLDER.

    The command exits with 1 when at least one document has a blocking issue, warnings are
    printed only. Every document is validated on its own, the images are looked for under
    FOLDER.

    Args:
        folder: The folder of knowledge base documents to validate.
    """
    blocking_total = 0
    for path in sorted(folder.glob("*.md")):
        report = validate_file(path, folder)
        blocking_total += len(report.blocking)
        click.echo(f"{path.name}: {len(report.blocking)} blocking, {len(report.warnings)} warnings")
        for issue in report.blocking + report.warnings:
            click.echo(f"  {issue.code} line {issue.line or '-'}: {issue.detail}")
    if blocking_total:
        sys.exit(1)


@kb_group.command("prepare")
@click.argument("source", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.argument("target", type=click.Path(file_okay=False, path_type=Path))
@click.option(
    "--add-source",
    "added",
    multiple=True,
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="A further folder of original documents, read like SOURCE.",
)
@click.option(
    "--scope",
    "scope_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=Path(__file__).resolve().parent.parent / "knowledge_base" / "kb_scope.yaml",
    help="The file of the rules, the one that sits next to the source metadata.",
)
@click.option(
    "--report",
    "report_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Where the report of what the preparation did is written.",
)
def prepare(
    source: Path,
    target: Path,
    added: tuple[Path, ...],
    scope_path: Path,
    report_path: Path | None,
) -> None:
    """Normalize, select and copy the documents of SOURCE into TARGET.

    Every document is normalized, reduced to the parts the rules written for it keep and written
    into TARGET; the images the prepared texts reference are copied with it, and what a previous run
    left in TARGET is removed first. The documents of every folder given with --add-source are read
    the same way, and their images are taken from the folder they come from. The command prints one
    line per document, the excluded ones with their reason and the totals, and exits with 1 when a
    document has a blocking issue, a rule matched nothing or an image is missing.

    Args:
        source: The folder of the original documents.
        added: Further folders of original documents, read like SOURCE.
        target: The folder the copy is written into, created when it is missing.
        scope_path: The file of the rules of every document.
        report_path: Where to write the report, when one is wanted.
    """
    report = prepare_knowledge_base(source, target, load_scope(scope_path), added)
    if report_path is not None:
        write_report(report, report_path)
    for document in report.documents:
        click.echo(
            f"{document.name}: {document.tokens_before} -> {document.tokens_after}, "
            f"{len(document.blocking)} blocking, {len(document.warnings)} warnings, "
            f"{len(document.unmatched_rules)} unmatched"
        )
    for name, reason in report.excluded.items():
        click.echo(f"{name}: escluso, {reason}")
    before = sum(document.tokens_before for document in report.documents)
    after = sum(document.tokens_after for document in report.documents)
    copied = sum(len(document.images) for document in report.documents) - len(report.missing_images)
    blocking = sum(len(document.blocking) for document in report.documents)
    unmatched = sum(len(document.unmatched_rules) for document in report.documents)
    click.echo(
        f"totale: {len(report.documents)} documenti, {len(report.excluded)} esclusi, "
        f"{before} -> {after} token, {copied} immagini, {len(report.missing_images)} mancanti, "
        f"{blocking} blocking, {unmatched} unmatched"
    )
    if not report.ok:
        sys.exit(1)


@kb_group.command("manifest")
@click.option(
    "--sources",
    "sources_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "kb_sources.yaml",
    help="The file of the sources of the documents, the one that sits next to the manifest.",
)
@click.option(
    "--kb-dir",
    "kb_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "kb",
    help="The folder of the documents the manifest describes.",
)
@click.option(
    "--out",
    "out_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "kb_manifest.yaml",
    help="Where the manifest is written, and read again for the ids it already has.",
)
def manifest(sources_path: Path, kb_dir: Path, out_path: Path) -> None:
    """Build the manifest of the knowledge base and write it into OUT.

    The tree is the root, the sets and the documents under the set their source says, built from
    the sources file and from the Markdown files of --kb-dir. The nodes the manifest written before
    already has keep their id, their description and where the description comes from, everything
    else is written again from the sources. The command prints the counts and exits with 1 when the
    manifest does not hold.

    Args:
        sources_path: The file of the sources of the documents.
        kb_dir: The folder of the documents of the knowledge base.
        out_path: Where the manifest is written, the one that is read again when it is already
            there.
    """
    sources = yaml.safe_load(sources_path.read_text(encoding="utf-8"))["documents"]
    files = sorted(path.name for path in kb_dir.glob("*.md"))
    previous = load_manifest(out_path, kb_dir=None) if out_path.exists() else None
    try:
        built = build_manifest(sources, files, previous)
    except ManifestError as error:
        click.echo(str(error))
        sys.exit(1)
    dump_manifest(built, out_path)
    kept_paths = {node.path for node in previous.nodes} if previous else set()
    kept = len([node for node in built.nodes if node.path in kept_paths])
    click.echo(
        f"manifest: {len(built.nodes)} nodi ({len(built.children(ROOT_PATH))} insiemi, "
        f"{len(built.documents())} documenti), "
        f"{kept} id conservati, {len(built.nodes) - kept} nuovi"
    )


@kb_group.command("describe")
@click.option(
    "--manifest",
    "manifest_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "kb_manifest.yaml",
    help="The file of the manifest, the one that is read and written again with its descriptions.",
)
@click.option(
    "--kb-dir",
    "kb_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "kb",
    help="The folder of the documents the manifest describes.",
)
@click.option(
    "--only",
    "only",
    multiple=True,
    metavar="PATH",
    help="The path of a node to describe, as many as needed; the ones that have no description.",
)
def describe(manifest_path: Path, kb_dir: Path, only: tuple[str, ...]) -> None:
    """Write the descriptions the manifest has not been given yet, with the language model.

    The documents are described from what their files hold, the sets and the root from the
    descriptions their children have just been given. A node that a description already has is
    left as it is, whoever wrote it, and only the nodes that have none are asked for, `--only`
    narrowing the list further. Every description the model writes is marked as generated and the
    manifest is written back all the same when some node is left without one: one line is printed
    for each description written, one for every node that was left without, and the totals last.
    The command exits with 1 when at least one node was left without a description.

    Args:
        manifest_path: The file of the manifest, the one that is read and written again.
        kb_dir: The folder of the documents the manifest describes.
        only: The paths of the nodes to describe, when not every node without a description is
            wanted.
    """
    manifest = load_manifest(manifest_path, kb_dir)
    described, problems = describe_manifest(manifest, kb_dir, LlmClient(), only=only or None)
    dump_manifest(described, manifest_path)
    written = [
        node
        for before, node in zip(manifest.nodes, described.nodes, strict=True)
        if node.description != before.description
    ]
    for node in written:
        click.echo(f"{node.path}: {node.description}")
    for problem in problems:
        click.echo(problem)
    already = len([node for node in manifest.nodes if node.description])
    click.echo(
        f"descrizioni: {len(written)} scritte, {len(problems)} problemi, {already} già presenti"
    )
    if problems:
        sys.exit(1)


@kb_group.command("build")
@click.option(
    "--manifest",
    "manifest_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "kb_manifest.yaml",
    help="The file of the manifest, the tree the build is made from.",
)
@click.option(
    "--kb-dir",
    "kb_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "kb",
    help="The folder of the documents the manifest describes.",
)
@click.option(
    "--summaries-dir",
    "summaries_dir",
    type=click.Path(exists=False, file_okay=False, path_type=Path),
    default=KNOWLEDGE_BASE / "summaries",
    help="The folder the agents wrote the summaries of the chunks in.",
)
@with_appcontext
def build(manifest_path: Path, kb_dir: Path, summaries_dir: Path) -> None:
    """Build the index of the knowledge base and write it into the database.

    The whole index is built in memory and handed to the DAO in the one transaction that replaces
    the index: a manifest that does not hold, a document that does not pass the validation and a
    chunk left without the summary it is pinned to all stop the build with their message, nothing
    being written. The model the embeddings are asked for is the one the configuration names, the
    command stopping before reading anything when that model is not set.

    Args:
        manifest_path: The file of the manifest, the tree the documents are read from.
        kb_dir: The folder of the documents the manifest describes.
        summaries_dir: The folder the agents wrote the summaries of the chunks in.
    """
    model = current_app.config["EMBEDDING_MODEL"]
    if not model:
        click.echo("EMBEDDING_MODEL non impostato: impossibile costruire l'indice")
        sys.exit(1)
    dim = current_app.config["EMBEDDING_DIM"]
    try:
        report = KnowledgeBaseIndexer(
            AssistantDAO(db.session),
            LlmClient(),
            embedding_model=model,
            embedding_dim=dim,
        ).build(load_manifest(manifest_path, kb_dir), kb_dir, summaries_dir)
    except (ManifestError, IndexBuildError, SummaryError) as error:
        click.echo(str(error))
        sys.exit(1)
    for path, counts in report.per_document.items():
        click.echo(
            f"{path}: {counts['sections']} sezioni, {counts['structured']} chunk, "
            f"{counts['b0']} finestre b0, {counts['tokens']} token"
        )
    for warning in report.warnings:
        click.echo(warning)
    if report.unused_summaries:
        click.echo(f"summary non usati: {len(report.unused_summaries)}")
    click.echo(
        f"indice costruito: {report.documents} documenti, {report.sections} sezioni, "
        f"{report.structured} chunk, {report.b0} finestre b0, modello {model} ({dim})"
    )


def _score(score: float | None) -> str:
    """The score the `search` command prints for one piece of evidence.

    Args:
        score: The score the reranker gave, None when nothing was scored.

    Returns:
        str: The score with three decimals, a dash when there is none.
    """
    return "-" if score is None else f"{score:.3f}"


def _preview(text: str) -> str:
    """The text of one evidence on the single line the `search` command prints.

    Args:
        text: The text of the evidence, as the retrieval handed it over.

    Returns:
        str: The text with its runs of whitespace reduced to one space, cut to `PREVIEW_CHARS`.
    """
    return " ".join(text.split())[:PREVIEW_CHARS]


@kb_group.command("search")
@click.argument("question")
@click.option(
    "--profile",
    default="structured",
    help="The index profile to search, `structured` or `b0`.",
)
@click.option(
    "--scope",
    "scope_path",
    default="root",
    help="The node of the tree the searches are limited to, with its subtree.",
)
@click.option(
    "--channels",
    default="",
    help=f"The channels to run, comma separated; all of them ({', '.join(CHANNELS)}) when empty.",
)
@click.option("--screen", default=None, help="The screen the question was asked from.")
@click.option("--field", default=None, help="The field of that screen the question is about.")
@click.option("--previous", "previous_turn", default=None, help="What the citizen asked before.")
@click.option(
    "--k",
    "k_final",
    type=int,
    default=K_FINAL,
    help="How many pieces of evidence the answer is built on.",
)
@click.option(
    "--threshold",
    type=float,
    default=None,
    help="The best score an answer needs, the one of the configuration when missing.",
)
@with_appcontext
def search(
    question: str,
    profile: str,
    scope_path: str,
    channels: str,
    screen: str | None,
    field: str | None,
    previous_turn: str | None,
    k_final: int,
    threshold: float | None,
) -> None:
    """Ask the query pipeline QUESTION and print the evidence it would answer with.

    The question goes through the whole pipeline the assistant uses, the embeddings, the channels
    that are on, the fusion, the reranker and the widening of the blocks, the database and the
    services being the ones the configuration names. Every piece of evidence is printed with the
    score the reranker gave it and with the beginning of its text on the line below; when nothing
    stays above the threshold the one line saying so is printed instead, and a reranker with no
    service leaves the order of the fusion standing, the score then being a dash. The latencies
    of the phases and the candidates each channel gave close the output. The command exits with 1
    when the profile or a channel is unknown and when a service the pipeline needs fails.

    Args:
        question: The question of the citizen, the one to ask the pipeline.
        profile: The index profile to search, `structured` or `b0`.
        scope_path: The node of the tree the searches are limited to, with its subtree.
        channels: The channels to run, comma separated; all of them when none is given.
        screen: The screen the question was asked from, when there is one.
        field: The field of that screen the question is about, when there is one.
        previous_turn: What the citizen asked on the turn before, when there is one.
        k_final: How many pieces of evidence the answer is built on.
        threshold: The best score an answer needs, the configured one when it is missing.
    """
    if threshold is None:
        threshold = current_app.config["ASSISTANT_RELEVANCE_THRESHOLD"]
    try:
        retriever = ContentRetriever(
            AssistantDAO(db.session),
            LlmClient(),
            RerankerClient(),
            profile=profile,
            threshold=threshold,
            k_final=k_final,
            channels=channels.split(",") if channels else None,
            scope_path=scope_path,
        )
        result = retriever.retrieve(question, screen, field, previous_turn)
    except ValueError as error:
        click.echo(str(error))
        sys.exit(1)
    except ExternalServiceError as error:
        click.echo(f"servizio non disponibile: {error.service}")
        sys.exit(1)
    scores = dict(result.log.reranked)
    for evidence in result.evidence:
        path = " › ".join([evidence.document_title, *evidence.heading_path])
        click.echo(f"{evidence.label}  {_score(scores.get(evidence.content_id))}  {path}")
        click.echo(f"  {_preview(evidence.text)}")
    if not result.evidence:
        click.echo(
            "nessuna prova sopra la soglia (miglior punteggio "
            f"{_score(result.log.best_score)}, soglia {_score(result.log.threshold)})"
        )
    if result.degraded:
        click.echo("reranker non configurato: ordine della fusione")
    latencies = ", ".join(f"{name} {ms:.0f} ms" for name, ms in result.log.latencies_ms.items())
    click.echo(f"latenze: {latencies}")
    candidates = ", ".join(f"{name} {len(hits)}" for name, hits in result.log.channels.items())
    click.echo(f"candidati: {candidates}")


def register_kb_commands(app: Flask) -> None:
    """Add the `kb` command group to the Flask CLI of the application.

    Args:
        app: The application to add the group to.
    """
    app.cli.add_command(kb_group)
