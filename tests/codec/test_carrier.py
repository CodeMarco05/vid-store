"""Spec 07: two neighbouring cells carry one symbol on top of a film frame."""

import io
import itertools

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from vidstore.codec.carrier import read_carrier, render_carrier
from vidstore.codec.grid import render
from vidstore.codec.stream import (
    BOOT_COPIES,
    boot_profile,
    decode_frames,
    encode_frames,
    render_message,
)
from vidstore.domain.capacity import frame_bytes, grid_shape, payload_per_frame
from vidstore.domain.chunking import chunk_count
from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.header import Message, MessageType
from vidstore.domain.profiles import Profile
from vidstore.domain.records import BootRecord, file_info, pack_boot, pack_meta

BW = Profile(width=480, height=320, cell_size=8, carrier=True)
COLOR = Profile(width=480, height=320, cell_size=8, color_bits=3, carrier=True)
ODD = Profile(width=472, height=320, cell_size=8, carrier=True)  # 57 inner columns


def film(seed: int, profile: Profile = BW) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, (profile.height, profile.width, 3), np.uint8)


def flat(value: int, profile: Profile = BW) -> np.ndarray:
    return np.full((profile.height, profile.width, 3), value, np.uint8)


def payload(profile: Profile, seed: int = 0) -> bytes:
    return np.random.default_rng(seed).integers(0, 256, frame_bytes(profile), np.uint8).tobytes()


@settings(max_examples=20, deadline=None)
@given(
    profile=st.sampled_from([BW, COLOR, ODD]),
    strength=st.sampled_from([8, 32, 120]),
    seed=st.integers(0, 1000),
    data=st.data(),
)
def test_round_trip_on_random_film(
    profile: Profile, strength: int, seed: int, data: st.DataObject
) -> None:
    content = data.draw(st.binary(max_size=frame_bytes(profile)))
    image = render_carrier(content, profile, film(seed, profile), strength)
    result = read_carrier(image, profile)
    assert len(result) == frame_bytes(profile)
    assert result[: len(content)] == content
    assert result[len(content) :] == bytes(frame_bytes(profile) - len(content))


@pytest.mark.parametrize("value", [0, 255, 10, 245])
@pytest.mark.parametrize("profile", [BW, COLOR])
def test_very_dark_or_bright_film_is_clipped_and_still_readable(
    profile: Profile, value: int
) -> None:
    content = payload(profile)
    image = render_carrier(content, profile, flat(value, profile), 32)
    assert read_carrier(image, profile) == content


def test_data_cells_stay_within_strength_of_the_film() -> None:
    background = film(1)
    strength = 20
    image = render_carrier(payload(BW), BW, background, strength).astype(int)
    cell = BW.cell_size
    rows, cols = grid_shape(BW)
    for row in (0, rows // 2, rows - 1):
        for pair in (0, cols // 4, cols // 2 - 1):
            y = (row + 1) * cell
            x = (2 * pair + 1) * cell
            film_pair = background[y : y + cell, x : x + 2 * cell].astype(float)
            centre = np.clip(film_pair.mean(axis=(0, 1)), strength, 255 - strength)
            left = image[y : y + cell, x : x + cell]
            right = image[y : y + cell, x + cell : x + 2 * cell]
            for half in (left, right):
                assert np.abs(half - centre).max() <= strength + 1
            assert np.all(left != right)  # the difference carries the bit


def test_border_is_the_checkerboard_and_leftover_pixels_show_the_film() -> None:
    background = film(2, ODD)
    image = render_carrier(b"", ODD, background, 32)
    plain = render(b"", Profile(width=472, height=320, cell_size=8))
    cell = ODD.cell_size
    assert np.array_equal(image[:cell], plain[:cell])  # top border row
    assert np.array_equal(image[:, :cell], plain[:, :cell])  # left border column
    last_inner = slice((1 + 2 * 28) * cell, (2 + 2 * 28) * cell)  # 57th inner column stays film
    assert np.array_equal(image[cell:-cell, last_inner], background[cell:-cell, last_inner])


def test_noise_and_destroyed_cell_edges_are_tolerated() -> None:
    content = payload(BW, 3)
    image = render_carrier(content, BW, film(3), 32).astype(float)
    noisy = image + np.random.default_rng(4).normal(0, 4, image.shape)
    assert read_carrier(np.clip(noisy, 0, 255).astype(np.uint8), BW) == content
    edged = image.copy()
    cell, margin = BW.cell_size, BW.cell_size // 4
    for k in range(margin):
        edged[k::cell] = 128
        edged[cell - 1 - k :: cell] = 128
        edged[:, k::cell] = 128
        edged[:, cell - 1 - k :: cell] = 128
    assert read_carrier(edged.astype(np.uint8), BW) == content


def test_invalid_input_is_rejected() -> None:
    with pytest.raises(InvalidParameterError, match="does not fit"):
        render_carrier(bytes(frame_bytes(BW) + 1), BW, film(0), 32)
    with pytest.raises(InvalidParameterError, match="background"):
        render_carrier(b"", BW, film(0)[:-2], 32)
    with pytest.raises(InvalidParameterError, match="background"):
        render_carrier(b"", BW, film(0).astype(np.float32), 32)
    for strength in (7, 121):
        with pytest.raises(InvalidParameterError, match="strength"):
            render_carrier(b"", BW, film(0), strength)
    with pytest.raises(InvalidParameterError, match="carrier"):
        render_carrier(b"", Profile(width=480, height=320, cell_size=8), film(0), 32)
    with pytest.raises(InvalidParameterError, match="shape"):
        read_carrier(film(0)[:-2], BW)


# --- stream with a carrier -----------------------------------------------------------------


def endless_film(profile: Profile = BW):  # type: ignore[no-untyped-def]
    for seed in itertools.count():
        yield film(seed % 50, profile)


def encode(data: bytes, profile: Profile, background, strength: int = 32) -> list[np.ndarray]:  # type: ignore[no-untyped-def]
    source = io.BytesIO(data)
    return list(encode_frames(source, file_info(source, "f.bin"), profile, background, strength))


@pytest.mark.parametrize("profile", [BW, COLOR])
def test_stream_round_trip_with_carrier(profile: Profile) -> None:
    data = np.random.default_rng(5).integers(0, 256, 2500, np.uint8).tobytes()
    frames = encode(data, profile, endless_film(profile))
    sink = io.BytesIO()
    assert decode_frames(frames, sink).size == len(data)
    assert sink.getvalue() == data


def test_boot_frames_are_plain_black_and_white_in_the_fixed_layout() -> None:
    frames = encode(b"abc", BW, endless_film())
    source = io.BytesIO(b"abc")
    meta = chunk_count(len(pack_meta(file_info(source, "f.bin"))), payload_per_frame(BW))
    for copy, image in enumerate(frames[:BOOT_COPIES]):
        assert set(np.unique(image).tolist()) <= {0, 255}  # no film in BOOT frames
        expected = Message(MessageType.BOOT, copy, pack_boot(BootRecord(BW, meta)))
        assert np.array_equal(image, render_message(expected, boot_profile(480, 320)))


def test_repeat_copies_use_the_next_film_frames() -> None:
    profile = Profile(width=480, height=320, cell_size=8, carrier=True, repeat=3)
    frames = encode(b"data", profile, endless_film())
    first_meta = BOOT_COPIES * 3
    copies = frames[first_meta : first_meta + 3]
    assert not np.array_equal(copies[0], copies[1])
    assert not np.array_equal(copies[1], copies[2])
    sink = io.BytesIO()
    decode_frames(frames, sink)
    assert sink.getvalue() == b"data"


def test_carrier_profile_needs_a_background_and_plain_profile_must_not_get_one() -> None:
    source = io.BytesIO(b"x")
    info = file_info(source, "f")
    with pytest.raises(InvalidParameterError, match="carrier"):
        encode_frames(source, info, BW)
    plain = Profile(width=480, height=320, cell_size=8)
    with pytest.raises(InvalidParameterError, match="carrier"):
        encode_frames(source, info, plain, endless_film())


def test_background_that_ends_too_early_is_an_error() -> None:
    with pytest.raises(InvalidParameterError, match="carrier film ended"):
        encode(bytes(3000), BW, iter([film(0), film(1)]))


def test_strength_is_checked_up_front() -> None:
    source = io.BytesIO(b"x")
    with pytest.raises(InvalidParameterError, match="strength"):
        encode_frames(source, file_info(source, "f"), BW, endless_film(), 200)


@pytest.mark.parametrize("strength", [8, 32, 120])
def test_pair_cells_differ_by_exactly_twice_the_strength(strength: int) -> None:
    profile = Profile(width=480, height=320, cell_size=8, color_bits=3, carrier=True)
    image = render_carrier(payload(profile, 6), profile, flat(128, profile), strength).astype(int)
    cell = profile.cell_size
    left = image[cell : 2 * cell, cell : 2 * cell]
    right = image[cell : 2 * cell, 2 * cell : 3 * cell]
    assert np.all(np.abs(left - right) == 2 * strength)


def test_opposite_artefacts_at_cell_edges_cannot_flip_bits() -> None:
    """Reading only the cell centre: edge damage pulling each cell the wrong way is ignored."""
    content = payload(BW, 7)
    image = render_carrier(content, BW, flat(128), 32)
    rows, cols = grid_shape(BW)
    cell, margin = BW.cell_size, BW.cell_size // 4
    damaged = image.copy()
    for column in range(2 * (cols // 2)):
        x = (column + 1) * cell
        cells = damaged[cell : (rows + 1) * cell, x : x + cell].reshape(rows, cell, cell, 3)
        centre = cells[:, margin : cell - margin, margin : cell - margin].copy()
        cells[:] = np.where(cells > 128, 0, 255).astype(np.uint8)  # push edges the other way
        cells[:, margin : cell - margin, margin : cell - margin] = centre
    assert read_carrier(damaged, BW) == content
