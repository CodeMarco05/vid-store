"""Spec 08: bilinear resize, candidate sizes, and decoding videos delivered at another size."""

import io

import av
import numpy as np
import pytest

from vidstore.codec import rescale, stream
from vidstore.codec.rescale import RESCALE_SEARCH_FRAMES, candidate_sizes, resize_bilinear
from vidstore.codec.stream import boot_profile, decode_frames, encode_frames, render_message
from vidstore.domain.errors import InvalidParameterError, StreamError
from vidstore.domain.header import Message, MessageType
from vidstore.domain.profiles import PRESETS, Profile
from vidstore.domain.records import BootRecord, file_info, pack_boot

# --- resize --------------------------------------------------------------------------------


def test_same_size_returns_an_equal_copy() -> None:
    image = np.random.default_rng(0).integers(0, 256, (6, 8, 3), np.uint8)
    result = resize_bilinear(image, 8, 6)
    assert np.array_equal(result, image)
    assert result is not image


@pytest.mark.parametrize(("width", "height"), [(3, 5), (40, 30), (17, 9), (1, 1)])
def test_constant_image_stays_constant(width: int, height: int) -> None:
    image = np.full((12, 16, 3), 77, np.uint8)
    result = resize_bilinear(image, width, height)
    assert result.shape == (height, width, 3) and result.dtype == np.uint8
    assert np.all(result == 77)


def test_upscale_2x2_to_4x4_uses_pixel_centres() -> None:
    image = np.array([[0, 100], [100, 200]], np.uint8)[:, :, None].repeat(3, axis=2)
    expected = np.array(
        [[0, 25, 75, 100], [25, 50, 100, 125], [75, 100, 150, 175], [100, 125, 175, 200]]
    )
    result = resize_bilinear(image, 4, 4)
    assert np.array_equal(result[:, :, 0], expected)
    assert np.array_equal(result[:, :, 2], expected)


def test_downscale_by_two_averages_neighbours() -> None:
    image = np.zeros((2, 4, 3), np.uint8)
    image[:, 1::2] = 200  # columns 0,200,0,200 -> two pixels of 100
    assert np.array_equal(resize_bilinear(image, 2, 2)[:, :, 0], [[100, 100], [100, 100]])


@pytest.mark.parametrize(
    "bad",
    [np.zeros((4, 4), np.uint8), np.zeros((4, 4, 4), np.uint8), np.zeros((4, 4, 3), np.float32)],
)
def test_invalid_images_are_rejected(bad: np.ndarray) -> None:
    with pytest.raises(InvalidParameterError):
        resize_bilinear(bad, 2, 2)


@pytest.mark.parametrize(("width", "height"), [(0, 2), (2, 0), (-1, 2)])
def test_invalid_target_sizes_are_rejected(width: int, height: int) -> None:
    with pytest.raises(InvalidParameterError, match="size"):
        resize_bilinear(np.zeros((4, 4, 3), np.uint8), width, height)


# --- candidates ----------------------------------------------------------------------------

WIDE = [(3840, 2160), (2560, 1440), (1920, 1080), (1280, 720), (854, 480), (640, 360)]
FOUR_THREE = [(1440, 1080), (960, 720), (640, 480), (480, 360)]


def test_candidates_for_720p_are_own_size_first_then_other_16_9_sizes() -> None:
    sizes = candidate_sizes(1280, 720)
    assert sizes[0] == (1280, 720)
    assert sorted(sizes[1:]) == sorted(s for s in WIDE if s != (1280, 720))
    assert len(sizes) == len(set(sizes))


def test_candidates_for_4_3_contain_only_4_3_sizes() -> None:
    sizes = candidate_sizes(640, 480)
    assert sizes[0] == (640, 480)
    assert sorted(sizes[1:]) == sorted(s for s in FOUR_THREE if s != (640, 480))


def test_odd_delivered_sizes_still_find_the_aspect_ratio() -> None:
    assert (1920, 1080) in candidate_sizes(853, 480)


def test_square_video_has_only_its_own_size() -> None:
    assert candidate_sizes(1000, 1000) == [(1000, 1000)]


def test_search_is_limited_to_three_frames() -> None:
    assert RESCALE_SEARCH_FRAMES == 3


# --- decoding scaled streams ---------------------------------------------------------------


def shrink(image: np.ndarray, width: int, height: int) -> np.ndarray:
    """Independent scaler (ffmpeg's swscale through PyAV), like a platform would use."""
    frame = av.VideoFrame.from_ndarray(image, format="rgb24")
    return np.asarray(frame.reformat(width=width, height=height).to_ndarray(format="rgb24"))


def stream_frames(profile: Profile, size: int = 1500) -> tuple[bytes, list[np.ndarray]]:
    data = np.random.default_rng(size).integers(0, 256, size, np.uint8).tobytes()
    source = io.BytesIO(data)
    return data, list(encode_frames(source, file_info(source, "f.bin"), profile))


def decode(frames: list[np.ndarray]) -> bytes:
    sink = io.BytesIO()
    decode_frames(frames, sink)
    return sink.getvalue()


@pytest.mark.parametrize("preset", ["youtube", "bw-hd"])
@pytest.mark.parametrize("size", [(1280, 720), (854, 480), (640, 360)])
def test_stream_delivered_smaller_is_decoded(preset: str, size: tuple[int, int]) -> None:
    data, frames = stream_frames(PRESETS[preset])
    assert decode([shrink(f, *size) for f in frames]) == data


def test_stream_delivered_larger_is_decoded() -> None:
    profile = Profile(width=1280, height=720, cell_size=8)
    data, frames = stream_frames(profile, 3000)
    assert decode([shrink(f, 1920, 1080) for f in frames]) == data


def test_header_in_the_third_frame_is_still_searched_at_other_sizes() -> None:
    data, frames = stream_frames(PRESETS["youtube"], 500)
    small = [shrink(f, 1280, 720) for f in frames]
    junk = [np.full((720, 1280, 3), 255, np.uint8)] * (RESCALE_SEARCH_FRAMES - 1)
    assert decode(junk + small) == data


def test_header_after_the_third_frame_is_only_searched_at_its_own_size() -> None:
    _, frames = stream_frames(PRESETS["youtube"], 500)
    small = [shrink(f, 1280, 720) for f in frames[: 4 * 2]]  # only the BOOT frames
    junk = [np.full((720, 1280, 3), 255, np.uint8)] * RESCALE_SEARCH_FRAMES
    with pytest.raises(StreamError, match="no vidstore header found"):
        decode(junk + small)


def test_header_is_only_accepted_if_its_stored_size_matches_the_candidate() -> None:
    # BOOT drawn in the 1920x1080 layout but claiming 1280x720: at candidate 1920x1080 it
    # reads fine, yet the stored size does not match, so it must be rejected.
    lying = BootRecord(Profile(width=1280, height=720, cell_size=8), meta_frames=1)
    image = render_message(Message(MessageType.BOOT, 0, pack_boot(lying)), boot_profile(1920, 1080))
    with pytest.raises(StreamError, match="no vidstore header found"):
        decode([shrink(image, 1280, 720)] * 3)


def test_later_frame_of_another_delivered_size_is_rejected() -> None:
    _, frames = stream_frames(PRESETS["youtube"], 500)
    small = [shrink(f, 1280, 720) for f in frames]
    small[-1] = shrink(frames[-1], 854, 480)
    with pytest.raises(StreamError, match="size"):
        decode(small)


def test_only_the_first_three_frames_are_scaled_to_other_sizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[int, int]] = []
    original = rescale.resize_bilinear

    def counting(image: np.ndarray, width: int, height: int) -> np.ndarray:
        calls.append((width, height))
        return original(image, width, height)

    monkeypatch.setattr(stream, "resize_bilinear", counting)
    junk = (np.full((720, 1280, 3), 128, np.uint8) for _ in range(50))
    with pytest.raises(StreamError, match="no vidstore header found"):
        decode_frames(junk, io.BytesIO())
    others = len(candidate_sizes(1280, 720)) - 1
    assert len(calls) == RESCALE_SEARCH_FRAMES * others


def test_other_candidates_are_tried_smallest_first() -> None:
    """Scaling to small sizes is cheap; 4K comes last (search cost, spec 08 R4)."""
    for width, height in [(1280, 720), (640, 480), (1920, 1080)]:
        areas = [w * h for w, h in candidate_sizes(width, height)[1:]]
        assert areas == sorted(areas)
