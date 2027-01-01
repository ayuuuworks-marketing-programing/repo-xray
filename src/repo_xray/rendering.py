"""Rich terminal views. Repository strings are always rendered as literal text."""

from collections import Counter
from pathlib import PurePosixPath

from rich import box
from rich.console import Console
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from repo_xray.models import ScanResult
from repo_xray.terminal import ascii_text


def safe(value: object) -> str:
    # Rich must measure the escaped text, including the extra characters in \xNN.
    return ascii_text("".join(c if c.isprintable() else " " for c in str(value)))


def table(console: Console, title: str, headers: tuple[str, ...], rows: list[tuple]) -> None:
    if not rows:
        console.print(Text(f"{title}  |  none discovered", style="dim"))
        return
    view = Table(
        title=title, title_justify="left", header_style="bold cyan", show_lines=False, box=box.ASCII
    )
    for header in headers:
        view.add_column(header, overflow="fold")
    for row in rows:
        view.add_row(*(Text(safe(v)) for v in row))
    console.print(view)


def header(console: Console, result: ScanResult) -> None:
    console.print(Text(f"REPO-XRAY  v{result.tool_version}", style="bold cyan"))
    console.print(Text(f"{safe(result.project)}  |  See through your codebase.", style="dim"))


def grouped_tests(result: ScanResult) -> list[tuple[str, str, int]]:
    """Summarize test evidence by kind and containing directory for the terminal."""
    counts: Counter[tuple[str, str]] = Counter()
    for item in result.tests:
        location = (
            str(PurePosixPath(item.path).parent)
            if item.name in {"test directory", "test file"}
            else item.path
        )
        counts[item.name, location] += 1
    return [(kind, path, count) for (kind, path), count in sorted(counts.items())]


def tree_view(console: Console, result: ScanResult) -> None:
    root = Tree(Text(safe(result.project), style="bold cyan"))
    branches: dict[str, Tree] = {"": root}
    for path in sorted(result.directories, key=lambda p: (p.count("/"), p)):
        p = PurePosixPath(path)
        parent = str(p.parent) if str(p.parent) != "." else ""
        role = result.structure_roles.get(path)
        label = Text(safe(p.name) + "/", style="cyan")
        if role:
            label.append(f"  {role}", style="dim")
        branches[path] = branches[parent].add(label)
    for file in result.files:
        if result.structure_roles.get(file.path) != "important project file":
            continue
        p = PurePosixPath(file.path)
        parent = str(p.parent) if str(p.parent) != "." else ""
        branches[parent].add(Text(safe(p.name), style="dim"))
    console.print(root)


def stats_view(console: Console, result: ScanResult) -> None:
    total = sum(result.languages.values())
    table(
        console,
        "Languages",
        ("Language", "Files", "Share"),
        [(n, c, f"{c / total:.1%}") for n, c in result.languages.items()],
    )
    table(
        console,
        "Technologies",
        ("Technology", "Manifest", "Evidence"),
        [(e.name, e.path, e.detail) for e in result.technologies],
    )
    table(console, "Coverage", ("Metric", "Count"), list(result.coverage.items()))


def scan_view(console: Console, result: ScanResult) -> None:
    header(console, result)
    stats_view(console, result)
    tree_view(console, result)
    table(
        console,
        "Dependencies",
        ("Name", "Kind", "Manifest"),
        [(d.name, d.kind, d.path) for d in result.dependencies],
    )
    table(
        console,
        "Entry-point candidates",
        ("Path", "Evidence"),
        [(e.path, e.detail) for e in result.entry_points],
    )
    table(console, "Test indicators", ("Indicator", "Location", "Count"), grouped_tests(result))
    table(
        console,
        "Health findings",
        ("Finding", "Path", "Line", "Detail"),
        [(f.kind, f.path, f.line or "-", f.detail) for f in result.health],
    )
    table(
        console,
        "Potential Python import cycles",
        ("Modules",),
        [(", ".join(group),) for group in result.imports.cycles],
    )
    console.print(
        Text(
            f"Circular imports  |  {result.imports.circular_status}"
            f"  |  {len(result.imports.cycles)} cyclic groups"
        )
    )
    console.print(Text(f"Git history  |  {result.history.status}  |  {result.history.detail}"))
    table(
        console, "Skipped paths", ("Path", "Reason"), [(s.path, s.reason) for s in result.skipped]
    )
    console.print(Text("Analysis limitations", style="bold cyan"))
    for limitation in result.limitations:
        console.print(Text("  - " + limitation))
    console.print(Text("Scan complete. Use report for full findings and limitations.", style="dim"))
