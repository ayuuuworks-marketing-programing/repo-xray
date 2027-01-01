import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from repo_xray import scanner, traversal
from repo_xray.models import ScanConfig


def snapshot(root: Path):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_read_only_and_exclusions(repository):
    before = snapshot(repository)
    result = scanner.scan(repository)
    assert snapshot(repository) == before
    assert not any("node_modules/" in f.path or "ignored/" in f.path for f in result.files)
    assert any(s.path == ".env" and s.reason == "sensitive name" for s in result.skipped)
    assert any(s.path == "skip.generated.py" for s in result.skipped)


def test_depth_custom_patterns_and_gitignore(tmp_path):
    (tmp_path / ".gitignore").write_text("*.tmp\n!keep.tmp\n", encoding="utf-8")
    (tmp_path / "keep.tmp").write_text("keep", encoding="utf-8")
    (tmp_path / "drop.tmp").write_text("drop", encoding="utf-8")
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / ".gitignore").write_text("skip.py\n", encoding="utf-8")
    (tmp_path / "a" / "skip.py").write_text("pass", encoding="utf-8")
    (tmp_path / "a" / "ok.py").write_text("pass", encoding="utf-8")
    result = scanner.scan(tmp_path)
    assert {s.path for s in result.skipped} >= {"drop.tmp", "a/skip.py"}
    assert "keep.tmp" in {f.path for f in result.files}
    limited = scanner.scan(tmp_path, ScanConfig(exclusions=("*.tmp",), max_depth=0))
    assert any(s.path == "a" and s.reason == "depth limit" for s in limited.skipped)
    assert not any(f.path.startswith("a/") for f in limited.files)
    unignored = scanner.scan(tmp_path, ScanConfig(respect_gitignore=False))
    assert "a/skip.py" in {f.path for f in unignored.files}


def test_size_limits_and_large_health(tmp_path):
    (tmp_path / "big.py").write_bytes(b"x" * 524_289)
    result = scanner.scan(tmp_path, ScanConfig(max_file_bytes=100))
    assert any(f.kind == "large file" for f in result.health)
    assert any(s.path == "big.py" and s.reason == "file size limit" for s in result.skipped)
    assert result.coverage["files_analysed"] == 0


@pytest.mark.parametrize("path", ["missing", "file"])
def test_invalid_root(tmp_path, path):
    (tmp_path / "file").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError):
        scanner.scan(tmp_path / path)


def test_link_safety(tmp_path):
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "private.py").write_text("# TODO outside", encoding="utf-8")
    try:
        (root / "linked").symlink_to(outside, target_is_directory=True)
        (root / "file.py").symlink_to(outside / "private.py")
    except OSError as exc:
        if os.environ.get("REPO_XRAY_REQUIRE_SYMLINK") == "1":
            pytest.fail(f"CI requires symlink coverage: {exc}")
        pytest.skip(f"OS does not permit creating symlinks: {exc}")
    result = scanner.scan(root)
    assert not result.files
    assert {s.path for s in result.skipped} >= {"linked", "file.py"}
    with pytest.raises(ValueError):
        scanner.scan(root / "linked")
    with pytest.raises(OSError):
        traversal.check_ancestors(root, root / "linked" / "private.py")
    with pytest.raises(OSError):
        traversal.read_bytes(root / "linked" / "private.py", 1024, root=root)


def test_link_and_reparse_detection():
    assert traversal.is_link(SimpleNamespace(st_mode=stat.S_IFLNK))
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if reparse:
        assert traversal.is_link(SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=reparse))
    assert not traversal.is_link(SimpleNamespace(st_mode=stat.S_IFREG))


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO is unavailable on this platform")
def test_file_replaced_by_fifo_cannot_block(tmp_path, monkeypatch):
    path = tmp_path / "race.py"
    path.write_text("pass", encoding="utf-8")
    original = os.open

    def replace_with_fifo(target, flags, **kwargs):
        assert flags & os.O_NONBLOCK
        path.unlink()
        os.mkfifo(path)
        return original(target, flags, **kwargs)

    monkeypatch.setattr(traversal.os, "open", replace_with_fifo)
    with pytest.raises(OSError):
        traversal.read_bytes(path, 100)


def test_file_permission_error_is_reported(tmp_path, monkeypatch):
    (tmp_path / "blocked.py").write_text("pass", encoding="utf-8")
    original = scanner.read_bytes

    def denied(path, limit, **kwargs):
        if path.name == "blocked.py":
            raise PermissionError()
        return original(path, limit, **kwargs)

    monkeypatch.setattr(scanner, "read_bytes", denied)
    result = scanner.scan(tmp_path)
    assert any(s.path == "blocked.py" and s.reason == "file access failed" for s in result.skipped)


def test_directory_permission_error_is_reported(tmp_path, monkeypatch):
    (tmp_path / "blocked").mkdir()
    original = traversal.open_directory

    def denied(root, path):
        if Path(path).name == "blocked":
            raise PermissionError()
        return original(root, path)

    monkeypatch.setattr(traversal, "open_directory", denied)
    result = scanner.scan(tmp_path)
    assert any(s.path == "blocked" and s.directory for s in result.skipped)
