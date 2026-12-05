"""Stream: a file as a sequence of images and back.

``BOOT x 4 | META x m | DATA x d``, every logical image shown ``repeat`` times.
Each image = grid(fec(header message)). BOOT images use a fixed layout (1 bit, cell 16,
nsym 32) so the decoder can read the settings without knowing them.
With a carrier (spec 07) META/DATA images are drawn on film frames, one per copy.
Videos delivered at another size are found and scaled back (spec 08).
No video: images are numpy arrays. Spec: docs/specs/05-strom.md
"""

import hashlib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from itertools import islice, repeat
from typing import BinaryIO

from vidstore.codec.carrier import read_carrier, render_carrier
from vidstore.codec.grid import Image, read, render
from vidstore.codec.rescale import RESCALE_SEARCH_FRAMES, candidate_sizes, resize_bilinear
from vidstore.domain.capacity import frame_bytes, payload_per_frame
from vidstore.domain.chunking import FixedSizeChunker, chunk_count
from vidstore.domain.errors import FecError, FrameError, InvalidParameterError, StreamError
from vidstore.domain.fec import ReedSolomonCorrector
from vidstore.domain.header import Message, MessageType, pack, payload_capacity, unpack
from vidstore.domain.profiles import DEFAULT_STRENGTH, Profile, check_strength
from vidstore.domain.records import (
    BOOT_RECORD_SIZE,
    BootRecord,
    FileInfo,
    pack_boot,
    pack_meta,
    unpack_boot,
    unpack_meta,
)

BOOT_COPIES = 4
BOOT_SEARCH_LIMIT = 300
_BOOT_CELL = 16
_BOOT_NSYM = 32
_MISSING_SHOWN = 10


def boot_profile(width: int, height: int) -> Profile:
    """The fixed layout of BOOT images for a video of ``width`` x ``height``."""
    return Profile(color_bits=1, cell_size=_BOOT_CELL, width=width, height=height, nsym=_BOOT_NSYM)


@dataclass(frozen=True)
class _Layout:
    corrector: ReedSolomonCorrector
    message_size: int  # header message bytes before parity
    encoded_size: int  # bytes after parity, at the start of the grid


@lru_cache(maxsize=16)
def _layout(profile: Profile) -> _Layout:
    corrector = ReedSolomonCorrector(profile.nsym)
    message_size = corrector.max_data_size(frame_bytes(profile))
    return _Layout(corrector, message_size, corrector.encoded_size(message_size))


def _encode_message(message: Message, profile: Profile) -> bytes:
    layout = _layout(profile)
    return layout.corrector.encode(pack(message, layout.message_size))


def _draw(encoded: bytes, profile: Profile, background: Image | None, strength: int) -> Image:
    if profile.carrier:
        if background is None:
            raise InvalidParameterError("a carrier profile needs a carrier film frame")
        return render_carrier(encoded, profile, background, strength)
    return render(encoded, profile)


def render_message(
    message: Message,
    profile: Profile,
    background: Image | None = None,
    strength: int = DEFAULT_STRENGTH,
) -> Image:
    """Draw one message (header + parity) into an image (on ``background`` with a carrier)."""
    return _draw(_encode_message(message, profile), profile, background, strength)


def read_message(image: Image, profile: Profile) -> Message | None:
    """Read one message, or ``None`` if the image is damaged or not a vidstore message."""
    layout = _layout(profile)
    cells = read_carrier(image, profile) if profile.carrier else read(image, profile)
    raw = cells[: layout.encoded_size]
    try:
        return unpack(layout.corrector.decode(raw))
    except (FecError, FrameError):
        return None


def _check_boot_fits(width: int, height: int) -> Profile:
    problem = (
        f"resolution {width}x{height} is too small for the vidstore header "
        f"({BOOT_RECORD_SIZE} bytes in {_BOOT_CELL}-pixel cells); use a larger resolution"
    )
    try:
        fixed = boot_profile(width, height)
        room = payload_capacity(_layout(fixed).message_size)
    except InvalidParameterError:
        raise InvalidParameterError(problem) from None
    if room < BOOT_RECORD_SIZE:
        raise InvalidParameterError(problem)
    return fixed


# --- encode --------------------------------------------------------------------------------


def frame_count(info: FileInfo, profile: Profile) -> int:
    """Exact number of images ``encode_frames`` yields for this file and profile."""
    payload = payload_per_frame(profile)
    meta_frames = chunk_count(len(pack_meta(info)), payload)
    data_frames = chunk_count(info.size, payload)
    return (BOOT_COPIES + meta_frames + data_frames) * profile.repeat


def encode_frames(
    source: BinaryIO,
    info: FileInfo,
    profile: Profile,
    background: Iterator[Image] | None = None,
    strength: int = DEFAULT_STRENGTH,
) -> Iterator[Image]:
    """Images for the whole stream. Checks everything up front, then reads chunk by chunk.

    ``background`` (film frames) is required exactly when ``profile.carrier`` is set; every
    META/DATA copy takes the next film frame. Without a carrier, repeats are the same array
    object; treat the images as read-only.
    """
    if profile.carrier and background is None:
        raise InvalidParameterError("a carrier profile needs a carrier film")
    if background is not None and not profile.carrier:
        raise InvalidParameterError("a carrier film was given, but the profile has no carrier")
    check_strength(strength)
    meta = pack_meta(info)
    payload = payload_per_frame(profile)
    fixed = _check_boot_fits(profile.width, profile.height)
    meta_count = chunk_count(len(meta), payload)
    boot = pack_boot(BootRecord(profile, meta_count))
    copies = _Copies(profile, background, strength)
    return _encode(source, info, profile, fixed, boot, meta, payload, copies)


class _Copies:
    """Draws the ``repeat`` copies of one message: identical, or each on the next film frame."""

    def __init__(self, profile: Profile, background: Iterator[Image] | None, strength: int) -> None:
        self.profile = profile
        self.background = background
        self.strength = strength

    def __call__(self, message: Message) -> Iterator[Image]:
        encoded = _encode_message(message, self.profile)
        if self.background is None:
            return repeat(render(encoded, self.profile), self.profile.repeat)
        return (self._on_film(encoded) for _ in range(self.profile.repeat))

    def _on_film(self, encoded: bytes) -> Image:
        assert self.background is not None
        frame = next(self.background, None)
        if frame is None:
            raise InvalidParameterError("carrier film ended before the data (it must loop)")
        return render_carrier(encoded, self.profile, frame, self.strength)


def _encode(
    source: BinaryIO,
    info: FileInfo,
    profile: Profile,
    fixed: Profile,
    boot: bytes,
    meta: bytes,
    payload: int,
    copies: _Copies,
) -> Iterator[Image]:
    shown = profile.repeat
    for copy in range(BOOT_COPIES):
        yield from repeat(render_message(Message(MessageType.BOOT, copy, boot), fixed), shown)
    for index, start in enumerate(range(0, len(meta), payload)):
        yield from copies(Message(MessageType.META, index, meta[start : start + payload]))
    total = 0
    for chunk in FixedSizeChunker(payload).split(source):
        total += len(chunk.data)
        if total > info.size:
            raise InvalidParameterError(
                f"input is larger than the announced size of {info.size} bytes"
            )
        yield from copies(Message(MessageType.DATA, chunk.index, chunk.data))
    if total != info.size:
        raise InvalidParameterError(
            f"input ended after {total} bytes, but the announced size is {info.size} bytes"
        )


# --- decode --------------------------------------------------------------------------------


Progress = Callable[[int, int | None], None]  # (frames read, expected frames or None)


class _Counter:
    """Counts frames as they are read; the total becomes known after the metadata."""

    def __init__(self, progress: Progress | None) -> None:
        self.progress = progress
        self.done = 0
        self.total: int | None = None

    def wrap(self, images: Iterable[Image]) -> Iterator[Image]:
        for image in images:
            self.done += 1
            if self.progress is not None:
                shown = self.done if self.total is None else min(self.done, self.total)
                self.progress(shown, self.total)
            yield image

    def set_total(self, total: int) -> None:
        self.total = total


def decode_frames(
    images: Iterable[Image], sink: BinaryIO, progress: Progress | None = None
) -> FileInfo:
    """Write the stored file to ``sink`` and return its checked metadata.

    Raises ``StreamError`` unless every data frame was read and size and sha256 match.
    Bytes already written to ``sink`` are then invalid; the caller discards them.
    ``progress(done, total)`` is called for every frame read; ``total`` is ``None`` until
    the metadata frames are complete, and ``done`` never exceeds it.
    """
    counter = _Counter(progress)
    frames = counter.wrap(images)
    boot, delivered = _find_boot(frames)
    return _Decoder(boot, sink, delivered, counter.set_total).run(frames)


@lru_cache(maxsize=4)
def _boot_profile_for(shape: tuple[int, ...]) -> Profile | None:
    if len(shape) != 3 or shape[2] != 3:
        return None
    try:
        return _check_boot_fits(shape[1], shape[0])
    except InvalidParameterError:
        return None


def _find_boot(frames: Iterator[Image]) -> tuple[BootRecord, tuple[int, ...]]:
    """Find the BOOT record; return it with the delivered frame shape.

    Each frame is tried at its own size; the first ``RESCALE_SEARCH_FRAMES`` frames also at
    the standard sizes with the same aspect ratio (the video may have been rescaled).
    """
    for position, image in enumerate(islice(frames, BOOT_SEARCH_LIMIT)):
        if image.ndim != 3 or image.shape[2] != 3:
            continue
        height, width = image.shape[0], image.shape[1]
        own = [(width, height)]
        sizes = candidate_sizes(width, height) if position < RESCALE_SEARCH_FRAMES else own
        for size in sizes:
            boot = _boot_at(image, size)
            if boot is not None:
                return boot, image.shape
    raise StreamError(
        f"no vidstore header found in the first {BOOT_SEARCH_LIMIT} frames: "
        "not a vidstore video, or too damaged"
    )


def _boot_at(image: Image, size: tuple[int, int]) -> BootRecord | None:
    """BOOT record if ``image`` scaled to ``size`` holds one that was stored for that size."""
    width, height = size
    fixed = _boot_profile_for((height, width, 3))
    if fixed is None:
        return None
    same_size = image.shape[:2] == (height, width)
    candidate = image if same_size else resize_bilinear(image, width, height)
    message = read_message(candidate, fixed)
    if message is None or message.type != MessageType.BOOT:
        return None
    boot = unpack_boot(message.payload)
    if (boot.profile.width, boot.profile.height) != size:
        return None  # readable by chance at this size, but made for another one
    return boot


class _Missing:
    """Missing data frames: how many, and the first few indices. Never a full list.

    The expected number of frames comes from the (untrusted) video, so it must not decide
    how much memory or time is spent on gaps (spec 11, S1).
    """

    def __init__(self) -> None:
        self.count = 0
        self.first: list[int] = []

    def add(self, start: int, stop: int) -> None:
        """Frames ``start`` to ``stop`` (exclusive) are missing; an empty range is ignored."""
        if stop <= start:
            return
        self.count += stop - start
        room = _MISSING_SHOWN - len(self.first)
        if room > 0:
            self.first.extend(range(start, min(stop, start + room)))


def _missing_message(missing: _Missing, total: int) -> str:
    shown = ", ".join(str(i) for i in missing.first)
    more = ", ..." if missing.count > _MISSING_SHOWN else ""
    return f"missing data frames: {shown}{more} ({missing.count} of {total})"


class _Decoder:
    """Accepts messages in stream order. Position: META i -> i, DATA j -> meta_count + j."""

    def __init__(
        self,
        boot: BootRecord,
        sink: BinaryIO,
        delivered: tuple[int, ...],
        on_total: Callable[[int], None],
    ) -> None:
        self.on_total = on_total
        self.profile = boot.profile
        self.fixed = boot_profile(self.profile.width, self.profile.height)
        self.shape = (self.profile.height, self.profile.width, 3)  # stored (original) size
        self.delivered = delivered  # size of the frames in this video
        self.payload = payload_per_frame(self.profile)
        self.meta_count = boot.meta_frames
        self.sink = sink
        self.meta_parts: list[bytes] = []
        self.info: FileInfo | None = None
        self.data_count = 0
        self.last = -1  # position of the last accepted message
        self.last_payload = b""
        self.missing = _Missing()
        self.digest = hashlib.sha256()

    def run(self, frames: Iterator[Image]) -> FileInfo:
        for image in frames:
            message = self._read(image)
            if message is not None:
                self._accept(message)
        return self._finish()

    def _read(self, image: Image) -> Message | None:
        if image.shape != self.delivered:
            raise StreamError(f"frame has size {image.shape}, expected {self.delivered}")
        if self.delivered != self.shape:
            image = resize_bilinear(image, self.profile.width, self.profile.height)
        message = read_message(image, self.profile)
        if message is None and self.profile != self.fixed:
            message = read_message(image, self.fixed)
            if message is not None and message.type != MessageType.BOOT:
                message = None
        if message is not None and message.type == MessageType.BOOT:
            if self.last >= 0:
                raise StreamError("unexpected vidstore header frame in the middle of the stream")
            return None  # another BOOT copy
        return message  # None: unreadable copy, a repeat may heal it

    def _accept(self, message: Message) -> None:
        is_meta = message.type == MessageType.META
        if is_meta and message.index >= self.meta_count:
            raise StreamError(
                f"metadata frame {message.index} beyond the announced {self.meta_count}"
            )
        position = message.index if is_meta else self.meta_count + message.index
        name = f"{'metadata' if is_meta else 'data'} frame {message.index}"
        if position == self.last:
            if message.payload != self.last_payload:
                raise StreamError(f"{name} appears twice with different content")
            return  # repeat
        if position < self.last:
            raise StreamError(f"{name} is out of order")
        if position > self.last + 1:
            if self.last + 1 < self.meta_count:
                raise StreamError("file metadata frames are missing or unreadable")
            self.missing.add(self.last + 1 - self.meta_count, message.index)
        self.last = position
        self.last_payload = message.payload
        if is_meta:
            self._take_meta(message)
        else:
            self._take_data(message)

    def _take_meta(self, message: Message) -> None:
        self.meta_parts.append(message.payload)
        if message.index == self.meta_count - 1:
            self.info = unpack_meta(b"".join(self.meta_parts))
            self.data_count = chunk_count(self.info.size, self.payload)
            frames = BOOT_COPIES + self.meta_count + self.data_count
            self.on_total(frames * self.profile.repeat)

    def _take_data(self, message: Message) -> None:
        assert self.info is not None  # positions guarantee META came first
        index = message.index
        if index >= self.data_count:
            raise StreamError(
                f"more data than announced: data frame {index}, "
                f"the file has {self.data_count} data frames"
            )
        last_size = self.info.size - (self.data_count - 1) * self.payload
        expected = self.payload if index < self.data_count - 1 else last_size
        if len(message.payload) != expected:
            raise StreamError(
                f"data frame {index} has {len(message.payload)} bytes, expected {expected}"
            )
        if not self.missing.count:
            self.sink.write(message.payload)
            self.digest.update(message.payload)

    def _finish(self) -> FileInfo:
        if self.info is None:
            raise StreamError(
                f"the video ends before the file metadata is complete "
                f"({len(self.meta_parts)} of {self.meta_count} metadata frames)"
            )
        self.missing.add(self.last + 1 - self.meta_count, self.data_count)
        if self.missing.count:
            raise StreamError(_missing_message(self.missing, self.data_count))
        if self.digest.hexdigest() != self.info.sha256:
            raise StreamError("sha256 of the restored data does not match: the video is damaged")
        return self.info
