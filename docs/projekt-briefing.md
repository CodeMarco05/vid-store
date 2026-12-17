# Project briefing (for Claude and other agent sessions)

Purpose: so that every new session can set the project up cleanly without prior knowledge. This is the **knowledge base from the first attempt**, deliberately *without* its code and history. The first attempt does not count (feedback: start over). This repo starts clean; nothing from the old folder is copied or imported.

> **Status of the idea: candidate "vidstore", not yet confirmed.** Marco and Carlo confirm the idea (and the open question "persistent data", see §9) before `docs/steckbrief.md` is filled in. Until then this is a draft, not a decision.

Process and git rules: `CLAUDE.md`, `AGENTS.md`.

---

## 1. The idea in one sentence
`vidstore`: a command-line tool that stores **any file as an mp4 video of pixel grids** and restores it **bit-exactly**, even after lossy re-encoding by a video platform (e.g. YouTube). Optionally the result looks like an arbitrary film (`--carrier`), with the file hidden in its pixels.

Character: experiment ("a cool project to try things out"), not production software. Probe the limits: bits per frame, compression survived, cell size, error correction, repetition. Side benefit: a video platform as free cloud storage (mind the terms of use, experiment only).

**Against the course warning:** no copy of a flashcard app, plenty of own decisions.

## 2. How it works (concept)
- Every video frame is a grid of large, single-coloured **cells**. A cell carries 1 bit (black/white, `bw`), 2 bit (4 grey levels, `gray`) or 3 bit (one bit each for R/G/B, 8 colours, `color`).
- The decoder reads only the **cell centre** and applies a threshold (bw: 128; gray: 3 limits; color: per channel). Larger cells = more robust, less data.
- Protection: Reed-Solomon per block (interleaved within the frame), CRC32 per frame, sha256 + size of the whole file in the stream header.
- Principle: **a loud error rather than a wrong file.** Never output wrong data unnoticed.
- No state between runs: input = file path, output = file path; everything needed for decoding is in the video.

## 3. What lives where (layers) – target structure

```
src/vidstore/
  domain/   pure business logic, no I/O, no images, no CLI, no av
    profiles.py   profiles/presets, validation (cell, resolution, fps, repetition, parity, strength)
    capacity.py   how many payload bytes per frame, frame/duration calculation
    chunking.py   file -> equally sized pieces, padding of the last one
    header.py     frame header (sync, type, index, length, CRC), stream metadata (name, size, sha256), BOOT record
    fec.py        Reed-Solomon wrapper, interleaving
    errors.py     VidstoreError + subclasses (expected errors)
  codec/    bytes <-> pixel grid (numpy); must NOT import av
    grid.py           cell grid, border/checkerboard, thresholds
    frame_encoder.py  message -> image
    frame_decoder.py  image -> message (sample the centre, rescaling)
    stream.py         iter_stream_frames (BOOT/META/DATA incl. repetition), StreamDecoder
  video/    the only place with PyAV (av)
    writer.py   write mp4 (H.264, libx264, CRF 18, yuv420p, constant fps)
    reader.py   read frames
    carrier.py  carrier film as an endless frame source (later)
  cli/      thin: Typer commands (app.py), use cases + checks + messages (pipeline.py)
tests/      mirrors the layers: domain/ codec/ video/ cli/
```
Dependencies only point downwards: `cli -> codec/video -> domain`. **Check automatically** (import-linter): domain imports nothing from codec/video/cli; only `video` imports `av`. The error message must name the rule and the remedy.

## 4. What happens where (flows)

**Frame (one message per image):** `Sync 0xA5 | type | index u32 | length u32 | CRC32 u32 | payload`. Type = `BOOT` (settings), `META` (file name, size, sha256; msgpack/msgspec, possibly several frames), `DATA` (content). The **sync byte** is needed: otherwise a white/empty image can be corrected by Reed-Solomon to the zero word and crc32(nothing)=0 would make it count as a valid empty frame (a real bug in the first attempt, regression test mandatory).
**Stream:** `BOOT x4 | META x m | DATA x d`, every logical frame shown `repeat` times (adjustable "flicker"). BOOT: fixed layout readable without prior knowledge (bw, cell 16, parity 32, image resolution); contains colour depth, cell size, fps, repetition, parity, metadata length, original resolution, carrier flag, strength, format version.
**Error correction:** blocks ≤255 bytes (of which `nsym` parity), interleaved within the frame; up to `nsym/2` wrong bytes per block can be corrected; beyond that the frame fails loudly. `--fec` default 32, `youtube` 64.

**Encode:** (1) The pipeline checks input, options, output path. (2) Read pass 1: sha256 + size → exact frame count/duration (`info` shows it in advance). (3) `iter_stream_frames` delivers frame by frame (constant memory). (4) The writer writes to `<out>.part`. (5) **Self-validation:** `.part` is decoded and sha256 compared; only on a match `os.replace` onto the output, otherwise clean up + exit 1. `--no-verify` skips this.
**Decode:** look for BOOT (up to 300 frames, otherwise "no vidstore header") → for smaller delivery (720p/480p) try common sizes with the same aspect ratio, then scale back bilinearly (numpy) to the original resolution → per frame check sync/length/CRC, correct RS, skip copies and remaining BOOT frames, report missing indices → write to `<out>.part` → check size + sha256 → only then rename. Output name optional (otherwise the stored name).

**Carrier film (`--carrier`, optional, late):** differential coding: two neighbouring cells = 1 symbol; `centre` = film value (clamped to [strength, 255−strength]), `left = centre ± strength`, `right = centre ∓ strength`; the decoder only compares neighbours → does not need the film. `--strength` 8–120 (default 32). The film is scaled by a cover crop, mapped to fps by timestamp, looped/cut (the data determines the length). BOOT frames stay pure b/w without the film. Capacity roughly halves.

## 5. CLI
```
vidstore encode <file> <out.mp4> [--preset NAME] [--color 1|2|3] [--cell-size N] [--resolution WxH]
                                 [--fps N] [--repeat N] [--fec N] [--carrier film.mp4] [--strength N] [--force] [--no-verify]
vidstore decode <video.mp4> [<out>]
vidstore verify <file> <video.mp4>
vidstore info   <file|video>      # capacity, duration, profile, sha256
vidstore presets
```
Presets: `bw-hd` (default), `bw-4k`, `color-hd`, `youtube` (1080p, b/w, cell 16, 30 fps, repetition 2, FEC 64). Every option overrides the preset. Expected errors → own class → short message + exit 1, no stack trace. Output is never input/carrier/the video to decode, **not even with `--force`** (data loss in the first attempt through swapped arguments).

## 6. Testable business rules (course criterion ≥ 3, with edge cases)
| Rule | Edge cases |
|---|---|
| Capacity/duration per profile | cell does not divide the resolution (remainder stays white), image too small (at least 1 payload byte), colour depth 1/2/3, repetition lengthens |
| Chunking | empty file, 1 byte, exactly 1 frame, 1 frame + 1 byte, padding |
| Error correction | no damage, exactly at the limit, beyond it → fail loudly |
| Frame header | empty image ≠ frame, truncated, wrong CRC, missing index |
| Profile validation | limits on both sides (strength 8/120 ok, 7/121 not), unknown preset |
| Output protection | `--force` changes nothing, swapped arguments |
| Integrity | sha256/size differs, video ends too early, more data than announced |

## 7. Technology (proposal from attempt 1, to be confirmed again in the new attempt)
Python 3.13 + uv · Typer (CLI) · numpy · PyAV (`av`, ffmpeg in the wheel) · reedsolo · msgspec · stdlib `struct`/`zlib`/`hashlib` · tests: pytest, Hypothesis, pytest-cov; ffmpeg CLI only as a test tool (compression simulation) · ruff, mypy strict, import-linter · `just` as entry point (`just check` = one check command: ruff, mypy, import-linter, pytest) · PyInstaller for a binary · week 8: pip-audit, pip-licenses, gitleaks.
New dependencies only after discussion; check each one (exists, needed, current, licence). **Licence:** PyAV bundles ffmpeg/x264 (GPL parts possible) → clarify before distributing the binary (fallback: LGPL encoder).
The stack is a team decision (decision log in `docs/architektur.md`); this only records what worked.

## 8. Story order (authoritative: `docs/backlog.md`; the team decides)
0 walking skeleton · 1 chunking + frame message (spec 01, implemented) · 2 Reed-Solomon error correction (spec 02, implemented) · 3 grid/codec · 4 streaming + safe output · 5 presets/options · 6 `youtube` preset + robustness test · 7 `verify`/`info`/error messages — **MVP line** — 8 rescaling · 9 binary · 10 carrier film · 11 speed-up.
As of 2026-11-13: chunking, frame header and error correction are implemented and tested as standalone, replaceable `domain` modules (see `docs/architektur.md`, section data format and error correction).

## 9. Open decisions (clarify before the project profile)
1. **Persistent data (course criterion 1).** Attempt 1 deliberately had no database ("stateless") and wanted to clarify this with the lecturer; whether this was part of the feedback for the restart is **not known**. Ask Marco / reread the feedback. Options the team has to decide: (a) agree the deviation with the lecturer; (b) add a real persistence part, e.g. an SQLite library for jobs/presets/measurement series ("experiment log": profile → measured capacity/survival rate at CRF X); (c) a different project. The agent had proposed SQLite for presets/job history in attempt 1, the team rejected it. Do not decide on your own.
2. Target platform preset: 1080p30 or 720p? (The error correction default `nsym` 32/`youtube` 64 is a proposal.)
   *Decided 2026-11-13 (agent, team still to confirm):* error correction = Reed-Solomon with `reedsolo`, interleaved (spec 02).
3. Team names and date for the project profile (Marco Brandt, Carlo Derouaux).
4. Agree the idea with the lecturer (week 4).

## 10. Lessons from attempt 1 (agent mistakes – avoid this time)
- Scaffold stubs: incomplete docstrings → run ruff/mypy before committing. `git add -A` picked up a course folder → **stage files selectively**, check `git status`/`git show --stat` before committing.
- A blank image counted as a valid frame → sync byte + regression test.
- BOOT copies were read as data frames when the data profile resembled the BOOT layout → regression test.
- The rescale search scaled every frame of a non-vidstore video up to 4K (minutes) → candidates only for the first frames; secure hot paths with a runtime test right away.
- Test helpers with Python pixel loops (>2 min) → vectorise (numpy).
- `--force` only checked "output exists", not "output is input" → for every command with several file arguments and overwriting, ask right away: what happens with swapped arguments?
- A PyInstaller binary with `cli/app.py` as entry point printed nothing (`app()` never called) → smoke test for the binary (`just test-binary`); when told "it doesn't work", first ask for the build type/version.
- `just` recipes: an optional positional parameter swallowed `--force` → variables/`*OPTIONS` instead of positional parameters.
- Errors were mostly noticed by tests, not by reading → tests first, take diff review seriously.
- The spec was approved by only one person after the implementation and written after the code → this time: **spec first, approval by both team members (names + date)**, then tests, then code.
- The persistence criterion was only addressed late → clarify early (§9).
- Measurements (strength, robustness) only with a synthetic carrier → check with a real film.

## 11. Documentation duties (reminder)
After every step: architecture decisions into the decision log, **including rejected agent proposals**; make deliberate decisions against the agent visible. Commits only when told; both people commit under their own name.
