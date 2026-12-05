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

### S5 – control characters in stored file names (done)
- Rule: names in the video (and when encoding) must not contain control characters (C0, DEL, C1), line/paragraph separators or the nine bidirectional controls; umlauts, emoji, CJK, no-break space and zero-width joiner stay allowed. Web uploads get such characters replaced by `_` so they can still be encoded.
- Tests first: 67 of the 86 new tests failed on the old code (the other 19 are "ordinary names stay allowed" guards). After the fix: `just check` 696 tests, later 699 with the hygiene guard.
- **One existing test was changed on purpose:** `test_meta_round_trip` in `tests/domain/test_records.py` generated random names that may contain any character except `/`, `\` and NUL; Hypothesis found `'\x1f'`. The rule changed, so the generator now excludes the newly forbidden characters. Only the generator changed, not the assertion.
- Mutation probe: 12 mutations (each category, each bidirectional character, the loop, the code point format, the escaped name in the message, both parts of the web replacement): all caught. Before the probe the agent noticed that the test list covered only 4 of the 9 bidirectional characters and completed it.
- **Reviewer agent (S5):** found **no real problems**. It probed the character set class by class (the allowed invisible characters U+200B, U+2060, U+FEFF, the directional marks U+200E/U+200F/U+061C and the Unicode tag block are only cosmetic for a local tool and stay allowed, with the tag block and U+FFF9-FFFB named as optional extra hardening), looked for leaks of video or upload names into the terminal, the page and HTTP headers (none: downloads use a percent-encoded `filename*`, `app.js` uses only `textContent`), checked `base_name`, and judged the boundary tests complete. Its small points were taken: a test for a name that is not valid UTF-8, and a boundary case right below the line separator. Not done on purpose: rejecting names that consist only of spaces.
- **A real crash found through the review:** the reviewer named "a name that is not valid text" as a path it could not confirm; the test written for it failed: a crafted video with invalid UTF-8 bytes in the name made `unpack_meta` raise a raw `UnicodeDecodeError` (msgspec does not wrap it in its own error class), which the CLI would show as a traceback and the web UI as "internal error". `unpack_meta` now catches it and raises the usual `StreamError`.
- Extra guard (agent's decision): `tests/test_source_hygiene.py` fails if a source file contains hidden or direction-changing characters.

### Agent mistakes so far
- **Committed on the wrong branch:** the first two commits (analysis docs, S1 fix) were created while `main` was checked out, because the agent did not look at the current branch. The project rule is to work on `dev` and let the team merge to `main`. It was noticed before pushing (the list of unpushed commits on `dev` was empty). Nothing was pushed to `main`; the same commits were pushed to `dev` (a fast-forward from `7d954af`), the first with Marco's credentials, the second with Carlo's token, and the agent switched to `dev`. Local `main` still carries the two commits and is now level with `dev`.
- **Hidden characters in the agent's own tests:** the agent typed `\uXXXX` escapes in a shell heredoc and the tool turned them into the real characters (including U+202E and other bidirectional controls) in three new test files. The tests passed, so only a failing exact-text edit revealed it. Fixed by converting them back to visible escapes, a scan of all repository text files (no other file affected) and the new hygiene test. Lesson: never type such escapes in a shell command; write them with doubled backslashes from a script and scan afterwards.
