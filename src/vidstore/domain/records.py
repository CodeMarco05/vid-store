"""Records carried by the stream: the BOOT record (settings) and the META record (file).

BOOT: fixed 13-byte struct, big-endian, readable without any prior knowledge:
version u8 | color_bits u8 | cell_size u8 | fps u8 | repeat u8 | nsym u8
| width u16 | height u16 | meta_frames u16 | flags u8 (bit 0 = carrier, spec 07)
META: msgpack map ``{name, size, sha256}`` via msgspec.
Pure: no codec, video or cli imports. Spec: docs/specs/05-strom.md
"""

import hashlib
import struct
import unicodedata
from dataclasses import dataclass
from typing import BinaryIO

import msgspec

from vidstore.domain.errors import InvalidParameterError, StreamError
from vidstore.domain.profiles import Profile

FORMAT_VERSION = 1
_BOOT = struct.Struct(">BBBBBBHHHB")
BOOT_RECORD_SIZE = _BOOT.size  # 13
_META_FRAMES_MAX = 2**16 - 1
_FLAG_CARRIER = 0b1
_NAME_BYTES_MAX = 255
_FORBIDDEN_IN_NAME = ("/", "\\", "\x00")
_BIDI_CONTROLS = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
_HEX = frozenset("0123456789abcdef")
_READ_BLOCK = 64 * 1024


@dataclass(frozen=True)
class BootRecord:
    """Settings the decoder needs before it can read any other frame."""

    profile: Profile
    meta_frames: int


class FileInfo(msgspec.Struct, frozen=True):
    """The stored file: its name (no path), size in bytes and sha256 (lower-case hex)."""

    name: str
    size: int
    sha256: str


def _check_meta_frames(meta_frames: int) -> str | None:
    if 1 <= meta_frames <= _META_FRAMES_MAX:
        return None
    return f"meta frames must be between 1 and {_META_FRAMES_MAX}, got {meta_frames}"


def pack_boot(record: BootRecord) -> bytes:
    if problem := _check_meta_frames(record.meta_frames):
        raise InvalidParameterError(problem)
    p = record.profile
    return _BOOT.pack(
        FORMAT_VERSION,
        p.color_bits,
        p.cell_size,
        p.fps,
        p.repeat,
        p.nsym,
        p.width,
        p.height,
        record.meta_frames,
        _FLAG_CARRIER if p.carrier else 0,
    )


def unpack_boot(data: bytes) -> BootRecord:
    """Parse a BOOT record. Raises ``StreamError`` for anything this version cannot read."""
    if len(data) != BOOT_RECORD_SIZE:
        raise StreamError(f"vidstore header must be {BOOT_RECORD_SIZE} bytes, got {len(data)}")
    version, bits, cell, fps, repeat, nsym, width, height, meta_frames, flags = _BOOT.unpack(data)
    if version != FORMAT_VERSION:
        raise StreamError(
            f"unsupported vidstore format version {version} (this program reads {FORMAT_VERSION})"
        )
    if flags & ~_FLAG_CARRIER:
        raise StreamError(f"invalid vidstore header: unknown flag bits {flags:#04x}")
    if problem := _check_meta_frames(meta_frames):
        raise StreamError(f"invalid vidstore header: {problem}")
    try:
        profile = Profile(
            color_bits=bits,
            cell_size=cell,
            width=width,
            height=height,
            fps=fps,
            repeat=repeat,
            nsym=nsym,
            carrier=bool(flags & _FLAG_CARRIER),
        )
    except InvalidParameterError as error:
        raise StreamError(f"invalid vidstore header: {error}") from None
    return BootRecord(profile, meta_frames)


def is_unsafe_name_char(char: str) -> bool:
    """Characters that can change what a terminal shows or hide the real name (spec 11, S5).

    Control characters (C0, DEL, C1), line and paragraph separators, bidirectional overrides.
    Everything else (umlauts, emoji, CJK, no-break space, zero-width joiner) is allowed.
    """
    return unicodedata.category(char) in {"Cc", "Zl", "Zp"} or char in _BIDI_CONTROLS


def _check_info(info: FileInfo) -> str | None:
    """Return a problem description, or None if the record is valid."""
    try:
        name_bytes = len(info.name.encode("utf-8"))
    except UnicodeEncodeError:
        return "file name is not valid text"
    if not 1 <= name_bytes <= _NAME_BYTES_MAX:
        return f"file name must have 1 to {_NAME_BYTES_MAX} bytes, got {name_bytes}"
    if info.name in {".", ".."} or any(c in info.name for c in _FORBIDDEN_IN_NAME):
        return f"file name {info.name!r} must be a plain name without path parts"
    for char in info.name:
        if is_unsafe_name_char(char):
            return (
                f"file name {info.name!r} must not contain control characters "
                f"(found U+{ord(char):04X})"
            )
    if info.size < 0:
        return f"file size must not be negative, got {info.size}"
    if len(info.sha256) != 64 or not set(info.sha256) <= _HEX:
        return "sha256 must be 64 lower-case hex characters"
    return None


def pack_meta(info: FileInfo) -> bytes:
    if problem := _check_info(info):
        raise InvalidParameterError(problem)
    return msgspec.msgpack.encode(info)


def unpack_meta(data: bytes) -> FileInfo:
    """Parse and validate a META record. Raises ``StreamError`` instead of returning it."""
    try:
        info = msgspec.msgpack.decode(data, type=FileInfo)
    except (msgspec.MsgspecError, UnicodeDecodeError) as error:  # bad UTF-8 is not a MsgspecError
        raise StreamError(f"invalid file metadata in the video: {error}") from None
    if problem := _check_info(info):
        raise StreamError(f"invalid file metadata in the video: {problem}")
    return info


def file_info(source: BinaryIO, name: str) -> FileInfo:
    """Hash ``source`` from its current position in blocks, then seek back there."""
    start = source.tell()
    digest = hashlib.sha256()
    size = 0
    while block := source.read(_READ_BLOCK):
        digest.update(block)
        size += len(block)
    source.seek(start)
    info = FileInfo(name=name, size=size, sha256=digest.hexdigest())
    if problem := _check_info(info):
        raise InvalidParameterError(problem)
    return info
