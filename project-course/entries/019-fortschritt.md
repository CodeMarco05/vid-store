# 019 – Job progress and remaining-time estimate in the web UI

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Story 12; `docs/specs/09-weboberflaeche.md` (section "Fortschritt und Restzeit")
- **Commit / MR:** see git history
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Why is there no status how long it will be still running the job for decoding or encoding

(Agent explained: not built, the conversion reports no progress; proposed a frame counter and a linear estimate.)

> Okay implement the estimate and time how long it will likely take

## Context given
Spec 09, `service/transcoder.py`, `codec/stream.py`, `web/jobs.py`, `web/server.py`, `app.js`.

## Result
- Spec 09 extended first (phases, totals, formula, display rules), then tests (red), then code.
- `codec/stream.py`: `frame_count(info, profile)` (exact, same formula as encoding); `decode_frames(..., progress)` reports every frame, the total after the metadata, never more than the total.
- `service/transcoder.py`: optional `progress(phase, done, total)` for `encode` (encoding + self-check against one total, so the bar never jumps back), `decode_to`, `verify`.
- `web/jobs.py`: `submit_with_progress`, job fields `phase`, `done`, `total`, `estimate_remaining`; API adds `elapsed_seconds`, `progress`, `remaining_seconds`.
- Page: progress bar, percent, phase, "about mm:ss left · done ≈ HH:MM" (first 2 s "estimating…").
- 27 new tests; 595 fast tests green. Real run (1 MB, `bw-hd`, 594 frames incl. self-check): predicted 15.9 s after 2.4 s, 17.4 s after 4.7 s, actual 17.0 s.

## Decision
Adopted; Marco confirmed in the browser that the jobs work as built.

## Agent mistakes or rejected proposals
- The self-check progress callback was first written as a function defined inside an `if` after `check = None` – hard to read; moved into a helper before the check.
- `Progress` was first a Protocol with named parameters; mypy rejected the plain function type from the web layer; changed to a function type alias.
- A headless screenshot of the running job came out empty (blue page); the follow-up measurement of response times during a job was stopped by the user, so how the page reacts while a CPU-heavy job runs is not measured (open point).

## Reflection
The estimate is linear and only as good as the speed stays constant; it is rough in the first seconds, which the page says ("estimating…"). Decode only knows its total after the metadata frames, so long header searches show a frame count without a percentage.

## Files changed
`src/vidstore/codec/stream.py`, `src/vidstore/service/transcoder.py`, `src/vidstore/web/{jobs,server}.py`, `src/vidstore/web/static/{app.js,style.css,index.html}`, `tests/codec/test_stream_progress.py`, `tests/service/test_progress.py`, `tests/web/test_progress.py`, `docs/specs/09-weboberflaeche.md`, `docs/{backlog,architektur}.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
