"""Spec 06: VideoTranscoder (encode/decode/verify) with .part files and self-check."""

from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np
import pytest

from vidstore.domain.errors import InputError, InvalidParameterError, StreamError, VideoError
from vidstore.domain.profiles import Profile
from vidstore.service.pipeline import Carrier
from vidstore.service.transcoder import VideoTranscoder
from vidstore.video.reader import read_video
from vidstore.video.writer import write_video

SMALL = Profile(width=480, height=320, cell_size=8)


def leftovers(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir() if p.name.endswith(".part"))


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "data.bin"
    path.write_bytes(np.random.default_rng(0).integers(0, 256, 4000, np.uint8).tobytes())
    return path


def failing_writer(after: int) -> object:
    def write(frames: Iterable[np.ndarray], path: Path, fps: int) -> int:
        with path.open("wb") as handle:
            for count, _ in enumerate(frames):
                handle.write(b"partial")
                if count == after:
                    raise VideoError("disk full (simulated)")
        return after

    return write


def corrupting_reader(path: Path) -> Iterator[np.ndarray]:
    """Reads the video but blanks every 7th frame (a data frame gets lost)."""
    for index, image in enumerate(read_video(path)):
        yield np.full_like(image, 255) if index % 7 == 6 else image


# --- encode + decode -----------------------------------------------------------------------


@pytest.mark.parametrize("size", [0, 1, 4000])
def test_encode_then_decode_is_bit_exact(tmp_path: Path, size: int) -> None:
    data = bytes(i % 256 for i in range(size))
    (tmp_path / "in.bin").write_bytes(data)
    transcoder = VideoTranscoder()
    transcoder.encode(tmp_path / "in.bin", tmp_path / "v.mp4", SMALL, verify=True)
    restored = transcoder.decode(tmp_path / "v.mp4", tmp_path / "out.bin")
    assert restored == tmp_path / "out.bin"
    assert restored.read_bytes() == data
    assert leftovers(tmp_path) == []


def test_encode_writes_a_real_mp4(tmp_path: Path, source: Path) -> None:
    target = tmp_path / "v.mp4"
    VideoTranscoder().encode(source, target, SMALL, verify=False)
    assert next(iter(read_video(target))).shape == (320, 480, 3)


# --- encode failures leave nothing behind --------------------------------------------------


def test_writer_failure_leaves_no_target_and_no_part(tmp_path: Path, source: Path) -> None:
    transcoder = VideoTranscoder(writer=failing_writer(after=3))  # type: ignore[arg-type]
    with pytest.raises(VideoError, match="disk full"):
        transcoder.encode(source, tmp_path / "v.mp4", SMALL, verify=True)
    assert not (tmp_path / "v.mp4").exists()
    assert leftovers(tmp_path) == []


def test_failure_keeps_an_existing_target_unchanged(tmp_path: Path, source: Path) -> None:
    target = tmp_path / "v.mp4"
    target.write_bytes(b"old video")
    transcoder = VideoTranscoder(writer=failing_writer(after=0))  # type: ignore[arg-type]
    with pytest.raises(VideoError):
        transcoder.encode(source, target, SMALL, verify=True)
    assert target.read_bytes() == b"old video"


def test_failed_self_check_removes_the_new_video(tmp_path: Path, source: Path) -> None:
    transcoder = VideoTranscoder(reader=corrupting_reader)
    with pytest.raises(StreamError, match="self-check of the new video failed"):
        transcoder.encode(source, tmp_path / "v.mp4", SMALL, verify=True)
    assert not (tmp_path / "v.mp4").exists()
    assert leftovers(tmp_path) == []


def test_without_verify_the_reader_is_not_used(tmp_path: Path, source: Path) -> None:
    transcoder = VideoTranscoder(reader=corrupting_reader)
    transcoder.encode(source, tmp_path / "v.mp4", SMALL, verify=False)
    assert (tmp_path / "v.mp4").exists()


def test_invalid_profile_for_the_header_leaves_nothing(tmp_path: Path, source: Path) -> None:
    profile = Profile(width=256, height=128, cell_size=4)
    with pytest.raises(InvalidParameterError, match="header"):
        VideoTranscoder().encode(source, tmp_path / "v.mp4", profile, verify=True)
    assert leftovers(tmp_path) == [] and not (tmp_path / "v.mp4").exists()


def test_part_file_must_not_be_the_input(tmp_path: Path) -> None:
    source = tmp_path / "v.mp4.part"
    source.write_bytes(b"precious")
    with pytest.raises(InputError, match="input"):
        VideoTranscoder().encode(source, tmp_path / "v.mp4", SMALL, verify=True)
    assert source.read_bytes() == b"precious"


def test_part_file_must_not_be_the_carrier_film(tmp_path: Path, source: Path) -> None:
    film = tmp_path / "v.mp4.part"
    write_video([np.full((320, 480, 3), 90, np.uint8)] * 3, film, fps=30)
    before = film.read_bytes()
    carrier_profile = Profile(width=480, height=320, cell_size=8, carrier=True)
    with pytest.raises(InputError, match="input"):
        VideoTranscoder().encode(
            source, tmp_path / "v.mp4", carrier_profile, verify=True, carrier=Carrier(film, 32)
        )
    assert film.read_bytes() == before


# --- decode --------------------------------------------------------------------------------


@pytest.fixture
def video(tmp_path: Path, source: Path) -> Path:
    target = tmp_path / "v.mp4"
    VideoTranscoder().encode(source, target, SMALL, verify=False)
    return target


def test_decode_without_output_uses_the_stored_name_in_the_current_folder(
    tmp_path: Path, source: Path, video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    restored = VideoTranscoder().decode(video, None)
    assert restored == work / "data.bin"
    assert restored.read_bytes() == source.read_bytes()
    assert leftovers(work) == []


def test_decode_without_output_never_overwrites(
    tmp_path: Path, video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    (work / "data.bin").write_bytes(b"mine")
    monkeypatch.chdir(work)
    with pytest.raises(InputError, match="already exists"):
        VideoTranscoder().decode(video, None)
    assert (work / "data.bin").read_bytes() == b"mine"
    assert leftovers(work) == []


def test_decode_writes_its_temporary_file_next_to_the_target(
    tmp_path: Path, video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Same folder = same filesystem, so os.replace is atomic."""
    out_folder, work = tmp_path / "out", tmp_path / "work"
    out_folder.mkdir()
    work.mkdir()
    monkeypatch.chdir(work)
    seen: list[tuple[list[str], list[str]]] = []

    def spying_reader(path: Path) -> Iterator[np.ndarray]:
        for image in read_video(path):
            seen.append((leftovers(out_folder), leftovers(work)))
            yield image

    VideoTranscoder(reader=spying_reader).decode(video, out_folder / "data.bin")
    assert seen[-1] == ([".v.mp4.vidstore.part"], [])
    assert leftovers(out_folder) == []


def test_decode_replaces_an_existing_target(tmp_path: Path, source: Path, video: Path) -> None:
    target = tmp_path / "out.bin"
    target.write_bytes(b"old")
    VideoTranscoder().decode(video, target)
    assert target.read_bytes() == source.read_bytes()


def test_decode_of_a_foreign_video_leaves_nothing(tmp_path: Path) -> None:
    foreign = tmp_path / "foreign.mp4"
    write_video([np.full((320, 480, 3), 255, np.uint8)] * 5, foreign, fps=30)
    with pytest.raises(StreamError, match="no vidstore header found"):
        VideoTranscoder().decode(foreign, tmp_path / "out.bin")
    assert not (tmp_path / "out.bin").exists()
    assert leftovers(tmp_path) == []


def test_decode_of_a_damaged_video_keeps_the_old_target(tmp_path: Path, video: Path) -> None:
    target = tmp_path / "out.bin"
    target.write_bytes(b"old")
    with pytest.raises(StreamError, match="missing data frames"):
        VideoTranscoder(reader=corrupting_reader).decode(video, target)
    assert target.read_bytes() == b"old"
    assert leftovers(tmp_path) == []


def test_decode_of_a_text_file_is_a_video_error(tmp_path: Path) -> None:
    fake = tmp_path / "fake.mp4"
    fake.write_text("hello")
    with pytest.raises(VideoError):
        VideoTranscoder().decode(fake, tmp_path / "out.bin")
    assert leftovers(tmp_path) == []


# --- verify --------------------------------------------------------------------------------


def test_verify_matches_the_same_file_even_if_renamed(
    tmp_path: Path, source: Path, video: Path
) -> None:
    renamed = tmp_path / "other-name.bin"
    renamed.write_bytes(source.read_bytes())
    assert VideoTranscoder().verify(source, video) is True
    assert VideoTranscoder().verify(renamed, video) is True


def test_verify_detects_a_different_file(tmp_path: Path, source: Path, video: Path) -> None:
    changed = tmp_path / "changed.bin"
    data = bytearray(source.read_bytes())
    data[100] ^= 1
    changed.write_bytes(bytes(data))
    assert VideoTranscoder().verify(changed, video) is False


def test_verify_of_a_foreign_video_is_an_error(tmp_path: Path, source: Path) -> None:
    foreign = tmp_path / "foreign.mp4"
    write_video([np.zeros((320, 480, 3), np.uint8)] * 3, foreign, fps=30)
    with pytest.raises(StreamError, match="no vidstore header found"):
        VideoTranscoder().verify(source, foreign)
    assert leftovers(tmp_path) == []
