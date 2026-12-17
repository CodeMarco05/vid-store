# Backlog – vidstore

Order = the team's decision (top first). Every story is a vertical slice with 2–3 testable acceptance criteria.
Once a spec exists, the criteria live there; this file keeps the story and a link. As of: 2026-12-06 (completion). A tick = implemented and evidenced; where the evidence is not an automated test (measurement, external test), it says so. Anything not implemented was dropped.

## Story 0 – Walking skeleton
As a team we want the thinnest slice through all components that builds, tests and starts with one command, so that we are runnable from day 1.
- [x] Build/test/start with one command, documented in the README (`just check`, `uv run vidstore hello`)
- [x] File → mp4 → file via the CLI `encode`/`decode`, byte-identical (with error correction; end-to-end tests in `tests/cli/test_cli_end_to_end.py`, spec 06)
- [x] Pipeline green: the CI (stages `lint`, `test`, JUnit report; now `.github/workflows/ci.yml`) runs green on the server

## Story 1 – Chunking and frame message
As a pipeline developer I want to split a file into equally sized pieces and pack each piece with a header and checksum into a block of fixed size (and back), so that damage is detected.
- Spec: [`01-chunking-und-framing.md`](specs/01-chunking-und-framing.md) (draft, approval pending)
- Status: implemented in `domain/chunking.py`, `domain/header.py`; wired into stream and video in the CLI.

## Story 2 – Error correction (Reed-Solomon)
As a user I want small image errors to be corrected and too large damage to be reported loudly, so that I never silently get wrong data.
- Spec: [`02-fehlerkorrektur.md`](specs/02-fehlerkorrektur.md) (draft, approval pending)
- Status: implemented in `domain/fec.py` (interleaved RS blocks, replaceable via `ErrorCorrector`); wired into stream and video in the CLI.

## Story 3 – Grid (codec): bytes ↔ pixel cells
As a user I want a block written into an image as a grid of large cells and read back, so that the data is carried by a video frame.
- [x] Round trip block → image → block for 1, 2 and 3 bits/cell, also when the cell size does not divide the resolution
- [x] Reading from the cell centre with a threshold; robust against noise, soft and destroyed cell edges, loss of contrast (1 and 3 bit)
- [x] Capacity (bytes per frame) computed and tested (`domain/capacity.grid_shape`)
- [x] Integration into stream (spec 05) and video (spec 06)
- Specs: [`04-raster.md`](specs/04-raster.md) and [`05-strom.md`](specs/05-strom.md) (implemented, approval pending); `domain/records.py` (BOOT/META), `codec/stream.py` (frame sequence ↔ file, repetition, gaps, sha256). Known limit: 2 bit is not robust against loss of contrast.

## Story 4 – Streaming and safe output
As a user I want to process very large files without memory or half-written outputs becoming a problem.
- [x] Input is read block by block, one frame at a time (test `test_encode_reads_one_chunk_at_a_time`; writer/reader work frame by frame)
- [x] Output goes through `.part` and an atomic rename; on error an old target stays unchanged (spec 06)
- [x] Output is never the input/video, even with `--force` (check in `cli/pipeline.py`, spec 03)
- Spec: [`06-video-und-pipeline.md`](specs/06-video-und-pipeline.md) (draft, implemented, approval pending)

## Story 5 – Presets and options
As a user I want to choose colour depth, cell size, resolution, fps, repetition and error correction or take a preset, so that I can trade data rate against robustness.
- [x] Presets `bw-hd` (default), `bw-4k`, `color-hd`, `youtube`; options override the preset
- [x] Invalid values (limits on both sides) are rejected with a clear message; `info` shows size/duration in advance
- [x] The conversion itself: `VideoTranscoder` (H.264, CRF 18) with self-check, spec 06. Measurement: 1 MB with `bw-hd` ≈ 17 s encode incl. check, ≈ 7 s decode
- Spec: [`03-cli.md`](specs/03-cli.md) (draft, approval pending; CLI commands, help, options, output protection)

## Story 6 – `youtube` preset and robustness test
As a user I want a preset that survives platform re-encoding.
- [x] `youtube` survives re-encoding with x264 up to CRF 45, also downscaled to 720p/480p, bit-exactly (measured on 2026-12-06 with 12 KB of test data, single runs, no automated test; re-encoding to 720p/480p at CRF 28 is covered automatically, see story 8)
- [x] Deliberately weak settings (`bw-hd` and `color-hd` at CRF 51 or downscaled to 360p/480p) fail loudly ("file metadata frames are missing or unreadable"), never with wrong data (measured on 2026-12-06, no automated test; the principle "loud rather than wrong" is covered by the tests of specs 01, 02 and 05)
- [x] Real upload to YouTube, WhatsApp and Instagram: done externally by Marco on 2026-12-06; result: works as intended on all three platforms (no automated test, not evidenced in the repository)

## Story 7 – `verify`, `info`, progress, error messages
As a user I want to check videos and see understandable errors.
- [x] `verify FILE VIDEO` compares without an output file (the name does not matter, spec 06)
- [x] Missing input, existing output without `--force`: own message and exit 1 (spec 03); `verify` command and help are in place
- [x] Not a vidstore video / not a video file: own message (`no vidstore header found`, `not a readable video`)

## ─── MVP line (everything above done by week 8, below only if time allows) ───

## Story 8 – Rescaling
- [x] The decoder rescales common platform sizes (1080p → 720p/480p) (test with swscale/PyAV and real re-encoding to 720p/480p at CRF 28, `slow`)
- Spec: [`08-rueckskalierung.md`](specs/08-rueckskalierung.md) (draft, implemented, approval pending). Limit: the original must be a standard size; the search only looks at the first 3 frames.

## Story 9 – Container and README
- [x] Container: `Dockerfile` + `compose.yaml`, checked locally (web UI, CLI with a mounted folder, Compose, health check); spec [`10-container.md`](specs/10-container.md)
- [x] Manual CI job `build-image` pushes the image with a short commit hash to the container registry (originally Kaniko on GitLab, now GitHub Actions and ghcr.io)
- [x] README: quick start locally (uv) and with Docker, tested step by step in a fresh copy

## Story 10 – Carrier film (`--carrier`)
- [x] The result looks like the film, the file is still fully recoverable, the decoder does not need the film (1 and 3 bit over real mp4; synthetic films only)
- [x] Output is never the film or the input (also with `--force`, also as `.part`)
- Spec: [`07-traegerfilm.md`](specs/07-traegerfilm.md) (draft, implemented, approval pending). Built on request before the MVP line; the deviation in order is noted openly.

## Story 11 – Speed-up by parallel processes (only an attempt)
- [x] Attempt on 2026-12-06, measured only and not adopted: 1 MB, `bw-hd`, 10 cores. Encode without self-check 9.8 s → 6.5 s (1.5×), decode 7.6 s → 3.2 s (2.4× with 4 processes), standard `encode` with self-check 17.5 s → 10.1 s (1.7×); the videos produced in parallel are byte-identical to the serial ones. There is no implementation in the product.

## Story 12 – Web UI (`just serve`)
As a user I want to upload files in the browser, convert them with all settings, restore and download them, without anything being left behind. (Built additionally on request, outside the MVP order.)
- [x] `just serve` starts `http://localhost:3000` (`--port` selectable), the temporary working folder is deleted on exit
- [x] Upload, list, download, delete; limits 1 GB per file, 2 GB in total
- [x] Encode with all options (incl. carrier film, strength, self-check, output name), decode, verify as jobs one after another
- [x] Progress and remaining time per job (bar, phase, "about mm:ss left", expected end)
- Spec: [`09-weboberflaeche.md`](specs/09-weboberflaeche.md) (draft, implemented, approval pending)

## Story 13 – Hardening after the security analysis
As a user I want foreign files (manipulated videos, large or many uploads) neither to crash the program nor to fill the disk. Findings, measurements and evidence: [`docs/sicherheit.md`](sicherheit.md). All seven findings are implemented. Deliberately not taken on: access by foreign web pages and a `--host` warning (the web UI only runs locally).
- [x] S1 (high): the decoder counts missing frames instead of listing them (the extra rule "index above the frame count" was deliberately not implemented)
- [x] S2 (medium): overall limit also for results, check free disk space (`--max-disk-mb`)
- [x] S3 (medium): reserve the upload limit under a lock (parallel uploads)
- [x] S4 (medium): limit the queue, remove finished jobs
- [x] S5 (medium): reject control characters in stored file names (web: replace with `_`)
- [x] S6 (low): the CLI catches `OSError`, no traceback
- [x] S7 (low): jobs can be cancelled (time limit deliberately not added)
- Spec: [`11-haertung.md`](specs/11-haertung.md) (draft, one section per finding, approval pending)
