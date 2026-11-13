"""A film as an endless source of background frames for carrier mode.

Every film frame is scaled to *cover* the output size and centre-cropped, mapped to the
output fps by its timestamp (frames repeat or are skipped), and the film loops forever.
Only PyAV and numpy; knows nothing about cells. Spec: docs/specs/07-traegerfilm.md
"""

import math
from collections.abc import Generator, Iterator
from fractions import Fraction
from pathlib import Path

import av
import numpy as np
from av.video.frame import VideoFrame
from numpy.typing import NDArray

from vidstore.domain.errors import VideoError

Image = NDArray[np.uint8]


def _cover(frame: VideoFrame, width: int, height: int) -> Image:
    scale = max(width / frame.width, height / frame.height)
    scaled_width = max(width, math.ceil(frame.width * scale))
    scaled_height = max(height, math.ceil(frame.height * scale))
    scaled = frame.reformat(width=scaled_width, height=scaled_height, format="rgb24")
    pixels = np.asarray(scaled.to_ndarray(), dtype=np.uint8)
    x = (scaled_width - width) // 2
    y = (scaled_height - height) // 2
    return np.ascontiguousarray(pixels[y : y + height, x : x + width])


def _film(path: Path, width: int, height: int) -> Iterator[tuple[Fraction, Image]]:
    """One pass over the film: (seconds since the first frame, covered image)."""
    try:
        container = av.open(str(path), mode="r")
    except av.FFmpegError:
        raise VideoError(f"carrier film is not a readable video: {path}") from None
    with container:
        if not container.streams.video:
            raise VideoError(f"carrier film has no video stream: {path}")
        stream = container.streams.video[0]
        average = stream.average_rate
        rate = Fraction(25) if not average else Fraction(average.numerator, average.denominator)
        start: Fraction | None = None
        try:
            for index, frame in enumerate(container.decode(stream)):
                if frame.pts is not None and frame.time_base is not None:
                    time = Fraction(frame.pts) * frame.time_base
                else:
                    time = Fraction(index) / rate
                start = time if start is None else start
                yield time - start, _cover(frame, width, height)
        except av.FFmpegError as error:
            raise VideoError(f"carrier film is damaged: {path} ({error})") from None


def carrier_frames(path: Path, width: int, height: int, fps: int) -> Iterator[Image]:
    """Endless film frames of ``width`` x ``height`` at ``fps``.

    Output frame ``k`` (at ``k / fps`` seconds) shows the film frame whose time span contains
    that moment. The last film frame lasts as long as the gap before it; then the film loops.
    """
    step = Fraction(1, fps)
    loop_start = Fraction(0)  # output time at which the current pass of the film began
    shown = 0  # output frames produced so far
    while True:
        previous: tuple[Fraction, Image] | None = None
        gap = step
        for time, image in _film(path, width, height):
            if previous is not None:
                if time > previous[0]:
                    gap = time - previous[0]
                shown = yield from _show(previous[1], loop_start + time, shown, step)
            previous = (time, image)
        if previous is None:
            raise VideoError(f"carrier film has no frames: {path}")
        end = previous[0] + gap
        shown = yield from _show(previous[1], loop_start + end, shown, step)
        loop_start += end


def _show(image: Image, until: Fraction, shown: int, step: Fraction) -> Generator[Image, None, int]:
    """Yield ``image`` for every output frame that starts before ``until``."""
    while shown * step < until:
        yield image
        shown += 1
    return shown
