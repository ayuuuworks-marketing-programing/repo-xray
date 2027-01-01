# REPO-XRAY

**See through your codebase.**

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

## Installation

Python 3.12 or newer is required. Install directly from the repository:

```sh
python -m pip install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git"
```

For an isolated command-line installation:

```sh
pipx install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git"
```

For development, clone the repository, create and activate a virtual environment,
then run `python -m pip install -e ".[dev]"`.

## Quick start

```sh
repo-xray .
repo-xray scan path/to/project
repo-xray tree path/to/project
repo-xray stats path/to/project
repo-xray report path/to/project --format json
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

### Example view

The following is an abbreviated example of the terminal layout. Values depend on
the repository being scanned.

```text
REPO-XRAY  v0.1.0
my-project  ·  See through your codebase.

Languages
  Language     Files   Share
  Python           8   80.0%
  TypeScript       2   20.0%

Technologies
  Technology   Manifest         Evidence
  FastAPI      pyproject.toml   dependency fastapi
```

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
- Non-Python comment detection uses line-based heuristics. Python comments use
  tokenization.
- Pruned directories are not enumerated. Coverage counts encountered regular
  files, including excluded files at visited levels. Skipped paths also include
  directories and links, which are counted separately from files.
- A large file exceeds 512 KiB. A large directory contains at least 100 direct
  inventoried files. A missing README is a documentation indicator.

## Development and testing

```sh
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m build
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidance and
[CHANGELOG.md](CHANGELOG.md) for release notes. The project is distributed under
the [MIT license](LICENSE).
