# 003 – Architecture and tech stack

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Sonnet 5.5)
- **Story / spec:** none (architecture, prepares story 0)
- **Commit / MR:** not committed yet
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> New project step: fill out the architecture more and what tech should be used, like uv, ffmpeg and the other parts.

## Context given
`docs/projekt-briefing.md`, `docs/architektur.md` (template), `requirements.md` section 4.2.

## Result
`docs/architektur.md` filled: Mermaid component sketch, data flow, layer table with forbidden dependencies, target file structure, tech-stack table (language, uv, just, Typer, numpy, PyAV + bundled ffmpeg, H.264, reedsolo, msgspec, test/lint/type/architecture tools, CI, security tools) with rationale and alternatives, planned commands, cross-cutting rules, open points, decision log. `AGENTS.md` commands section updated.

## Decision
Adopted as a draft. The decision-log rows are agent **proposals** based on the first attempt and still need the team's confirmation. Package versions were deliberately not pinned or verified yet (do when creating `pyproject.toml`). Open: persistent-data criterion; ffmpeg/x264 licence.

## Agent mistakes or rejected proposals
None yet. Reminder: at least one decision against an agent proposal must be visible later; the team should actively challenge rows in the decision log.

## Reflection
Reusing decisions from the discarded attempt is efficient but risks accepting them uncritically; hence they are marked as proposals.

## Files changed
`docs/architektur.md`, `AGENTS.md`, `project-course/README.md`, `project-course/entries/003-architektur-und-stack.md`.
