import json
import os
import subprocess
import sys
from importlib.metadata import entry_points

import pytest
from typer.testing import CliRunner

from repo_xray.cli import app

runner = CliRunner()


def module_cli(*args, cwd=None):
    env = {**os.environ, "PYTHONUTF8": "1", "NO_COLOR": "1"}
    return subprocess.run(
        [sys.executable, "-m", "repo_xray", *map(str, args)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.parametrize("command", ["scan", "tree", "stats"])
def test_commands(repository, command):
    result = runner.invoke(app, [command, str(repository)])
    assert result.exit_code == 0, result.output
    assert "REPO-XRAY" in result.output


def test_shorthand_and_default(repository):
    for args in [(repository,), ()]:
        result = module_cli(*args, cwd=repository)
        assert result.returncode == 0, result.stderr
        assert "Scan complete" in result.stdout


def test_version_help_and_entry_point():
    assert module_cli("--version").stdout.strip() == "repo-xray 0.1.2"
    assert module_cli("--help").returncode == 0
    assert any(
        ep.name == "repo-xray" and ep.value == "repo_xray.cli:main"
        for ep in entry_points(group="console_scripts")
    )


@pytest.mark.parametrize("format", ["json", "markdown"])
def test_report_output(repository, tmp_path, format):
    result = module_cli("report", repository, "--format", format)
    assert result.returncode == 0, result.stderr
    if format == "json":
        assert json.loads(result.stdout)["project"] == "sample"
    else:
        assert result.stdout.startswith("# REPO-XRAY report")
    output = tmp_path / f"report.{format}"
    written = module_cli("report", repository, "--format", format, "--output", output)
    assert written.returncode == 0
    assert output.read_text(encoding="utf-8").startswith(
        "{" if format == "json" else "# REPO-XRAY report"
    )
    previous = output.read_bytes()
    assert module_cli("report", repository, "--format", format, "--output", output).returncode == 2
    assert output.read_bytes() == previous


def test_errors(repository, tmp_path):
    assert module_cli("scan", tmp_path / "missing").returncode == 2
    assert module_cli("report", repository, "--format", "xml").returncode == 2
    assert module_cli("scan", repository, "--depth", "-1").returncode == 2
    assert module_cli("scan", repository, "--max-file-bytes", "0").returncode == 2
