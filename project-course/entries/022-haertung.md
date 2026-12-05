# 022 – Hardening S1–S7, one finding at a time with a reviewer agent per step

- **Date:** 2026-12-05
- **Author:** Marco Brandt (with Claude Code, Claude Sonnet 5.5)
- **Story / spec:** Story 13; `docs/specs/11-haertung.md` (draft, one section per finding); findings in `docs/sicherheit.md`
- **Commit / MR:** see git history (one commit per finding)
- **Model / mode:** Claude Sonnet 5.5, agent mode, plus one reviewer agent (general-purpose, read-only) per step

## Prompt(s)
> Okay now please loop over the tasks. Fix them one by one to satisfaction. Let it check by a subagent for each step if there are issues with your implementation.

## Context given
`docs/sicherheit.md` (findings S1–S7 with measurements and proposed fixes), `docs/specs/11-haertung.md`, the existing code and tests.

## Working method (per finding)
Spec section first, then tests (seen red against the old code), then the fix, `just check`, mutation probe (every mutation applied is checked to differ from the original, the file is restored and compared), a **reviewer agent** that reads the diff and tries to find bugs, missed edge cases and weak tests (it may not edit or commit), documentation, and only then the commit. Order: S1, S5, S6, S3, S2, S4, S7.

## Progress

### S1 – decoder counts missing frames (done)
- **Spec 11 written for all seven findings first**; for S1 one deviation from the proposal in `sicherheit.md`: the extra rule "reject a DATA index above the number of frames read" was **not** implemented, because counting already removes the problem and the rule could reject real videos with a long gap.
- Tests first: `tests/codec/test_stream_limits.py` (13 tests at first, 15 after the review). Against the old code the three memory tests failed (peak 60 MB and more against a limit of 20 MB), the counting tests passed and serve as a guard for the refactor. The 10^15 claim was deliberately **not** made a test, because on the old code it hangs and eats memory; it was measured once by hand after the fix.
- Fix: `_Missing` in `codec/stream.py` (count plus the first 10 indices, never a list); all messages unchanged; the 9 existing stream tests did not change.
- Result: claim of 10^15 bytes without data now fails after 4 ms and 1.8 MB (before: more than 5 minutes, unbounded memory); a frame with index 4,294,967,295 after 5 ms and 1.8 MB. `just check`: 608 tests.
- Mutation probe: 9 mutations (count, the ten-index window, the `...` boundary, writing after a gap, both gap additions, the final check, the shown indices): all caught.
- **Reviewer agent (S1):** found **no defects**. It compared the new counter with the old list version on 2000 random inputs (same count and first ten every time), looked for any other place where a value from the video still drives memory or time (none: the claimed size, the meta count, the name and the progress total are plain integer arithmetic), and checked the tests. Two gaps it named were closed: a test with repeated frames (`repeat` 3) and a huge claim, and a test with a DATA index beyond the announced count after a gap (the old code built the whole list before raising "more data than announced"). Both new tests fail on the old code. It also found the timing assertion nearly vacuous for this bug (the memory limit is what catches it) and the docstring of `_Missing.add` unclear; the docstring was reworded. Final state: 15 tests in `test_stream_limits.py`, `just check` 610 tests.
