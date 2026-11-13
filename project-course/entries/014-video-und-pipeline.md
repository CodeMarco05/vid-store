# 014 – Video adapter (PyAV) and real encode/decode/verify

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Stories 0, 4, 5, 7; `docs/specs/06-video-und-pipeline.md` (draft, implemented); changes Spec 03
- **Commit / MR:** – (not committed yet)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Okay now that we finished this. Please implement the video adapter with the pyav writer and reader. The encoding and decoding can also be implemented. Can you please make all testable.

During the step:
> Can the encoding and decoding be parallelised

## Context given
Specs 03 and 05, `cli/pipeline.py` (port `Transcoder`), `codec/stream.py`, briefing (encode/decode flow, `.part`, self-check).

## Result
- Spike first (scratchpad, not committed): stream → H.264 CRF 18 yuv420p → stream is bit-exact for 1, 2 and 3 bits, ~0.3 s per small video.
- Spec 06 written, then tests (red), then code; the spec was not reviewed before implementing (the prompt asked to implement directly) – noted in the spec.
- `video/writer.py` (`write_video`), `video/reader.py` (`read_video`), `VideoError`. New import-linter contract: `video` imports neither `codec` nor `cli`.
- `cli/transcoder.py` `VideoTranscoder`: `.part` + `os.replace`, self-check, decode to the stored name without OUTPUT (never overwrites), `verify` compares size + sha256. Writer and reader are injected, so failures are tested with fakes.
- CLI uses `VideoTranscoder` by default. `UnavailableTranscoder` and `NotImplementedYetError` removed.
- **Test changed because the spec changed:** `test_without_a_backend_the_commands_say_so_after_all_checks` (Spec 03: "not implemented yet") was removed and replaced by end-to-end CLI tests. Recorded in Spec 03 ("Änderungen") and Spec 06.
- 385 fast + 4 slow tests green; ruff, mypy strict, 3 import contracts. Measurement: 1 MB with `bw-hd` ≈ 17 s encode incl. self-check, ≈ 7 s decode; profile: ~60 % Reed-Solomon (pure Python), ~20 % x264, ~20 % numpy.

## Decision
Adopted. Agent decisions V1–V7 are listed in Spec 06 for the team to confirm. Parallelisation was answered but not built (team decision, Story 11 is below the MVP line).

## Agent mistakes or rejected proposals
- Test setup bug: an audio-only test file used a mono array for AAC, which defaults to stereo; fixed the test construction.
- Assumed `av.open` fails at once for a missing folder; PyAV opens lazily, so the error came from the write loop. Code fixed, not the test.
- First version of the fixed writer used an `if True:` block to keep indentation; replaced before the check.
- mypy strict found two typing gaps in PyAV's stubs (`add_stream` may return any stream type, `to_ndarray` any dtype); narrowed explicitly instead of `type: ignore`.
- **Mutation probe (15 mutations):** 13 caught. Survivors: (1) the decode temporary file could be put in the current folder instead of next to the target – a new test checks the location, and the first version of that test was itself too weak (it merged both folder listings) and only caught the mutation after a fix; (2) the `OSError` branch in the reader was dead code (PyAV's `FileNotFoundError` is already an `FFmpegError`) and was removed.

## Reflection
The video stage only proves robustness against H.264 at CRF 18 on our own machine, not against a platform's re-encoding (Story 6). The self-check doubles the encode time; that is the price of "never a broken video". Speed is acceptable for MB-sized files, not for GB.

## Files changed
`src/vidstore/video/{writer,reader}.py` (new), `src/vidstore/cli/transcoder.py` (new), `src/vidstore/cli/{app,pipeline}.py`, `src/vidstore/domain/errors.py`, `pyproject.toml`, `tests/video/` (new), `tests/cli/test_transcoder.py` (new), `tests/cli/test_cli_end_to_end.py` (new), `tests/cli/test_cli.py`, `docs/specs/{03-cli,06-video-und-pipeline}.md`, `docs/{backlog,architektur,steckbrief,tagebuch}.md`, `README.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
