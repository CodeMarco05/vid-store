# 001 – Project setup: agent files, docs skeleton, project-course

- **Date:** 2026-11-13
- **Author:** Marco (with Claude Code, Sonnet 5.5)
- **Story / spec:** none (formalities)
- **Commit / MR:** not committed yet (user decides when)
- **Model / mode:** Claude Sonnet 5.5, agent mode in Claude Code

## Prompt(s)
> There is a requirements.md with context. Don't commit anything. Read the requirements and create agent files for code structure and what's important. Also document prompts and what happened: create a `project-course` folder where we document after each addition. Fill CLAUDE.md with what we should build and what should happen; skip the project idea (comes later). Create all parts for the formalities, including the Tagebuch.

## Context given
`requirements.md`, repo state (only README + requirements, one initial commit).

## Result
Created: `CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md`, `docs/{steckbrief,backlog,architektur,tagebuch}.md`, `docs/specs/_template.md`, `docs/adr/`, `project-course/` (README, entry template, this entry), empty `src/` and `tests/`. All project-specific parts are placeholders (idea, names, stack).

## Decision
Adopted as a baseline. Open: project idea, team names, stack, build/test command, README rewrite (current README is the GitLab default), CI file. Not done on purpose: committing; README rewrite (needs stack).

## Agent mistakes or rejected proposals
None yet.

## Reflection
Instruction files only steer softly; hard rules (no test edits, no weakened checks) need automatic checks once a stack exists.

## Files changed
See Result.
