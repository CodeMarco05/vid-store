# vidstore: store any file as an mp4 video of pixel grids and restore it bit-exactly.
# Run `just` to list all commands, grouped by purpose.

# Film used by the transform commands; override per call: CARRIER=other.mp4 just transform ...
carrier := env("CARRIER", "sample/carrier.mp4")

# List all commands (default)
default:
    @just --list --unsorted

# ---------------------------------------------------------------------------
# 1. Plain video: the file becomes a video of black/white or coloured cells
#    usage: just video INPUT OUTPUT.mp4 [--force] [more vidstore options]
# ---------------------------------------------------------------------------

# File -> video with the default preset bw-hd (1080p, black/white, 8 px cells)
[group('1 video')]
video INPUT OUTPUT *OPTIONS:
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} {{ OPTIONS }}

# File -> video made to survive a platform re-encode (big cells, repeated frames, strong FEC)
[group('1 video')]
video-youtube INPUT OUTPUT *OPTIONS:
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --preset youtube {{ OPTIONS }}

# File -> video with 8 colours per cell: 3x the data per frame, less robust
[group('1 video')]
video-color INPUT OUTPUT *OPTIONS:
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --preset color-hd {{ OPTIONS }}

# File -> 4K black/white video: the most data per frame
[group('1 video')]
video-4k INPUT OUTPUT *OPTIONS:
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --preset bw-4k {{ OPTIONS }}

# Video -> original file (OUTPUT optional: the stored file name in the current folder)
[group('1 video')]
decode VIDEO *OUTPUT:
    uv run vidstore decode {{ VIDEO }} {{ OUTPUT }}

# Check that a video contains exactly the given file (writes nothing)
[group('1 video')]
verify INPUT VIDEO:
    uv run vidstore verify {{ INPUT }} {{ VIDEO }}

# Show how big and how long the video for a file would be
[group('1 video')]
info FILE *OPTIONS:
    uv run vidstore info {{ FILE }} {{ OPTIONS }}

# List the presets with their payload per frame
[group('1 video')]
presets:
    uv run vidstore presets

# Any vidstore command, e.g. `just run encode in.zip out.mp4 --fps 24`
[group('1 video')]
run *ARGS:
    uv run vidstore {{ ARGS }}

# Start the web UI on http://localhost:3000 (other port: `just serve --port 8080`)
[group('1 video')]
serve *OPTIONS:
    uv run vidstore serve {{ OPTIONS }}

# ---------------------------------------------------------------------------
# 2. Film transform: the result looks like a film, the file hides in its pixels
#    The film is sample/carrier.mp4 (create it with `just sample-film`) or CARRIER=...
#    It is never overwritten. usage: just transform INPUT OUTPUT.mp4 [--force]
# ---------------------------------------------------------------------------

# File -> video that looks like the film (1 bit per cell pair, strength 32)
[group('2 film transform')]
transform INPUT OUTPUT *OPTIONS: _need-carrier
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --carrier {{ carrier }} {{ OPTIONS }}

# Same with colour coding: 3 bits per cell pair, shorter video, a bit less robust
[group('2 film transform')]
transform-color INPUT OUTPUT *OPTIONS: _need-carrier
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --carrier {{ carrier }} --color 3 {{ OPTIONS }}

# Subtle texture (strength 16): closest to the film, least robust against compression
[group('2 film transform')]
transform-subtle INPUT OUTPUT *OPTIONS: _need-carrier
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --carrier {{ carrier }} --strength 16 {{ OPTIONS }}

# Strong texture (strength 64): clearly visible pattern, most robust
[group('2 film transform')]
transform-strong INPUT OUTPUT *OPTIONS: _need-carrier
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --carrier {{ carrier }} --strength 64 {{ OPTIONS }}

# Film transform for platform re-encoding (youtube preset, strength 40)
[group('2 film transform')]
transform-youtube INPUT OUTPUT *OPTIONS: _need-carrier
    uv run vidstore encode {{ INPUT }} {{ OUTPUT }} --preset youtube --carrier {{ carrier }} --strength 40 {{ OPTIONS }}

# ---------------------------------------------------------------------------
# 3. Showcases: ready-made examples with generated sample data, results in sample/out/
#    Each one encodes, decodes again and compares with the original (cmp).
# ---------------------------------------------------------------------------

# Generate a markdown text sized for about SECONDS seconds of film video
[group('3 showcase')]
sample-text SECONDS="5" OUTPUT="sample/short-text.md":
    uv run python scripts/make_sample.py text {{ SECONDS }} {{ OUTPUT }}

# Generate a synthetic film (moving gradient) to use as carrier
[group('3 showcase')]
sample-film OUTPUT="sample/carrier.mp4" SECONDS="4":
    uv run python scripts/make_sample.py film {{ OUTPUT }} --seconds {{ SECONDS }}

# Showcase: plain video with the default preset
[group('3 showcase')]
showcase-video: _tiny-text
    mkdir -p sample/out
    just video sample/tiny-text.md sample/out/video.mp4 --force
    just _restore sample/out/video.mp4 sample/tiny-text.md

# Showcase: plain video made for platforms
[group('3 showcase')]
showcase-video-youtube: _tiny-text
    mkdir -p sample/out
    just video-youtube sample/tiny-text.md sample/out/video-youtube.mp4 --force
    just _restore sample/out/video-youtube.mp4 sample/tiny-text.md

# Showcase: plain video with colour cells
[group('3 showcase')]
showcase-video-color: _tiny-text
    mkdir -p sample/out
    just video-color sample/tiny-text.md sample/out/video-color.mp4 --force
    just _restore sample/out/video-color.mp4 sample/tiny-text.md

# Showcase: film transform
[group('3 showcase')]
showcase-transform: _short-text _carrier
    mkdir -p sample/out
    just transform sample/short-text.md sample/out/transform.mp4 --force
    just _restore sample/out/transform.mp4 sample/short-text.md

# Showcase: film transform with colour coding
[group('3 showcase')]
showcase-transform-color: _short-text _carrier
    mkdir -p sample/out
    just transform-color sample/short-text.md sample/out/transform-color.mp4 --force
    just _restore sample/out/transform-color.mp4 sample/short-text.md

# Showcase: subtle and strong texture side by side, to compare them
[group('3 showcase')]
showcase-strength: _short-text _carrier
    mkdir -p sample/out
    just transform-subtle sample/short-text.md sample/out/transform-subtle.mp4 --force
    just transform-strong sample/short-text.md sample/out/transform-strong.mp4 --force
    just _restore sample/out/transform-subtle.mp4 sample/short-text.md
    just _restore sample/out/transform-strong.mp4 sample/short-text.md

# Showcase: film transform made for platform re-encoding
[group('3 showcase')]
showcase-transform-youtube: _tiny-text _carrier
    mkdir -p sample/out
    just transform-youtube sample/tiny-text.md sample/out/transform-youtube.mp4 --force
    just _restore sample/out/transform-youtube.mp4 sample/tiny-text.md

# Showcase: run all of the above one after the other
[group('3 showcase')]
showcase-all: showcase-video showcase-video-youtube showcase-video-color showcase-transform showcase-transform-color showcase-strength showcase-transform-youtube
    @echo "All showcase videos are in sample/out/"

# ---------------------------------------------------------------------------
# 4. Development (the same recipes run in CI)
# ---------------------------------------------------------------------------

# THE check command: lint, format check, types, architecture rules, fast tests
[group('4 development')]
check: lint types arch test

# Install the environment from uv.lock
[group('4 development')]
setup:
    uv sync

# Fast tests (skips tests marked slow)
[group('4 development')]
test:
    uv run pytest -m "not slow"

# Fast tests with a JUnit report (used by CI)
[group('4 development')]
test-ci:
    uv run pytest -m "not slow" --junitxml=report.xml

# All tests including the slow ones (real presets, re-encoding, timing; about 1 minute)
[group('4 development')]
test-all:
    uv run pytest

# Tests with a coverage report
[group('4 development')]
coverage:
    uv run pytest -m "not slow" --cov=vidstore --cov-report=term-missing

# Lint and format check
[group('4 development')]
lint:
    uv run ruff check .
    uv run ruff format --check .

# Auto-fix lint issues and format the code (formats even if some lint issues remain)
[group('4 development')]
fmt:
    -uv run ruff check --fix .
    uv run ruff format .

# Static type check (strict)
[group('4 development')]
types:
    uv run mypy src tests scripts

# Architecture rules (domain stays pure, only the video adapter imports PyAV)
[group('4 development')]
arch:
    uv run lint-imports

# Remove generated files (sample/ is generated too and is never committed)
[group('4 development')]
clean:
    rm -rf sample/out .pytest_cache .ruff_cache .mypy_cache .coverage report.xml

# ---------------------------------------------------------------------------
# 5. Container (needs Docker): same image as the manual CI job builds
# ---------------------------------------------------------------------------

# Build the image vidstore:local from the Dockerfile
[group('5 container')]
docker-build:
    docker build -t vidstore:local .

# Run the web UI in a container on http://localhost:PORT (Ctrl+C stops and cleans up)
[group('5 container')]
docker-serve PORT="3000": docker-build
    docker run --rm --init -p 127.0.0.1:{{ PORT }}:3000 vidstore:local

# Any vidstore command in the container, files from the current folder, e.g. `just docker-run encode a.zip a.mp4`
[group('5 container')]
docker-run *ARGS: docker-build
    docker run --rm -v "$PWD:/data" -w /data vidstore:local {{ ARGS }}

# Start the web UI with docker compose in the background (VIDSTORE_PORT=8080 for another port)
[group('5 container')]
compose-up:
    docker compose up --build --detach

# Stop the compose service and remove its container (uploaded files are gone)
[group('5 container')]
compose-down:
    docker compose down

# ---------------------------------------------------------------------------
# helpers (hidden from the list)
# ---------------------------------------------------------------------------

[private]
_need-carrier:
    @test -f "{{ carrier }}" || { echo "Film not found: {{ carrier }} (run 'just sample-film' or set CARRIER=...)"; exit 1; }

# the showcases create the sample film if it is missing
[private]
_carrier:
    @test -f "{{ carrier }}" || just sample-film "{{ carrier }}"

[private]
_short-text:
    @test -f sample/short-text.md || just sample-text 5 sample/short-text.md

[private]
_tiny-text: _short-text
    @test -f sample/tiny-text.md || head -c 30000 sample/short-text.md > sample/tiny-text.md

# decode VIDEO next to itself and compare with ORIGINAL
[private]
_restore VIDEO ORIGINAL:
    uv run vidstore decode {{ VIDEO }} {{ VIDEO }}.restored --force
    cmp {{ ORIGINAL }} {{ VIDEO }}.restored
    @echo "OK: {{ VIDEO }} restores {{ ORIGINAL }} bit-exactly"
