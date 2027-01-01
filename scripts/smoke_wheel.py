"""Exercise a built wheel in a fresh venv and a fresh pipx environment."""

import json
import os
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(args: list[str], env: dict[str, str]) -> str:
    result = subprocess.run(
        args, cwd=ROOT, env=env, check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return result.stdout


def verify(command: Path, env: dict[str, str]) -> None:
    output = run([str(command), "."], env)
    assert "REPO-XRAY" in output and "Circular imports" in output
    report = json.loads(run([str(command), "report", ".", "--format", "json"], env))
    assert report["imports"]["circular_status"] == "Checked"
    assert report["schema_version"] == "1.0"
    assert "repo-xray 0.1.2" in run([str(command), "--version"], env)


def main() -> None:
    with (ROOT / "pyproject.toml").open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    wheels = list((ROOT / "dist").glob(f"repo_xray-{version}-*.whl"))
    if len(wheels) != 1:
        raise SystemExit("Build exactly one wheel in dist before running this check")
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        env.update(
            PYTHONUTF8="1",
            NO_COLOR="1",
            PIPX_HOME=str(base / "pipx"),
            PIPX_BIN_DIR=str(base / "bin"),
            PIPX_MAN_DIR=str(base / "man"),
        )
        venv = base / "venv"
        run([sys.executable, "-m", "venv", str(venv)], env)
        scripts = venv / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        run([str(python), "-m", "pip", "install", str(wheels[0])], env)
        executable = "repo-xray.exe" if os.name == "nt" else "repo-xray"
        verify(scripts / executable, env)
        run([sys.executable, "-m", "pipx", "install", str(wheels[0])], env)
        verify(base / "bin" / executable, env)
    print("Wheel and pipx smoke checks passed.")


if __name__ == "__main__":
    main()
