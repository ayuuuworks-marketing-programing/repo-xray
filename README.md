# REPO-XRAY

**See through your codebase.**

[![Release checks](https://github.com/ayuuuworks-marketing-programing/repo-xray/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ayuuuworks-marketing-programing/repo-xray/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/ayuuuworks-marketing-programing/repo-xray)](https://github.com/ayuuuworks-marketing-programing/repo-xray/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

REPO-XRAY is a read-only codebase intelligence CLI for exploring unfamiliar
repositories. It brings file structure, declared dependencies, likely entry points
and health indicators into one terminal view or portable report.

## Features

- Count recognized source files by language and show their share.
- Identify technologies from declared dependencies and selected configuration imports.
- Explore directories, important files and conventional project roles.
- Inspect dependency names and production, development or other declared categories.
- Find entry-point candidates, test indicators, empty and large files, and comment markers.
- Inspect static local Python imports and potential cyclic groups.
- Export versioned JSON or Markdown with evidence, skipped paths and coverage.

## Quick Start

Install Python 3.12 or newer and pipx, then install the CLI:

```sh
pipx install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git"
repo-xray .
```

To install a locally built wheel:

```sh
pipx install path/to/repo_xray-0.1.2-py3-none-any.whl
```

If the command is unavailable after installation, run `pipx ensurepath` and
restart your terminal. The scanner works offline after installation. It requires
no account, API key, database or server.

The GitHub install command uses the default branch. To install the released
0.1.2 version explicitly, use the tag:

```sh
pipx install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git@v0.1.2"
```

### Windows launcher fallback

If Windows Application Control blocks the generated `repo-xray.exe` launcher,
use the Python module from the environment where REPO-XRAY is installed.
For a regular virtual environment, activate it and run
`python -P -m repo_xray .`. For a default pipx installation, use PowerShell:

```powershell
$venvs = pipx environment --value PIPX_LOCAL_VENVS
& "$venvs\repo-xray\Scripts\python.exe" -P -m repo_xray .
```

The `-P` flag prevents the current directory from shadowing the installed module.
Keep untrusted directories out of `PYTHONPATH` as well.

If organizational policy also blocks the interpreter, contact your administrator.

## Installation

Python 3.12 or newer is required. Install directly from the repository:

```sh
python -P -m pip install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git"
```

For an isolated command-line installation:

```sh
pipx install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git"
```

For development, clone the repository, create and activate a virtual environment,
then run `python -P -m pip install -e ".[dev]"`.

## Usage

```sh
repo-xray .
repo-xray scan path/to/project
repo-xray tree path/to/project
repo-xray stats path/to/project
repo-xray report path/to/project --format json
repo-xray path/to/project --json
repo-xray report path/to/project --format markdown --output report.md
repo-xray report path/to/project --format json --output report.json
repo-xray --version
repo-xray --help
```

With no arguments, `repo-xray` scans the current directory. A bare path is shorthand
for `scan PATH`. Use `--exclude 'pattern'` for additional gitignore-style
exclusions, `--depth 2` to limit traversal, and `--max-file-bytes 1048576` to
bound reads. Depth 0 scans root files and records immediate directories.
Use `--no-gitignore` to disable local ignore files. Report output files must be new;
existing files are never overwritten.

Terminal test indicators are grouped by kind and directory. Use `--json` for
the full per-file evidence. Terminal output uses ASCII, with non-ASCII path
characters escaped.

### Example view

The following is an abbreviated example of the terminal layout. Values depend on
the repository being scanned.

```text
REPO-XRAY  v0.1.2
repo-xray  |  See through your codebase.

Languages
+---------------------------+
| Language | Files | Share  |
|----------+-------+--------|
| Python   | 9     | 100.0% |
+---------------------------+

Technologies
+-------------------------------------------------+
| Technology | Manifest       | Evidence          |
|------------+----------------+-------------------|
| pytest     | pyproject.toml | dependency pytest |
+-------------------------------------------------+
```

This excerpt was captured with `repo-xray . --depth 1` in this repository.

## Agent Skills

Developers use Repo-Xray directly as a CLI. AI agents use the same CLI through
the [Agent Skill](.agents/skills/repo-xray/SKILL.md). The identical
[Claude Code copy](.claude/skills/repo-xray/SKILL.md) is also included.
See [installation and invocation instructions](docs/agent-skill.md) for
Codex, Antigravity and Claude Code.

## Supported languages

Python, JavaScript, TypeScript, Java, C, C++, C#, Go, Rust, Ruby, PHP, Swift,
Kotlin, Dart, HTML, CSS, SCSS, SQL, Shell, PowerShell, Vue and Svelte.
Counts use file extensions and include recognized files that exceed the read limit.

## Supported manifests

`requirements.txt`, `pyproject.toml`, `Pipfile`, `setup.cfg`, `package.json`,
`Cargo.toml`, `go.mod`, `composer.json` and Maven `pom.xml` are parsed for
dependency names. Common lockfiles and some other build formats are reported as
unsupported. Version constraints, URLs and script commands are omitted.
Nested dependency tables and ecosystem-specific features may be incomplete.

## Security and privacy

Scanning reads local files only. It does not execute project code, install
dependencies, contact network services or modify the scanned repository. Directory
links and Windows reparse points are skipped. Common generated directories and
sensitive filenames are excluded, and file reads are size bounded. Local
`.gitignore` files are respected where practical. Explicit `--output` creates a new
file at the requested destination. Reports contain relative paths and dependency
names, which may themselves be sensitive. Review reports before sharing.

Python source encoding declarations are respected. Other text files are read
as UTF-8. On systems supporting descriptor-relative access, traversal opens
directory components without following links.

Git is optional. When Git is available, the scanner reads the local HEAD
reference when possible. It never runs Git commands or contacts remotes. Missing
Git, unsupported worktrees and unreadable references are reported as `Not checked`.
The HEAD reference is not a verification of the commit object or full history.

The scanner checks paths before access. A repository being modified concurrently
can still produce inconsistent results. Avoid scanning hostile, actively changing
directories where filesystem race protection is required.

## Architecture

The package lives in `src/repo_xray`. Traversal builds a bounded inventory,
detectors inspect eligible files, and the scanner combines findings into a
structured result. Terminal and report renderers consume that result. Tests use
temporary repositories and exercise the CLI, parsing and safety behavior.

## Known limitations

- Framework detections use declarations and selected config imports. Transitive
  dependencies are not resolved.
- Entry points, test discovery and directory roles are convention-based indicators.
  Tests are never run by the scanner.
- Python imports are static. Dynamic imports, custom import paths and runtime
  conditions are not resolved. Cyclic groups may include type-checking imports.
- Circular-import status is `Not checked` when no unambiguous Python modules
  were available for analysis.
- Non-Python comment detection uses line-based heuristics. Python comments use
  tokenization.
- Pruned directories are not enumerated. Coverage counts encountered regular
  files, including excluded files at visited levels. Skipped paths also include
  directories and links, which are counted separately from files.
- A large file exceeds 512 KiB. A large directory contains at least 100 direct
  inventoried files. A missing README is a documentation indicator.

## Development and testing

```sh
python -P -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m build
# With pipx installed, exercise the wheel in fresh environments
python scripts/smoke_wheel.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidance and
[CHANGELOG.md](CHANGELOG.md) for release notes. The project is distributed under
the [MIT license](LICENSE).
