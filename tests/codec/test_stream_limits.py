"""Spec 11 S1: the decoder counts missing frames; untrusted sizes and indices cost no memory."""

import io
import time
import tracemalloc
from collections.abc import Iterable
from dataclasses import replace

import msgspec
import numpy as np
import pytest

from vidstore.codec.stream import boot_profile, decode_frames, encode_frames, render_message
from vidstore.domain.capacity import payload_per_frame
from vidstore.domain.chunking import chunk_count
from vidstore.domain.errors import StreamError
from vidstore.domain.header import Message, MessageType
from vidstore.domain.profiles import Profile
from vidstore.domain.records import BootRecord, file_info, pack_boot

SMALL = Profile(width=480, height=320, cell_size=8)
PAY = payload_per_frame(SMALL)
MEMORY_LIMIT_MB = 20  # the old list-based code needed about 40 bytes per claimed frame


def forged(
    claimed_bytes: int, data_indices: Iterable[int] = (), repeat: int = 1
) -> list[np.ndarray]:
    """A video whose META claims ``claimed_bytes`` and that holds only the given DATA frames."""
    profile = replace(SMALL, repeat=repeat)
    meta = msgspec.msgpack.encode({"name": "x", "size": claimed_bytes, "sha256": "0" * 64})
    meta_count = chunk_count(len(meta), PAY)
    boot = Message(MessageType.BOOT, 0, pack_boot(BootRecord(profile, meta_count)))
    frames = [render_message(boot, boot_profile(480, 320))] * 4  # BOOT copies, as in a real video
    for i in range(meta_count):
        chunk = Message(MessageType.META, i, meta[i * PAY : (i + 1) * PAY])
        frames += [render_message(chunk, profile)] * repeat
    for index in data_indices:
        frame = render_message(Message(MessageType.DATA, index, bytes(PAY)), profile)
        frames += [frame] * repeat
    return frames


def decode_failing(frames: list[np.ndarray]) -> tuple[str, float, float]:
    """Decode, expect ``StreamError``; return (message, peak memory in MB, seconds)."""
    tracemalloc.start()
    start = time.perf_counter()
    with pytest.raises(StreamError) as raised:
        decode_frames(frames, io.BytesIO())
    seconds = time.perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1] / 1e6
    tracemalloc.stop()
    return str(raised.value), peak, seconds


FIRST_TEN = "0, 1, 2, 3, 4, 5, 6, 7, 8, 9"


def test_huge_claimed_size_without_data_needs_no_memory_for_the_gap() -> None:
    claimed = 3_000_000
    message, peak, seconds = decode_failing(forged(claimed * PAY))
    assert message == f"missing data frames: {FIRST_TEN}, ... ({claimed} of {claimed})"
    assert peak < MEMORY_LIMIT_MB
    assert seconds < 3


def test_one_data_frame_with_a_huge_index_needs_no_memory_for_the_gap() -> None:
    index, claimed = 2_000_000, 3_000_000
    message, peak, seconds = decode_failing(forged(claimed * PAY, [index]))
    # the frame at `index` is not missing: every other of the claimed frames is
    assert message == f"missing data frames: {FIRST_TEN}, ... ({claimed - 1} of {claimed})"
    assert peak < MEMORY_LIMIT_MB
    assert seconds < 3


def test_huge_claim_with_repeated_frames_is_counted_per_logical_frame() -> None:
    claimed = 3_000_000
    message, peak, _ = decode_failing(forged(claimed * PAY, [0, 1], repeat=3))
    assert (
        message
        == f"missing data frames: 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, ... ({claimed - 2} of {claimed})"
    )
    assert peak < MEMORY_LIMIT_MB


def test_index_beyond_the_announced_count_after_a_gap_fails_without_a_list() -> None:
    message, peak, _ = decode_failing(forged(100 * PAY, [3_000_000]))
    assert message == "more data than announced: data frame 3000000, the file has 100 data frames"
    assert peak < MEMORY_LIMIT_MB


def test_last_frame_of_a_huge_claim_leaves_all_others_missing() -> None:
    claimed = 1_500_000
    last = claimed - 1
    frames = forged((claimed - 1) * PAY + 5, [])  # last frame carries 5 bytes
    frames.append(render_message(Message(MessageType.DATA, last, bytes(5)), SMALL))
    message, peak, _ = decode_failing(frames)
    assert message == f"missing data frames: {FIRST_TEN}, ... ({claimed - 1} of {claimed})"
    assert peak < MEMORY_LIMIT_MB


# --- counting is exact: gaps in the middle and at the end add up ---------------------------

DATA_FRAMES = 20


def stream_without(missing: Iterable[int]) -> tuple[list[np.ndarray], bytes]:
    data = np.random.default_rng(3).integers(0, 256, DATA_FRAMES * PAY, np.uint8).tobytes()
    source = io.BytesIO(data)
    frames = list(encode_frames(source, file_info(source, "f.bin"), SMALL))
    first_data = len(frames) - DATA_FRAMES
    for index in sorted(missing, reverse=True):
        del frames[first_data + index]
    return frames, data


@pytest.mark.parametrize(
    ("missing", "listed", "count"),
    [
        ([2], "2", 1),
        ([0, 1], "0, 1", 2),
        (list(range(5, 15)), "5, 6, 7, 8, 9, 10, 11, 12, 13, 14", 10),  # exactly ten: no "..."
        ([5, 6, 7, 18, 19], "5, 6, 7, 18, 19", 5),  # middle gap and end gap add up
        ([3, 4, 12, 13, 19], "3, 4, 12, 13, 19", 5),  # two gaps in the middle and the end
        ([0, 19], "0, 19", 2),
    ],
)
def test_counts_and_first_indices_are_exact(missing: list[int], listed: str, count: int) -> None:
    frames, _ = stream_without(missing)
    message, _, _ = decode_failing(frames)
    assert message == f"missing data frames: {listed} ({count} of {DATA_FRAMES})"


def test_eleven_missing_frames_are_cut_off_after_ten() -> None:
    frames, _ = stream_without(range(5, 16))
    message, _, _ = decode_failing(frames)
    assert message == (
        f"missing data frames: 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, ... (11 of {DATA_FRAMES})"
    )


def test_first_indices_come_from_all_gaps_in_order() -> None:
    # 4 + 4 + 4 missing: the listed ten are the first gap, the second gap and two of the third
    missing = [1, 2, 3, 4, 8, 9, 10, 11, 15, 16, 17, 18]
    frames, _ = stream_without(missing)
    message, _, _ = decode_failing(frames)
    assert message == (
        f"missing data frames: 1, 2, 3, 4, 8, 9, 10, 11, 15, 16, ... (12 of {DATA_FRAMES})"
    )


def test_no_data_is_written_after_the_first_gap() -> None:
    frames, data = stream_without([5])
    sink = io.BytesIO()
    with pytest.raises(StreamError):
        decode_frames(frames, sink)
    assert sink.getvalue() == data[: 5 * PAY]


def test_complete_stream_still_decodes() -> None:
    frames, data = stream_without([])
    sink = io.BytesIO()
    decode_frames(frames, sink)
    assert sink.getvalue() == data
