# 011 – Raster: bytes <-> pixel cells

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Story 3, `docs/specs/04-raster.md` (draft)
- **Commit / MR:** see git history
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Now please look into what needs to be done as the next part. Tell me your plan and I give the go or no-go.
> (After the plan:) Okay this sounds reasonable. Start with little parts and we will continue. Don't make huge changes, just subsystems we can test individually.

## Context given
Backlog, architecture, briefing (frame layout of the first attempt), `domain/capacity.py`, `domain/profiles.py`.

## Result
- Plan proposed: real round trip in three small sub-steps (raster, stream, video + pipeline), each its own commit. Go given; only **sub-step 1 (raster)** done, as asked.
- Spec 04 first (format, interface, 5 acceptance criteria, edge cases, decisions), then tests (red), then code.
- `codec/grid.py`: `render(data, profile)` and `read(image, profile)` in numpy; one-cell checkerboard border, bit 1 = dark, 1/2/3 bits per cell, centre sampling. `domain/capacity.grid_shape` added so capacity and raster share one formula (`frame_bytes` now uses it).
- 34 tests: round trips (property and full capacity) for 1/2/3 bits, exact colours, border pattern, uneven resolution, bit count not a multiple of 8, smallest cell, noise, blur, destroyed cell edges, contrast loss, wrong sizes, too much data. All 231 tests, ruff, mypy, import-linter green.

## Decision
Adopted. Known limit documented and pinned by a test: 2-bit gray cells are not robust against contrast loss (fixed levels shift to the neighbour level); platforms should use 1 bit (`youtube` preset).

## Agent mistakes or rejected proposals
- First error message did not match the test wording ("do not fit" vs "does not fit"); the code was changed, not the test.
- **Mutation probe found weak tests:** sampling the whole cell instead of its centre, and a threshold of 64 instead of 128, went unnoticed. Two tests added (destroyed cell edges, contrast loss); afterwards all 10 mutations were caught.
- **Stale bytecode:** after restoring a mutated file the full suite showed 6 failures although the file was byte-identical. Cause: the mutation had the same size and the restore happened in the same second, so Python reused the cached `.pyc`. Fixed by clearing `__pycache__`; probes now run with `PYTHONDONTWRITEBYTECODE=1`; rule added to `AGENTS.md`/`CLAUDE.md`. Earlier probes (entries 006, 008, 010) only reported "caught" results, which stale bytecode cannot fake, and their final full runs were green.

## Reflection
The mutation probe paid off twice: it showed that "robust against noise" tests were too gentle to prove why the design samples the centre, and it led to an honest limit (2-bit) instead of an untested claim.

## Files changed
`docs/specs/04-raster.md`, `src/vidstore/codec/grid.py`, `src/vidstore/domain/capacity.py`, `tests/codec/__init__.py`, `tests/codec/test_grid.py`, `docs/{backlog,architektur,tagebuch}.md`, `AGENTS.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
