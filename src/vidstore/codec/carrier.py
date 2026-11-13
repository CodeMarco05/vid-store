"""Carrier mode: two horizontally adjacent inner cells carry one symbol on top of a film frame.

Per pair and channel: centre = mean of the film pixels of both cells, clipped to
[strength, 255 - strength]; left cell = centre + sign, right cell = centre - sign with
sign = (bit * 2 - 1) * strength. Reading needs no film: bit = (left - right) > 0.
1 bit: one bit per pair on all channels; 3 bits: one bit per RGB channel. Gray is not allowed.
The one-cell checkerboard border stays. Spec: docs/specs/07-traegerfilm.md
"""

import numpy as np
from numpy.typing import NDArray

from vidstore.codec.grid import Image, render, to_symbols
from vidstore.domain.capacity import frame_bytes, grid_shape
from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.profiles import Profile, check_strength

_CHANNEL_SHIFTS = np.array([2, 1, 0], dtype=np.uint8)


def _check_carrier(profile: Profile) -> None:
    if not profile.carrier:
        raise InvalidParameterError("profile is not a carrier profile (carrier flag missing)")


def _bits(symbols: NDArray[np.uint8], color_bits: int) -> NDArray[np.uint8]:
    """rows x pairs x 3 bits: the same bit on every channel (1 bit) or one per channel."""
    if color_bits == 1:
        same: NDArray[np.uint8] = np.repeat(symbols[:, :, None], 3, axis=2).astype(np.uint8)
        return same
    bits: NDArray[np.uint8] = (symbols[:, :, None] >> _CHANNEL_SHIFTS) & np.uint8(1)
    return bits


def render_carrier(data: bytes, profile: Profile, background: Image, strength: int) -> Image:
    """Draw ``data`` as cell pairs onto a copy of ``background`` (the film frame)."""
    _check_carrier(profile)
    check_strength(strength)
    capacity = frame_bytes(profile)
    if len(data) > capacity:
        raise InvalidParameterError(
            f"data of {len(data)} bytes does not fit into a frame of {capacity} bytes"
        )
    expected = (profile.height, profile.width, 3)
    if background.shape != expected or background.dtype != np.uint8:
        raise InvalidParameterError(
            f"background must be uint8 {expected}, got {background.dtype} {background.shape}"
        )
    rows, columns = grid_shape(profile)
    pairs = columns // 2
    cell = profile.cell_size
    top, left_edge = cell, cell
    bottom, right_edge = (rows + 1) * cell, (1 + 2 * pairs) * cell

    area = background[top:bottom, left_edge:right_edge].astype(np.float32)
    centre = area.reshape(rows, cell, pairs, 2 * cell, 3).mean(axis=(1, 3))
    centre = np.clip(centre, strength, 255 - strength)
    symbols = to_symbols(data, rows * pairs, profile.color_bits).reshape(rows, pairs)
    sign = (_bits(symbols, profile.color_bits).astype(np.float32) * 2 - 1) * strength
    pair_cells = np.stack([centre + sign, centre - sign], axis=2)  # rows x pairs x 2 x 3
    pair_cells = np.rint(pair_cells).astype(np.uint8).reshape(rows, 2 * pairs, 3)

    image = background.copy()
    image[top:bottom, left_edge:right_edge] = pair_cells.repeat(cell, axis=0).repeat(cell, axis=1)
    _draw_border(image, profile, rows, columns)
    return image


def _draw_border(image: Image, profile: Profile, rows: int, columns: int) -> None:
    """Copy the checkerboard ring of the plain raster; everything else keeps the film."""
    plain_profile = Profile(
        color_bits=1, cell_size=profile.cell_size, width=profile.width, height=profile.height
    )
    plain = render(b"", plain_profile)
    cell = profile.cell_size
    height, width = (rows + 2) * cell, (columns + 2) * cell
    for rows_slice, cols_slice in (
        (slice(0, cell), slice(0, width)),
        (slice(height - cell, height), slice(0, width)),
        (slice(0, height), slice(0, cell)),
        (slice(0, height), slice(width - cell, width)),
    ):
        image[rows_slice, cols_slice] = plain[rows_slice, cols_slice]


def read_carrier(image: Image, profile: Profile) -> bytes:
    """Read the pairs back; always returns ``frame_bytes(profile)`` bytes. Needs no film."""
    _check_carrier(profile)
    expected = (profile.height, profile.width, 3)
    if image.shape != expected:
        raise InvalidParameterError(f"image has shape {image.shape}, expected {expected}")
    rows, columns = grid_shape(profile)
    pairs = columns // 2
    cell = profile.cell_size
    margin = cell // 4
    area = image[cell : (rows + 1) * cell, cell : (1 + 2 * pairs) * cell].astype(np.float32)
    blocks = area.reshape(rows, cell, 2 * pairs, cell, 3)
    means = blocks[:, margin : cell - margin, :, margin : cell - margin].mean(axis=(1, 3))
    difference = means[:, 0::2] - means[:, 1::2]  # rows x pairs x 3
    if profile.color_bits == 1:
        bits = (difference.mean(axis=2) > 0).astype(np.uint8)[:, :, None]
    else:
        bits = (difference > 0).astype(np.uint8)
    capacity = frame_bytes(profile)
    return np.packbits(bits.reshape(-1)[: capacity * 8]).tobytes()
