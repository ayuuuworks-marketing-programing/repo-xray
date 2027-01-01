import ast
import io
import subprocess
import sys

from rich.progress import BarColumn, Progress

from repo_xray.dependencies import parse_manifest
from repo_xray.detection import config_technology, entry_candidates
from repo_xray.detection import test_indicators as discover_tests
from repo_xray.imports import analyze_imports
from repo_xray.rendering import table
from repo_xray.reporting import cell
from repo_xray.terminal import AsciiConsole


class Utf8Stream(io.StringIO):
    @property
    def encoding(self):
        return "utf-8"


def test_progress_bar_preserves_width_in_utf8_terminal():
    stream = Utf8Stream()
    console = AsciiConsole(
        file=stream,
        force_terminal=True,
        legacy_windows=False,
        color_system="standard",
        _environ={"TERM": "xterm-256color", "LANG": "en_US.UTF-8"},
    )
    with Progress(BarColumn(bar_width=20), console=console) as progress:
        progress.add_task("scan", total=100, completed=32)
    output = stream.getvalue()
    output.encode("ascii")
    assert "\\u25" not in output
    assert "------" in output


def test_narrow_table_folds_long_paths():
    stream = io.StringIO()
    console = AsciiConsole(file=stream, width=30, color_system=None)
    table(console, "Paths", ("Path",), [("a/verylongcomponentverylongcomponent/main.py",)])
    output = stream.getvalue()
    assert "main.py" in output
    assert "\\u2026" not in output


def test_package_initializer_does_not_create_a_spurious_cycle():
    result = analyze_imports(
        {
            "pkg/__init__.py": ast.parse("from . import a"),
            "pkg/a.py": ast.parse("from . import b"),
            "pkg/b.py": ast.parse(""),
        }
    )
    assert result.edges == [("pkg", "pkg.a"), ("pkg.a", "pkg.b")]
    assert result.cycles == []


def test_markdown_paths_cannot_inject_links_or_html():
    escaped = cell("![x](evil) | <img> & a_b")
    assert "![x]" not in escaped and "<img>" not in escaped
    assert r"\|" in escaped and "&amp;" in escaped


def test_poetry_python_constraint_is_not_a_dependency():
    deps = parse_manifest(
        "pyproject.toml", '[tool.poetry.dependencies]\npython = "^3.12"\nflask = "*"'
    )
    assert [dep.name for dep in deps] == ["flask"]


def test_test_discovery_ignores_non_source_and_recognizes_tsx():
    assert discover_tests("tests/README.md") == []
    assert {e.name for e in discover_tests("web/button.test.tsx")} == {"test file"}


def test_config_comments_are_not_framework_evidence():
    assert not config_technology("vite.config.ts", "// import 'vite'\n/* import 'vite' */")
    assert not config_technology("vite.config.ts", "/*" * 100_000 + "\nimport 'vite'")
    assert (
        config_technology("vite.config.ts", "import { defineConfig } from 'vite'")[0].name == "Vite"
    )


def test_config_import_forms_and_quoted_comments():
    for source in (
        "const files = ['src/**'];\nimport { defineConfig } from 'vite';",
        "import {\n  defineConfig,\n  loadEnv\n} from 'vite';",
        "module.exports = require('vite').defineConfig({});",
        "const vite = require('vite');",
        """const quote = /["']/;\nimport { defineConfig } from 'vite';""",
        "const ratio = 10 / 2;\nimport { 'defineConfig' as defineConfig } from 'vite';",
    ):
        assert config_technology("vite.config.ts", source)[0].name == "Vite"
    for source in (
        "// import 'vite'\n/* import 'vite' */",
        "const text = \"import 'vite'\";",
        "const text = `import 'vite'`;",
        "import 'vite",
        """const pattern = /import 'vite'/;""",
    ):
        assert not config_technology("vite.config.ts", source)


def test_config_long_whitespace_finishes():
    # A subprocess timeout keeps a future pathological regex from hanging pytest.
    subprocess.run(
        [
            sys.executable,
            "-P",
            "-c",
            "from repo_xray.detection import config_technology; "
            "assert not config_technology('vite.config.ts', "
            "'const ' + ' ' * 100_000 + 'config = {};'); "
            "assert config_technology('vite.config.ts', '/[= ' * 20_000 + "
            "chr(10) + \"import 'vite';\")",
        ],
        check=True,
        timeout=15,
    )


def test_plain_module_cannot_contain_a_submodule():
    result = analyze_imports(
        {
            "a.py": ast.parse("b = 42"),
            "a/b.py": ast.parse(""),
            "consumer.py": ast.parse("from a import b"),
            "ns/child.py": ast.parse(""),
            "other.py": ast.parse("from ns import child"),
        }
    )
    assert result.edges == [("consumer", "a"), ("other", "ns.child")]


def test_nested_main_guard_is_not_an_entry_point():
    source = 'def f():\n    if __name__ == "__main__":\n        pass\n'
    assert not entry_candidates("helper.py", source, ast.parse(source))


def test_invalid_manifest_sections_are_reported(tmp_path):
    from repo_xray.scanner import scan

    (tmp_path / "package.json").write_text('{"dependencies": ["react"]}', encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text('[project]\nscripts = "abc"', encoding="utf-8")
    result = scan(tmp_path)
    assert {f.path for f in result.health if f.kind == "malformed manifest"} == {
        "package.json",
        "pyproject.toml",
    }
    assert not result.entry_points and not result.dependencies


def test_python_source_encoding_cookie(tmp_path):
    from repo_xray.scanner import scan

    (tmp_path / "legacy.py").write_bytes(b"# coding: latin-1\n# TODO: caf\xe9\n")
    result = scan(tmp_path)
    assert result.files[0].status == "analysed"
    assert any(f.kind == "TODO" and f.line == 2 for f in result.health)
