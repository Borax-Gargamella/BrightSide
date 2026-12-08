"""CLI commands that ask the assistant a question from the terminal.

The group is registered on the Flask CLI of the application, as `kb_cli.py` does with the `kb`
group: `flask --app app assistant <command>`. The question goes through the whole flow of the
service, the one the factory builds from the configuration exactly as the controller builds it, so
what the terminal prints is what the citizen would see on the screen; the command adds only the
time the question took, the models being the slow part of it.
"""

import sys
import time
from typing import NoReturn

import click
from flask import Flask
from flask.cli import with_appcontext

from errors import BrightSideError
from services.assistant.assistant_support_service import AssistantReply
from services.assistant.factory import build_assistant_service


@click.group("assistant")
def assistant_group() -> None:
    """Ask the assistant from the terminal, the way the app does."""


def _report_error(error: BrightSideError) -> NoReturn:
    """Print the error the service raised and leave the command with 1.

    Args:
        error: The error the service raised, its code and its Italian message being the ones the
            client of the API would see, the hour it opens again being added when it has one.

    Raises:
        SystemExit: Always, with 1, the command having nothing else to say.
    """
    click.echo(f"errore: {error.code} · {error.message}")
    blocked_until = getattr(error, "blocked_until", None)
    if blocked_until is not None:
        click.echo(f"blocked_until: {blocked_until.isoformat()}")
    sys.exit(1)


def _print_outcome(reply: AssistantReply) -> None:
    """The outcome of the question and the warnings the conversation has left.

    Args:
        reply: What the question ended with, the reason being there for every outcome but the
            answer.
    """
    reason = f" {reply.reason}" if reply.reason else ""
    click.echo(f"esito: {reply.outcome}{reason}")
    click.echo(f"avvisi rimasti: {reply.warnings_left}")


def _print_answer(reply: AssistantReply) -> None:
    """The answer the citizen got, with the sources it cites.

    Args:
        reply: What the question ended with, the answer being there.
    """
    click.echo(reply.answer)
    if reply.citations:
        click.echo("Fonti:")
        for source in reply.citations:
            click.echo(f"[{source.n}] {' › '.join([source.document, *source.path])}")
    if reply.faq_link:
        click.echo(f"FAQ: {reply.faq_link}")


def _print_no_answer(reply: AssistantReply) -> None:
    """The fixed text the citizen reads when there is no answer, with what goes with it.

    Args:
        reply: What the question ended with: the message, the link to the FAQs, the offices the
            citizen may write to and the topics of the assistant, each printed only when the
            outcome asks for some.
    """
    click.echo(reply.message)
    if reply.faq_link:
        click.echo(f"FAQ: {reply.faq_link}")
    if reply.contacts:
        click.echo("Contatti:")
        for contact in reply.contacts:
            click.echo(f"- {contact['office']} · {contact['email']} · {contact['phone']}")
    if reply.topics:
        click.echo("Argomenti:")
        for topic in reply.topics:
            click.echo(f"- {topic}")


@assistant_group.command("ask")
@click.argument("question")
@click.option("--user", "user_id", default="1", help="The user the conversation belongs to.")
@click.option("--screen", default="Home", help="The screen the question is asked from.")
@click.option("--field", default=None, help="The field of that screen the question is about.")
@with_appcontext
def ask(question: str, user_id: str, screen: str, field: str | None) -> None:
    """Ask QUESTION to the assistant and print what the citizen would see.

    The conversation of the user is opened first, the screen and the field being written down as
    the app writes them, and the question goes through the whole flow the service runs: what comes
    back is printed as the citizen would read it, the answer with its sources or the fixed text
    with the FAQs, the offices and the topics it asks for, and the time the question took. The
    command exits with 1 when the service raises one of the errors of the application, the
    conversation being suspended or a service not answering, the error being printed as it is.

    Args:
        question: The question of the citizen, the one to ask the assistant.
        user_id: The user the conversation belongs to, the one the answer is given to.
        screen: The screen the question is asked from, the one the conversation is written under.
        field: The field of that screen the question is about, when there is one.
    """
    try:
        service = build_assistant_service()
        service.start_conversation(user_id, screen, field)
        started = time.perf_counter()
        reply = service.handle_question(user_id, question)
        elapsed = time.perf_counter() - started
    except BrightSideError as error:
        _report_error(error)
    _print_outcome(reply)
    if reply.answer is not None:
        _print_answer(reply)
    else:
        _print_no_answer(reply)
    if reply.suggested_section:
        click.echo(f"sezione suggerita: {reply.suggested_section}")
    click.echo(f"tempo: {elapsed:.1f} s")


@assistant_group.command("clear")
@click.option("--user", "user_id", default="1", help="The user the conversation belongs to.")
@with_appcontext
def clear(user_id: str) -> None:
    """Clear every exchange of the conversation of the user, the counters staying as they are.

    Args:
        user_id: The user the conversation belongs to, the one the conversation is found by.
    """
    try:
        build_assistant_service().clear_conversation(user_id)
    except BrightSideError as error:
        _report_error(error)
    click.echo("conversazione cancellata (avvisi e limiti restano)")


def register_assistant_commands(app: Flask) -> None:
    """Add the `assistant` command group to the Flask CLI of the application.

    Args:
        app: The application to add the group to.
    """
    app.cli.add_command(assistant_group)
