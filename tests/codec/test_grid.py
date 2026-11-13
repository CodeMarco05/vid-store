import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from vidstore.codec.grid import read, render
from vidstore.domain.capacity import frame_bytes, grid_shape
from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.profiles import Profile

# small profiles keep the tests fast; 100x70 with cell 8 does not divide evenly
SMALL = {bits: Profile(width=128, height=96, cell_size=8, color_bits=bits) for bits in (1, 2, 3)}
UNEVEN = Profile(width=100, height=70, cell_size=8)


def cell_pixels(image: np.ndarray, row: int, col: int, cell: int) -> np.ndarray:
    """Pixels of grid cell (row, col) including the border ring (row 0 = border)."""
    return image[row * cell : (row + 1) * cell, col * cell : (col + 1) * cell]


@settings(max_examples=30)
@given(bits=st.sampled_from([1, 2, 3]), data=st.data())
def test_render_then_read_returns_the_data(bits: int, data: st.DataObject) -> None:
    profile = SMALL[bits]
    payload = data.draw(st.binary(max_size=frame_bytes(profile)))
    result = read(render(payload, profile), profile)
    assert len(result) == frame_bytes(profile)
    assert result[: len(payload)] == payload
    assert result[len(payload) :] == bytes(frame_bytes(profile) - len(payload))


@pytest.mark.parametrize("bits", [1, 2, 3])
def test_full_capacity_round_trip(bits: int) -> None:
    profile = SMALL[bits]
    payload = np.random.default_rng(bits).integers(0, 256, frame_bytes(profile), np.uint8).tobytes()
    assert read(render(payload, profile), profile) == payload


@pytest.mark.parametrize("bits", [1, 2, 3])
def test_image_has_the_profile_size_and_type(bits: int) -> None:
    image = render(b"abc", SMALL[bits])
    assert image.shape == (96, 128, 3)
    assert image.dtype == np.uint8


def test_bit_one_is_dark() -> None:
    profile = SMALL[1]
    image = render(b"\x80", profile)  # first bit 1, rest 0
    assert (cell_pixels(image, 1, 1, 8) == 0).all()
    assert (cell_pixels(image, 1, 2, 8) == 255).all()


def test_two_bit_symbols_use_four_gray_levels() -> None:
    profile = SMALL[2]
    image = render(bytes([0b00011011]), profile)  # symbols 0, 1, 2, 3
    levels = [int(cell_pixels(image, 1, c, 8)[0, 0, 0]) for c in (1, 2, 3, 4)]
    assert levels == [255, 170, 85, 0]
    assert (cell_pixels(image, 1, 2, 8) == 170).all()  # gray: same value in R, G, B


def test_three_bit_symbols_set_one_channel_each() -> None:
    profile = SMALL[3]
    image = render(bytes([0b10001000]), profile)  # cells: 100 (R), 010 (G)
    assert list(cell_pixels(image, 1, 1, 8)[0, 0]) == [0, 255, 255]
    assert list(cell_pixels(image, 1, 2, 8)[0, 0]) == [255, 0, 255]


def test_border_is_a_checkerboard_with_a_black_corner() -> None:
    profile = SMALL[1]
    image = render(b"", profile)
    rows, cols = grid_shape(profile)
    for col in range(cols + 2):
        expected = 0 if col % 2 == 0 else 255
        assert (cell_pixels(image, 0, col, 8) == expected).all()
    for row in range(rows + 2):
        expected = 0 if row % 2 == 0 else 255
        assert (cell_pixels(image, row, 0, 8) == expected).all()
    bottom = rows + 1
    assert (
        cell_pixels(image, bottom, cols + 1, 8) == (0 if (bottom + cols + 1) % 2 == 0 else 255)
    ).all()


def test_empty_data_gives_white_data_cells_and_reads_zeros() -> None:
    profile = SMALL[1]
    image = render(b"", profile)
    rows, cols = grid_shape(profile)
    assert (image[8 : (rows + 1) * 8, 8 : (cols + 1) * 8] == 255).all()
    assert read(image, profile) == bytes(frame_bytes(profile))


def test_uneven_resolution_keeps_size_and_leaves_the_rest_white() -> None:
    image = render(b"\xff" * frame_bytes(UNEVEN), UNEVEN)
    assert image.shape == (70, 100, 3)
    rows, cols = grid_shape(UNEVEN)
    assert (image[:, (cols + 2) * 8 :] == 255).all()  # 100 - 96 = 4 columns
    assert (image[(rows + 2) * 8 :, :] == 255).all()  # 70 - 64 = 6 rows
    assert read(image, UNEVEN) == b"\xff" * frame_bytes(UNEVEN)


def test_bit_count_not_multiple_of_eight() -> None:
    profile = Profile(width=104, height=96, cell_size=8, color_bits=3)  # 11 x 10 cells = 330 bits
    rows, cols = grid_shape(profile)
    assert rows * cols * 3 % 8 != 0
    payload = b"\xff" * frame_bytes(profile)
    assert read(render(payload, profile), profile) == payload


def test_smallest_cell_works() -> None:
    profile = Profile(width=64, height=64, cell_size=4)
    payload = bytes(range(frame_bytes(profile)))
    assert read(render(payload, profile), profile) == payload


@pytest.mark.parametrize(("bits", "sigma"), [(1, 30), (2, 15), (3, 15)])
def test_noise_is_tolerated(bits: int, sigma: int) -> None:
    profile = SMALL[bits]
    payload = np.random.default_rng(10 + bits).integers(0, 256, frame_bytes(profile), np.uint8)
    image = render(payload.tobytes(), profile).astype(np.float64)
    noisy = image + np.random.default_rng(20 + bits).normal(0, sigma, image.shape)
    assert read(np.clip(noisy, 0, 255).astype(np.uint8), profile) == payload.tobytes()


@pytest.mark.parametrize("bits", [1, 2, 3])
def test_blurred_cell_edges_are_tolerated(bits: int) -> None:
    profile = SMALL[bits]
    payload = np.random.default_rng(30 + bits).integers(0, 256, frame_bytes(profile), np.uint8)
    image = render(payload.tobytes(), profile).astype(np.float64)
    blurred = image.copy()
    for axis in (0, 1):  # 3-pixel box blur along both axes
        blurred = (np.roll(blurred, 1, axis) + blurred + np.roll(blurred, -1, axis)) / 3
    assert read(blurred.round().astype(np.uint8), profile) == payload.tobytes()


def test_too_much_data_is_rejected() -> None:
    profile = SMALL[1]
    with pytest.raises(InvalidParameterError, match="does not fit"):
        render(b"x" * (frame_bytes(profile) + 1), profile)


@pytest.mark.parametrize(
    "shape", [(96, 126, 3), (94, 128, 3), (96, 128), (96, 128, 4), (48, 64, 3)]
)
def test_image_of_the_wrong_size_is_rejected(shape: tuple[int, ...]) -> None:
    with pytest.raises(InvalidParameterError, match="image"):
        read(np.full(shape, 255, np.uint8), SMALL[1])


def test_all_black_image_reads_ones() -> None:
    profile = SMALL[1]
    assert read(np.zeros((96, 128, 3), np.uint8), profile) == b"\xff" * frame_bytes(profile)


@pytest.mark.parametrize("bits", [1, 2, 3])
def test_destroyed_cell_edges_are_ignored_by_centre_sampling(bits: int) -> None:
    # compression artefacts sit at cell borders: invert the outer cell//4 pixels of every cell
    profile = SMALL[bits]
    payload = np.random.default_rng(40 + bits).integers(0, 256, frame_bytes(profile), np.uint8)
    image = render(payload.tobytes(), profile)
    cell, margin = 8, 8 // 4
    edge = np.ones((cell, cell), dtype=bool)
    edge[margin : cell - margin, margin : cell - margin] = False
    rows, cols = grid_shape(profile)
    mask = np.tile(edge, (rows + 2, cols + 2))
    damaged = image.copy()
    region = damaged[: mask.shape[0], : mask.shape[1]]
    region[mask] = 255 - region[mask]
    assert read(damaged, profile) == payload.tobytes()


@pytest.mark.parametrize("bits", [1, 3])
def test_contrast_loss_is_tolerated(bits: int) -> None:
    # compression pulls black and white towards gray: squeeze 0..255 into 80..175
    profile = SMALL[bits]
    payload = np.random.default_rng(50 + bits).integers(0, 256, frame_bytes(profile), np.uint8)
    image = render(payload.tobytes(), profile).astype(np.float64)
    squeezed = 80 + image * (175 - 80) / 255
    assert read(squeezed.round().astype(np.uint8), profile) == payload.tobytes()


def test_two_bit_gray_is_not_robust_against_contrast_loss() -> None:
    # documented limit (spec 04): fixed gray levels shift onto their neighbours
    profile = SMALL[2]
    payload = bytes([0b00011011]) * frame_bytes(profile)
    image = render(payload, profile).astype(np.float64)
    squeezed = 80 + image * (175 - 80) / 255
    assert read(squeezed.round().astype(np.uint8), profile) != payload
