"""Command-line interface: ``python -m agentic_doc_reviewer review <file>``."""

from __future__ import annotations

import sys
from pathlib import Path

import click

from .backends import AnthropicBackend, HeuristicBackend, default_backend
from .orchestrator import Orchestrator


def _select_backend(name: str):
    if name == "auto":
        return default_backend()
    if name == "heuristic":
        return HeuristicBackend()
    if name == "anthropic":
        return AnthropicBackend()
    raise click.BadParameter(f"unknown backend: {name}")


@click.group()
@click.version_option(package_name=None, version="0.1.0", prog_name="adr")
def cli() -> None:
    """Agentic document reviewer."""


@cli.command()
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--backend",
    type=click.Choice(["auto", "heuristic", "anthropic"]),
    default="auto",
    show_default=True,
    help="Which review backend to use.",
)
@click.option(
    "--out",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Write the markdown report to this file instead of stdout.",
)
@click.option("--fail-on-major", is_flag=True, help="Exit non-zero if any major findings.")
def review(path: Path, backend: str, out: Path | None, fail_on_major: bool) -> None:
    """Run the review panel over a document and print a markdown report."""
    document = path.read_text(encoding="utf-8")
    orch = Orchestrator(backend=_select_backend(backend))
    report = orch.review(document, document_name=path.name)
    markdown = report.to_markdown()

    if out:
        out.write_text(markdown, encoding="utf-8")
        click.echo(f"Wrote report to {out}")
    else:
        click.echo(markdown)

    if fail_on_major and report.severity_counts()["major"] > 0:
        sys.exit(1)


if __name__ == "__main__":
    cli()
