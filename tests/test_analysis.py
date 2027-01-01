import ast
import json

import pytest

from repo_xray.dependencies import dependency_name, parse_manifest
from repo_xray.detection import comment_findings, config_technology
from repo_xray.imports import analyze_imports, module_name
from repo_xray.languages import EXTENSIONS, language, language_counts
from repo_xray.models import ScanConfig
from repo_xray.reporting import json_report, markdown_report
from repo_xray.scanner import scan


def test_language_detection():
    assert language("SRC/EXAMPLE.TSX") == "TypeScript"
    assert language("README") is None
    assert language_counts(["a.py", "b.py", "x.js"]) == {"Python": 2, "JavaScript": 1}
    assert len(set(EXTENSIONS.values())) == 22


@pytest.mark.parametrize(
    ("name", "content", "expected"),
    [
        (
            "requirements.txt",
            "requests>=2\n# comment\n-r other.txt\n",
            [("requests", "production")],
        ),
        (
            "pyproject.toml",
            '[project]\ndependencies=["fastapi"]\n[dependency-groups]\ndev=["pytest"]',
            [("fastapi", "production"), ("pytest", "development")],
        ),
        (
            "Pipfile",
            '[packages]\nflask="*"\n[dev-packages]\npytest="*"',
            [("flask", "production"), ("pytest", "development")],
        ),
        (
            "setup.cfg",
            "[options]\ninstall_requires =\n    requests\n",
            [("requests", "production")],
        ),
        (
            "package.json",
            '{"dependencies":{"@angular/core":"*"},"devDependencies":{"vite":"*"}}',
            [("@angular/core", "production"), ("vite", "development")],
        ),
        (
            "Cargo.toml",
            '[dependencies]\nserde="1"\n[dev-dependencies]\nmock="1"',
            [("mock", "development"), ("serde", "production")],
        ),
        (
            "go.mod",
            "module example.org/x\nrequire (\n example.org/lib v1.0.0\n)\n",
            [("example.org/lib", "production")],
        ),
        (
            "composer.json",
            '{"require":{"laravel/framework":"^11"}}',
            [("laravel/framework", "production")],
        ),
        (
            "pom.xml",
            "<project><dependencies><dependency><artifactId>spring-boot-starter</artifactId>"
            "</dependency></dependencies></project>",
            [("spring-boot-starter", "production")],
        ),
    ],
)
def test_manifests(name, content, expected):
    assert [(d.name, d.kind) for d in parse_manifest(name, content)] == expected


def test_dependency_names_do_not_include_urls_or_values():
    assert dependency_name("https://example.com/token") is None
    assert dependency_name("requests[extra]>=2") == "requests"


def test_comment_and_config_evidence():
    findings = comment_findings(
        "src/a.ts", 'const url = "https://example.test/TODO"; // FIXME\n/* HACK\nTODO */'
    )
    assert [(f.kind, f.line) for f in findings] == [("FIXME", 1), ("HACK", 2), ("TODO", 3)]
    assert config_technology("vite.config.ts", "import { x } from 'vite'")[0].name == "Vite"
    assert not config_technology("vite.config.ts", "export default {}")


def test_full_scan(repository):
    result = scan(repository)
    assert result.languages["Python"] >= 5
    assert {"FastAPI", "React", "Next.js", "Vite", "pytest"} <= {
        e.name for e in result.technologies
    }
    assert all(e.path and e.detail for e in result.technologies)
    assert result.imports.cycles == [["pkg.a", "pkg.b"]]
    assert {f.kind for f in result.health} >= {"empty file", "TODO", "FIXME", "HACK"}
    assert {(f.kind, f.line) for f in result.health if f.line} >= {
        ("TODO", 2),
        ("FIXME", 2),
        ("HACK", 2),
    }
    assert any(e.path == "main.py" for e in result.entry_points)
    assert any(e.detail == "project script sample" for e in result.entry_points)
    assert any(e.path == "tests/test_sample.py" for e in result.tests)
    assert any(e.name == "pytest" for e in result.tests)
    assert result.structure_roles["tests"] == "tests"
    assert result.coverage["files_discovered"] == (
        result.coverage["files_analysed"] + result.coverage["files_skipped"]
    )
    report = json_report(result)
    assert json.loads(report)["schema_version"] == "1.0"
    assert "super-secret-value" not in report and "secret-command" not in report
    markdown = markdown_report(result)
    assert "## Python imports" in markdown and "pkg.a" in markdown
    assert "super-secret-value" not in markdown and "secret-command" not in markdown


def test_import_resolution_and_no_false_cycles():
    trees = {
        "src/pkg/__init__.py": ast.parse(""),
        "src/pkg/a.py": ast.parse("from . import b\nimport os"),
        "src/pkg/b.py": ast.parse("from .a import item"),
        "src/pkg/c.py": ast.parse("import pkg.a"),
    }
    result = analyze_imports(trees)
    assert ("pkg.a", "pkg.b") in result.edges
    assert ("pkg.c", "pkg.a") in result.edges
    assert result.cycles == [["pkg.a", "pkg.b"]]
    assert module_name("src/pkg/__init__.py") == "pkg"


def test_duplicate_modules_are_ambiguous():
    result = analyze_imports({"src/a.py": ast.parse("import a"), "a.py": ast.parse("")})
    assert "a" not in result.modules
    assert not result.edges


def test_malformed_and_unreadable_content(tmp_path):
    (tmp_path / "package.json").write_text("{", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("project = 4", encoding="utf-8")
    (tmp_path / "broken.py").write_text("def (", encoding="utf-8")
    (tmp_path / "bad.py").write_bytes(b"\xff\x00")
    (tmp_path / "yarn.lock").write_text("lock", encoding="utf-8")
    result = scan(tmp_path)
    assert sum(f.kind == "malformed manifest" for f in result.health) == 2
    assert any(f.kind == "Python parse error" for f in result.health)
    assert {s.reason for s in result.skipped} >= {
        "binary or invalid Python encoding",
        "unsupported manifest format",
    }


def test_config_limits():
    with pytest.raises(ValueError):
        ScanConfig(max_depth=-1)
    with pytest.raises(ValueError):
        ScanConfig(max_file_bytes=0)
