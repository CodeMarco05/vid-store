"""Spec 07: carrier flag in the profile, capacity with cell pairs, flag byte in BOOT."""

import struct

import pytest

from vidstore.domain.capacity import frame_bytes, grid_shape, payload_per_frame, symbol_count
from vidstore.domain.errors import InvalidParameterError, StreamError
from vidstore.domain.profiles import (
    DEFAULT_STRENGTH,
    PRESETS,
    Profile,
    check_strength,
    resolve_profile,
)
from vidstore.domain.records import FORMAT_VERSION, BootRecord, pack_boot, unpack_boot


def test_carrier_is_off_by_default_and_in_no_preset() -> None:
    assert Profile().carrier is False
    assert all(not p.carrier for p in PRESETS.values())


def test_gray_is_not_allowed_with_a_carrier() -> None:
    with pytest.raises(InvalidParameterError, match="gray"):
        Profile(color_bits=2, carrier=True)
    Profile(color_bits=1, carrier=True)
    Profile(color_bits=3, carrier=True)


def test_resolve_profile_sets_the_carrier_flag() -> None:
    assert resolve_profile("bw-hd", carrier=True).carrier is True
    assert resolve_profile("bw-hd").carrier is False
    with pytest.raises(InvalidParameterError, match="gray"):
        resolve_profile("bw-hd", color_bits=2, carrier=True)


@pytest.mark.parametrize("strength", [8, 32, 120])
def test_valid_strengths(strength: int) -> None:
    check_strength(strength)


@pytest.mark.parametrize("strength", [7, 121, 0, -1])
def test_invalid_strengths(strength: int) -> None:
    with pytest.raises(InvalidParameterError, match="strength must be between 8 and 120"):
        check_strength(strength)


def test_default_strength_is_32() -> None:
    assert DEFAULT_STRENGTH == 32


# --- capacity ------------------------------------------------------------------------------


def test_symbols_without_carrier_are_all_inner_cells() -> None:
    profile = Profile(width=480, height=320, cell_size=8)
    rows, columns = grid_shape(profile)
    assert symbol_count(profile) == rows * columns == 38 * 58


@pytest.mark.parametrize(("width", "pairs_per_row"), [(480, 29), (472, 28)])  # 58 / 57 columns
def test_carrier_uses_pairs_and_drops_an_odd_last_column(width: int, pairs_per_row: int) -> None:
    profile = Profile(width=width, height=320, cell_size=8, carrier=True)
    assert symbol_count(profile) == pairs_per_row * 38


def test_carrier_frame_bytes_for_one_and_three_bits() -> None:
    bw = Profile(width=480, height=320, cell_size=8, carrier=True)
    color = Profile(width=480, height=320, cell_size=8, color_bits=3, carrier=True)
    assert frame_bytes(bw) == 29 * 38 // 8
    assert frame_bytes(color) == 29 * 38 * 3 // 8


def test_carrier_roughly_halves_the_payload() -> None:
    plain = payload_per_frame(PRESETS["bw-hd"])
    carried = payload_per_frame(resolve_profile("bw-hd", carrier=True))
    assert plain // 2 - 40 <= carried <= plain // 2


# --- BOOT flag byte ------------------------------------------------------------------------


def test_boot_round_trip_with_carrier() -> None:
    for bits in (1, 3):
        record = BootRecord(Profile(color_bits=bits, carrier=True), meta_frames=2)
        assert unpack_boot(pack_boot(record)) == record


def test_carrier_flag_is_bit_zero_of_the_last_byte() -> None:
    data = pack_boot(BootRecord(Profile(carrier=True), meta_frames=1))
    assert len(data) == 13
    assert data[-1] == 0b1
    assert data[0] == FORMAT_VERSION == 1


@pytest.mark.parametrize("flags", [0b10, 0b11, 0x80])
def test_unknown_flag_bits_are_rejected(flags: int) -> None:
    data = struct.pack(">BBBBBBHHHB", FORMAT_VERSION, 1, 8, 30, 1, 32, 1920, 1080, 1, flags)
    with pytest.raises(StreamError, match="unknown flag"):
        unpack_boot(data)


def test_boot_with_carrier_and_gray_is_rejected() -> None:
    data = struct.pack(">BBBBBBHHHB", FORMAT_VERSION, 2, 8, 30, 1, 32, 1920, 1080, 1, 1)
    with pytest.raises(StreamError, match="gray"):
        unpack_boot(data)
