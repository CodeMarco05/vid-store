# 013 – Stream: implementation and tests

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Stories 0, 3, 4, 7; `docs/specs/05-strom.md` (draft, implemented)
- **Commit / MR:** – (not committed yet)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Okay next step. Please continue to build the stream part. Test it and then iterate on your result till it fits and ask me if there is stuff unclear.

## Context given
Spec 05 draft (entry 012), `AGENTS.md`/`CLAUDE.md`, the existing domain and codec modules.

## Result
- The go came without changes to the agent decisions E1–E8, so they were implemented as drafted (spec says so; no formal approval yet).
- **05a** `domain/records.py`: BOOT record (13-byte struct, format version, reserved byte), META record (msgspec `FileInfo`), name/size/sha256 validation on both sides, `file_info` (hash in 64 KiB blocks, seek back). New `StreamError` in `domain/errors.py`. 55 tests.
- **05b** `codec/stream.py`: `encode_frames` (checks up front, then chunk by chunk), `decode_frames` (BOOT search ≤ 300 frames, repeats heal, gaps named, duplicate/out-of-order/extra data/BOOT-in-the-middle rejected, sha256 at the end), `render_message`/`read_message`/`boot_profile`. 55 tests, in memory only.
- Total 341 tests; ruff, mypy strict, import-linter green. Stream tests run in about 3 s.

## Decision
Adopted. Additions made by the agent during implementation are listed in the spec ("Bei der Umsetzung ergänzt"): name check already at encode, exact size per DATA frame, clear error for lost META frames, error for a frame of another size.

## Agent mistakes or rejected proposals
- A freshly written test (before any code) built a DATA frame one byte larger than a frame can carry; noticed while planning the implementation, the test construction was fixed (not to make code green — there was no code yet).
- mypy rejected a deprecated Hypothesis argument (`blacklist_categories`) in the test; replaced by `codec="utf-8"`.
- **Mutation probe (17 mutations, run without bytecode cache, restore checked by `diff`):** 15 caught at once, 2 survived and showed real test gaps:
  1. the check "BOOT frame has room, but less than 13 bytes" was never reached, because the test resolution already failed one step earlier;
  2. a lost META frame was untested; without the check the decoder would have crashed with an `AssertionError` instead of a clear message.
  Two tests added; both mutations are now caught.

## Reflection
All tests were green on the first run, which said little by itself; only the mutation probe showed the two blind spots. Limit: everything is tested with synthetic damage (white/noise frames, dropped frames), not with real video compression. That comes with the video adapter (sub-step 3) and Story 6. The decoder needs frames in order; a platform that reorders or drops frames in bulk is not handled (decision E6).

## Files changed
`src/vidstore/domain/records.py` (new), `src/vidstore/domain/errors.py`, `src/vidstore/codec/stream.py` (new), `tests/domain/test_records.py` (new), `tests/codec/test_stream.py` (new), `docs/specs/05-strom.md`, `docs/{backlog,architektur,tagebuch}.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
