"""Bounded, read-only traversal. Directory links and Windows reparse points are skipped."""

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from pathspec import GitIgnoreSpec

from repo_xray.models import ScanConfig, Skipped

DEFAULT_EXCLUDES = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    ".cache",
    "coverage",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".tox",
}
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".keystore"}


def is_link(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def sensitive(name: str) -> bool:
    lower = name.lower()
    return (
        lower == ".env"
        or lower.startswith(".env.")
        or Path(lower).suffix in SECRET_SUFFIXES
        or lower in {"id_rsa", "id_ed25519", "credentials", ".netrc", ".npmrc", ".pypirc"}
    )


def check_ancestors(root: Path, path: Path) -> None:
    """Reject links in the selected root and every path component before access."""
    relative = path.relative_to(root)
    current = root
    for part in ("", *relative.parts):
        if part:
            current = current / part
        if is_link(current.lstat()):
            raise OSError("linked path")


def read_bytes(path: Path, limit: int) -> bytes:
    """Read at most limit bytes from a regular, non-link file."""
    info = path.lstat()
    if is_link(info) or not stat.S_ISREG(info.st_mode):
        raise OSError("not a regular file")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(info, opened):
            raise OSError("file changed during scan")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise OverflowError("file exceeds size limit")
    return data


@dataclass
class Inventory:
    discovered_files: int = 0
    directories: list[str] = field(default_factory=list)
    files: list[tuple[str, int]] = field(default_factory=list)
    skipped: list[Skipped] = field(default_factory=list)


def discover(root: Path, config: ScanConfig) -> Inventory:
    result = Inventory()
    # Each rule set is relative to the directory containing its .gitignore.
    stack: list[tuple[Path, str, int, list[tuple[str, GitIgnoreSpec]]]] = [(root, "", 0, [])]
    user_spec = GitIgnoreSpec.from_lines(config.exclusions)
    while stack:
        directory, prefix, depth, inherited = stack.pop()
        try:
            check_ancestors(root, directory)
        except OSError:
            result.skipped.append(
                Skipped(prefix.rstrip("/") or ".", "linked or inaccessible directory", True)
            )
            continue
        rules = list(inherited)
        if config.respect_gitignore:
            ignore_file = directory / ".gitignore"
            try:
                content = read_bytes(ignore_file, min(config.max_file_bytes, 262_144))
                rules.append(
                    (prefix, GitIgnoreSpec.from_lines(content.decode("utf-8").splitlines()))
                )
            except FileNotFoundError:
                pass
            except (OSError, UnicodeError, OverflowError, ValueError):
                result.skipped.append(Skipped(f"{prefix}.gitignore", "unreadable ignore rules"))
        try:
            with os.scandir(directory) as entries:
                children = sorted(entries, key=lambda entry: entry.name.casefold())
        except OSError:
            result.skipped.append(
                Skipped(prefix.rstrip("/") or ".", "directory access denied", True)
            )
            continue
        pending = []
        for entry in children:
            rel = prefix + entry.name
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                result.skipped.append(Skipped(rel, "stat failed"))
                continue
            if is_link(info):
                result.skipped.append(Skipped(rel, "symlink or reparse point"))
                continue
            is_dir = stat.S_ISDIR(info.st_mode)
            if stat.S_ISREG(info.st_mode):
                result.discovered_files += 1
            match_path = rel + ("/" if is_dir else "")
            ignored = False
            for base, spec in rules:
                match = spec.check_file(match_path.removeprefix(base)).include
                if match is not None:
                    ignored = match
            if (
                entry.name in DEFAULT_EXCLUDES
                or (is_dir and entry.name.endswith((".egg-info", ".dist-info")))
                or ignored
                or user_spec.match_file(match_path)
            ):
                result.skipped.append(Skipped(rel, "excluded", is_dir))
            elif sensitive(entry.name):
                result.skipped.append(Skipped(rel, "sensitive name", is_dir))
            elif is_dir:
                result.directories.append(rel)
                if config.max_depth is not None and depth >= config.max_depth:
                    result.skipped.append(Skipped(rel, "depth limit", True))
                else:
                    pending.append((Path(entry.path), rel + "/", depth + 1, rules))
            elif stat.S_ISREG(info.st_mode):
                result.files.append((rel, info.st_size))
            else:
                result.skipped.append(Skipped(rel, "not a regular file"))
        stack.extend(reversed(pending))
    result.directories.sort()
    result.files.sort()
    result.skipped.sort(key=lambda item: item.path)
    return result


def validate_root(path: Path) -> Path:
    try:
        if is_link(path.lstat()) or not path.is_dir():
            raise ValueError("scan path must be a directory and cannot be a link")
        return path.resolve(strict=True)
    except OSError as exc:
        raise ValueError("scan path does not exist or cannot be accessed") from exc


def suffix(path: str) -> str:
    return PurePosixPath(path).suffix.lower()
