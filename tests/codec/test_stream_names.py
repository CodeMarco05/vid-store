"""Spec 11 S5: a video with control characters in the stored name is refused before any write."""

import hashlib
import io

import msgspec
import numpy as np
import pytest

from vidstore.codec.stream import boot_profile, decode_frames, render_message
from vidstore.domain.capacity import payload_per_frame
from vidstore.domain.chunking import chunk_count
from vidstore.domain.errors import StreamError
from vidstore.domain.header import Message, MessageType
from vidstore.domain.profiles import Profile
from vidstore.domain.records import BootRecord, pack_boot

SMALL = Profile(width=480, height=320, cell_size=8)
PAY = payload_per_frame(SMALL)
DATA = b"abc"


def video_named(name: str) -> list[np.ndarray]:
    """A well-formed video whose META carries ``name`` (built by hand, so it is not checked)."""
    meta = msgspec.msgpack.encode(
        {"name": name, "size": len(DATA), "sha256": hashlib.sha256(DATA).hexdigest()}
    )
    meta_count = chunk_count(len(meta), PAY)
    boot = Message(MessageType.BOOT, 0, pack_boot(BootRecord(SMALL, meta_count)))
    frames = [render_message(boot, boot_profile(480, 320))]
    for i in range(meta_count):
        chunk = Message(MessageType.META, i, meta[i * PAY : (i + 1) * PAY])
        frames.append(render_message(chunk, SMALL))
    frames.append(render_message(Message(MessageType.DATA, 0, DATA), SMALL))
    return frames


@pytest.mark.parametrize(
    "name", ["a\x1b]0;PWNED\x07b", "a\x1b[31mred\x1b[0m.txt", "a\u202eb", "a\nb"]
)
def test_decode_refuses_a_name_with_control_characters_and_writes_nothing(name: str) -> None:
    sink = io.BytesIO()
    with pytest.raises(StreamError, match="control character") as raised:
        decode_frames(video_named(name), sink)
    assert sink.getvalue() == b""
    assert "\x1b" not in str(raised.value) and "\u202e" not in str(raised.value)


@pytest.mark.parametrize("name", ["Größe.txt", "😀.txt", "日本語.txt", "a b"])
def test_decode_accepts_ordinary_unicode_names(name: str) -> None:
    sink = io.BytesIO()
    assert decode_frames(video_named(name), sink).name == name
    assert sink.getvalue() == DATA
