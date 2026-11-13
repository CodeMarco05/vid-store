"""Spec 07: a film as an endless source of background frames (cover, crop, fps, loop)."""

from itertools import islice
from pathlib import Path

import numpy as np
import pytest

from vidstore.domain.errors import VideoError
from vidstore.video.carrier import carrier_frames
from vidstore.video.writer import write_video

GRAYS = [0, 60, 120, 180, 240]


@pytest.fixture
def film(tmp_path: Path) -> Path:
    """5 flat gray frames at 10 fps, 320x240 (0.5 s)."""
    path = tmp_path / "film.mp4"
    write_video([np.full((240, 320, 3), g, np.uint8) for g in GRAYS], path, fps=10)
    return path


def level(image: np.ndarray) -> float:
    return float(image.mean())


def test_frames_have_the_output_size(film: Path) -> None:
    frames = list(islice(carrier_frames(film, 480, 320, 30), 4))
    assert all(f.shape == (320, 480, 3) and f.dtype == np.uint8 for f in frames)


def test_film_frames_are_mapped_by_timestamp_and_looped(film: Path) -> None:
    frames = list(islice(carrier_frames(film, 480, 320, 30), 18))
    levels = [level(f) for f in frames]
    expected = [g for g in GRAYS for _ in range(3)] + [GRAYS[0]] * 3  # 10 -> 30 fps, then loop
    assert np.allclose(levels, expected, atol=4)


def test_lower_output_fps_skips_film_frames(film: Path) -> None:
    levels = [level(f) for f in islice(carrier_frames(film, 480, 320, 5), 4)]
    # t = 0, 0.2, 0.4, 0.6 s; the film lasts 0.5 s, so 0.6 s is 0.1 s into the second loop
    assert np.allclose(levels, [GRAYS[0], GRAYS[2], GRAYS[4], GRAYS[1]], atol=4)


def test_source_is_endless(film: Path) -> None:
    assert len(list(islice(carrier_frames(film, 64, 64, 30), 200))) == 200


def test_cover_scaling_crops_the_overhang_in_the_middle(tmp_path: Path) -> None:
    # 320x240 -> cover 480x320 means scale 1.5 to 480x360 and 20 rows cut top and bottom.
    image = np.zeros((240, 320, 3), np.uint8)
    image[:20] = 255  # top band: 30 rows after scaling, 10 rows left after the crop
    path = tmp_path / "band.mp4"
    write_video([image], path, fps=10)
    frame = next(iter(carrier_frames(path, 480, 320, 30)))
    assert frame[:6].mean() > 200
    assert frame[16:].mean() < 20


def test_wide_film_is_cropped_left_and_right_without_bars(tmp_path: Path) -> None:
    image = np.full((240, 640, 3), 128, np.uint8)
    image[:, :80] = 0  # far left; scaled 1.333 -> 107 px, crop removes (853 - 480) / 2 = 186 px
    path = tmp_path / "wide.mp4"
    write_video([image], path, fps=10)
    frame = next(iter(carrier_frames(path, 480, 320, 30)))
    assert abs(frame.mean() - 128) < 4


def test_single_frame_film_repeats_forever(tmp_path: Path) -> None:
    path = tmp_path / "one.mp4"
    write_video([np.full((64, 64, 3), 200, np.uint8)], path, fps=25)
    levels = [level(f) for f in islice(carrier_frames(path, 64, 64, 30), 50)]
    assert np.allclose(levels, 200, atol=4)


def test_missing_and_invalid_films_are_video_errors(tmp_path: Path) -> None:
    with pytest.raises(VideoError, match="not a readable video"):
        next(iter(carrier_frames(tmp_path / "nothing.mp4", 64, 64, 30)))
    text = tmp_path / "text.mp4"
    text.write_text("not a film")
    with pytest.raises(VideoError, match="not a readable video"):
        next(iter(carrier_frames(text, 64, 64, 30)))
