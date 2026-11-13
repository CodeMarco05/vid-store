# 015 – Carrier film (`--carrier`)

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Story 10; `docs/specs/07-traegerfilm.md` (draft, implemented); changes Spec 05 (flag byte)
- **Commit / MR:** – (not committed yet)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Now please also implement the transcoding with a carrier video. The technical details are: [a full technical description of the format: pipeline, video layout, frame header, bootstrap struct `"VST1"`, capacity, FEC, bits to cells, carrier mode, video I/O, decoder state machine with resolution search, integrity rules, presets]

Agent follow-up questions (answered by Marco):
- The description differs from our implemented byte format (type numbers, `VST1` bootstrap, equal-size FEC blocks, `veryfast`, stripping names). **Answer: carrier only, keep our format.**
- The description also contains the resolution search (Story 8). **Answer: later, as a separate step.**

## Context given
The pasted description, Specs 01–06, briefing §4 (carrier), current code.

## Result
- Spec 07 first (with a table of deliberate deviations from the description), then tests (red), then code.
- `Profile.carrier` (gray forbidden), `check_strength` 8–120 (default 32), `capacity.symbol_count` (cell pairs), BOOT flag byte (bit 0 = carrier; format stays 13 bytes / version 1).
- `codec/carrier.py`: `render_carrier` / `read_carrier` (pair difference, no film needed to read). `codec/stream.py`: every META/DATA copy on the next film frame; BOOT stays plain.
- `video/carrier.py`: endless film source (cover + centre crop, timestamp mapping with exact fractions, loop).
- CLI: `--carrier FILM`, `--strength`, `info --carrier`; output never the film (also with `--force`, also as `.part`); `--strength` without `--carrier` is an error.
- 454 fast + 4 slow tests green; ruff, mypy strict, 3 import contracts. Visual check: a gradient "film" stays clearly visible under the data.

## Decision
Adopted. Two team decisions against the full agent-provided scope were asked for and taken by Marco (keep format; resolution search later). Agent decisions C1–C6 listed in Spec 07.

## Agent mistakes or rejected proposals
- Tests written before the code had two own errors, fixed before any code existed: a useless helper and a too weak BOOT test; a wrong expectation for looping at 5 fps (0.6 s is 0.1 s into the second pass, i.e. film frame 1, not 0).
- First version of the film loop used a fake "end marker" frame (time −1); rewritten into a clearer form before the check (same tests).
- `app.py` first called the port in two different ways depending on the carrier; replaced by one call.
- mypy strict: `Profile(**dict[str, int])` no longer type-checks with a bool field. Source fixed by writing the overrides out; **one existing test file (`test_profiles.py`) got a typing-only change** (`dict[str, Any]`), behaviour unchanged. The CLI fake got the new port parameter. One existing test in `test_records.py` changed because Spec 05 changed (reserved byte → flag byte).
- **Mutation probe:** the backup step copied `codec/carrier.py` and `video/carrier.py` to the same name, so the restore check compared the wrong files and looked like damage; nothing was damaged (each mutation restores its own file), backups redone with unique names. Same kind of mistake as in entry 004 (README backup mix-up). One pattern was not unique (also in the docstring) and stopped the script.
- Probe result (18 mutations): 15 caught, 3 survived and showed real gaps: exact pair difference `2 · strength`, edge artefacts pulling each cell the opposite way (the earlier test damaged both cells the same way), temporary `.part` = carrier film. Three tests added; all caught afterwards.

## Reflection
Asking before implementing the pasted description avoided a silent rewrite of five specs; the deviations are now explicit. Limits: only synthetic films and our own H.264 CRF 18; a real film with motion and a platform re-encode (Story 6) may need a higher strength. The checkerboard border is visually prominent – a design question for the team.

## Files changed
`src/vidstore/domain/{profiles,capacity,records}.py`, `src/vidstore/codec/{grid,stream,carrier}.py`, `src/vidstore/video/carrier.py` (new), `src/vidstore/cli/{app,pipeline,transcoder}.py`, `tests/domain/test_carrier_domain.py` (new), `tests/domain/{test_records,test_profiles}.py`, `tests/codec/test_carrier.py` (new), `tests/video/test_carrier_frames.py` (new), `tests/cli/test_cli_carrier.py` (new), `tests/cli/{test_cli,test_transcoder}.py`, `docs/specs/{05-strom,07-traegerfilm}.md`, `docs/{backlog,architektur,steckbrief,tagebuch}.md`, `README.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
