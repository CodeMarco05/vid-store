"""Raster: write bytes as a grid of large cells into an RGB image and read them back.

Pure numpy, no video. A one-cell checkerboard ring surrounds the data cells; bit 1 = dark.
Spec: docs/specs/04-raster.md
"""

import numpy as np
from numpy.typing import NDArray

from vidstore.domain.capacity import frame_bytes, grid_shape
from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.profiles import Profile

Image = NDArray[np.uint8]

_WHITE = 255
_GRAY_LEVELS = np.array([255, 170, 85, 0], dtype=np.uint8)  # 2-bit symbols 0..3


def render(data: bytes, profile: Profile) -> Image:
    """Draw ``data`` (at most ``frame_bytes(profile)`` bytes) into an image."""
    capacity = frame_bytes(profile)
    if len(data) > capacity:
        raise InvalidParameterError(
            f"data of {len(data)} bytes does not fit into a frame of {capacity} bytes"
        )
    rows, columns = grid_shape(profile)
    symbols = _to_symbols(data, rows * columns, profile.color_bits).reshape(rows, columns)

    cells = np.empty((rows + 2, columns + 2, 3), dtype=np.uint8)
    ring = (np.indices((rows + 2, columns + 2)).sum(axis=0) % 2) * _WHITE  # (0, 0) black
    cells[:] = ring[:, :, None].astype(np.uint8)
    cells[1:-1, 1:-1] = _symbol_colours(symbols, profile.color_bits)

    pixels = cells.repeat(profile.cell_size, axis=0).repeat(profile.cell_size, axis=1)
    image = np.full((profile.height, profile.width, 3), _WHITE, dtype=np.uint8)
    image[: pixels.shape[0], : pixels.shape[1]] = pixels
    return image


def read(image: Image, profile: Profile) -> bytes:
    """Read the data cells back; always returns ``frame_bytes(profile)`` bytes."""
    expected = (profile.height, profile.width, 3)
    if image.shape != expected:
        raise InvalidParameterError(f"image has shape {image.shape}, expected {expected}")
    rows, columns = grid_shape(profile)
    cell = profile.cell_size
    margin = cell // 4
    inner = image[cell : (rows + 1) * cell, cell : (columns + 1) * cell].astype(np.float32)
    blocks = inner.reshape(rows, cell, columns, cell, 3)
    means = blocks[:, margin : cell - margin, :, margin : cell - margin].mean(axis=(1, 3))

    bits = _bits_from_means(means, profile.color_bits).reshape(-1)
    capacity = frame_bytes(profile)
    return np.packbits(bits[: capacity * 8]).tobytes()


def _to_symbols(data: bytes, cell_count: int, color_bits: int) -> NDArray[np.uint8]:
    """Split data into ``color_bits``-wide symbols (MSB first), padded with zeros."""
    bits = np.zeros(cell_count * color_bits, dtype=np.uint8)
    unpacked = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
    bits[: unpacked.size] = unpacked
    weights = 1 << np.arange(color_bits - 1, -1, -1, dtype=np.uint8)
    symbols: NDArray[np.uint8] = (bits.reshape(cell_count, color_bits) * weights).sum(
        axis=1, dtype=np.uint8
    )
    return symbols


def _symbol_colours(symbols: NDArray[np.uint8], color_bits: int) -> Image:
    """RGB colour per symbol: black/white, four grays, or one bit per channel."""
    if color_bits == 1:
        gray = np.where(symbols == 1, 0, _WHITE).astype(np.uint8)
        return np.repeat(gray[:, :, None], 3, axis=2)
    if color_bits == 2:
        return np.repeat(_GRAY_LEVELS[symbols][:, :, None], 3, axis=2)
    channel_bits = (symbols[:, :, None] >> np.array([2, 1, 0], dtype=np.uint8)) & 1
    return np.where(channel_bits == 1, 0, _WHITE).astype(np.uint8)


def _bits_from_means(means: NDArray[np.float32], color_bits: int) -> NDArray[np.uint8]:
    """Threshold the cell means back into bits (rows x columns x color_bits)."""
    if color_bits == 1:
        return (means.mean(axis=2) < 128).astype(np.uint8)[:, :, None]
    if color_bits == 2:
        gray = means.mean(axis=2)
        distance = np.abs(gray[:, :, None] - _GRAY_LEVELS.astype(np.float32))
        symbols = distance.argmin(axis=2).astype(np.uint8)
        return np.stack([(symbols >> 1) & 1, symbols & 1], axis=2)
    return (means < 128).astype(np.uint8)
