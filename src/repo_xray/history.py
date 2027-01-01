"""Read the local Git HEAD reference without invoking Git or contacting a remote."""

import re
import shutil
from pathlib import Path

from repo_xray.models import HistoryAnalysis
from repo_xray.traversal import check_ancestors, read_bytes

SHA = re.compile(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})")
REF = re.compile(r"refs/[A-Za-z0-9._/-]+")


def inspect_history(root: Path) -> HistoryAnalysis:
    if shutil.which("git") is None:
        return HistoryAnalysis(detail="Git is unavailable")
    git_dir = root / ".git"

    def read(path: Path) -> str:
        check_ancestors(root, path)
        return read_bytes(path, 1_048_576, root=root).decode("ascii").strip()

    try:
        check_ancestors(root, git_dir)
        if not git_dir.is_dir():
            return HistoryAnalysis(detail="No supported local Git directory")
        try:
            (git_dir / "commondir").lstat()
        except FileNotFoundError:
            pass
        else:
            return HistoryAnalysis(detail="Git worktrees are not supported")
        head = read(git_dir / "HEAD")
        if head.startswith("ref: "):
            ref = head.removeprefix("ref: ").strip()
            if (
                not REF.fullmatch(ref)
                or ref.endswith(".")
                or any(not p or p.startswith(".") or p.endswith(".lock") for p in ref.split("/"))
            ):
                return HistoryAnalysis(detail="Invalid local HEAD reference")
            try:
                head = read(git_dir / ref)
            except FileNotFoundError:
                packed = read(git_dir / "packed-refs")
                head = next(
                    (
                        line.split()[0]
                        for line in packed.splitlines()
                        if len(line.split()) == 2 and line.split()[1] == ref
                    ),
                    "",
                )
        if SHA.fullmatch(head):
            return HistoryAnalysis("Checked", head.lower(), "Local HEAD reference only")
    except (OSError, UnicodeError, OverflowError, ValueError):
        pass
    return HistoryAnalysis(detail="Local HEAD reference unavailable")
