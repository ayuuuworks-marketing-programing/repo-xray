"""Validate the two copies of the portable Agent Skill."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = (
    ROOT / ".agents/skills/repo-xray/SKILL.md",
    ROOT / ".claude/skills/repo-xray/SKILL.md",
)


def test_portable_skill() -> None:
    assert all(path.is_file() for path in SKILLS)
    contents = [path.read_bytes() for path in SKILLS]
    assert contents[0] == contents[1]
    text = SKILLS[0].read_text(encoding="utf-8")
    assert len(text.splitlines()) < 500
    assert text.startswith("---\n")
    _, frontmatter, body = text.split("---\n", 2)
    # The skill uses single-line YAML scalars and a two-space metadata mapping.
    fields = {}
    metadata = {}
    in_metadata = False
    for line in frontmatter.splitlines():
        key, separator, value = line.strip().partition(": ")
        if line == "metadata:":
            in_metadata = True
            continue
        assert separator, line
        value = value.strip()
        if value.startswith('"'):
            value = json.loads(value)
        if line.startswith("  "):
            assert in_metadata
            metadata[key] = value
        else:
            in_metadata = False
            fields[key] = value
    name = fields["name"]
    assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)
    assert len(name) <= 64
    assert all(path.parent.name == name for path in SKILLS)
    assert 0 < len(fields["description"]) <= 1024
    assert fields["license"] == "MIT"
    assert 0 < len(fields["compatibility"]) <= 500
    assert metadata["author"] == "AyuuuWorks"
    assert metadata["repository"] == "https://github.com/ayuuuworks-marketing-programing/repo-xray"
    for instruction in (
        "repo-xray --version",
        "repo-xray --help",
        "python -P -m repo_xray",
        "python -P -m pip install",
        "implicitly prepending the current directory",
        "repo-xray scan",
        "repo-xray tree",
        "repo-xray stats",
        "--format json",
        "--format markdown",
        "read-only",
        "sensitive",
        "Never overwrite",
        "not a vulnerability or secrets scanner",
        "static",
        "Never claim",
    ):
        assert instruction in body
    assert "python -m repo_xray" not in body
    assert "python -m pip install" not in body


def test_safe_python_module_resolution(tmp_path: Path) -> None:
    # Disable site packages so the safe invocation cannot find an installed copy.
    (tmp_path / "repo_xray.py").write_text("print('LOCAL_MARKER')\n", encoding="utf-8")
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONSAFEPATH", "PYTHONHOME"):
        env.pop(key, None)
    normal = subprocess.run(
        [sys.executable, "-S", "-m", "repo_xray"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert normal.stdout.strip() == "LOCAL_MARKER"
    safe = subprocess.run(
        [sys.executable, "-P", "-S", "-m", "repo_xray"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert safe.returncode != 0
    assert "No module named repo_xray" in safe.stderr
    assert "LOCAL_MARKER" not in safe.stdout
    paths = json.loads(
        subprocess.check_output(
            [sys.executable, "-P", "-S", "-c", "import json, sys; print(json.dumps(sys.path))"],
            cwd=tmp_path,
            env=env,
            text=True,
        )
    )
    assert "" not in paths
    assert tmp_path.resolve() not in {Path(path).resolve() for path in paths}
