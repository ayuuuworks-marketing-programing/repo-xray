# Repo-Xray Agent Skill

This open [Agent Skills](https://agentskills.io/specification)-compatible skill
teaches agents to use the original Repo-Xray CLI on local repositories. Install
Python 3.12 or newer and Repo-Xray first.

```sh
pipx install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git"
repo-xray --version
```

Alternatively, install into an activated Python environment with
`python -m pip install "git+https://github.com/ayuuuworks-marketing-programing/repo-xray.git"`.
The [README](../README.md#windows-launcher-fallback) explains the Windows
launcher fallback. Installation needs network access and Git. Scanning works
offline after installation.

## Project locations

| Client | Project skill path | Invocation |
| --- | --- | --- |
| Codex | `.agents/skills/repo-xray/SKILL.md` | `$repo-xray` or ask naturally |
| Antigravity | `.agents/skills/repo-xray/SKILL.md` | `/repo-xray` or ask naturally |
| Claude Code | `.claude/skills/repo-xray/SKILL.md` | `/repo-xray` or ask naturally |

The two copies are identical. Other Agent Skills-compatible clients may use the
same format, but their discovery paths and shell access can differ. Consult the
client's documentation for loading skills.

## Copy to another project

From this repository's root, replace `path/to/other-project` with the destination
project path. Choose the command for your client. The destination skill directory
must not already exist, so existing files are preserved.

```sh
python -c "import shutil; shutil.copytree('.agents/skills/repo-xray', 'path/to/other-project/.agents/skills/repo-xray')"
python -c "import shutil; shutil.copytree('.claude/skills/repo-xray', 'path/to/other-project/.claude/skills/repo-xray')"
```

Open the destination project in the client and invoke the skill as shown above.
For example, ask “Use Repo-Xray to map this codebase before we start refactoring.”
The agent needs local shell access to run the CLI. Without it, provide a report
generated with `repo-xray report path/to/project --format json`.

The skill summarizes evidence and limitations. Review reports for sensitive
paths and dependency names before sharing them. Repo-Xray does not execute
project tests or scan for vulnerabilities or secrets.
