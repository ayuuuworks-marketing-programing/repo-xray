"""Orchestrate a bounded, read-only scan."""

import ast
import configparser
import io
import tokenize
import warnings
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from repo_xray import __version__
from repo_xray.dependencies import MANIFESTS, UNSUPPORTED, parse_manifest
from repo_xray.detection import (
    TEST_FRAMEWORKS,
    comment_findings,
    config_technology,
    entry_candidates,
    technologies,
    test_indicators,
)
from repo_xray.history import inspect_history
from repo_xray.imports import analyze_imports
from repo_xray.languages import language, language_counts
from repo_xray.models import FileRecord, Finding, ScanConfig, ScanResult, Skipped
from repo_xray.structure import structure_roles
from repo_xray.traversal import check_ancestors, discover, read_bytes, validate_root

TEXT_SUFFIXES = {".md", ".rst", ".txt", ".toml", ".json", ".yaml", ".yml", ".ini", ".cfg"}
LIMITATIONS = [
    "Language counts use recognized file extensions, including files too large to read.",
    "Frameworks use declarations or config imports. Transitive dependencies are not resolved.",
    "Entry points, directory roles and test discovery are conventions and may be incomplete.",
    "Python imports are static local relationships. Dynamic imports and path changes are omitted.",
    "Cyclic groups may include conditional or type-checking imports.",
    "Comment checks outside Python use line-based heuristics. Tests are never executed.",
    "Pruned directories are not enumerated. Totals count encountered regular files.",
    "Manifest values, source excerpts and command contents are intentionally omitted.",
]


def scan(
    path: Path, config: ScanConfig | None = None, progress: Callable[[int, int], None] | None = None
) -> ScanResult:
    root = validate_root(path)
    config = config or ScanConfig()
    inventory = discover(root, config)
    files = []
    skipped = list(inventory.skipped)
    deps, entries, tests, health, config_tech = [], [], [], [], []
    trees: dict[str, ast.Module] = {}
    for index, (rel, size) in enumerate(inventory.files, 1):
        p = PurePosixPath(rel)
        if size == 0:
            health.append(Finding("empty file", rel))
        if size > 524_288:
            health.append(Finding("large file", rel, detail=f"{size} bytes"))
        tests.extend(test_indicators(rel))
        reason = None
        if size > config.max_file_bytes:
            reason = "file size limit"
        elif p.name in UNSUPPORTED:
            reason = "unsupported manifest format"
        elif not (
            language(rel)
            or p.name in MANIFESTS
            or p.suffix.lower() in TEXT_SUFFIXES
            or p.name in {".gitignore", "Dockerfile", "Makefile"}
        ):
            reason = "unsupported format"
        if reason is None:
            try:
                check_ancestors(root, root / rel)
                raw = read_bytes(root / rel, config.max_file_bytes, root=root)
                if b"\x00" in raw:
                    raise UnicodeError("binary")
                if p.suffix.lower() in {".py", ".pyi"}:
                    encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
                    content = raw.decode(encoding)
                else:
                    content = raw.decode("utf-8-sig")
            except OverflowError:
                reason = "file size limit"
            except (UnicodeError, SyntaxError, LookupError):
                reason = (
                    "binary or invalid UTF-8"
                    if p.suffix.lower() not in {".py", ".pyi"}
                    else "binary or invalid Python encoding"
                )
            except OSError:
                reason = "file access failed"
        if reason is None:
            tree = None
            if p.suffix.lower() in {".py", ".pyi"}:
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", SyntaxWarning)
                        warnings.simplefilter("ignore", DeprecationWarning)
                        tree = ast.parse(content, filename=rel)
                    if p.suffix.lower() == ".py":
                        trees[rel] = ast.Module(
                            body=[
                                node
                                for node in ast.walk(tree)
                                if isinstance(node, (ast.Import, ast.ImportFrom))
                            ],
                            type_ignores=[],
                        )
                except (SyntaxError, ValueError, RecursionError):
                    health.append(Finding("Python parse error", rel))
                    reason = "Python parse error"
            if p.name in MANIFESTS:
                try:
                    deps.extend(parse_manifest(rel, content))
                except (
                    ValueError,
                    TypeError,
                    AttributeError,
                    KeyError,
                    configparser.Error,
                    ET.ParseError,
                    RecursionError,
                ):
                    health.append(Finding("malformed manifest", rel))
                    reason = "malformed manifest"
            config_tech.extend(config_technology(rel, content))
            with suppress(ValueError, TypeError, AttributeError, RecursionError):
                entries.extend(entry_candidates(rel, content, tree))
            if language(rel):
                health.extend(comment_findings(rel, content))
        if reason is not None:
            skipped.append(Skipped(rel, reason))
        files.append(FileRecord(rel, size, "analysed" if reason is None else "skipped"))
        if progress:
            progress(index, len(inventory.files))
    counts = Counter(str(PurePosixPath(rel).parent) for rel, _ in inventory.files)
    for directory, count in counts.items():
        if count >= 100:
            health.append(Finding("large directory", directory, detail=f"{count} direct files"))
    if not any(
        "/" not in rel and PurePosixPath(rel).name.lower().startswith("readme")
        for rel, _ in inventory.files
    ):
        health.append(Finding("documentation indicator", ".", detail="No root README discovered"))
    imports = analyze_imports(trees)
    tech = technologies(deps) + config_tech
    tests.extend(e for e in tech if e.name in TEST_FRAMEWORKS)
    analysed = sum(file.status == "analysed" for file in files)
    return ScanResult(
        project=root.name or "repository",
        timestamp=datetime.now(UTC).isoformat(),
        tool_version=__version__,
        schema_version="1.0",
        languages=language_counts([rel for rel, _ in inventory.files]),
        technologies=tech,
        directories=inventory.directories,
        structure_roles=structure_roles(inventory.directories, [rel for rel, _ in inventory.files]),
        files=files,
        dependencies=deps,
        entry_points=entries,
        tests=tests,
        health=health,
        imports=imports,
        history=inspect_history(root),
        skipped=sorted(skipped, key=lambda item: (item.path, item.reason)),
        coverage={
            "files_discovered": inventory.discovered_files,
            "files_analysed": analysed,
            "files_skipped": inventory.discovered_files - analysed,
            "directories_discovered": len(inventory.directories),
        },
        limitations=list(LIMITATIONS),
    )
