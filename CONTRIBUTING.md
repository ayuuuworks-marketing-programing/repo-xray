# Contributing

Use Python 3.12 or newer. Create a virtual environment and install the development extras.

```sh
python -m venv .venv
# Activate .venv for your shell
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

Add tests using temporary repositories for new detectors and safety changes. Findings
should cite the file or line that supports them and avoid including source excerpts,
credentials or command values. Preserve read-only traversal and bounded file reads.

Open an issue or pull request on the repository linked in the README. Include a
minimal, sanitized example when reporting a bug.
