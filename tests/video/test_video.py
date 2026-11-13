"""Spec 06: PyAV adapter writes RGB images as H.264 mp4 and reads them back."""

import io
from pathlib import Path

import av
import numpy as np
import pytest

from vidstore.codec.stream import decode_frames, encode_frames
from vidstore.domain.errors import InvalidParameterError, VideoError
from vidstore.domain.profiles import PRESETS, Profile
from vidstore.domain.records import file_info
from vidstore.video.reader import read_video
from vidstore.video.writer import write_video


def images(count: int, width: int = 64, height: int = 48) -> list[np.ndarray]:
    rng = np.random.default_rng(count)
    return [rng.integers(0, 256, (height, width, 3), np.uint8) for _ in range(count)]


def test_write_then_read_keeps_count_size_and_type(tmp_path: Path) -> None:
    path = tmp_path / "v.mp4"
    assert write_video(images(5), path, fps=30) == 5
    frames = list(read_video(path))
    assert len(frames) == 5
    assert all(f.shape == (48, 64, 3) and f.dtype == np.uint8 for f in frames)


def test_file_is_h264_yuv420p_mp4_with_the_fps(tmp_path: Path) -> None:
    path = tmp_path / "v.mp4"
    write_video(images(3), path, fps=24)
    with av.open(str(path)) as container:
        assert "mp4" in container.format.name
        stream = container.streams.video[0]
        assert stream.codec_context.name == "h264"
        assert stream.codec_context.pix_fmt == "yuv420p"
        assert stream.average_rate == 24


def test_flat_colours_survive_almost_unchanged(tmp_path: Path) -> None:
    path = tmp_path / "v.mp4"
    colours = [np.full((48, 64, 3), value, np.uint8) for value in (0, 85, 170, 255)]
    write_video(colours, path, fps=30)
    for original, read in zip(colours, read_video(path), strict=True):
        assert np.abs(read.astype(int) - original.astype(int)).max() <= 3


def test_any_file_name_is_written_as_mp4(tmp_path: Path) -> None:
    path = tmp_path / "out.mp4.part"
    write_video(images(2), path, fps=30)
    assert len(list(read_video(path))) == 2


def test_reader_is_lazy(tmp_path: Path) -> None:
    path = tmp_path / "v.mp4"
    write_video(images(4), path, fps=30)
    frames = read_video(path)
    assert next(iter(frames)).shape == (48, 64, 3)


@pytest.mark.parametrize(
    ("frames", "word"),
    [
        ([], "no frames"),
        ([np.zeros((48, 64, 3), np.uint8), np.zeros((50, 64, 3), np.uint8)], "size"),
        ([np.zeros((47, 64, 3), np.uint8)], "even"),
        ([np.zeros((48, 63, 3), np.uint8)], "even"),
        ([np.zeros((48, 64), np.uint8)], "RGB"),
        ([np.zeros((48, 64, 3), np.float32)], "uint8"),
    ],
)
def test_invalid_frames_are_rejected(tmp_path: Path, frames: list[np.ndarray], word: str) -> None:
    with pytest.raises(InvalidParameterError, match=word):
        write_video(frames, tmp_path / "v.mp4", fps=30)


def test_missing_folder_is_a_video_error(tmp_path: Path) -> None:
    with pytest.raises(VideoError, match="cannot write"):
        write_video(images(1), tmp_path / "missing" / "v.mp4", fps=30)


@pytest.mark.parametrize("content", [b"", b"hello, not a video", bytes(range(256)) * 10])
def test_non_video_files_are_rejected(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "fake.mp4"
    path.write_bytes(content)
    with pytest.raises(VideoError, match="not a readable video"):
        list(read_video(path))


def test_missing_video_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(VideoError, match="not a readable video"):
        list(read_video(tmp_path / "nothing.mp4"))


def test_audio_only_file_has_no_video_stream(tmp_path: Path) -> None:
    path = tmp_path / "sound.mp4"
    with av.open(str(path), "w", format="mp4") as container:
        stream = container.add_stream("aac", rate=8000)
        frame = av.AudioFrame.from_ndarray(np.zeros((2, 1024), np.float32), format="fltp")
        frame.sample_rate = 8000
        for packet in stream.encode(frame):
            container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    with pytest.raises(VideoError, match="no video stream"):
        list(read_video(path))


# --- stream through a real mp4 -------------------------------------------------------------


def round_trip(tmp_path: Path, profile: Profile, data: bytes) -> bytes:
    source = io.BytesIO(data)
    path = tmp_path / "s.mp4"
    write_video(encode_frames(source, file_info(source, "f"), profile), path, profile.fps)
    sink = io.BytesIO()
    decode_frames(read_video(path), sink)
    return sink.getvalue()


@pytest.mark.parametrize("bits", [1, 2, 3])
def test_stream_survives_h264_for_every_colour_depth(tmp_path: Path, bits: int) -> None:
    profile = Profile(width=480, height=320, cell_size=8, color_bits=bits)
    data = np.random.default_rng(bits).integers(0, 256, 3000, np.uint8).tobytes()
    assert round_trip(tmp_path, profile, data) == data


@pytest.mark.slow
@pytest.mark.parametrize("preset", ["bw-hd", "color-hd", "youtube"])
def test_stream_survives_h264_for_presets(tmp_path: Path, preset: str) -> None:
    data = np.random.default_rng(7).integers(0, 256, 50_000, np.uint8).tobytes()
    assert round_trip(tmp_path, PRESETS[preset], data) == data
