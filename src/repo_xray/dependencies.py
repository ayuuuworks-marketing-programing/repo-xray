"""Extract dependency names only. Manifest values and commands may contain credentials."""

import configparser
import json
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import PurePosixPath

from repo_xray.models import Dependency

MANIFESTS = {
    "requirements.txt",
    "pyproject.toml",
    "Pipfile",
    "setup.cfg",
    "package.json",
    "Cargo.toml",
    "go.mod",
    "composer.json",
    "pom.xml",
}
UNSUPPORTED = {
    "poetry.lock",
    "Pipfile.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "Cargo.lock",
    "go.sum",
    "build.gradle",
    "build.gradle.kts",
    "Gemfile",
    "Gemfile.lock",
}
NAME = re.compile(r"^(?:@[a-zA-Z0-9_.-]+/)?[a-zA-Z0-9][a-zA-Z0-9_.-]*")


def dependency_name(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if value.startswith(("-", ".", "/", "http:", "https:", "git+")):
        return None
    match = NAME.match(value)
    return match.group() if match else None


def parse_manifest(path: str, content: str) -> list[Dependency]:
    name = PurePosixPath(path).name
    pairs: list[tuple[object, str]] = []

    def add(values: object, kind: str) -> None:
        if isinstance(values, dict):
            pairs.extend((key, kind) for key in values)
        elif isinstance(values, list):
            pairs.extend((value, kind) for value in values)

    if name == "requirements.txt":
        for line in content.splitlines():
            line = line.strip()
            if line and not line.startswith(("#", "-")):
                pairs.append((line, "production"))
    elif name in {"package.json", "composer.json"}:
        obj = json.loads(content)
        if not isinstance(obj, dict):
            raise ValueError("invalid manifest")
        if name == "package.json" and any(
            key in obj and not isinstance(obj[key], dict)
            for key in (
                "dependencies",
                "devDependencies",
                "peerDependencies",
                "optionalDependencies",
                "scripts",
            )
        ):
            raise ValueError("invalid package section")
        for key, kind in (
            ("dependencies", "production"),
            ("devDependencies", "development"),
            ("peerDependencies", "peer"),
            ("optionalDependencies", "optional"),
        ):
            add(obj.get(key), kind)
        if name == "composer.json":
            result = []
            for section, kind in (("require", "production"), ("require-dev", "development")):
                values = obj.get(section, {})
                if isinstance(values, dict):
                    result.extend(
                        Dependency(key, kind, path)
                        for key in sorted(values)
                        if re.fullmatch(r"[a-z0-9_.-]+/[a-z0-9_.-]+", key)
                    )
            return result
    elif name == "pom.xml":
        root = ET.fromstring(content)
        for element in root.iter():
            if element.tag.rsplit("}", 1)[-1] == "dependency":
                children = {child.tag.rsplit("}", 1)[-1]: child.text for child in element}
                pairs.append(
                    (
                        children.get("artifactId"),
                        "development" if children.get("scope") == "test" else "production",
                    )
                )
    elif name in {"pyproject.toml", "Pipfile", "Cargo.toml"}:
        obj = tomllib.loads(content)
        if name == "pyproject.toml":
            project = obj.get("project", {})
            scripts = project.get("scripts", {})
            if not isinstance(scripts, dict) or not all(
                isinstance(target, str) and target.strip() for target in scripts.values()
            ):
                raise ValueError("invalid project scripts")
            add(project.get("dependencies"), "production")
            for group in project.get("optional-dependencies", {}).values():
                add(group, "optional")
            for group in obj.get("dependency-groups", {}).values():
                add(group, "development")
            poetry = obj.get("tool", {}).get("poetry", {})
            poetry_deps = poetry.get("dependencies", {})
            if isinstance(poetry_deps, dict):
                add(
                    {key: value for key, value in poetry_deps.items() if key.lower() != "python"},
                    "production",
                )
            add(poetry.get("dev-dependencies"), "development")
            for group in poetry.get("group", {}).values():
                add(group.get("dependencies"), "development")
        elif name == "Pipfile":
            add(obj.get("packages"), "production")
            add(obj.get("dev-packages"), "development")
        else:
            for section, kind in (
                ("dependencies", "production"),
                ("dev-dependencies", "development"),
                ("build-dependencies", "build"),
            ):
                add(obj.get(section), kind)
    elif name == "setup.cfg":
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read_string(content)
        add(cfg.get("options", "install_requires", fallback="").splitlines(), "production")
        if cfg.has_section("options.extras_require"):
            for _, value in cfg.items("options.extras_require"):
                add(value.splitlines(), "optional")
    elif name == "go.mod":
        in_block = False
        for line in content.splitlines():
            line = line.split("//", 1)[0].strip()
            if line == "require (":
                in_block = True
            elif in_block and line == ")":
                in_block = False
            elif line.startswith("require "):
                parts = line.split()
                if len(parts) >= 3:
                    pairs.append((parts[1], "production"))
            elif in_block and line:
                pairs.append((line.split()[0], "production"))
        # Go module paths contain slashes, unlike Python package names.
        return _go_dependencies(pairs, path)
    unique = {(n, kind) for value, kind in pairs if (n := dependency_name(value))}
    return [Dependency(n, kind, path) for n, kind in sorted(unique)]


def _go_dependencies(pairs: list[tuple[object, str]], path: str) -> list[Dependency]:
    names = {n for n, _ in pairs if isinstance(n, str) and re.fullmatch(r"[A-Za-z0-9._~/-]+", n)}
    return [Dependency(n, "production", path) for n in sorted(names)]
