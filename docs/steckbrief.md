# Project profile – vidstore

**Team:** Marco Brandt, Carlo Derouaux · **As of:** 2026-12-06 (project completion; approval of the idea and the specs by both members is still pending)

## Vision
For tech enthusiasts who want to find out how far video can be pushed as a data channel, vidstore is a command-line experiment (with a local web UI) that stores any file as an mp4 video of pixel grids and restores it bit-exactly, even after a video platform has re-encoded it.

## Target audience and usage scenario
Tech enthusiasts and students who want to measure limits: how many bits fit into one frame, how much compression a pattern survives, how strong the error correction has to be. Users run `vidstore encode file out.mp4`, put the video somewhere (e.g. on a video platform) and get the file back later with `vidstore decode out.mp4`; both directions check themselves with a checksum. It is an experiment, not a reliable archive.

## Core features (from the user's point of view)
1. I can turn a file of any size into an mp4 video and get it back (streaming, constant memory).
2. I choose colour depth, cell size, resolution, frame rate, repetition and error correction, or I take a preset (`bw-hd`, `bw-4k`, `color-hd`, `youtube`).
3. The `youtube` preset survives lossy re-encoding and scaling (Reed-Solomon error correction).
4. Encode and decode check themselves (CRC per frame, sha256 per file) and give understandable errors instead of wrong data.
5. With `--carrier film.mp4` the result looks like a film.
6. `just serve` starts a local web UI (upload, convert with all options, progress, cancel, download); everything also runs as a container.

## Scope
| In scope | Deliberately out of scope |
|---|---|
| Commands `encode`, `decode`, `verify`, `info`, `presets`, `serve` | Graphical desktop application (the local web UI is in scope) |
| Streaming for large files | Audio in the video |
| Presets and options | Encryption of the data |
| Chunking, frame header with CRC, Reed-Solomon error correction (interleaved) | Repairing dropped frames, crop detection |
| Rescaling common platform sizes | Guarantee that a platform accepts the video (terms of use) |
| Carrier film mode, local web UI, container image | Database/state between runs (see criteria check, open) |

## Criteria check
| Criterion | Status |
|---|---|
| Persistent data | **OPEN, not met:** vidstore is stateless (file in, video out). A decision is needed: agree the deviation with the lecturer or add a persistence part (e.g. an SQLite experiment log). See `docs/projekt-briefing.md` §9. |
| ≥ 3 testable business rules with edge cases | Met (implemented and tested): chunking (empty, 1 byte, exactly one chunk, +1), frame header (sync, CRC, length, index limits), error correction (limit per block, burst, damage beyond it fails loudly). Further: capacity, profile limits, output protection. |
| Runnable | `just setup`, `just check` (lint, types, architecture rules, tests), `uv run vidstore ...`; documented in the README. |

## Risks and open questions
- Persistent data (see above) – the main risk for the assessment.
- Platform compression is lossy and unpredictable: measured (backlog story 6) and tested externally by Marco on 2026-12-06 with real uploads to YouTube, WhatsApp and Instagram, with the result that it works as intended on all three; a platform may still re-encode videos differently or delete them.
- Licence: PyAV (BSD-3) bundles FFmpeg 9.0.2 with the libx264 encoder, and x264 is under the GPL. This has not been checked legally for distributing the container image.
- Terms of use of video platforms.
- Specs 01–11 are implemented but not yet approved by both team members.
- Security analysis (2026-12-05, `docs/sicherheit.md`): 7 findings measured and fixed (story 13, spec 11). Deliberately not taken on: access by foreign web pages and a `--host` warning (the web UI only runs locally). Low-severity leftovers are listed in the analysis.

## Change log
| Date | Change compared with the first version | Reason |
|---|---|---|
| 2026-11-13 | First version, derived from the project briefing | Fresh start after feedback on the first attempt |
| 2026-12-05 | New risk: security findings S1–S7 open (story 13) | Security and stability analysis, `docs/sicherheit.md` |
| 2026-12-06 | Completion: scope extended by web UI and container, unimplemented items dropped (binary, crop/frame repair, resuming encodes), risks updated | Project completion; platform test validated externally by Marco |
