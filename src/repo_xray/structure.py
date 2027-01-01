"""Conventional repository roles. These are indicators based on paths."""

from pathlib import PurePosixPath

ROLES = {
    "source": {"src", "app", "lib", "services", "packages", "cmd", "internal"},
    "tests": {"test", "tests", "__tests__", "spec", "specs"},
    "documentation": {"doc", "docs", "documentation"},
    "build/deployment": {"scripts", "deploy", "deployment", "infra", "docker", "k8s", ".github"},
    "configuration": {"config", "configs", ".config"},
}
IMPORTANT = {
    "readme.md",
    "readme.rst",
    "license",
    "license.md",
    "contributing.md",
    "changelog.md",
    "dockerfile",
    "compose.yaml",
    "docker-compose.yml",
    "pyproject.toml",
    "package.json",
    "cargo.toml",
    "go.mod",
    "requirements.txt",
    "setup.cfg",
    "pipfile",
    "pom.xml",
    "composer.json",
    "makefile",
    ".gitignore",
}


def structure_roles(directories: list[str], files: list[str]) -> dict[str, str]:
    roles = {}
    for directory in directories:
        name = PurePosixPath(directory).name.lower()
        for role, names in ROLES.items():
            if name in names:
                roles[directory] = role
                break
    for file in files:
        if PurePosixPath(file).name.lower() in IMPORTANT:
            roles[file] = "important project file"
    return dict(sorted(roles.items()))
