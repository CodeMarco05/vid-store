# 023 – Experiment: render and read frames in parallel

- **Date:** 2026-12-06
- **Author:** Marco Brandt (with Claude Code, Claude Sonnet 5.5)
- **Story / spec:** Story 11 (optional speed-up); experiment only, no spec, **no product code changed**
- **Commit / MR:** – (nothing to commit except these notes; prototypes stayed in the scratchpad)
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> For another feature to test and make it faster. can we try to render in parallel?

Marco's instruction for this step: only test it and report back, and log the attempt and the results in the markdown files.

## Context given
Earlier measurements (entry 014: 1 MB with `bw-hd` about 17 s encode with self-check and 7 s decode; the rough guess then was "mostly Reed-Solomon"), the code of `codec/stream.py`, `codec/grid.py`, `service/transcoder.py`.

## Method
- Test data: 1 MB random bytes, preset `bw-hd` (1920x1080, 297 frames), MacBook with 10 cores, each number from a single run (no repetitions, so the run-to-run variance is unknown).
- First a **baseline per stage**, single process. Then prototypes with `concurrent.futures.ProcessPoolExecutor` and a bounded, ordered window of in-flight frames (2 x workers, so memory stays constant), written as scratch scripts outside the repository. Each prototype was checked for correct output.

## Results

**Where the time goes today (single process)**

| | total | stages |
|---|---|---|
| Encode, no self-check | 9.8 s | Reed-Solomon encode 2.6 s (27 %) · drawing the frames (numpy) 2.5 s (25 %) · x264 and writing 4.7 s (48 %) |
| Decode | 7.6 s | PyAV decoding 0.4 s (5 %) · reading the cells (numpy) 3.1 s (41 %) · Reed-Solomon decode 4.1 s (54 %) |

(The earlier guess "about 60 % Reed-Solomon" was too rough: it holds for decode, not for encode.)

**Parallel prototypes (speed-up against the serial time)**

| Variant | what the workers do | 2 workers | 4 workers | 8 workers |
|---|---|---|---|---|
| Encode A | Reed-Solomon **and** drawing, send the finished image back | 1.48x | 1.49x | 1.55x |
| Encode B | only Reed-Solomon, send small byte blocks back | 1.31x | 1.31x | 1.27x |
| Decode C | read the cells **and** Reed-Solomon, the image is sent to the worker | 1.45x | **2.39x** | 2.37x |
| Decode D | only Reed-Solomon, the main process reads the cells | 2.13x | 2.11x | 2.13x |

- **Default `encode` (with self-check): 17.5 s serial, 12.1 s with 2 workers (1.45x), 10.1 s with 4 workers (1.74x).**
- **All outputs correct:** every parallel video decodes to the original, and the videos from variants A and B are **byte-identical** to the serial one (same hash, 3,390,155 bytes). The parallel renderer is deterministic.
- **Where it stops:** encode flattens out at 2 workers because the x264 encoder (itself multi-threaded) and writing are the serial part (about 4.7 s); decode flattens at 4 workers because of the transfer of the images (6 MB each) and PyAV decoding.

## Decision
**Not adopted; the team decides.** The experiment answers the question: yes, it works and is deterministic, with about 1.5x for encode, 2.4x for decode and 1.7x for the default encode with self-check, at the cost of complexity.

## What adopting it would involve (not done)
- A spec first (Story 11 has none). A `--workers` option or an automatic choice (for example 4 workers), and a way to switch it off for the tests.
- The pool must be shut down cleanly when a job is cancelled (S7: the exception comes out of the progress callback in the main process; outstanding futures must be cancelled) and when the disk limit stops a job (S2).
- Worker processes start by re-importing the program on macOS (`spawn`); this works in the CLI and in the server, but not from a script read from stdin.
- Memory: the window holds about 2 x workers images of 6 MB (about 50 MB with 4 workers); CPU: all cores are busy during a job, which competes with the web page and the other tools.
- Cheaper ideas that were **not** tested: a compiled Reed-Solomon library (a new dependency to be checked), letting PyAV upscale the cell grid instead of numpy `repeat` (encode drawing), shared memory instead of copying the images into the workers (decode C).

## Agent mistakes or rejected proposals
- A first combined measurement was started from a script piped through stdin; the worker processes (macOS `spawn`) could not re-import it and the pool broke. Rerun from a file. It is also the practical caveat listed above.
- The baseline script contained a leftover dead line; it did not change the numbers.

## Reflection
The number that matters for users is the default `encode` (with its self-check) going from 17.5 s to about 10 s for 1 MB, and decode from 7.6 s to 3.2 s; for larger files the gain stays the same factor, so a 100 MB file still takes minutes either way. The measurements come from one machine, one preset and one run each; the `youtube` and colour presets and a slower machine (for example the CI runner) are untested.

## Files changed
`project-course/entries/023-paralleles-rendern.md` (this entry), `project-course/README.md`, `docs/backlog.md`, `docs/architektur.md`, `docs/tagebuch.md`, `CLAUDE.md`. No source or test files.
