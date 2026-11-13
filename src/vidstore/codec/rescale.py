"""Rescaling for videos a platform delivered at another size (spec 08).

``resize_bilinear`` scales an RGB image with pixel-centre alignment (like ffmpeg/OpenCV
without "align corners"). ``candidate_sizes`` lists the sizes the original may have had:
the delivered size first, then standard sizes with about the same aspect ratio.
Pure numpy. Spec: docs/specs/08-rueckskalierung.md
"""

import numpy as np
from numpy.typing import NDArray

from vidstore.codec.grid import Image
from vidstore.domain.errors import InvalidParameterError

RESCALE_SEARCH_FRAMES = 3  # only the first frames are tried at other sizes (cost)
STANDARD_SIZES: tuple[tuple[int, int], ...] = (
    (3840, 2160),
    (2560, 1440),
    (1920, 1080),
    (1280, 720),
    (854, 480),
    (640, 360),
    (1440, 1080),
    (960, 720),
    (640, 480),
    (480, 360),
)
_ASPECT_TOLERANCE = 0.02


def candidate_sizes(width: int, height: int) -> list[tuple[int, int]]:
    """Own size first, then standard sizes whose aspect ratio differs by at most 2 %,
    smallest first (scaling to small sizes is cheap; 4K is tried last)."""
    aspect = width / height
    others = [
        size
        for size in STANDARD_SIZES
        if size != (width, height) and abs(size[0] / size[1] / aspect - 1) <= _ASPECT_TOLERANCE
    ]
    return [(width, height), *sorted(others, key=lambda size: size[0] * size[1])]


_Axis = tuple[NDArray[np.intp], NDArray[np.intp], NDArray[np.float32]]


def _axis(size_out: int, size_in: int) -> _Axis:
    """Source indices and weights for one axis (pixel centres, clamped at the edges)."""
    position = (np.arange(size_out, dtype=np.float32) + 0.5) * (size_in / size_out) - 0.5
    position = np.clip(position, 0, size_in - 1)
    low = np.floor(position).astype(np.intp)
    high = np.minimum(low + 1, size_in - 1)
    return low, high, (position - low).astype(np.float32)


def resize_bilinear(image: Image, width: int, height: int) -> Image:
    """Scale an RGB ``uint8`` image to ``width`` x ``height``."""
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
        raise InvalidParameterError(f"expected an RGB uint8 image, got {image.dtype} {image.shape}")
    if width < 1 or height < 1:
        raise InvalidParameterError(f"target size must be at least 1x1, got {width}x{height}")
    if image.shape[:2] == (height, width):
        return image.copy()
    top, bottom, down = _axis(height, image.shape[0])
    left, right, across = _axis(width, image.shape[1])
    pixels = image.astype(np.float32)
    rows = pixels[top] * (1 - down)[:, None, None] + pixels[bottom] * down[:, None, None]
    across3 = across[None, :, None]
    result = rows[:, left] * (1 - across3) + rows[:, right] * across3
    return np.clip(np.rint(result), 0, 255).astype(np.uint8)
