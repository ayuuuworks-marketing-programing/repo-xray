"""Evidence-based project indicators and bounded text checks."""

import ast
import io
import json
import re
import tokenize
import tomllib
from collections.abc import Iterator
from pathlib import PurePosixPath

from repo_xray.languages import language
from repo_xray.models import Dependency, Evidence, Finding

FRAMEWORKS = {
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "react": "React",
    "next": "Next.js",
    "vue": "Vue",
    "nuxt": "Nuxt",
    "@angular/core": "Angular",
    "svelte": "Svelte",
    "express": "Express",
    "@nestjs/core": "NestJS",
    "vite": "Vite",
    "tailwindcss": "Tailwind CSS",
    "laravel/framework": "Laravel",
    "spring-boot-starter": "Spring Boot",
    "spring-boot-starter-web": "Spring Boot",
    "spring-boot": "Spring Boot",
    "pytest": "pytest",
    "jest": "Jest",
    "vitest": "Vitest",
    "playwright": "Playwright",
    "@playwright/test": "Playwright",
    "mocha": "Mocha",
}
TEST_FRAMEWORKS = {"pytest", "Jest", "Vitest", "Playwright", "Mocha"}
CONFIG_TECH = {
    "vite.config": ("vite", "Vite"),
    "vitest.config": ("vitest", "Vitest"),
    "next.config": ("next", "Next.js"),
    "nuxt.config": ("nuxt", "Nuxt"),
    "svelte.config": ("@sveltejs/kit", "SvelteKit"),
}
MARKER = re.compile(r"\b(TODO|FIXME|HACK)\b", re.IGNORECASE)
IDENTIFIER = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def technologies(dependencies: list[Dependency]) -> list[Evidence]:
    found = []
    for dep in dependencies:
        key = dep.name.lower().replace("_", "-")
        if name := FRAMEWORKS.get(key):
            found.append(Evidence(name, dep.path, f"dependency {dep.name}"))
    return sorted(found, key=lambda e: (e.name, e.path, e.detail))


def config_tokens(content: str) -> Iterator[tuple[str, str]]:
    """Tokenize the JS syntax needed for config imports in a single pass."""
    pos = 0
    previous = ""
    regex_failure_end = 0
    while pos < len(content):
        char = content[pos]
        if char.isspace():
            pos += 1
        elif content.startswith("//", pos):
            end = content.find("\n", pos + 2)
            pos = len(content) if end < 0 else end + 1
        elif content.startswith("/*", pos):
            end = content.find("*/", pos + 2)
            pos = len(content) if end < 0 else end + 2
        elif (
            char == "/"
            and pos >= regex_failure_end
            and previous in {"", "=", "(", ":", ",", "!", "return"}
        ):
            # A slash in expression position can start a regex literal.
            end = pos + 1
            in_class = False
            while end < len(content) and content[end] not in "\r\n":
                if content[end] == "\\":
                    end += 2
                    continue
                if content[end] == "[":
                    in_class = True
                elif content[end] == "]":
                    in_class = False
                elif content[end] == "/" and not in_class:
                    break
                end += 1
            if end < len(content) and content[end] == "/":
                pos = end + 1
                while pos < len(content) and content[pos].isalpha():
                    pos += 1
                previous = "literal"
                yield "literal", "regex"
            else:
                # Do not rescan this unterminated line for every subsequent slash.
                regex_failure_end = end
                pos += 1
                previous = char
                yield "symbol", char
        elif char in "\"'`":
            start = pos + 1
            pos = start
            while pos < len(content) and content[pos] != char:
                pos += 2 if content[pos] == "\\" else 1
            # Template literals are skipped, including their contents.
            if char != "`" and pos < len(content):
                yield "string", content[start:pos]
            pos += 1
            previous = "literal"
        elif char.isalnum() or char in "_$":
            start = pos
            pos += 1
            while pos < len(content) and (content[pos].isalnum() or content[pos] in "_$"):
                pos += 1
            previous = content[start:pos]
            yield "word", previous
        else:
            yield "symbol", char
            previous = char
            pos += 1


def config_technology(path: str, content: str) -> list[Evidence]:
    name = PurePosixPath(path).name
    for prefix, (package, label) in CONFIG_TECH.items():
        if not name.startswith(prefix + "."):
            continue
        previous: list[tuple[str, str]] = []
        importing = False
        for kind, value in config_tokens(content):
            if kind == "word" and value == "import":
                importing = True
            elif kind == "string":
                specifier = bool(
                    previous and previous[-1] in {("word", "import"), ("word", "from")}
                )
                if value == package and (
                    importing
                    and specifier
                    or previous[-3:] == [("symbol", "="), ("word", "require"), ("symbol", "(")]
                ):
                    return [Evidence(label, path, f"configuration imports {package}")]
                if specifier:
                    importing = False
            elif (kind, value) in {
                ("symbol", ";"),
                ("symbol", "="),
                ("word", "const"),
                ("word", "let"),
                ("word", "var"),
                ("word", "export"),
            }:
                importing = False
            previous.append((kind, value))
            if len(previous) > 3:
                previous.pop(0)
    return []


def test_indicators(path: str) -> list[Evidence]:
    p = PurePosixPath(path)
    if language(path) is None:
        return []
    name = p.name.lower()
    found = []
    if any(
        part.lower() in {"test", "tests", "__tests__", "spec", "specs"} for part in p.parts[:-1]
    ):
        found.append(Evidence("test directory", path, "file under a conventional test directory"))
    if name.startswith("test_") or name.endswith(
        (
            "_test.py",
            "_test.go",
            ".test.js",
            ".test.ts",
            ".test.jsx",
            ".test.tsx",
            ".spec.js",
            ".spec.ts",
            ".spec.jsx",
            ".spec.tsx",
        )
    ):
        found.append(Evidence("test file", path, "conventional test filename"))
    return found


def entry_candidates(path: str, content: str, tree: ast.Module | None) -> list[Evidence]:
    name = PurePosixPath(path).name
    found = []
    if name in {
        "__main__.py",
        "main.py",
        "app.py",
        "manage.py",
        "server.js",
        "index.js",
        "server.ts",
        "main.ts",
        "main.go",
        "main.rs",
        "main.c",
        "main.cpp",
    }:
        found.append(Evidence("candidate", path, "conventional filename"))
    if tree:
        for node in tree.body:
            if (
                isinstance(node, ast.If)
                and isinstance(node.test, ast.Compare)
                and isinstance(node.test.left, ast.Name)
                and node.test.left.id == "__name__"
                and len(node.test.ops) == 1
                and isinstance(node.test.ops[0], ast.Eq)
                and len(node.test.comparators) == 1
                and isinstance(node.test.comparators[0], ast.Constant)
                and node.test.comparators[0].value == "__main__"
            ):
                detail = f"Python main guard at line {node.lineno}"
                if found:
                    found[0].detail += f", {detail}"
                else:
                    found.append(Evidence("candidate", path, detail))
                break
    if name == "pyproject.toml":
        obj = tomllib.loads(content)
        scripts = obj.get("project", {}).get("scripts", {})
        for key, target in scripts.items():
            if IDENTIFIER.fullmatch(key) and isinstance(target, str) and target.strip():
                found.append(Evidence("candidate", path, f"project script {key}"))
    elif name == "package.json":
        scripts = json.loads(content).get("scripts", {})
        if isinstance(scripts, dict):
            for key in ("start", "dev", "serve"):
                if isinstance(scripts.get(key), str) and scripts[key].strip():
                    found.append(Evidence("candidate", path, f"package script {key}"))
    return found


def comment_findings(path: str, content: str) -> list[Finding]:
    if path.lower().endswith((".py", ".pyi")):
        try:
            comments = [
                (t.start[0], t.string)
                for t in tokenize.generate_tokens(io.StringIO(content).readline)
                if t.type == tokenize.COMMENT
            ]
        except (tokenize.TokenError, IndentationError, SyntaxError):
            return []
    else:
        comments = _other_comments(path, content)
    return [
        Finding(match.group(1).upper(), path, line, "comment marker")
        for line, comment in comments
        for match in MARKER.finditer(comment)
    ]


def _other_comments(path: str, content: str) -> list[tuple[int, str]]:
    """Recognize common comment delimiters while ignoring single-line quoted strings."""
    lang = language(path)
    if lang in {"Shell", "PowerShell", "Ruby"}:
        line_markers, blocks = ("#",), ()
    elif lang == "SQL":
        line_markers, blocks = ("--",), (("/*", "*/"),)
    elif lang == "HTML":
        line_markers, blocks = (), (("<!--", "-->"),)
    elif lang in {"CSS", "SCSS"}:
        line_markers, blocks = ("//",), (("/*", "*/"),)
    else:
        line_markers, blocks = ("//",), (("/*", "*/"),)
        if lang == "PHP":
            line_markers += ("#",)
    comments = []
    end = None
    for number, line in enumerate(content.splitlines(), 1):
        i = 0
        while i < len(line):
            if end:
                stop = line.find(end, i)
                comments.append((number, line[i : stop if stop >= 0 else len(line)]))
                if stop < 0:
                    break
                i, end = stop + len(end), None
                continue
            if line[i] in "\"'\x60":
                quote = line[i]
                i += 1
                while i < len(line):
                    if line[i] == "\\":
                        i += 2
                    elif line[i] == quote:
                        i += 1
                        break
                    else:
                        i += 1
                continue
            if any(line.startswith(marker, i) for marker in line_markers):
                comments.append((number, line[i:]))
                break
            block = next((pair for pair in blocks if line.startswith(pair[0], i)), None)
            if block:
                i += len(block[0])
                end = block[1]
            else:
                i += 1
    return comments
