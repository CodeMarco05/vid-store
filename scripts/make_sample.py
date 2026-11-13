"""Generate sample data for the showcase recipes in the justfile (not part of the product).

    uv run python scripts/make_sample.py text SECONDS OUTPUT   # markdown sized for SECONDS of video
    uv run python scripts/make_sample.py film OUTPUT           # synthetic carrier film (mp4)

Both are deterministic, so the same command always gives the same file.
"""

import argparse
import random
from pathlib import Path

import numpy as np

from vidstore.domain.capacity import payload_per_frame
from vidstore.domain.profiles import Profile, resolve_profile
from vidstore.video.writer import write_video

WORDS = [
    "video",
    "frame",
    "cell",
    "pixel",
    "grid",
    "parity",
    "block",
    "carrier",
    "film",
    "stream",
    "header",
    "checksum",
    "platform",
    "compression",
    "encode",
    "decode",
    "restore",
    "bit",
    "byte",
    "colour",
    "gray",
    "sample",
    "chunk",
    "index",
    "repeat",
    "strength",
    "robust",
    "lossless",
    "square",
    "border",
    "signal",
    "noise",
    "reed",
    "solomon",
]


def text_size(seconds: float, profile: Profile) -> int:
    """Bytes that fill about ``seconds`` of video with ``profile`` (data frames only)."""
    frames = seconds * profile.fps / profile.repeat
    return max(1, int(frames * payload_per_frame(profile)))


def sample_text(size: int, seed: int = 7) -> str:
    """Markdown text of exactly ``size`` bytes (ASCII), built from paragraphs of words."""
    rng = random.Random(seed)
    parts = ["# vidstore sample text\n\n"]
    length = len(parts[0])
    section = 1
    while length < size:
        if rng.random() < 0.1:
            block = f"## Section {section}\n\n"
            section += 1
        else:
            words = [rng.choice(WORDS) for _ in range(rng.randint(20, 60))]
            block = " ".join(words).capitalize() + ".\n\n"
        parts.append(block)
        length += len(block)
    return "".join(parts)[:size]


def film_frames(width: int, height: int, count: int) -> list[np.ndarray]:
    """A moving colour gradient with a bouncing bright disc: something that looks like a film."""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    frames = []
    for index in range(count):
        phase = index / max(1, count)
        red = 128 + 100 * np.sin(2 * np.pi * (x / width + phase))
        green = 128 + 100 * np.sin(2 * np.pi * (y / height + phase / 2))
        blue = 128 + 100 * np.cos(2 * np.pi * ((x + y) / (width + height) - phase))
        image = np.stack([red, green, blue], axis=2)
        cx = width * (0.2 + 0.6 * abs(np.sin(np.pi * phase)))
        cy = height * (0.3 + 0.4 * abs(np.cos(np.pi * phase * 2)))
        disc = (x - cx) ** 2 + (y - cy) ** 2 < (height / 6) ** 2
        image[disc] = [250, 240, 200]
        frames.append(np.clip(image, 0, 255).astype(np.uint8))
    return frames


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="kind", required=True)
    text = sub.add_parser("text", help="markdown text sized for SECONDS of carrier video")
    text.add_argument("seconds", type=float)
    text.add_argument("output", type=Path)
    film = sub.add_parser("film", help="synthetic carrier film")
    film.add_argument("output", type=Path)
    film.add_argument("--seconds", type=float, default=4)
    film.add_argument("--width", type=int, default=1920)
    film.add_argument("--height", type=int, default=1080)
    film.add_argument("--fps", type=int, default=30)
    args = parser.parse_args(argv)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.kind == "text":
        size = text_size(args.seconds, resolve_profile("bw-hd", carrier=True))
        args.output.write_text(sample_text(size), encoding="ascii")
        print(f"{args.output}: {size} bytes (about {args.seconds:g} s of carrier video)")
    else:
        count = max(1, round(args.seconds * args.fps))
        write_video(film_frames(args.width, args.height, count), args.output, args.fps)
        print(f"{args.output}: {count} frames, {args.width}x{args.height} at {args.fps} fps")


if __name__ == "__main__":
    main()
