"""Command-line interface for REPO-XRAY."""

import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn

from repo_xray import __version__
from repo_xray.models import ScanConfig, ScanResult
from repo_xray.rendering import header, scan_view, stats_view, tree_view
from repo_xray.reporting import json_report, markdown_report
from repo_xray.scanner import scan as scan_repository
from repo_xray.terminal import AsciiConsole

app = typer.Typer(
    help="See through your codebase. Scan a repository without executing its code.",
    no_args_is_help=False,
    add_completion=False,
)
console = AsciiConsole()
errors = AsciiConsole(stderr=True)
PathArg = Annotated[Path, typer.Argument(help="Directory to scan.")]
Exclude = Annotated[
    list[str] | None, typer.Option("--exclude", help="Additional gitignore pattern; repeatable.")
]
Depth = Annotated[
    int | None, typer.Option("--depth", min=0, help="Maximum directory depth; 0 scans root files.")
]
Size = Annotated[
    int,
    typer.Option("--max-file-bytes", min=1, max=67_108_864, help="Maximum bytes read per file."),
]
Ignore = Annotated[
    bool, typer.Option("--gitignore/--no-gitignore", help="Respect local .gitignore files.")
]


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"repo-xray {__version__}")
        raise typer.Exit()


@app.callback()
def root(
    version: Annotated[
        bool,
        typer.Option(
            "--version", callback=version_callback, is_eager=True, help="Show the version and exit."
        ),
    ] = False,
) -> None:
    """Inspect a repository using local evidence."""


def run_scan(
    path: Path,
    exclude: list[str] | None,
    depth: int | None,
    max_file_bytes: int,
    gitignore: bool,
    progress: bool = True,
) -> ScanResult:
    config = ScanConfig(tuple(exclude or ()), depth, max_file_bytes, gitignore)
    try:
        if progress and errors.is_terminal:
            with Progress(
                TextColumn("Scanning"),
                BarColumn(),
                MofNCompleteColumn(),
                console=errors,
                transient=True,
            ) as bar:
                task = bar.add_task("scan", total=None)

                def advance(done: int, total: int) -> None:
                    bar.update(task, completed=done, total=total)

                return scan_repository(path, config, advance)
        return scan_repository(path, config)
    except (ValueError, OSError) as exc:
        errors.print(f"Scan failed: {exc}", markup=False, highlight=False)
        raise typer.Exit(2) from exc
    except KeyboardInterrupt as exc:
        errors.print("Scan interrupted.")
        raise typer.Exit(130) from exc


@app.command("scan")
def scan(
    path: PathArg,
    exclude: Exclude = None,
    depth: Depth = None,
    max_file_bytes: Size = 1_048_576,
    gitignore: Ignore = True,
    json: Annotated[bool, typer.Option("--json", help="Output the full JSON report.")] = False,
) -> None:
    """Show a repository overview and health findings."""
    result = run_scan(path, exclude, depth, max_file_bytes, gitignore, progress=not json)
    if json:
        typer.echo(json_report(result), nl=False)
    else:
        scan_view(console, result)


@app.command()
def tree(
    path: PathArg,
    exclude: Exclude = None,
    depth: Depth = None,
    max_file_bytes: Size = 1_048_576,
    gitignore: Ignore = True,
) -> None:
    """Show directories and important project files."""
    result = run_scan(path, exclude, depth, max_file_bytes, gitignore)
    header(console, result)
    tree_view(console, result)


@app.command()
def stats(
    path: PathArg,
    exclude: Exclude = None,
    depth: Depth = None,
    max_file_bytes: Size = 1_048_576,
    gitignore: Ignore = True,
) -> None:
    """Show language, technology and coverage statistics."""
    result = run_scan(path, exclude, depth, max_file_bytes, gitignore)
    header(console, result)
    stats_view(console, result)


@app.command()
def report(
    path: PathArg,
    format: Annotated[
        str, typer.Option("--format", help="Report format, json or markdown.")
    ] = "markdown",
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Create a new report file.")
    ] = None,
    exclude: Exclude = None,
    depth: Depth = None,
    max_file_bytes: Size = 1_048_576,
    gitignore: Ignore = True,
) -> None:
    """Write a structured report to stdout or a new file."""
    if format not in {"json", "markdown"}:
        raise typer.BadParameter("choose json or markdown", param_hint="--format")
    result = run_scan(path, exclude, depth, max_file_bytes, gitignore, progress=False)
    content = json_report(result) if format == "json" else markdown_report(result)
    if output is None:
        typer.echo(content, nl=False)
    else:
        try:
            # Exclusive creation prevents overwriting any existing scanned file.
            with output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
        except OSError as exc:
            errors.print(f"Cannot create report: {exc}", markup=False, highlight=False)
            raise typer.Exit(2) from exc
        console.print("Report created.", markup=False)


def main() -> None:
    """Accept a bare path as a shorthand for scan."""
    args = sys.argv[1:]
    commands = {"scan", "tree", "stats", "report"}
    if not args:
        args = ["scan", "."]
    elif args[0] not in commands and not args[0].startswith("-"):
        args = ["scan", *args]
    app(args=args)
