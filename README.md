# vidstore

vidstore stores any file as an mp4 video and restores it bit-exactly. The video consists of frames with black and white (or coloured) cells that carry the bytes of the file. It survives re-encoding and downscaling, for example by YouTube, WhatsApp or Instagram. A video can also look like an ordinary film (`--carrier`). When you restore a file, you get either exactly the original or a clear error message, never a wrong file.

There is a command-line tool (`encode`, `decode`, `verify`, `info`, `presets`) and a local web UI. vidstore is an experiment (project WP057 "Software mit KI entwickeln"), not an archive: a platform may delete videos or compress them harder than the error correction can handle.

## Usage

Turn a file into a video and get it back:
```
vidstore encode data.zip data.mp4
vidstore decode data.mp4 restored.zip
```
Web UI: run `just serve` and open `http://localhost:3000` (Docker variant below).

All commands:
```
vidstore encode INPUT OUTPUT.mp4 [--preset bw-hd|bw-4k|color-hd|youtube] [--color 1-3] [--cell-size 4-64]
                                 [--resolution WxH] [--fps 1-60] [--repeat 1-10] [--fec 2-254] [--force] [--no-verify]
                                 [--carrier FILM.mp4] [--strength 8-120]
vidstore decode VIDEO [OUTPUT] [--force]
vidstore verify FILE VIDEO
vidstore info FILE [profile options as for encode]     # compute size and duration in advance
vidstore presets
```
`vidstore <command> --help` shows details and an example. Errors appear as `Error: …` with exit code 1. An output never overwrites the input, the carrier film or the video, not even with `--force`. With `--carrier` the video looks like the film (1 or 3 bit, about half the capacity); `decode` does not need the film. For video platforms, use `--preset youtube`.

## Installation A: locally with uv

**Requirements**
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (≥ 0.11; manages Python and all packages), e.g. `brew install uv` or `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [just](https://just.systems/) (≥ 1.27, for command groups), e.g. `brew install just` or `uv tool install rust-just`
- Python 3.13 does **not** have to be installed beforehand: uv downloads it when needed (`.python-version`).
- **No** ffmpeg needed: PyAV ships the ffmpeg libraries (also for the tests).

**Set up and start**
```
git clone https://github.com/CodeMarco05/vid-store.git
cd vid-store
just setup                 # = uv sync: Python 3.13 + all dependencies exactly as in uv.lock into .venv/
just check                 # lint, types, architecture rules, fast tests (as in CI)
uv run vidstore --help     # the command line (or: just run --help)
just serve                 # web UI on http://localhost:3000 (other port: just serve --port 8080)
```
Without just, everything also works directly with uv: `uv sync`, `uv run vidstore serve`, `uv run pytest -m "not slow"`.

## Installation B: with Docker

**Requirement:** Docker (Docker Desktop or Engine with Compose v2). uv, Python and just are not needed for this.

```
docker build -t vidstore:local .                               # build the image
docker run --rm --init -p 127.0.0.1:3000:3000 vidstore:local   # web UI on http://localhost:3000, Ctrl+C stops it
```
Command line in the container, files from the current folder:
```
docker run --rm -v "$PWD:/data" -w /data vidstore:local encode data.zip data.mp4
docker run --rm -v "$PWD:/data" -w /data vidstore:local decode data.mp4 restored.zip
```
With Docker Compose (in the background, other port with `VIDSTORE_PORT=8080`):
```
docker compose up --build -d     # start
docker compose down              # stop; uploaded files are gone afterwards
```
Short forms: `just docker-build`, `just docker-serve [PORT]`, `just docker-run encode …`, `just compose-up`, `just compose-down`.

The port is only published on `127.0.0.1`, so it is reachable from this machine only. The image runs without root rights, contains only the finished program (no sources, no uv) and checks itself with a health check.

## just commands
`just` without an argument lists all commands, grouped. Always call `just` in the project folder: relative paths are relative to it, and `decode` without OUTPUT writes there.

| Group | Commands |
|---|---|
| Web UI | `just serve` (http://localhost:3000, other port: `just serve --port 8080`; limits: `--max-upload-mb`, `--max-workspace-mb`, `--max-disk-mb`): upload files, convert with all options, decode, verify, download; everything lives in a temporary folder that is deleted on exit |
| 1 Video | `just video IN OUT.mp4`, `video-youtube`, `video-color`, `video-4k`, `decode VIDEO [OUT]`, `verify IN VIDEO`, `info IN`, `presets`, `run …` (any `vidstore` command) |
| 2 Carrier film | `just transform IN OUT.mp4`, `transform-color`, `transform-subtle` (strength 16), `transform-strong` (64), `transform-youtube`; film: `sample/carrier.mp4` or `CARRIER=film.mp4 just transform …` |
| 3 Showcase | `just showcase-all` (all examples: creates a sample text and film in `sample/`, encodes, decodes, compares with `cmp`; about 1.5 min), individually `showcase-video`, `showcase-transform`, `showcase-strength` …; `sample-text`, `sample-film` |
| 4 Development | **`just check`** (lint, types, architecture rules, fast tests – locally as in CI), `setup`, `test`, `test-all`, `coverage`, `fmt`, `clean` |
| 5 Container | `docker-build`, `docker-serve [PORT]`, `docker-run …`, `compose-up`, `compose-down` |

Additional options are passed through, e.g. `just video data.zip data.mp4 --force --fps 24`. `sample/` is generated and never checked in.

---

# Technical part

Further material: [`docs/projekt-briefing.md`](docs/projekt-briefing.md), [`docs/architektur.md`](docs/architektur.md), [`docs/steckbrief.md`](docs/steckbrief.md), [`docs/backlog.md`](docs/backlog.md), specs in [`docs/specs/`](docs/specs/), [`docs/sicherheit.md`](docs/sicherheit.md).

## How it works

vidstore turns any file into a video in which every frame is a grid of large black/white (or coloured) cells. Each cell carries 1 to 3 bits. Because the video may be re-encoded lossily (e.g. by a video platform), everything is protected several times over, and when restoring, a wrong file is never produced: either it matches bit for bit, or there is a clear error message.

### Flow

```
encode:  file → pieces (chunks) → message (header + CRC32) → Reed-Solomon (interleaved)
              → bits → cells → RGB image → H.264 (libx264, CRF 18, yuv420p) → <out>.mp4.part
              → self-check (the new video is decoded, sha256 compared) → renamed atomically
decode:  mp4 → frames → (find size, rescale if needed) → read cells → Reed-Solomon → CRC32
              → file pieces into <out>.part → check size and sha256 → renamed atomically
```

Writing always goes to a `.part` file, which only replaces its target via `os.replace` after the checks passed. On any error (including an abort) it is deleted, and an existing output file stays unchanged. The input is read in pieces and processed frame by frame, so memory use does not depend on the file size.

### Layout of the video

`BOOT × 4 | META × m | DATA × d`, and each of these frames is shown `repeat` times in a row (2 times for `youtube`; a damaged copy is replaced by the other).

| Part | Content |
|---|---|
| **BOOT** | fixed representation (1 bit, cell 16, 32 parity bytes) so that the decoder can read the settings without prior knowledge. 13 bytes: format version, colour depth, cell size, fps, repetition, parity, width, height, number of META frames, flags (carrier film) |
| **META** | file name, size and sha256 as msgpack (a name with a path separator, `.`/`..` or control characters is rejected at encode and at decode) |
| **DATA** | the file, split into pieces of equal size; the last one is shorter |

Every frame contains exactly one **message** of fixed size: `sync 0xA5 · type · index · length · CRC32 of the payload` (14-byte header, big-endian), then the payload, padded with zeros. The sync byte makes sure that an empty white or black frame never passes as a valid message.

### The frame (grid)

- A ring of one cell around the image is a checkerboard; inside, the data cells run row by row from the top left, MSB first. Bit 1 = dark.
- 1 bit: black/white. 2 bit: four grey levels (255/170/85/0; not robust against loss of contrast). 3 bit: one bit per colour channel (8 colours).
- What is read is the **mean of the inner square** of each cell (the margin of `cell/4` pixels is ignored, because compression artefacts sit there), decided with the threshold 128. Larger cells are more robust but carry less data.
- Payload per frame (after subtracting parity and header), 30 frames per second:

| Preset | Resolution | Bit | Cell | Rep. | Parity | Payload bytes/frame | Data rate |
|---|---|---|---|---|---|---|---|
| `bw-hd` (default) | 1920×1080 | 1 | 8 | 1 | 32 | 3430 | ≈ 103 KB/s |
| `bw-4k` | 3840×2160 | 1 | 8 | 1 | 32 | 13983 | ≈ 420 KB/s |
| `color-hd` | 1920×1080 | 3 | 8 | 1 | 32 | 10352 | ≈ 310 KB/s |
| `youtube` | 1920×1080 | 1 | 16 | 2 | 64 | 688 | ≈ 10 KB/s |

For comparison, measured (1 MB, `bw-hd`, one process, 10 cores): encode including self-check ≈ 17.5 s, decode ≈ 7.6 s.

### Error protection in several stages

1. **Reed-Solomon** (library `reedsolo`): blocks of at most 255 bytes, of which `parity` are check bytes; up to `parity/2` wrong bytes are corrected per block. The blocks are **interleaved**, so contiguous damage (one compression block) hits many blocks a little instead of one completely. If a block can no longer be saved, the frame fails loudly.
2. **CRC32** per message catches the rare miscorrection; **sync byte** and type check that it is a vidstore message at all.
3. **Repetition:** if one copy is unreadable, the next one steps in.
4. **Order and gaps:** missing, duplicate or swapped frames are detected and named ("missing data frames: 5, 6 …"); a frame with the same index but different content is an error.
5. **sha256 and size** of the whole file at the end. Only when everything matches is the output created.

### Special cases

- **Downscaled videos:** platforms often deliver 720p or 480p. In the first three frames the decoder additionally tries the usual sizes with the same aspect ratio (4K down to 360p, plus four 4:3 sizes), accepts one only if the size stored in BOOT matches, and then scales every frame back to the original size bilinearly (numpy). The original must be one of these standard sizes.
- **Carrier film (`--carrier`):** every two neighbouring cells carry one bit: left `centre + strength`, right `centre − strength` (centre = the film's colour at that spot). Only `left − right > 0` is read; the film is not needed for decoding. The film is cropped to size, mapped to the frame rate by timestamp and repeated. The capacity roughly halves; grey levels are not allowed here.
- **Output protection:** the output is never the input, the carrier film or the video, not even with `--force` or via a symlink.

### Program structure

```
cli (Typer)      web (FastAPI + page)         ← two interfaces, unaware of each other
        \            /
         service        path checks, VideoTranscoder (.part, self-check, progress)
        /          \
   codec (numpy)    video (PyAV)               images ↔ bytes   |   images ↔ mp4, carrier film
        \          /
          domain        pure business logic: profiles, capacity, chunking, header, Reed-Solomon, error classes
```

The layers may only depend downwards; `import-linter` enforces this on every `just check` (for example: `domain` knows neither images nor video, only `video` imports PyAV). Replaceable parts are hidden behind protocols (`Chunker`, `ErrorCorrector`, `Transcoder`) so that tests do not need a real video.

### Web UI (`just serve`)

- A FastAPI application with a static page (plain HTML/CSS/JS, no build step, Courier Prime font). By default it only listens on `127.0.0.1`.
- All files live in a **temporary folder** under random IDs (the file name is only a data field) and are deleted on exit.
- Converting, decoding and verifying run as **jobs** one after another in a worker thread. The page polls status, progress and estimated remaining time every second; jobs can be cancelled.
- API: `GET /api/presets`, `GET/POST /api/files`, `GET/DELETE /api/files/{id}`, `POST /api/info`, `GET/POST /api/jobs`, `GET /api/jobs/{id}`, `POST /api/jobs/{id}/cancel`. Errors always come as `{"error": "…"}`, never as a stack trace.

### Security and limits

- Whatever comes from a video is foreign input: names, sizes and indices are checked, and large values in the video do not produce large lists in memory.
- Web UI limits: 1 GB per upload, 2 GB for all uploads, 8 GB for all files together (`--max-upload-mb`, `--max-workspace-mb`, `--max-disk-mb`), at least 256 MB free space, at most 20 waiting jobs; uploads need a `Content-Length`.
- The container image runs without root rights, `compose.yaml` publishes the port locally only.
- The measurements and the fixed findings are in [`docs/sicherheit.md`](docs/sicherheit.md).
- vidstore is an experiment, not an archive: a platform may delete videos or compress them harder than the error correction can handle. Then decoding fails loudly, and no wrong file is produced.
