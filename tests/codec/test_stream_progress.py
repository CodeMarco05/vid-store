"""Spec 09 (progress): exact frame count for encoding, progress reports while decoding."""

import io

import numpy as np
import pytest

from vidstore.codec.stream import decode_frames, encode_frames, frame_count
from vidstore.domain.profiles import Profile
from vidstore.domain.records import file_info

SMALL = Profile(width=480, height=320, cell_size=8)


def frames_for(data: bytes, profile: Profile) -> list[np.ndarray]:
    source = io.BytesIO(data)
    return list(encode_frames(source, file_info(source, "f.bin"), profile))


@pytest.mark.parametrize("size", [0, 1, 196, 197, 2000])
@pytest.mark.parametrize("repeat", [1, 3])
def test_frame_count_is_exact(size: int, repeat: int) -> None:
    profile = Profile(width=480, height=320, cell_size=8, repeat=repeat)
    data = bytes(size)
    info = file_info(io.BytesIO(data), "f.bin")
    assert frame_count(info, profile) == len(frames_for(data, profile))


def test_decode_reports_every_frame_and_the_total_after_the_metadata() -> None:
    frames = frames_for(bytes(1500), SMALL)
    calls: list[tuple[int, int | None]] = []
    decode_frames(frames, io.BytesIO(), progress=lambda done, total: calls.append((done, total)))
    assert [done for done, _ in calls] == list(range(1, len(frames) + 1))
    assert calls[0][1] is None  # BOOT frame: total not known yet
    assert calls[-1] == (len(frames), len(frames))
    known = [total for _, total in calls if total is not None]
    assert set(known) == {len(frames)}


def test_reported_progress_never_exceeds_the_total() -> None:
    frames = [np.full((320, 480, 3), 255, np.uint8)] * 3 + frames_for(b"abc", SMALL)
    calls: list[tuple[int, int | None]] = []
    decode_frames(frames, io.BytesIO(), progress=lambda done, total: calls.append((done, total)))
    assert all(total is None or done <= total for done, total in calls)
    assert calls[-1][0] == calls[-1][1]


def test_decode_without_progress_still_works() -> None:
    sink = io.BytesIO()
    decode_frames(frames_for(b"abc", SMALL), sink)
    assert sink.getvalue() == b"abc"
