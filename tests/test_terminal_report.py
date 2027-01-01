import json
import os
import subprocess
import sys

from repo_xray.rendering import safe
from repo_xray.scanner import scan


def test_non_utf8_console_is_ascii(tmp_path):
    root = tmp_path / "café"
    root.mkdir()
    (root / "naïve.py").write_text("# TODO: check\n", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "NO_COLOR": "1", "COLUMNS": "80"}
    result = subprocess.run(
        [sys.executable, "-m", "repo_xray", "scan", str(root)],
        env=env,
        capture_output=True,
        check=True,
    )
    output = result.stdout.decode("ascii")
    assert "REPO-XRAY" in output
    assert r"caf\xe9" in output
    assert r"na\xefve.py" in output
    assert "TODO" in output
    assert b"\xb7" not in result.stdout
    report = subprocess.check_output(
        [sys.executable, "-m", "repo_xray", "scan", str(root), "--json"], env=env
    )
    data = json.loads(report)
    assert data["project"] == "café"
    assert [f["path"] for f in data["files"]] == ["naïve.py"]
    assert data["health"][0]["path"] == "naïve.py"


def test_ascii_presentation_is_idempotent():
    escaped = safe("naïve.py")
    assert escaped == r"na\xefve.py"
    assert safe(escaped) == escaped


def test_entry_points_deduplicate_by_file(tmp_path):
    for directory in ("one", "two"):
        folder = tmp_path / directory
        folder.mkdir()
        (folder / "__main__.py").write_text(
            'if __name__ == "__main__":\n    pass\n', encoding="utf-8"
        )
    entries = scan(tmp_path).entry_points
    assert [e.path for e in entries] == ["one/__main__.py", "two/__main__.py"]
    assert all("conventional filename" in e.detail and "main guard" in e.detail for e in entries)


def test_grouped_terminal_keeps_full_json(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    for name in ("test_a.py", "test_b.py"):
        (tests / name).write_text("pass\n", encoding="utf-8")
    command = [sys.executable, "-m", "repo_xray", "scan", str(tmp_path)]
    terminal = subprocess.check_output(command, text=True, encoding="utf-8")
    report = json.loads(subprocess.check_output([*command, "--json"], text=True, encoding="utf-8"))
    assert "test_a.py" not in terminal and "test_b.py" not in terminal
    assert "Test indicators" in terminal
    assert {item["path"] for item in report["tests"]} == {"tests/test_a.py", "tests/test_b.py"}
    assert len(report["tests"]) == 4
