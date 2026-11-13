# 008 – Error correction: implementation

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Sonnet 5.5)
- **Story / spec:** Story 2, `docs/specs/02-fehlerkorrektur.md` (draft, not yet approved)
- **Commit / MR:** see git history (commit "feat(domain): Fehlerkorrektur mit Reed-Solomon")
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> The code for the error correction can be implemented and should be covered by tests. You can iterate until you have a solution, or report back if something does not work or needs my decision.

## Context given
Spec 02, specs 01 and its modules (`header.py` for the chain test), `reedsolo`.

## Result
- Order followed: tests written from the spec (collection error, module missing) -> `domain/fec.py` -> green. 44 tests in `tests/domain/test_fec.py`.
- `ErrorCorrector` protocol and `ReedSolomonCorrector(nsym)`: even block split, byte interleaving via slicing (no per-byte loops), `encoded_size`, `max_data_size`, `encode`, `decode` (-> `FecError` for unrepairable block or impossible length); `FecError` added to `errors.py`.
- Tests: round trip (property), layout table, interleaving visible in the output, limit per block (and +1), odd `nsym`, bursts of `n·nsym/2` bytes at several offsets, parity damage, destroyed block, invalid parameters, impossible lengths, blank frames, 300 random heavy-damage trials through `fec.decode` + `header.unpack` that must never yield a wrong message, full chain pack -> encode -> burst -> decode -> unpack, swapped-in alternative corrector.
- `just check` green: 102 tests, ruff, mypy strict, import-linter.
- **Mutation probe** (7 deliberate bugs): no correction, `max_data_size` not maximal, no length validation, blocks stored one after another, no deinterleave, uncorrectable not reported, wrong `nsym` lower bound: all caught (13/1/4/13/12/5/1 failing tests).

## Decision
Adopted. Nothing needed the user's decision. Not covered: speed with large frames (measure in the codec story), erasure decoding, cross-frame correction.

## Agent mistakes or rejected proposals
None found. All tests passed on the first run of the implementation, which is why the mutation probe was run before trusting them.

## Reflection
Tests that were green immediately say little by themselves; the mutation probe showed they would fail for the relevant bugs. Remaining limit: tests simulate damage by flipping bytes, not by real video compression (Story 6).

## Files changed
`src/vidstore/domain/fec.py`, `src/vidstore/domain/errors.py`, `tests/domain/test_fec.py`, this entry, `project-course/README.md`, spec 02 status.
