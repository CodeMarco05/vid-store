"""Write RGB images as an H.264 mp4 (libx264, CRF 18, yuv420p, constant fps).

The only writer that imports PyAV. Knows images only, no raster or stream.
Spec: docs/specs/06-video-und-pipeline.md
"""

from collections.abc import Iterable
from pathlib import Path

import av
import numpy as np
from av.video.stream import VideoStream
from numpy.typing import NDArray

from vidstore.domain.errors import InvalidParameterError, VideoError

Image = NDArray[np.uint8]

CODEC = "libx264"
PIXEL_FORMAT = "yuv420p"
CODEC_OPTIONS = {"crf": "18", "preset": "medium"}


def _check_first(image: Image) -> tuple[int, int]:
    if image.dtype != np.uint8:
        raise InvalidParameterError(f"frames must be uint8, got {image.dtype}")
    if image.ndim != 3 or image.shape[2] != 3:
        raise InvalidParameterError(f"frames must be RGB (height x width x 3), got {image.shape}")
    height, width = image.shape[0], image.shape[1]
    if height % 2 or width % 2:
        raise InvalidParameterError(f"frame size must be even for yuv420p, got {width}x{height}")
    return height, width


def write_video(frames: Iterable[Image], path: Path, fps: int) -> int:
    """Write ``frames`` to ``path`` as mp4 (whatever the suffix). Returns the frame count."""
    try:
        with av.open(str(path), mode="w", format="mp4") as container:
            return _write_all(container, frames, fps)
    except av.FFmpegError as error:  # PyAV opens the file lazily, so errors come late
        raise VideoError(f"cannot write video {path}: {error}") from None


def _video_stream(container: av.container.OutputContainer, fps: int) -> VideoStream:
    stream = container.add_stream(CODEC, rate=fps, options=CODEC_OPTIONS)
    if not isinstance(stream, VideoStream):
        raise VideoError(f"{CODEC} did not create a video stream")
    return stream


def _write_all(container: av.container.OutputContainer, frames: Iterable[Image], fps: int) -> int:
    stream: VideoStream | None = None
    shape: tuple[int, ...] = ()
    count = 0
    for image in frames:
        if stream is None:
            height, width = _check_first(image)
            shape = image.shape
            stream = _video_stream(container, fps)
            stream.width, stream.height, stream.pix_fmt = width, height, PIXEL_FORMAT
        elif image.shape != shape or image.dtype != np.uint8:
            raise InvalidParameterError(
                f"frame {count} has size {image.shape}, the first frame had {shape}"
            )
        container.mux(stream.encode(av.VideoFrame.from_ndarray(image, format="rgb24")))
        count += 1
    if stream is None:
        raise InvalidParameterError("no frames to write")
    container.mux(stream.encode(None))
    return count
