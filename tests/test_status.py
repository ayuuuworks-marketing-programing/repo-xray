import json
import socket
import subprocess

from typer.testing import CliRunner

from repo_xray import history
from repo_xray.cli import app
from repo_xray.reporting import json_report, markdown_report
from repo_xray.scanner import scan


def test_circular_status_in_terminal_and_json(repository):
    result = scan(repository)
    assert result.imports.circular_status == "Checked"
    assert result.imports.cycles == [["pkg.a", "pkg.b"]]
    report = json.loads(json_report(result))
    assert report["imports"]["circular_status"] == "Checked"
    assert report["imports"]["cycles"] == [["pkg.a", "pkg.b"]]
    terminal = CliRunner().invoke(app, ["scan", str(repository)])
    assert terminal.exit_code == 0
    assert "Circular imports" in terminal.output and "Checked" in terminal.output
    assert "Circular imports: Checked" in markdown_report(result)


def test_no_python_reports_not_checked(tmp_path):
    result = scan(tmp_path)
    assert result.imports.circular_status == "Not checked"
    terminal = CliRunner().invoke(app, ["scan", str(tmp_path)])
    assert "Circular imports" in terminal.output and "Not checked" in terminal.output


def test_missing_git_reports_not_checked(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "HEAD").write_text("a" * 40, encoding="ascii")
    monkeypatch.setattr(history.shutil, "which", lambda _: None)
    result = scan(tmp_path)
    assert result.history.status == "Not checked"
    assert json.loads(json_report(result))["history"]["status"] == "Not checked"
    terminal = CliRunner().invoke(app, ["scan", str(tmp_path)])
    assert "Git history" in terminal.output and "Not checked" in terminal.output


def test_local_head_and_unsafe_ref(tmp_path, monkeypatch):
    monkeypatch.setattr(history.shutil, "which", lambda _: "git")
    git = tmp_path / ".git"
    git.mkdir()
    (git / "HEAD").write_text("ref: refs/heads/main", encoding="ascii")
    (git / "packed-refs").write_text("b" * 40 + " refs/heads/main\n", encoding="ascii")
    result = history.inspect_history(tmp_path)
    assert result.status == "Checked" and result.head == "b" * 40
    (git / "HEAD").write_text("ref: refs/../../outside", encoding="ascii")
    assert history.inspect_history(tmp_path).status == "Not checked"


def test_head_ref_allows_intermediate_trailing_dot(tmp_path, monkeypatch):
    git = tmp_path / ".git"
    git.mkdir()
    monkeypatch.setattr(history.shutil, "which", lambda _: "git")
    monkeypatch.setattr(history, "check_ancestors", lambda *_: None)

    def read_ref(path, *_args, **_kwargs):
        relative = path.relative_to(git).as_posix()
        return {"HEAD": b"ref: refs/heads/release./main", "refs/heads/release./main": b"a" * 40}[
            relative
        ]

    monkeypatch.setattr(history, "read_bytes", read_ref)
    assert history.inspect_history(tmp_path).status == "Checked"


def test_scan_never_uses_network_or_subprocess(repository, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Runtime network and subprocess access are forbidden")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    assert scan(repository).project == "sample"
