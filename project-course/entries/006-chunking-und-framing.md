# 006 – Chunking and message framing

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Sonnet 5.5)
- **Story / spec:** Story 1 (header, checksums, index), `docs/specs/01-chunking-und-framing.md` (draft)
- **Commit / MR:** not committed yet
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> Next step: start with the chunking and coding the input into data we can save in the binary format. First create the transformation code and make it so it can stand alone and is interchangeable.

## Context given
`docs/projekt-briefing.md` (frame format), `docs/architektur.md` (layers), existing project setup and conventions.

## Result
- Order followed: spec draft -> tests (failing: modules missing) -> code -> `just check`.
- `domain/chunking.py`: `Chunk`, `Chunker` protocol (swappable), `FixedSizeChunker` (lazy streaming, tolerates short reads, `join` rejects gaps/duplicates/wrong order/bad sizes), `chunk_count`.
- `domain/header.py`: message block `sync 0xA5 | type | index u32 | length u32 | crc32 | payload | 0x00 padding` (14-byte header, big-endian), `pack`/`unpack`/`payload_capacity`; blank (all 0x00/0xFF) blocks are rejected by the sync byte.
- `domain/errors.py`: `VidstoreError` and subclasses.
- Both modules depend only on the standard library, not on each other.
- 50 new tests (incl. Hypothesis round-trips, boundaries on both sides, truncation, corruption, a swapped-in alternative `Chunker`). All 58 tests, ruff, mypy strict and import-linter green.
- Test sensitivity checked by deliberately breaking the code (no CRC check, no short-chunk check, no sync check, wrong chunk count): the tests failed each time.

## Decision
Adopted, with a **deviation from the process**: the spec is only a draft and not approved (three open questions: CRC scope, 14-byte header/endianness, chunk size vs payload capacity), yet code exists because the task asked for the code first. The spec must be approved by both members; any change goes spec -> tests -> code. Marked as such in the spec and the backlog. The CRC covers only the payload (as in the briefing); a flipped index byte is therefore not detected by the CRC (documented, tested, open question 1).

## Agent mistakes or rejected proposals
- Agent's first mutation-check commands used `sed -i` syntax that does not work on macOS; the mutations were silently not applied and the first result ("56 passed") looked like the tests missed the bugs. Noticed because the sed errors were in the output; redone with Python and all four mutations were caught. Lesson: a passing mutation run proves nothing until you confirm the mutation was applied.
- First lint run failed (`SIM113`, line length); fixed.

## Reflection
Tests written before the code pass the first time only if they encode the format precisely; the sync-byte case comes straight from a bug in the discarded first attempt. Risk: the format is now fixed in code before the team approved the spec, which is exactly the "agent decides, humans acknowledge" pattern the course warns about.

## Files changed
`docs/specs/01-chunking-und-framing.md`, `docs/backlog.md`, `src/vidstore/domain/{chunking,header,errors}.py`, `tests/domain/test_{chunking,header}.py`, `project-course/README.md`, this entry.
