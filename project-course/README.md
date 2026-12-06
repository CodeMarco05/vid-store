# project-course

Our running record of what happened in this project: what we asked the AI, what came back, what we decided. This is the raw material for `docs/tagebuch.md` (graded diary) and the AI reflection (Teil 2).

## Rules
- **One entry per addition/step**, written right after it, never retroactively polished. File: `entries/NNN-<kurzname>.md` (copy `entries/_template.md`).
- Add a line to the index below for every entry.
- Record prompts (shortened is fine, but the real intent), model, mode, outcome, and our decision incl. why.
- Note rejected/adjusted agent proposals and agent mistakes explicitly – they count positively.
- Commit hash/MR link is filled in after the user commits (we do not commit until told).
- Author per entry. Reflection notes about limits/risks of our own project go in the "Reflection" field.
- Important entries get distilled into `docs/tagebuch.md`; architecture decisions into `docs/architektur.md`.

## Index
| Nr | Date | Title | Author | Commit |
|---|---|---|---|---|
| 001 | 2026-11-13 | Project setup: agent files, docs skeleton, project-course | Marco (with Claude) | – |
| 002 | 2026-11-13 | Briefing from discarded first attempt (`docs/projekt-briefing.md`) | Marco (with Claude) | – |
| 003 | 2026-11-13 | Architecture and tech stack filled out | Carlo (with Claude) | – |
| 004 | 2026-11-13 | Base project with uv, hello world, tests, justfile | Carlo (with Claude) | – |
| 005 | 2026-11-13 | Setup check against the video plan, dependencies added | Carlo (with Claude) | – |
| 006 | 2026-11-13 | Chunking and message framing (spec draft, tests, code) | Marco (with Claude) | – |
| 007 | 2026-11-13 | Error correction: decision (Reed-Solomon) and spec 02 | Marco (with Claude) | – |
| 008 | 2026-11-13 | Error correction: implementation and tests | Carlo (with Claude) | – |
| 009 | 2026-11-13 | GitLab CI pipeline on every push | Marco (with Claude) | – |
| 010 | 2026-11-13 | CLI: commands, options, help, output protection | Carlo (with Claude) | – |
| 011 | 2026-11-13 | Raster: bytes <-> pixel cells (codec/grid.py) | Marco (with Claude) | – |
| 012 | 2026-11-13 | Stream: spec draft 05 (BOOT, META, DATA), waiting for review | Carlo (with Claude) | – |
| 013 | 2026-11-13 | Stream: implementation and tests (records + codec/stream.py) | Carlo (with Claude) | – |
| 014 | 2026-11-13 | Video adapter (PyAV) and real encode/decode/verify | Marco (with Claude) | – |
| 015 | 2026-11-13 | Carrier film (`--carrier`): cell pairs on a film | Marco (with Claude) | – |
| 016 | 2026-11-13 | Resolution search and rescaling on decode (Story 8) | Carlo (with Claude) | – |
| 017 | 2026-11-13 | justfile: grouped commands, film transform, showcases | Carlo (with Claude) | – |
| 018 | 2026-11-13 | Web UI (`just serve`): workspace, jobs, typewriter theme | Marco (with Claude) | – |
| 019 | 2026-11-13 | Job progress and remaining-time estimate in the web UI | Marco (with Claude) | – |
| 020 | 2026-11-13 | Container image, compose, manual CI build to the registry, README quickstarts | Carlo (with Claude) | – |
| 021 | 2026-12-05 | Security and stability analysis (measured findings S1–S7) | Marco (with Claude) | – |
| 022 | 2026-12-05 | Hardening S1–S7, one finding at a time with a reviewer agent per step | Marco (with Claude) | – |
| 023 | 2026-12-06 | Experiment: render and read frames in parallel (measured, not adopted yet) | Marco (with Claude) | – |
