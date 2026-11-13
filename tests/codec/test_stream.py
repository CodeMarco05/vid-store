"""Spec 05b: stream of images (BOOT x4, META x m, DATA x d, each repeated) and back."""

import hashlib
import io
import itertools
from collections.abc import Iterator

import msgspec
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from vidstore.codec.grid import render
from vidstore.codec.stream import (
    BOOT_COPIES,
    BOOT_SEARCH_LIMIT,
    boot_profile,
    decode_frames,
    encode_frames,
    read_message,
    render_message,
)
from vidstore.domain.capacity import payload_per_frame
from vidstore.domain.chunking import chunk_count
from vidstore.domain.errors import InvalidParameterError, StreamError
from vidstore.domain.header import Message, MessageType
from vidstore.domain.profiles import PRESETS, Profile
from vidstore.domain.records import BootRecord, FileInfo, file_info, pack_boot, pack_meta

Image = np.ndarray

# 480x320 is the smallest handy size whose BOOT frame (cell 16) holds the 13-byte record
SMALL = Profile(width=480, height=320, cell_size=8)
COLOR = Profile(width=480, height=320, cell_size=8, color_bits=3)
BOOT_LIKE = Profile(width=480, height=320, cell_size=16, nsym=32)  # same layout as BOOT
P = payload_per_frame(SMALL)


def payload_bytes(size: int, seed: int = 0) -> bytes:
    return np.random.default_rng(seed).integers(0, 256, size, np.uint8).tobytes()


def encode(data: bytes, profile: Profile = SMALL, name: str = "file.bin") -> list[Image]:
    source = io.BytesIO(data)
    return list(encode_frames(source, file_info(source, name), profile))


def decode(frames: list[Image]) -> tuple[bytes, FileInfo]:
    sink = io.BytesIO()
    info = decode_frames(frames, sink)
    return sink.getvalue(), info


def meta_frames(profile: Profile, info: FileInfo) -> int:
    return chunk_count(len(pack_meta(info)), payload_per_frame(profile))


def white(profile: Profile = SMALL) -> Image:
    return np.full((profile.height, profile.width, 3), 255, np.uint8)


def black(profile: Profile = SMALL) -> Image:
    return np.zeros((profile.height, profile.width, 3), np.uint8)


def noise(seed: int, profile: Profile = SMALL) -> Image:
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, (profile.height, profile.width, 3), np.uint8)


def handmade(
    profile: Profile, meta: bytes, data: list[Message], meta_frame_count: int = 1
) -> list[Image]:
    """Build a stream by hand (repeat 1) to inject well-formed but wrong content."""
    boot = Message(MessageType.BOOT, 0, pack_boot(BootRecord(profile, meta_frame_count)))
    frames = [render_message(boot, boot_profile(profile.width, profile.height))]
    p = payload_per_frame(profile)
    for i in range(meta_frame_count):
        chunk = meta[i * p : (i + 1) * p]
        frames.append(render_message(Message(MessageType.META, i, chunk), profile))
    frames += [render_message(m, profile) for m in data]
    return frames


# --- round trip ----------------------------------------------------------------------------


@settings(max_examples=15, deadline=None)
@given(data=st.binary(max_size=4 * P), profile=st.sampled_from([SMALL, COLOR, BOOT_LIKE]))
def test_round_trip_returns_the_same_bytes_and_info(data: bytes, profile: Profile) -> None:
    restored, info = decode(encode(data, profile))
    assert restored == data
    assert info == FileInfo("file.bin", len(data), hashlib.sha256(data).hexdigest())


@pytest.mark.parametrize("size", [0, 1, P - 1, P, P + 1, 3 * P])
def test_round_trip_at_chunk_boundaries(size: int) -> None:
    data = payload_bytes(size)
    assert decode(encode(data))[0] == data


@pytest.mark.parametrize("preset", ["bw-hd", "color-hd"])
def test_round_trip_with_real_presets(preset: str) -> None:
    profile = PRESETS[preset]
    data = payload_bytes(payload_per_frame(profile) + 7)
    assert decode(encode(data, profile))[0] == data


def test_boot_like_data_profile_is_not_confused_with_boot_copies() -> None:
    """Regression (first attempt): BOOT copies were read as data with this layout."""
    data = payload_bytes(5 * payload_per_frame(BOOT_LIKE) + 3)
    restored, _ = decode(encode(data, BOOT_LIKE))
    assert restored == data


def test_long_name_needs_several_meta_frames() -> None:
    name = "n" * 255
    source = io.BytesIO(b"abc")
    info = file_info(source, name)
    assert meta_frames(BOOT_LIKE, info) > 1
    restored, decoded = decode(list(encode_frames(source, info, BOOT_LIKE)))
    assert restored == b"abc"
    assert decoded.name == name


# --- frame layout --------------------------------------------------------------------------


@pytest.mark.parametrize("repeat", [1, 2, 3])
def test_frame_count_is_boot_meta_data_times_repeat(repeat: int) -> None:
    profile = Profile(width=480, height=320, cell_size=8, repeat=repeat)
    data = payload_bytes(2 * payload_per_frame(profile) + 1)
    source = io.BytesIO(data)
    info = file_info(source, "file.bin")
    frames = list(encode_frames(source, info, profile))
    data_frames = chunk_count(len(data), payload_per_frame(profile))
    assert len(frames) == (BOOT_COPIES + meta_frames(profile, info) + data_frames) * repeat
    assert all(f.shape == (320, 480, 3) and f.dtype == np.uint8 for f in frames)


def test_stream_starts_with_four_boot_copies_in_the_fixed_layout() -> None:
    profile = Profile(width=480, height=320, cell_size=8, repeat=2)
    frames = encode(b"x", profile)
    fixed = boot_profile(480, 320)
    assert (fixed.color_bits, fixed.cell_size, fixed.nsym) == (1, 16, 32)
    for copy in range(BOOT_COPIES):
        for shown in range(2):
            message = read_message(frames[copy * 2 + shown], fixed)
            assert message is not None
            assert (message.type, message.index) == (MessageType.BOOT, copy)
            assert message.payload == pack_boot(BootRecord(profile, 1))
    after_boot = read_message(frames[BOOT_COPIES * 2], profile)
    assert after_boot is not None and after_boot.type == MessageType.META


def test_read_message_returns_none_for_unreadable_images() -> None:
    assert read_message(white(), SMALL) is None
    assert read_message(black(), SMALL) is None
    assert read_message(noise(1), SMALL) is None


def test_render_and_read_message_round_trip() -> None:
    message = Message(MessageType.DATA, 7, b"hello")
    assert read_message(render_message(message, SMALL), SMALL) == message


# --- repeats heal, gaps are named ----------------------------------------------------------


def test_one_damaged_copy_per_frame_is_healed_by_repeat() -> None:
    profile = Profile(width=480, height=320, cell_size=8, repeat=2)
    data = payload_bytes(3 * payload_per_frame(profile))
    frames = encode(data, profile)
    for i in range(0, len(frames), 2):
        damaged = i + (i // 2) % 2  # alternate first and second copy
        frames[damaged] = white() if i % 4 else noise(i)
    assert decode(frames)[0] == data


def test_all_boot_copies_but_the_last_may_be_destroyed() -> None:
    frames = encode(b"data")
    frames[0:3] = [white(), noise(2), black()]
    assert decode(frames)[0] == b"data"


@pytest.mark.parametrize("how", ["dropped", "white", "noise"])
def test_lost_data_frame_without_repeat_is_named(how: str) -> None:
    data = payload_bytes(5 * P)
    frames = encode(data)
    first_data = len(frames) - 5
    if how == "dropped":
        del frames[first_data + 2]
    else:
        frames[first_data + 2] = white() if how == "white" else noise(3)
    with pytest.raises(StreamError, match=r"missing data frames: 2 \(1 of 5\)"):
        decode(frames)


def test_stream_ending_early_lists_missing_indices() -> None:
    frames = encode(payload_bytes(6 * P))
    with pytest.raises(StreamError, match=r"missing data frames: 3, 4, 5 \(3 of 6\)"):
        decode(frames[:-3])


def test_long_gap_lists_only_the_first_ten() -> None:
    frames = encode(payload_bytes(20 * P))
    expected = r"missing data frames: 5, 6, .*, 14, \.\.\. \(15 of 20\)"
    with pytest.raises(StreamError, match=expected):
        decode(frames[:-15])


def test_missing_last_data_frame_is_detected() -> None:
    frames = encode(payload_bytes(2 * P + 1))
    with pytest.raises(StreamError, match=r"missing data frames: 2 \(1 of 3\)"):
        decode(frames[:-1])


# --- loud failure instead of a wrong file --------------------------------------------------


def test_forged_data_frame_with_valid_crc_fails_the_checksum() -> None:
    data = payload_bytes(2 * P)
    frames = encode(data)
    forged = Message(MessageType.DATA, 0, bytes(b ^ 0xFF for b in data[:P]))
    frames[-2] = render_message(forged, SMALL)
    with pytest.raises(StreamError, match="sha256"):
        decode(frames)


def test_same_index_with_different_content_is_rejected() -> None:
    profile = Profile(width=480, height=320, cell_size=8, repeat=2)
    data = payload_bytes(2 * payload_per_frame(profile))
    frames = encode(data, profile)
    other = Message(MessageType.DATA, 1, bytes(payload_per_frame(profile)))
    frames[-1] = render_message(other, profile)
    with pytest.raises(StreamError, match="different content"):
        decode(frames)


def test_lower_index_after_a_higher_one_is_out_of_order() -> None:
    frames = encode(payload_bytes(3 * P))
    frames[-3], frames[-2] = frames[-2], frames[-3]
    with pytest.raises(StreamError, match="order"):
        decode(frames)


def test_more_data_than_announced_is_rejected() -> None:
    frames = encode(payload_bytes(P))
    frames.append(render_message(Message(MessageType.DATA, 1, b"extra"), SMALL))
    with pytest.raises(StreamError, match="more data"):
        decode(frames)


def test_boot_frame_in_the_middle_of_the_data_is_rejected() -> None:
    frames = encode(payload_bytes(3 * P))
    frames.insert(-1, frames[0])
    with pytest.raises(StreamError, match="header"):
        decode(frames)


def test_short_data_frame_that_is_not_the_last_is_rejected() -> None:
    data = payload_bytes(2 * P)
    info = FileInfo("f", len(data), hashlib.sha256(data).hexdigest())
    frames = handmade(
        SMALL,
        pack_meta(info),
        [Message(MessageType.DATA, 0, data[: P - 1]), Message(MessageType.DATA, 1, data[P:])],
    )
    with pytest.raises(StreamError, match="data frame 0 has"):
        decode(frames)


def test_frame_of_another_size_is_rejected() -> None:
    frames = encode(payload_bytes(P))
    frames.append(np.full((322, 480, 3), 255, np.uint8))
    with pytest.raises(StreamError, match="size"):
        decode(frames)


# --- header search -------------------------------------------------------------------------


def counting(images: Iterator[Image], seen: list[int]) -> Iterator[Image]:
    for image in images:
        seen.append(1)
        yield image


@pytest.mark.parametrize("kind", ["white", "black", "noise"])
def test_no_header_in_endless_junk_stops_after_the_search_limit(kind: str) -> None:
    junk = {"white": itertools.repeat(white()), "black": itertools.repeat(black())}
    images = junk.get(kind, (noise(i) for i in itertools.count()))
    seen: list[int] = []
    with pytest.raises(StreamError, match="no vidstore header found"):
        decode_frames(counting(images, seen), io.BytesIO())
    assert BOOT_SEARCH_LIMIT == 300
    assert len(seen) <= BOOT_SEARCH_LIMIT


def test_header_found_late_but_within_the_limit() -> None:
    frames = [white()] * (BOOT_SEARCH_LIMIT - BOOT_COPIES) + encode(b"late")
    assert decode(frames)[0] == b"late"


def test_empty_frame_sequence_has_no_header() -> None:
    with pytest.raises(StreamError, match="no vidstore header found"):
        decode([])


def test_unknown_format_version_is_reported() -> None:
    record = bytearray(pack_boot(BootRecord(SMALL, 1)))
    record[0] = 2
    boot = render_message(Message(MessageType.BOOT, 0, bytes(record)), boot_profile(480, 320))
    frames = encode(b"x")
    frames[0:BOOT_COPIES] = [boot] * BOOT_COPIES
    with pytest.raises(StreamError, match="version 2"):
        decode(frames)


def test_header_without_metadata_is_rejected() -> None:
    with pytest.raises(StreamError, match="metadata"):
        decode(encode(b"abc")[:BOOT_COPIES])


@pytest.mark.parametrize("how", ["dropped", "white"])
def test_lost_metadata_frame_is_reported(how: str) -> None:
    frames = encode(payload_bytes(2 * P))
    if how == "dropped":
        del frames[BOOT_COPIES]
    else:
        frames[BOOT_COPIES] = white()
    with pytest.raises(StreamError, match="metadata"):
        decode(frames)


def test_image_too_small_for_a_profile_has_no_header() -> None:
    with pytest.raises(StreamError, match="no vidstore header found"):
        decode([np.full((63, 64, 3), 255, np.uint8)])


# --- metadata is checked before data is written --------------------------------------------


@pytest.mark.parametrize("name", ["../x", "a/b", "", "..", "x\x00", "n" * 256])
def test_unsafe_stored_name_is_rejected_and_nothing_written(name: str) -> None:
    data = b"secret"
    meta = msgspec.msgpack.encode(
        {"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    )
    count = chunk_count(len(meta), P)
    frames = handmade(SMALL, meta, [Message(MessageType.DATA, 0, data)], count)
    sink = io.BytesIO()
    with pytest.raises(StreamError, match="name"):
        decode_frames(frames, sink)
    assert sink.getvalue() == b""


# --- encode checks -------------------------------------------------------------------------


def test_resolution_too_small_for_the_header_is_rejected() -> None:
    profile = Profile(width=256, height=128, cell_size=4)  # data fits, BOOT (cell 16) does not
    payload_per_frame(profile)
    with pytest.raises(InvalidParameterError, match="header"):
        encode(b"x", profile)


def test_header_frame_with_some_but_not_enough_room_is_rejected() -> None:
    # 480x272 at cell 16: 52 bytes per BOOT frame, 6 bytes left for the 13-byte record
    profile = Profile(width=480, height=272, cell_size=8)
    with pytest.raises(InvalidParameterError, match="header"):
        encode(b"x", profile)


@pytest.mark.parametrize("claimed", [2, 4])
def test_size_in_info_must_match_the_stream(claimed: int) -> None:
    info = FileInfo("f", claimed, hashlib.sha256(b"abc").hexdigest())
    with pytest.raises(InvalidParameterError, match="size"):
        list(encode_frames(io.BytesIO(b"abc"), info, SMALL))


def test_invalid_info_is_rejected_before_any_frame() -> None:
    info = FileInfo("a/b", 0, hashlib.sha256(b"").hexdigest())
    with pytest.raises(InvalidParameterError, match="name"):
        next(encode_frames(io.BytesIO(b""), info, SMALL))


class CountingReader(io.BytesIO):
    largest_read = 0

    def read(self, size: int | None = -1) -> bytes:
        self.largest_read = max(self.largest_read, size if size and size > 0 else 1 << 62)
        return super().read(size)


def test_encode_reads_one_chunk_at_a_time() -> None:
    data = payload_bytes(10 * P)
    source = CountingReader(data)
    info = file_info(io.BytesIO(data), "f")
    frames = encode_frames(source, info, SMALL)
    first_data = BOOT_COPIES + meta_frames(SMALL, info) + 1
    list(itertools.islice(frames, first_data))
    assert source.tell() <= P
    assert source.largest_read <= P
    list(frames)
    assert source.largest_read <= P


def test_render_of_raw_bytes_is_not_a_message() -> None:
    assert read_message(render(b"\xa5" * 20, SMALL), SMALL) is None
