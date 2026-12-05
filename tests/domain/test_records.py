"""Spec 05a: BOOT record (fixed struct) and META record (msgspec) with validation."""

import hashlib
import io
import struct

import msgspec
import pytest
from hypothesis import given
from hypothesis import strategies as st

from vidstore.domain.errors import InvalidParameterError, StreamError
from vidstore.domain.profiles import PRESETS, Profile
from vidstore.domain.records import (
    BOOT_RECORD_SIZE,
    FORMAT_VERSION,
    BootRecord,
    FileInfo,
    file_info,
    pack_boot,
    pack_meta,
    unpack_boot,
    unpack_meta,
)

SHA_EMPTY = hashlib.sha256(b"").hexdigest()


def info(name: str = "file.bin", size: int = 0, sha256: str = SHA_EMPTY) -> FileInfo:
    return FileInfo(name=name, size=size, sha256=sha256)


# --- BOOT record ---------------------------------------------------------------------------


def test_boot_record_has_fixed_size_of_13_bytes() -> None:
    assert BOOT_RECORD_SIZE == 13
    assert len(pack_boot(BootRecord(Profile(), meta_frames=1))) == 13


@pytest.mark.parametrize("name", list(PRESETS))
def test_boot_round_trip_for_presets(name: str) -> None:
    record = BootRecord(PRESETS[name], meta_frames=3)
    assert unpack_boot(pack_boot(record)) == record


def test_boot_round_trip_at_the_limits() -> None:
    low = Profile(color_bits=1, cell_size=4, width=64, height=64, fps=1, repeat=1, nsym=2)
    high = Profile(color_bits=3, cell_size=64, width=7680, height=4320, fps=60, repeat=10, nsym=254)
    for profile in (low, high):
        for meta_frames in (1, 65535):
            record = BootRecord(profile, meta_frames)
            assert unpack_boot(pack_boot(record)) == record


def test_boot_layout_is_version_first_big_endian() -> None:
    profile = Profile(color_bits=2, cell_size=8, width=1920, height=1080, fps=30, repeat=2, nsym=64)
    data = pack_boot(BootRecord(profile, meta_frames=5))
    assert data == struct.pack(">BBBBBBHHHB", FORMAT_VERSION, 2, 8, 30, 2, 64, 1920, 1080, 5, 0)


@pytest.mark.parametrize("meta_frames", [0, -1, 65536])
def test_pack_boot_rejects_bad_meta_frame_count(meta_frames: int) -> None:
    with pytest.raises(InvalidParameterError, match="meta"):
        pack_boot(BootRecord(Profile(), meta_frames))


def test_unpack_boot_rejects_unknown_version() -> None:
    data = bytearray(pack_boot(BootRecord(Profile(), 1)))
    data[0] = 2
    with pytest.raises(StreamError, match="version 2"):
        unpack_boot(bytes(data))


@pytest.mark.parametrize(
    ("offset", "value", "word"),
    [(1, 4, "color"), (2, 3, "cell"), (3, 0, "fps"), (4, 11, "repeat"), (5, 1, "nsym")],
)
def test_unpack_boot_rejects_invalid_profile_values(offset: int, value: int, word: str) -> None:
    data = bytearray(pack_boot(BootRecord(Profile(), 1)))
    data[offset] = value
    with pytest.raises(StreamError, match=word):
        unpack_boot(bytes(data))


def test_unpack_boot_rejects_odd_resolution_and_zero_meta_frames() -> None:
    odd = struct.pack(">BBBBBBHHHB", FORMAT_VERSION, 1, 8, 30, 1, 32, 1921, 1080, 1, 0)
    with pytest.raises(StreamError, match="width"):
        unpack_boot(odd)
    zero = struct.pack(">BBBBBBHHHB", FORMAT_VERSION, 1, 8, 30, 1, 32, 1920, 1080, 0, 0)
    with pytest.raises(StreamError, match="meta"):
        unpack_boot(zero)


def test_unpack_boot_rejects_unknown_flags_and_wrong_length() -> None:
    # Spec 07: the former reserved byte is the flag byte (bit 0 = carrier); other bits invalid
    flags = struct.pack(">BBBBBBHHHB", FORMAT_VERSION, 1, 8, 30, 1, 32, 1920, 1080, 1, 2)
    with pytest.raises(StreamError, match="unknown flag"):
        unpack_boot(flags)
    good = pack_boot(BootRecord(Profile(), 1))
    for data in (good[:-1], good + b"\x00", b""):
        with pytest.raises(StreamError, match="13"):
            unpack_boot(data)


# --- META record ---------------------------------------------------------------------------


@given(
    name=st.text(
        # spec 11 S5: control characters, line/paragraph separators and bidirectional
        # overrides are not allowed in names (the generator used to allow them)
        alphabet=st.characters(
            codec="utf-8",
            exclude_characters="/\\\x00\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069",
            exclude_categories=["Cc", "Zl", "Zp"],
        ),
        min_size=1,
        max_size=60,
    ).filter(lambda n: n not in {".", ".."}),
    size=st.integers(min_value=0, max_value=2**63 - 1),
    digest=st.binary(min_size=32, max_size=32),
)
def test_meta_round_trip(name: str, size: int, digest: bytes) -> None:
    record = info(name, size, digest.hex())
    assert unpack_meta(pack_meta(record)) == record


def test_meta_is_msgpack() -> None:
    record = info("a.txt", 3, SHA_EMPTY)
    decoded = msgspec.msgpack.decode(pack_meta(record))
    assert decoded == {"name": "a.txt", "size": 3, "sha256": SHA_EMPTY}


BAD_NAMES = ["", ".", "..", "../x", "a/b", "a\\b", "x\x00y", "é" * 128]  # 256 bytes UTF-8


@pytest.mark.parametrize("name", BAD_NAMES)
def test_unpack_meta_rejects_unsafe_names(name: str) -> None:
    raw = msgspec.msgpack.encode({"name": name, "size": 0, "sha256": SHA_EMPTY})
    with pytest.raises(StreamError, match="name"):
        unpack_meta(raw)


@pytest.mark.parametrize("name", BAD_NAMES)
def test_pack_meta_rejects_unsafe_names(name: str) -> None:
    with pytest.raises(InvalidParameterError, match="name"):
        pack_meta(info(name))


def test_name_of_exactly_255_bytes_is_allowed() -> None:
    record = info("a" * 255)
    assert unpack_meta(pack_meta(record)) == record
    with pytest.raises(InvalidParameterError, match="name"):
        pack_meta(info("a" * 256))


@pytest.mark.parametrize(
    ("fields", "word"),
    [
        ({"name": "a", "size": -1, "sha256": SHA_EMPTY}, "size"),
        ({"name": "a", "size": 0, "sha256": "ab"}, "sha256"),
        ({"name": "a", "size": 0, "sha256": SHA_EMPTY.upper()}, "sha256"),
        ({"name": "a", "size": 0, "sha256": "g" * 64}, "sha256"),
        ({"name": "a", "size": "0", "sha256": SHA_EMPTY}, "metadata"),
        ({"name": "a", "sha256": SHA_EMPTY}, "metadata"),
    ],
)
def test_unpack_meta_rejects_invalid_fields(fields: dict[str, object], word: str) -> None:
    with pytest.raises(StreamError, match=word):
        unpack_meta(msgspec.msgpack.encode(fields))


@pytest.mark.parametrize("raw", [b"", b"\xc1", b"\x93\x01\x02\x03", bytes(range(40))])
def test_unpack_meta_rejects_garbage(raw: bytes) -> None:
    with pytest.raises(StreamError, match="metadata"):
        unpack_meta(raw)


def test_pack_meta_rejects_negative_size_and_bad_digest() -> None:
    with pytest.raises(InvalidParameterError, match="size"):
        pack_meta(info(size=-1))
    with pytest.raises(InvalidParameterError, match="sha256"):
        pack_meta(info(sha256="0" * 63))


# --- file_info -----------------------------------------------------------------------------


@pytest.mark.parametrize("size", [0, 1, 65535, 65536, 200_001])
def test_file_info_hashes_and_rewinds(size: int) -> None:
    data = bytes(i % 251 for i in range(size))
    source = io.BytesIO(data)
    result = file_info(source, "x.bin")
    assert result == info("x.bin", size, hashlib.sha256(data).hexdigest())
    assert source.tell() == 0


def test_file_info_rewinds_to_the_start_position() -> None:
    source = io.BytesIO(b"skipABC")
    source.seek(4)
    result = file_info(source, "x")
    assert result.size == 3
    assert result.sha256 == hashlib.sha256(b"ABC").hexdigest()
    assert source.tell() == 4


def test_file_info_rejects_unsafe_name() -> None:
    with pytest.raises(InvalidParameterError, match="name"):
        file_info(io.BytesIO(b""), "../x")
