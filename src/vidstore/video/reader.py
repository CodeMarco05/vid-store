"""Read the images of a video as RGB arrays, one after the other (constant memory).

The only reader that imports PyAV. Spec: docs/specs/06-video-und-pipeline.md
"""

from collections.abc import Iterator
from pathlib import Path

import av
import numpy as np
from numpy.typing import NDArray

from vidstore.domain.errors import VideoError

Image = NDArray[np.uint8]


def read_video(path: Path) -> Iterator[Image]:
    """Yield the frames of the first video stream. Raises ``VideoError`` lazily."""
    try:
        container = av.open(str(path), mode="r")
    except av.FFmpegError:  # includes PyAV's FileNotFoundError / IsADirectoryError
        raise VideoError(f"not a readable video: {path}") from None
    with container:
        if not container.streams.video:
            raise VideoError(f"no video stream in {path}")
        try:
            for frame in container.decode(video=0):
                yield np.asarray(frame.to_ndarray(format="rgb24"), dtype=np.uint8)
        except av.FFmpegError as error:
            raise VideoError(f"video is damaged: {path} ({error})") from None
