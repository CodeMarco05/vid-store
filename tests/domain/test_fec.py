import random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vidstore.domain.errors import FecError, InvalidParameterError, VidstoreError
from vidstore.domain.fec import ErrorCorrector, ReedSolomonCorrector
from vidstore.domain.header import Message, MessageType, pack, payload_capacity, unpack


def block_count(total: int) -> int:
    return -(-total // 255)


def block_positions(total: int, block: int) -> range:
    """Positions of one block's bytes in the interleaved output (spec 02 layout)."""
    return range(block, total, block_count(total))


def corrupt(data: bytes, positions: list[int], seed: int = 0) -> bytes:
    rng = random.Random(seed)
    out = bytearray(data)
    for p in positions:
        out[p] ^= rng.randint(1, 255)  # never XOR with 0: the byte really changes
    return bytes(out)


# --- round trip and layout ------------------------------------------------------------


@given(data=st.binary(max_size=900), nsym=st.sampled_from([2, 7, 16, 32, 64]))
def test_encode_then_decode_returns_the_data(data: bytes, nsym: int) -> None:
    rs = ReedSolomonCorrector(nsym)
    encoded = rs.encode(data)
    assert len(encoded) == rs.encoded_size(len(data))
    assert rs.decode(encoded) == data


@pytest.mark.parametrize(
    ("data_size", "expected_size"),
    [
        (0, 0),  # empty
        (1, 33),  # one block, 1 + 32 parity
        (223, 255),  # exactly one full block
        (224, 224 + 2 * 32),  # one more byte: two blocks
        (446, 446 + 2 * 32),  # exactly two full blocks
        (447, 447 + 3 * 32),
    ],
)
def test_encoded_size_follows_the_block_layout(data_size: int, expected_size: int) -> None:
    rs = ReedSolomonCorrector(32)
    assert rs.encoded_size(data_size) == expected_size
    assert len(rs.encode(bytes(data_size))) == expected_size


def test_empty_data_encodes_to_nothing() -> None:
    rs = ReedSolomonCorrector(32)
    assert rs.encode(b"") == b""
    assert rs.decode(b"") == b""


def test_encoded_data_is_interleaved_not_block_after_block() -> None:
    rs = ReedSolomonCorrector(32)
    data = bytes(range(250))  # two blocks (k = 223)
    encoded = rs.encode(data)
    # block 0 holds data[0:125], block 1 data[125:250]; interleaving puts them side by side
    assert encoded[0] == data[0]
    assert encoded[1] == data[125]
    assert encoded[2] == data[1]
    assert encoded[3] == data[126]


@given(total=st.integers(min_value=33, max_value=3000))
def test_max_data_size_is_the_largest_that_fits(total: int) -> None:
    rs = ReedSolomonCorrector(32)
    best = rs.max_data_size(total)
    assert rs.encoded_size(best) <= total
    assert rs.encoded_size(best + 1) > total


@pytest.mark.parametrize("total", [-1, 0, 1, 32])
def test_max_data_size_rejects_totals_without_room_for_data(total: int) -> None:
    with pytest.raises(InvalidParameterError):
        ReedSolomonCorrector(32).max_data_size(total)


def test_max_data_size_of_the_smallest_possible_block() -> None:
    assert ReedSolomonCorrector(32).max_data_size(33) == 1


# --- correction -----------------------------------------------------------------------


@pytest.mark.parametrize(("data_size", "nsym"), [(100, 32), (600, 32), (900, 16), (400, 64)])
def test_damage_at_the_limit_per_block_is_corrected(data_size: int, nsym: int) -> None:
    rs = ReedSolomonCorrector(nsym)
    data = random.Random(1).randbytes(data_size)
    encoded = rs.encode(data)
    damage: list[int] = []
    for block in range(block_count(len(encoded))):
        damage += list(block_positions(len(encoded), block))[: nsym // 2]  # exactly the limit
    assert rs.decode(corrupt(encoded, damage)) == data


def test_one_error_over_the_limit_in_a_block_is_not_returned_as_good_data() -> None:
    rs = ReedSolomonCorrector(32)
    data = random.Random(2).randbytes(100)  # one block
    encoded = rs.encode(data)
    damaged = corrupt(encoded, list(range(17)))  # limit is 16
    with pytest.raises(FecError):
        rs.decode(damaged)


def test_odd_nsym_corrects_floor_half() -> None:
    rs = ReedSolomonCorrector(7)  # corrects 3
    data = b"hello world"
    encoded = rs.encode(data)
    assert rs.decode(corrupt(encoded, [0, 4, 9])) == data
    with pytest.raises(FecError):
        rs.decode(corrupt(encoded, [0, 1, 2, 3]))


@pytest.mark.parametrize("start", [0, 1, 37, 150])
def test_burst_damage_is_spread_over_blocks_and_corrected(start: int) -> None:
    rs = ReedSolomonCorrector(32)
    data = random.Random(3).randbytes(600)  # three blocks
    encoded = rs.encode(data)
    n = block_count(len(encoded))
    burst = list(range(start, start + n * (32 // 2)))  # longest burst the layout promises
    assert rs.decode(corrupt(encoded, burst)) == data


def test_the_same_burst_without_interleaving_would_be_too_long_for_one_block() -> None:
    # a burst longer than nsym // 2 inside one block region still works only because of the
    # interleaving: guard against someone replacing it by "block after block"
    rs = ReedSolomonCorrector(32)
    data = random.Random(4).randbytes(600)
    encoded = rs.encode(data)
    assert rs.decode(corrupt(encoded, list(range(40)))) == data  # 40 > 16 in a row


def test_damage_in_the_parity_bytes_is_corrected_too() -> None:
    rs = ReedSolomonCorrector(32)
    data = random.Random(5).randbytes(100)  # one block: parity = last 32 bytes
    encoded = rs.encode(data)
    assert rs.decode(corrupt(encoded, list(range(100, 116)))) == data


def test_a_destroyed_block_fails_loudly() -> None:
    rs = ReedSolomonCorrector(32)
    data = random.Random(6).randbytes(600)
    encoded = rs.encode(data)
    positions = list(block_positions(len(encoded), 1))
    with pytest.raises(FecError, match="block 1"):
        rs.decode(corrupt(encoded, positions))


# --- invalid input --------------------------------------------------------------------


@pytest.mark.parametrize("nsym", [-1, 0, 1, 255, 300])
def test_invalid_nsym_is_rejected(nsym: int) -> None:
    with pytest.raises(InvalidParameterError, match="nsym"):
        ReedSolomonCorrector(nsym)


@pytest.mark.parametrize("nsym", [2, 254])
def test_nsym_bounds_are_valid(nsym: int) -> None:
    rs = ReedSolomonCorrector(nsym)
    assert rs.decode(rs.encode(b"abc")) == b"abc"


@pytest.mark.parametrize("length", [1, 5, 32, 256])
def test_encoded_input_with_an_impossible_length_is_rejected(length: int) -> None:
    with pytest.raises(FecError, match="length"):
        ReedSolomonCorrector(32).decode(bytes(length))


# --- never silently wrong: together with the message checksum ------------------------


@pytest.mark.parametrize("fill", [0x00, 0xFF])
def test_blank_frames_never_become_a_valid_message(fill: int) -> None:
    rs = ReedSolomonCorrector(32)
    blank = bytes([fill]) * rs.encoded_size(200)
    with pytest.raises(VidstoreError):
        unpack(rs.decode(blank))


def test_heavy_random_damage_never_yields_a_wrong_message() -> None:
    rs = ReedSolomonCorrector(16)
    capacity = rs.max_data_size(500)
    message = Message(MessageType.DATA, 7, random.Random(7).randbytes(payload_capacity(capacity)))
    encoded = rs.encode(pack(message, capacity))
    accepted = failed = 0
    for seed in range(300):
        rng = random.Random(seed)
        count = rng.randint(1, len(encoded) // 2)
        positions = rng.sample(range(len(encoded)), count)
        try:
            result = unpack(rs.decode(corrupt(encoded, positions, seed)))
        except VidstoreError:
            failed += 1
            continue
        assert result == message  # decoded without error => it must be the right message
        accepted += 1
    assert failed > 0
    assert accepted > 0


def test_message_survives_the_whole_chain_with_damage() -> None:
    rs = ReedSolomonCorrector(32)
    frame_bytes = 1000
    capacity = rs.max_data_size(frame_bytes)
    message = Message(MessageType.DATA, 3, bytes(range(256)) * 3)
    message = Message(message.type, message.index, message.payload[: payload_capacity(capacity)])
    encoded = rs.encode(pack(message, capacity))
    assert len(encoded) <= frame_bytes
    burst = list(range(300, 300 + 4 * 16))
    assert unpack(rs.decode(corrupt(encoded, burst))) == message


# --- interchangeable ------------------------------------------------------------------


def test_corrector_can_be_swapped_via_protocol() -> None:
    class Identity:
        def encoded_size(self, data_size: int) -> int:
            return data_size

        def max_data_size(self, total_size: int) -> int:
            return total_size

        def encode(self, data: bytes) -> bytes:
            return data

        def decode(self, encoded: bytes) -> bytes:
            return encoded

    def roundtrip(corrector: ErrorCorrector, data: bytes) -> bytes:
        return corrector.decode(corrector.encode(data))

    assert roundtrip(ReedSolomonCorrector(32), b"hello") == b"hello"
    assert roundtrip(Identity(), b"hello") == b"hello"
