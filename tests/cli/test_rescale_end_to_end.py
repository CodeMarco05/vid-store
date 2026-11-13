"""Spec 08 (slow): a real youtube-preset mp4, re-encoded smaller like a platform, decodes."""

from pathlib import Path

import av
import numpy as np
import pytest
from typer.testing import CliRunner

from vidstore.cli.app import app
from vidstore.video.reader import read_video

runner = CliRunner()


def reencode(source: Path, target: Path, width: int, height: int, crf: int) -> None:
    """Simulate a platform: scale with swscale and re-encode with stronger compression."""
    with av.open(str(target), "w", format="mp4") as container:
        stream = container.add_stream("libx264", rate=30, options={"crf": str(crf)})
        stream.width, stream.height, stream.pix_fmt = width, height, "yuv420p"
        for image in read_video(source):
            frame = av.VideoFrame.from_ndarray(image, format="rgb24")
            container.mux(stream.encode(frame.reformat(width=width, height=height)))
        container.mux(stream.encode(None))


@pytest.mark.slow
@pytest.mark.parametrize(("width", "height"), [(1280, 720), (854, 480)])
def test_youtube_video_reencoded_smaller_decodes(tmp_path: Path, width: int, height: int) -> None:
    data = np.random.default_rng(11).integers(0, 256, 20_000, np.uint8).tobytes()
    (tmp_path / "data.bin").write_bytes(data)
    original = tmp_path / "original.mp4"
    encoded = runner.invoke(
        app, ["encode", str(tmp_path / "data.bin"), str(original), "--preset", "youtube"]
    )
    assert encoded.exit_code == 0, encoded.output
    delivered = tmp_path / "delivered.mp4"
    reencode(original, delivered, width, height, crf=28)
    result = runner.invoke(app, ["decode", str(delivered), str(tmp_path / "back.bin")])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "back.bin").read_bytes() == data
