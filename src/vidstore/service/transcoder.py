"""The real ``Transcoder``: file <-> stream (codec) <-> mp4 (video).

Writes go to a ``.part`` file and are moved into place with ``os.replace`` only after every
check passed; on any failure the ``.part`` file is removed and an existing target stays as it
was. Writer and reader are injected so failures can be tested without a real video.
Spec: docs/specs/06-video-und-pipeline.md
"""

import os
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Protocol

from vidstore.codec.grid import Image
from vidstore.codec.stream import decode_frames, encode_frames, frame_count
from vidstore.domain.errors import InputError, StreamError
from vidstore.domain.profiles import DEFAULT_STRENGTH, Profile
from vidstore.domain.records import FileInfo, file_info
from vidstore.service.pipeline import Carrier
from vidstore.video.carrier import carrier_frames
from vidstore.video.reader import read_video
from vidstore.video.writer import write_video


class VideoWriter(Protocol):
    def __call__(self, frames: Iterable[Image], path: Path, fps: int) -> int: ...


class VideoReader(Protocol):
    def __call__(self, path: Path) -> Iterator[Image]: ...


# (phase, done, total); phases: encoding, checking, decoding. ``total`` may be None.
Progress = Callable[[str, int, int | None], None]


def _count(frames: Iterable[Image], phase: str, total: int, progress: Progress) -> Iterator[Image]:
    for done, image in enumerate(frames, start=1):
        progress(phase, done, total)
        yield image


def _same_file(first: Path, second: Path) -> bool:
    return first.resolve() == second.resolve()


def _remove(path: Path) -> None:
    path.unlink(missing_ok=True)


def _checking(
    progress: Progress | None, count: int, total: int
) -> Callable[[int, int | None], None] | None:
    """Self-check pass: continues after the ``count`` written frames, against ``total``."""
    if progress is None:
        return None
    report = progress
    return lambda done, expected: report("checking", count + min(done, count), total)


def _decoding(progress: Progress | None) -> Callable[[int, int | None], None] | None:
    if progress is None:
        return None
    report = progress
    return lambda done, total: report("decoding", done, total)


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
        stored_name: str | None = None,
        progress: Progress | None = None,
    ) -> None:
        """``stored_name`` is the name kept in the video (default: the source's file name).

        ``progress`` counts written frames, then (with ``verify``) the frames of the self-check,
        against one total for both passes."""
        part = target.with_name(target.name + ".part")
        protected = [source] + ([carrier.path] if carrier else [])
        if part.exists() and any(_same_file(part, path) for path in protected):
            raise InputError(f"the temporary file {part} would overwrite an input file")
        try:
            with source.open("rb") as handle:
                info = file_info(handle, stored_name or source.name)
                film, strength = None, DEFAULT_STRENGTH
                if carrier is not None:
                    w, h, fps = profile.width, profile.height, profile.fps
                    film, strength = carrier_frames(carrier.path, w, h, fps), carrier.strength
                frames = encode_frames(handle, info, profile, film, strength)
                count = frame_count(info, profile)
                total = 2 * count if verify else count
                if progress is not None:
                    frames = _count(frames, "encoding", total, progress)
                self.writer(frames, part, profile.fps)
            if verify:
                self._self_check(part, info, _checking(progress, count, total))
            os.replace(part, target)
        except BaseException:
            _remove(part)
            raise

    def _self_check(
        self, video: Path, expected: FileInfo, progress: Callable[[int, int | None], None] | None
    ) -> None:
        try:
            stored = self._read_info(video, progress)
        except StreamError as error:
            raise StreamError(f"self-check of the new video failed: {error}") from None
        if stored != expected:
            raise StreamError("self-check of the new video failed: stored file differs")

    def _read_info(
        self, video: Path, progress: Callable[[int, int | None], None] | None = None
    ) -> FileInfo:
        with open(os.devnull, "wb") as sink:
            return decode_frames(self.reader(video), sink, progress)

    def decode(self, video: Path, target: Path | None) -> Path:
        return self._decode(video, target)[0]

    def decode_to(self, video: Path, target: Path, progress: Progress | None = None) -> FileInfo:
        """Restore into ``target`` and return the checked metadata (name, size, sha256)."""
        return self._decode(video, target, progress)[1]

    def _decode(
        self, video: Path, target: Path | None, progress: Progress | None = None
    ) -> tuple[Path, FileInfo]:
        folder = target.parent if target is not None else Path.cwd()
        part = folder / f".{video.name}.vidstore.part"
        try:
            with part.open("wb") as sink:
                info = decode_frames(self.reader(video), sink, _decoding(progress))
            final = target if target is not None else folder / info.name
            if target is None and (final.exists() or final.is_symlink()):
                raise InputError(
                    f"output already exists: {final} (give OUTPUT to choose another path)"
                )
            os.replace(part, final)
        except BaseException:
            _remove(part)
            raise
        return final, info

    def verify(self, source: Path, video: Path, progress: Progress | None = None) -> bool:
        with source.open("rb") as handle:
            expected = file_info(handle, "check")
        stored = self._read_info(video, _decoding(progress))
        return (stored.size, stored.sha256) == (expected.size, expected.sha256)
