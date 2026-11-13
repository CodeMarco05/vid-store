"""The real ``Transcoder``: file <-> stream (codec) <-> mp4 (video).

Writes go to a ``.part`` file and are moved into place with ``os.replace`` only after every
check passed; on any failure the ``.part`` file is removed and an existing target stays as it
was. Writer and reader are injected so failures can be tested without a real video.
Spec: docs/specs/06-video-und-pipeline.md
"""

import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Protocol

from vidstore.cli.pipeline import Carrier
from vidstore.codec.grid import Image
from vidstore.codec.stream import decode_frames, encode_frames
from vidstore.domain.errors import InputError, StreamError
from vidstore.domain.profiles import DEFAULT_STRENGTH, Profile
from vidstore.domain.records import FileInfo, file_info
from vidstore.video.carrier import carrier_frames
from vidstore.video.reader import read_video
from vidstore.video.writer import write_video


class VideoWriter(Protocol):
    def __call__(self, frames: Iterable[Image], path: Path, fps: int) -> int: ...


class VideoReader(Protocol):
    def __call__(self, path: Path) -> Iterator[Image]: ...


def _same_file(first: Path, second: Path) -> bool:
    return first.resolve() == second.resolve()


def _remove(path: Path) -> None:
    path.unlink(missing_ok=True)


class VideoTranscoder:
    """encode / decode / verify through the stream (Spec 05) and an mp4 file."""

    def __init__(self, writer: VideoWriter = write_video, reader: VideoReader = read_video) -> None:
        self.writer = writer
        self.reader = reader

    def encode(
        self,
        source: Path,
        target: Path,
        profile: Profile,
        verify: bool,
        carrier: Carrier | None = None,
    ) -> None:
        part = target.with_name(target.name + ".part")
        protected = [source] + ([carrier.path] if carrier else [])
        if part.exists() and any(_same_file(part, path) for path in protected):
            raise InputError(f"the temporary file {part} would overwrite an input file")
        try:
            with source.open("rb") as handle:
                info = file_info(handle, source.name)
                film, strength = None, DEFAULT_STRENGTH
                if carrier is not None:
                    w, h, fps = profile.width, profile.height, profile.fps
                    film, strength = carrier_frames(carrier.path, w, h, fps), carrier.strength
                frames = encode_frames(handle, info, profile, film, strength)
                self.writer(frames, part, profile.fps)
            if verify:
                self._self_check(part, info)
            os.replace(part, target)
        except BaseException:
            _remove(part)
            raise

    def _self_check(self, video: Path, expected: FileInfo) -> None:
        try:
            stored = self._read_info(video)
        except StreamError as error:
            raise StreamError(f"self-check of the new video failed: {error}") from None
        if stored != expected:
            raise StreamError("self-check of the new video failed: stored file differs")

    def _read_info(self, video: Path) -> FileInfo:
        with open(os.devnull, "wb") as sink:
            return decode_frames(self.reader(video), sink)

    def decode(self, video: Path, target: Path | None) -> Path:
        folder = target.parent if target is not None else Path.cwd()
        part = folder / f".{video.name}.vidstore.part"
        try:
            with part.open("wb") as sink:
                info = decode_frames(self.reader(video), sink)
            final = target if target is not None else folder / info.name
            if target is None and (final.exists() or final.is_symlink()):
                raise InputError(
                    f"output already exists: {final} (give OUTPUT to choose another path)"
                )
            os.replace(part, final)
        except BaseException:
            _remove(part)
            raise
        return final

    def verify(self, source: Path, video: Path) -> bool:
        with source.open("rb") as handle:
            expected = file_info(handle, "check")
        stored = self._read_info(video)
        return (stored.size, stored.sha256) == (expected.size, expected.sha256)
