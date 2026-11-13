# 005 – Setup check against the video plan

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Sonnet 5.5)
- **Story / spec:** Story 0 (walking skeleton), preparation – no spec yet
- **Commit / MR:** not committed yet
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> Run the tests and check the project setup again so it works with our plan for the video transcoder.

## Context given
`docs/architektur.md` (stack), `just check` setup from entry 004.

## Result
- `just check` green (lint, types, architecture, 8 tests).
- Added runtime deps `av 19.0.2`, `numpy 2.5.4`, `reedsolo 1.7.0`, `msgspec 0.22.0`; dev deps `hypothesis`, `pytest-cov` (all resolved by uv, i.e. they exist for Python 3.13 on this Mac).
- Throw-away feasibility script (scratchpad, not in repo) proved the plan's core assumptions: PyAV has `libx264` (bundled ffmpeg), a cell grid written as H.264 yuv420p and read back is bit-exact (CRF 18), also after ffmpeg-CLI re-encode at CRF 40 at the same size; a downscale changes the frame size, so the decoder's rescale step (planned) is really needed; reedsolo corrects injected errors; msgspec round-trips a typed struct. System `ffmpeg 9.0.2` is available for the slow robustness tests.
- Only `reedsolo` lacks type info: mypy override added. Other libs type-check under strict.
- import-linter verified with a deliberate violation (domain importing `av` and `cli`): both contracts reported BROKEN, restored afterwards -> KEPT. The architecture rule is a real check.
- README notes that `ffmpeg` CLI is only needed for slow tests.

## Decision
Adopted. Not verified yet: PyInstaller binary (deferred to the binary story), real YouTube behaviour, ffmpeg/x264 licence, GitLab CI image having ffmpeg for slow tests (decide when writing `.gitlab-ci.yml`: install ffmpeg or run only fast tests in CI).

## Agent mistakes or rejected proposals
None. The assumption "stack works" was tested, not assumed.

## Reflection
A cheap feasibility spike before building catches stack problems early (here none), but it used a clean synthetic grid; real behaviour under platform compression still has to be measured in story 5.

## Files changed
`pyproject.toml`, `uv.lock`, `README.md`, `project-course/README.md`, `project-course/entries/005-setup-check-video-plan.md`.
