"""Spec 09: the service can store a chosen name and report the restored file's metadata."""

import hashlib
from pathlib import Path

import pytest

from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.profiles import Profile
from vidstore.service.transcoder import VideoTranscoder

SMALL = Profile(width=480, height=320, cell_size=8)


def test_stored_name_replaces_the_name_on_disk(tmp_path: Path) -> None:
    source = tmp_path / "3f2a9c0d"  # e.g. an upload stored under its id
    source.write_bytes(b"content")
    transcoder = VideoTranscoder()
    transcoder.encode(source, tmp_path / "v.mp4", SMALL, verify=True, stored_name="report.pdf")
    info = transcoder.decode_to(tmp_path / "v.mp4", tmp_path / "out")
    assert info.name == "report.pdf"
    assert info.size == 7 and info.sha256 == hashlib.sha256(b"content").hexdigest()
    assert (tmp_path / "out").read_bytes() == b"content"


def test_without_stored_name_the_file_name_is_used(tmp_path: Path) -> None:
    source = tmp_path / "data.bin"
    source.write_bytes(b"x")
    transcoder = VideoTranscoder()
    transcoder.encode(source, tmp_path / "v.mp4", SMALL, verify=False)
    assert transcoder.decode_to(tmp_path / "v.mp4", tmp_path / "o").name == "data.bin"


def test_unsafe_stored_name_is_rejected_and_nothing_is_written(tmp_path: Path) -> None:
    source = tmp_path / "a"
    source.write_bytes(b"x")
    with pytest.raises(InvalidParameterError, match="name"):
        VideoTranscoder().encode(
            source, tmp_path / "v.mp4", SMALL, verify=False, stored_name="../x"
        )
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a"]
