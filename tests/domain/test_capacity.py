import pytest

from vidstore.domain.capacity import check_usable, payload_per_frame, plan
from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.profiles import PRESETS, Profile

# Hand-calculated reference (spec 03): 1920x1080, cell 16, 1 bit, nsym 32
#   grid (1920//16 - 2) x (1080//16 - 2) = 118 x 65 = 7670 cells = 7670 bits -> 958 bytes
#   RS: n = 4 blocks, 958 - 4*32 = 830 message bytes; header 14 -> 816 payload bytes
YOUTUBE_LIKE = Profile(cell_size=16, repeat=1, nsym=32)


def test_payload_per_frame_matches_the_hand_calculation() -> None:
    assert payload_per_frame(YOUTUBE_LIKE) == 816


def test_more_bits_per_cell_means_more_payload() -> None:
    assert payload_per_frame(Profile(cell_size=16, color_bits=3)) > 2 * payload_per_frame(
        YOUTUBE_LIKE
    )


def test_bigger_cells_mean_less_payload() -> None:
    assert payload_per_frame(Profile(cell_size=8)) > payload_per_frame(Profile(cell_size=16))


def test_more_parity_means_less_payload() -> None:
    assert payload_per_frame(Profile(cell_size=16, nsym=64)) < payload_per_frame(YOUTUBE_LIKE)


def test_cell_size_that_does_not_divide_the_resolution_is_fine() -> None:
    assert 1080 % 16 != 0
    assert payload_per_frame(YOUTUBE_LIKE) > 0


def test_a_profile_without_room_for_payload_is_rejected_with_a_hint() -> None:
    tiny = Profile(width=64, height=64, cell_size=64)
    with pytest.raises(InvalidParameterError, match="smaller cells|larger resolution"):
        check_usable(tiny)
    with pytest.raises(InvalidParameterError):
        payload_per_frame(tiny)


def test_a_profile_with_less_room_than_the_parity_is_rejected() -> None:
    with pytest.raises(InvalidParameterError):
        check_usable(Profile(width=128, height=128, cell_size=32, nsym=254))


def test_all_presets_are_usable() -> None:
    for profile in PRESETS.values():
        check_usable(profile)
        assert payload_per_frame(profile) > 0


def test_plan_for_an_empty_file_has_no_data_frames() -> None:
    result = plan(YOUTUBE_LIKE, 0)
    assert result.data_frames == 0
    assert result.boot_frames == 4
    assert result.meta_frames >= 1


def test_plan_counts_data_frames_at_the_boundaries() -> None:
    n = payload_per_frame(YOUTUBE_LIKE)
    assert plan(YOUTUBE_LIKE, 1).data_frames == 1
    assert plan(YOUTUBE_LIKE, n).data_frames == 1
    assert plan(YOUTUBE_LIKE, n + 1).data_frames == 2


def test_plan_repeat_multiplies_video_frames_and_duration() -> None:
    once = plan(Profile(cell_size=16, repeat=1, fps=30), 10_000)
    twice = plan(Profile(cell_size=16, repeat=2, fps=30), 10_000)
    assert twice.video_frames == 2 * once.video_frames
    assert twice.duration_seconds == pytest.approx(2 * once.duration_seconds)


def test_plan_duration_is_frames_over_fps() -> None:
    result = plan(Profile(cell_size=16, repeat=1, fps=24), 100_000)
    assert result.duration_seconds == pytest.approx(result.video_frames / 24)
    assert result.video_frames == result.boot_frames + result.meta_frames + result.data_frames


def test_plan_rejects_a_negative_size() -> None:
    with pytest.raises(InvalidParameterError):
        plan(YOUTUBE_LIKE, -1)
