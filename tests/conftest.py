from pathlib import Path

import pytest


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    root = tmp_path / "sample"
    root.mkdir()
    files = {
        "README.md": "# Sample\n",
        "pyproject.toml": """
[project]
name = "sample"
dependencies = ["fastapi>=0.100", "requests"]
[project.optional-dependencies]
test = ["pytest>=8"]
[project.scripts]
sample = "pkg.a:main"
""",
        "src/pkg/__init__.py": "",
        "src/pkg/a.py": "from . import b\n# TODO: improve\n",
        "src/pkg/b.py": "from . import a\n# FIXME and HACK\n",
        "main.py": (
            'raise RuntimeError("must never execute")\nif __name__ == "__main__":\n    pass\n'
        ),
        "tests/test_sample.py": "def test_example():\n    assert True\n",
        "web/package.json": '{"dependencies":{"react":"^19","next":"^15"},'
        '"devDependencies":{"vite":"*"},"scripts":{"start":"secret-command"}}',
        "web/vite.config.ts": "import { defineConfig } from 'vite';\n",
        ".env": "API_KEY=super-secret-value",
        "node_modules/hidden.js": "throw new Error('do not run')",
        ".gitignore": "ignored/\n*.generated.py\n",
        "ignored/hidden.py": "pass",
        "skip.generated.py": "pass",
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root
