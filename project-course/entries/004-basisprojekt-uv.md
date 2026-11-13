# 004 – Base project with uv, hello world, tests, justfile

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Sonnet 5.5)
- **Story / spec:** Story 0 (walking skeleton), first part – no spec yet
- **Commit / MR:** not committed yet
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> Set up the base project with uv and run a simple hello world with tests. Also add a simple justfile for the project.

## Context given
`docs/architektur.md` (stack, layers, planned commands), `docs/projekt-briefing.md`.

## Result
- `uv init --package` (src layout, `uv_build`), Python 3.13, `uv.lock`.
- Dependencies: `typer`; dev: `pytest`, `ruff`, `mypy`, `import-linter` (latest versions resolved by uv, only these added).
- Layers `domain/ codec/ video/ cli/` created; hello world: pure `domain/greeting.py` (blank name -> "world", whitespace trimmed), Typer command `vidstore hello [NAME]` in `cli/app.py`, `python -m vidstore`.
- 8 tests (domain + CLI) green. import-linter contracts from the architecture are active and kept.
- `justfile`: `setup run test test-all lint fmt types arch check`; `just check` = lint + types + arch + fast tests, all green.
- README rewritten (was GitLab default) with commands and Definition of Done. `.gitignore` extended for Python/tool caches.

## Decision
Adopted. Not done yet (rest of story 0): real encode/decode round trip, `.gitlab-ci.yml` (should call `just check`). PyAV, numpy, reedsolo, msgspec deliberately not added yet – only when a story needs them (principle: nothing without a reason). Checks pass, but `hello` is a placeholder and will be removed or replaced by the first real story.

## Agent mistakes or rejected proposals
None. Verified by running `just check` (lint, types, architecture, tests) rather than assuming.

## Reflection
Rules in `pyproject.toml` (strict mypy, import-linter) turn the architecture from soft instructions into hard checks, as the course asks.

## Files changed
`pyproject.toml`, `uv.lock`, `.python-version`, `justfile`, `README.md`, `.gitignore`, `AGENTS.md`, `docs/architektur.md`, `src/vidstore/**`, `tests/**`, `project-course/**`.
