# 012 – Stream: spec draft (BOOT, META, DATA)

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Stories 0, 3, 4, 7; `docs/specs/05-strom.md` (draft)
- **Commit / MR:** – (not committed yet)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)

> Next sub-step: the stream layer `codec/stream.py`. Follow the full process from AGENTS.md (spec → red tests → code → `just check` → mutation probe → update checklist).
>
> Scope:
> - Write Spec 05 (`docs/specs/05-stream.md`) as a draft first and show it to me before writing any tests. List the open decisions and mark which ones you made yourself.
> - Encode side: BOOT frames ×4 with a fixed layout (bw, cell 16, nsym 32) that carry the profile, a META message (msgspec: file name, size, sha256), then DATA frames, each repeated `profile.repeat` times.
> - Decode side: takes a sequence of frame images (in memory). It detects BOOT and reads the profile, tolerates duplicates and repeats, reports missing chunks with their indices, and checks size and sha256 at the end.
> - Use the existing modules (chunking, header, fec, grid, capacity). Don't change their behaviour without telling me first.
> - No video and no PyAV in this step. Tests only use numpy arrays.
> - Stay small: if the spec gets big, propose splitting it into 5a/5b.
>
> Stop after the spec and wait for my OK. Don't commit.

## Context given
`AGENTS.md`/`CLAUDE.md`, briefing §4 (stream format, lessons from the first attempt), Specs 01–04, `domain/{header,fec,capacity,profiles,chunking}.py`, `codec/grid.py`.

## Result
- Spec 05 as a draft only; no tests, no code (as asked). File named `05-strom.md` (German, like the other specs) instead of `05-stream.md` from the prompt.
- Agent proposes a split: 05a records (`domain/records.py`: BOOT record as a fixed 13-byte struct, META via msgspec, name validation) and 05b stream (`codec/stream.py`: `encode_frames`, `decode_frames`).
- 7 rules, 11 acceptance criteria, edge cases. Security rule added: the stored file name is validated (no path parts, length limit) before anything is written.
- 8 agent decisions listed with alternatives (E1–E8) for Carlo to accept or reject. One small domain change announced: new error class `StreamError`.

## Decision
Open – waiting for Carlo's review of E1–E8. Whatever Carlo decides differently from the agent is recorded here and in the diary (not filled in in advance).

## Agent mistakes or rejected proposals
- The prompt (written by the agent) said `05-stream.md`; the spec naming convention in this repo is German, so the agent deviated and says so here.

## Reflection
Having the agent write its own next prompt is fast, but the prompt then carries the agent's assumptions (BOOT layout, msgspec, 4 copies). The spec therefore lists them as open choices with alternatives, so the review is a real decision and not a rubber stamp.

## Files changed
`docs/specs/05-strom.md` (new), `docs/backlog.md`, `project-course/README.md`, this entry.
