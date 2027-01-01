# Changelog

## 0.1.2

- Add portable Agent Skills for Codex, Antigravity and Claude Code.
- Document agent workflows, improve README discovery and package metadata, and use
  Python safe-path mode for module fallbacks.

- Harden descriptor-relative traversal on supported systems and bound nonblocking file opens.
- Correct package import cycles, manifest validation and test-file classification.
- Recognize multiline and CommonJS configuration imports with bounded scanning.
- Honor Python source encoding declarations and escape Markdown table content.
- Preserve long paths and progress-bar width in terminal reports.
- Render terminal output using ASCII, including on non-UTF-8 consoles.
- Combine entry-point evidence for the same Python file.
- Group test indicators in the terminal while preserving full JSON detail.

## 0.1.1

- Report circular-import status explicitly in terminal and structured reports.
- Read local Git HEAD references when available and report unavailable history as not checked.
- Require symlink tests and wheel and pipx smoke checks in cross-platform CI.
- Document the Windows launcher fallback and local-only runtime behavior.

## 0.1.0

- Add read-only repository scanning, language and technology detection.
- Add manifest parsing, entry-point and test discovery, health indicators and Python import analysis.
- Add Rich terminal views and versioned JSON and Markdown reports.
