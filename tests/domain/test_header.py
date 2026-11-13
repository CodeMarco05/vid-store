import pytest
from hypothesis import given
from hypothesis import strategies as st

from vidstore.domain.errors import FrameError, InvalidParameterError
from vidstore.domain.header import (
    HEADER_SIZE,
    SYNC,
    Message,
    MessageType,
    pack,
    payload_capacity,
    unpack,
)

CAPACITY = 64


def test_header_size_is_14_bytes() -> None:
    assert HEADER_SIZE == 14
    assert payload_capacity(CAPACITY) == CAPACITY - 14


@given(
    kind=st.sampled_from(list(MessageType)),
    index=st.integers(min_value=0, max_value=2**32 - 1),
    payload=st.binary(max_size=CAPACITY - HEADER_SIZE),
)
def test_pack_then_unpack_returns_the_message(
    kind: MessageType, index: int, payload: bytes
) -> None:
    message = Message(kind, index, payload)
    block = pack(message, CAPACITY)
    assert len(block) == CAPACITY
    assert block[HEADER_SIZE + len(payload) :] == bytes(CAPACITY - HEADER_SIZE - len(payload))
    assert unpack(block) == message


def test_empty_payload_is_a_valid_message() -> None:
    message = Message(MessageType.META, 0, b"")
    assert unpack(pack(message, CAPACITY)) == message


def test_payload_exactly_at_capacity_is_valid() -> None:
    message = Message(MessageType.DATA, 7, b"z" * payload_capacity(CAPACITY))
    assert unpack(pack(message, CAPACITY)) == message


def test_first_byte_is_the_sync_byte() -> None:
    assert pack(Message(MessageType.DATA, 0, b"x"), CAPACITY)[0] == SYNC


@pytest.mark.parametrize("position", [0, 5, 9, 10, 11, 12, 13, 14, 15])
def test_changed_byte_in_sync_length_crc_or_payload_is_detected(position: int) -> None:
    # layout: 0 sync, 1 type, 2-5 index, 6-9 length, 10-13 crc, 14+ payload
    block = bytearray(pack(Message(MessageType.DATA, 3, b"abcd"), CAPACITY))
    block[position] ^= 0x01
    if position in (5,):  # index byte: not covered by the crc (see spec, open question 1)
        assert unpack(bytes(block)).index != 3
    else:
        with pytest.raises(FrameError):
            unpack(bytes(block))


@pytest.mark.parametrize("fill", [0x00, 0xFF])
def test_blank_block_is_never_a_valid_message(fill: int) -> None:
    with pytest.raises(FrameError, match="sync"):
        unpack(bytes([fill]) * CAPACITY)


@pytest.mark.parametrize("size", [0, 1, HEADER_SIZE - 1])
def test_block_shorter_than_the_header_is_rejected(size: int) -> None:
    with pytest.raises(FrameError, match="truncated"):
        unpack(bytes([SYNC]) * size)


def test_length_larger_than_the_block_is_rejected() -> None:
    block = pack(Message(MessageType.DATA, 0, b"abcd"), CAPACITY)
    with pytest.raises(FrameError, match="truncated"):
        unpack(block[: HEADER_SIZE + 2])


def test_unknown_type_is_rejected() -> None:
    block = bytearray(pack(Message(MessageType.DATA, 0, b"abcd"), CAPACITY))
    block[1] = 99
    with pytest.raises(FrameError, match="type"):
        unpack(bytes(block))


def test_payload_too_large_is_rejected() -> None:
    with pytest.raises(InvalidParameterError, match="payload"):
        pack(Message(MessageType.DATA, 0, b"x" * (CAPACITY - HEADER_SIZE + 1)), CAPACITY)


@pytest.mark.parametrize("capacity", [-1, 0, 1, HEADER_SIZE])
def test_capacity_must_leave_room_for_payload(capacity: int) -> None:
    with pytest.raises(InvalidParameterError):
        pack(Message(MessageType.DATA, 0, b""), capacity)
    with pytest.raises(InvalidParameterError):
        payload_capacity(capacity)


@pytest.mark.parametrize("index", [-1, 2**32])
def test_index_outside_u32_is_rejected(index: int) -> None:
    with pytest.raises(InvalidParameterError, match="index"):
        pack(Message(MessageType.DATA, index, b""), CAPACITY)


@pytest.mark.parametrize("index", [0, 2**32 - 1])
def test_index_bounds_are_valid(index: int) -> None:
    message = Message(MessageType.DATA, index, b"x")
    assert unpack(pack(message, CAPACITY)).index == index
