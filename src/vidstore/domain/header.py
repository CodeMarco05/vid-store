"""Message block: one fixed-size block of bytes with header and checksum.

Layout (big-endian), total ``capacity`` bytes:
sync 0xA5 (1) | type (1) | index u32 (4) | length u32 (4) | crc32 u32 (4)
| payload | 0x00 padding
The CRC32 covers the payload only. Standalone: standard library only.
Spec: docs/specs/01-chunking-und-framing.md
"""

import struct
import zlib
from dataclasses import dataclass
from enum import IntEnum

from vidstore.domain.errors import FrameError, InvalidParameterError

SYNC = 0xA5
_HEADER = struct.Struct(">BBIII")
HEADER_SIZE = _HEADER.size  # 14
_MAX_INDEX = 2**32 - 1


class MessageType(IntEnum):
    BOOT = 1  # settings the decoder needs first
    META = 2  # file name, size, sha256
    DATA = 3  # file content


@dataclass(frozen=True)
class Message:
    type: MessageType
    index: int
    payload: bytes


def payload_capacity(capacity: int) -> int:
    """How many payload bytes fit into a block of ``capacity`` bytes."""
    if capacity <= HEADER_SIZE:
        raise InvalidParameterError(
            f"block capacity must be larger than the {HEADER_SIZE}-byte header, got {capacity}"
        )
    return capacity - HEADER_SIZE


def pack(message: Message, capacity: int) -> bytes:
    """Serialise ``message`` into exactly ``capacity`` bytes (zero padded)."""
    room = payload_capacity(capacity)
    if not 0 <= message.index <= _MAX_INDEX:
        raise InvalidParameterError(
            f"index must be between 0 and {_MAX_INDEX}, got {message.index}"
        )
    if len(message.payload) > room:
        raise InvalidParameterError(
            f"payload of {len(message.payload)} bytes does not fit into {room} bytes"
        )
    header = _HEADER.pack(
        SYNC,
        int(message.type),
        message.index,
        len(message.payload),
        zlib.crc32(message.payload),
    )
    return (header + message.payload).ljust(capacity, b"\x00")


def unpack(block: bytes) -> Message:
    """Parse a block. Raises ``FrameError`` instead of returning wrong data."""
    if len(block) < HEADER_SIZE:
        raise FrameError(f"block truncated: {len(block)} bytes, header needs {HEADER_SIZE}")
    sync, kind, index, length, crc = _HEADER.unpack_from(block)
    if sync != SYNC:
        raise FrameError("sync byte missing: not a vidstore message")
    try:
        message_type = MessageType(kind)
    except ValueError:
        raise FrameError(f"unknown message type {kind}") from None
    payload = block[HEADER_SIZE : HEADER_SIZE + length]
    if len(payload) < length:
        raise FrameError(f"block truncated: payload needs {length} bytes, got {len(payload)}")
    if zlib.crc32(payload) != crc:
        raise FrameError(f"checksum mismatch in message {index}")
    return Message(message_type, index, payload)
