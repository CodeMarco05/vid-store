"""Capacity maths: how many payload bytes fit into a frame and how long a video gets.

Pure. Grid = cells inside a one-cell border; bytes per frame go through the error corrector
(spec 02) and the message header (spec 01). Spec: docs/specs/03-cli.md
"""

from dataclasses import dataclass

from vidstore.domain.chunking import chunk_count
from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.fec import ReedSolomonCorrector
from vidstore.domain.header import payload_capacity
from vidstore.domain.profiles import Profile

BOOT_FRAMES = 4
META_BYTES_ESTIMATE = 300  # file name + size + sha256, assumed for planning only
_HINT = "use smaller cells, a larger resolution or less parity (fec)"


def grid_shape(profile: Profile) -> tuple[int, int]:
    """Data cells as (rows, columns): whole cells inside a one-cell border ring."""
    rows = profile.height // profile.cell_size - 2
    columns = profile.width // profile.cell_size - 2
    if columns < 1 or rows < 1:
        raise InvalidParameterError(f"no room for data cells in the frame: {_HINT}")
    return rows, columns


def symbol_count(profile: Profile) -> int:
    """Symbols per frame: one per inner cell, or one per horizontal cell pair with a carrier."""
    rows, columns = grid_shape(profile)
    return rows * (columns // 2 if profile.carrier else columns)


def frame_bytes(profile: Profile) -> int:
    """Bytes one frame can carry (before parity and header)."""
    return symbol_count(profile) * profile.color_bits // 8


def payload_per_frame(profile: Profile) -> int:
    """Payload bytes per frame after parity and message header."""
    try:
        message = ReedSolomonCorrector(profile.nsym).max_data_size(frame_bytes(profile))
        return payload_capacity(message)
    except InvalidParameterError as error:
        raise InvalidParameterError(f"frame too small for data ({error}); {_HINT}") from None


def check_usable(profile: Profile) -> None:
    """Raise if the profile cannot carry even one payload byte per frame."""
    payload_per_frame(profile)


@dataclass(frozen=True)
class Plan:
    """Estimated size of the video for a file."""

    payload_per_frame: int
    boot_frames: int
    meta_frames: int
    data_frames: int
    video_frames: int  # includes repeats
    duration_seconds: float


def plan(profile: Profile, file_size: int) -> Plan:
    """Estimate frames and duration for a file of ``file_size`` bytes."""
    if file_size < 0:
        raise InvalidParameterError(f"file size must not be negative, got {file_size}")
    payload = payload_per_frame(profile)
    meta = chunk_count(META_BYTES_ESTIMATE, payload)
    data = chunk_count(file_size, payload)
    video_frames = (BOOT_FRAMES + meta + data) * profile.repeat
    return Plan(payload, BOOT_FRAMES, meta, data, video_frames, video_frames / profile.fps)
