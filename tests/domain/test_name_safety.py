"""Spec 11 S5: control characters are not allowed in the file name stored in a video."""

import io

import msgspec
import pytest

from vidstore.domain.errors import InvalidParameterError, StreamError
from vidstore.domain.records import FileInfo, file_info, pack_meta, unpack_meta

SHA = "0" * 64

# every one of these can change what a terminal shows or hide the real name
FORBIDDEN = [
    "a\x1bb",  # escape: starts terminal sequences
    "a\x07b",  # bell
    "a\tb",
    "a\nb",
    "a\rb",
    "a\x1fb",  # last C0 control
    "a\x7fb",  # delete
    "a\u0080b",  # first C1 control
    "a\u0085b",
    "a\u009fb",  # last C1 control
    "a\u2028b",  # line separator
    "a\u2029b",  # paragraph separator
    # bidirectional embeddings, overrides and isolates: make a name read backwards
    "a\u202ab",
    "a\u202bb",
    "a\u202cb",
    "a\u202db",
    "a\u202eb",
    "a\u2066b",
    "a\u2067b",
    "a\u2068b",
    "a\u2069b",
    "\x1b[31mred\x1b[0m.txt",
    "x\x1b]0;title\x07y",
]

ALLOWED = [
    "a b",  # \x20 is the first allowed character
    "a~b",  # \x7e is the last ASCII character below DEL
    "a\u00a0b",  # no-break space is right after the C1 range
    "a¡b",
    "Größe.txt",
    "😀.txt",
    "日本語.txt",
    "a\u200db",  # zero-width joiner is part of emoji sequences and some scripts
    "a\u2027b",  # hyphenation point, right below the line separator
    "a\u2065b",  # unassigned code point between the isolates: not in the forbidden set
    "a\u202fb",  # narrow no-break space is a space, not a separator
    ".hidden",
    "a.b.c",
]


def info(name: str) -> FileInfo:
    return FileInfo(name=name, size=0, sha256=SHA)


@pytest.mark.parametrize("name", FORBIDDEN)
def test_pack_meta_rejects_control_characters(name: str) -> None:
    with pytest.raises(InvalidParameterError, match="control character"):
        pack_meta(info(name))


@pytest.mark.parametrize("name", FORBIDDEN)
def test_unpack_meta_rejects_control_characters(name: str) -> None:
    raw = msgspec.msgpack.encode({"name": name, "size": 0, "sha256": SHA})
    with pytest.raises(StreamError, match="control character"):
        unpack_meta(raw)


@pytest.mark.parametrize("name", FORBIDDEN)
def test_file_info_rejects_control_characters(name: str) -> None:
    with pytest.raises(InvalidParameterError, match="control character"):
        file_info(io.BytesIO(b"x"), name)


@pytest.mark.parametrize("name", ALLOWED)
def test_ordinary_names_still_round_trip(name: str) -> None:
    assert unpack_meta(pack_meta(info(name))).name == name


def test_the_message_shows_the_name_escaped_not_raw() -> None:
    with pytest.raises(InvalidParameterError) as raised:
        pack_meta(info("a\x1b[31mb"))
    assert "\x1b" not in str(raised.value)
    assert "\\x1b" in str(raised.value)
    assert "U+001B" in str(raised.value)


def test_nul_and_slashes_keep_their_own_message() -> None:
    with pytest.raises(InvalidParameterError, match="plain name without path parts"):
        pack_meta(info("a/b"))
    with pytest.raises(InvalidParameterError, match="plain name without path parts"):
        pack_meta(info("x\x00y"))


def test_a_name_that_is_not_valid_text_is_refused() -> None:
    """Raw msgpack whose name bytes are not UTF-8 (a lone surrogate cannot be sent either)."""
    raw = b"\x83\xa4name\xa3\xff\xfe\xfd\xa4size\x00\xa6sha256\xd9\x40" + SHA.encode()
    with pytest.raises(StreamError, match="metadata"):
        unpack_meta(raw)
