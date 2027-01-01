"""Portable reports generated from the same scan result."""

import json
from dataclasses import asdict

from repo_xray.models import ScanResult


def json_report(result: ScanResult) -> str:
    return json.dumps(asdict(result), indent=2, ensure_ascii=True) + "\n"


def cell(value: object) -> str:
    text = "".join(c if c.isprintable() else " " for c in str(value))
    return (
        text.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("`", "\\`")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def markdown_report(result: ScanResult) -> str:
    lines = [
        "# REPO-XRAY report",
        "",
        f"Project: {cell(result.project)}",
        "",
        f"Scanned: {result.timestamp} · Tool: {result.tool_version}"
        f" · Schema: {result.schema_version}",
        "",
        "## Coverage",
        "",
    ]

    def table(headers: tuple[str, ...], rows: list[tuple]) -> None:
        if not rows:
            lines.extend(["None discovered.", ""])
            return
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("| " + " | ".join("---" for _ in headers) + " |")
        for row in rows:
            lines.append("| " + " | ".join(cell(v) if v is not None else "—" for v in row) + " |")
        lines.append("")

    table(("Metric", "Count"), list(result.coverage.items()))
    lines.extend(["## Languages", ""])
    total = sum(result.languages.values())
    table(
        ("Language", "Files", "Share"),
        [(n, c, f"{c / total:.1%}") for n, c in result.languages.items()],
    )
    lines.extend(["## Technologies", ""])
    table(
        ("Technology", "Path", "Evidence"),
        [(e.name, e.path, e.detail) for e in result.technologies],
    )
    lines.extend(["## Repository structure", ""])
    table(
        ("Directory", "Role"), [(p, result.structure_roles.get(p, "")) for p in result.directories]
    )
    table(
        ("Important file", "Role"),
        [(p, r) for p, r in result.structure_roles.items() if r == "important project file"],
    )
    lines.extend(["## Dependencies", ""])
    table(("Name", "Kind", "Manifest"), [(d.name, d.kind, d.path) for d in result.dependencies])
    for title, items in (
        ("Entry-point candidates", result.entry_points),
        ("Test discovery", result.tests),
    ):
        lines.extend([f"## {title}", ""])
        table(("Indicator", "Path", "Evidence"), [(e.name, e.path, e.detail) for e in items])
    lines.extend(["## Health findings", ""])
    table(
        ("Finding", "Path", "Line", "Detail"),
        [(f.kind, f.path, f.line, f.detail) for f in result.health],
    )
    lines.extend(
        [
            "## Git history",
            "",
            f"Status: {result.history.status}",
            "",
            f"Detail: {cell(result.history.detail)}",
            "",
            f"HEAD: {result.history.head or '—'}",
            "",
            "## Python imports",
            "",
            f"Circular imports: {result.imports.circular_status}",
            "",
            "### Modules",
            "",
        ]
    )
    table(("Module", "Path"), list(result.imports.modules.items()))
    lines.extend(["### Relationships", ""])
    table(("From", "To"), list(result.imports.edges))
    lines.extend(["### Cyclic groups", ""])
    table(("Modules",), [(", ".join(group),) for group in result.imports.cycles])
    lines.extend(["## Files", ""])
    table(("Path", "Bytes", "Status"), [(f.path, f.size, f.status) for f in result.files])
    lines.extend(["## Skipped paths", ""])
    table(
        ("Path", "Reason", "Directory"), [(s.path, s.reason, s.directory) for s in result.skipped]
    )
    lines.extend(["## Limitations", ""])
    lines.extend(f"- {cell(item)}" for item in result.limitations)
    return "\n".join(lines) + "\n"
