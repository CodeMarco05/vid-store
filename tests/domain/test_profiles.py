from typing import Any

import pytest

from vidstore.domain.errors import InvalidParameterError
from vidstore.domain.profiles import (
    DEFAULT_PRESET,
    PRESETS,
    Profile,
    parse_resolution,
    resolve_profile,
)


def test_all_presets_are_valid_profiles() -> None:
    assert set(PRESETS) == {"bw-hd", "bw-4k", "color-hd", "youtube"}
    assert DEFAULT_PRESET in PRESETS


def test_youtube_preset_is_robust_not_dense() -> None:
    youtube, standard = PRESETS["youtube"], PRESETS["bw-hd"]
    assert youtube.cell_size > standard.cell_size
    assert youtube.repeat > standard.repeat
    assert youtube.nsym > standard.nsym


@pytest.mark.parametrize(
    ("field", "valid", "invalid"),
    [
        ("color_bits", [1, 3], [0, 4]),
        ("cell_size", [4, 64], [3, 65]),
        ("width", [64, 7680], [62, 7682]),
        ("height", [64, 4320], [62, 4322]),
        ("fps", [1, 60], [0, 61]),
        ("repeat", [1, 10], [0, 11]),
        ("nsym", [2, 254], [1, 255]),
    ],
)
def test_limits_are_checked_on_both_sides(field: str, valid: list[int], invalid: list[int]) -> None:
    for value in valid:
        fields: dict[str, Any] = {field: value}  # typing only: Profile now has a bool field
        assert getattr(Profile(**fields), field) == value
    for value in invalid:
        fields = {field: value}
        with pytest.raises(InvalidParameterError):
            Profile(**fields)


@pytest.mark.parametrize("field", ["width", "height"])
def test_odd_dimensions_are_rejected(field: str) -> None:
    fields: dict[str, Any] = {field: 1001}  # typing only: Profile now has a bool field
    with pytest.raises(InvalidParameterError, match="even"):
        Profile(**fields)


def test_error_message_names_the_value_and_the_range() -> None:
    with pytest.raises(InvalidParameterError, match=r"cell size.*4.*64.*got 3"):
        Profile(cell_size=3)


def test_resolve_uses_the_preset_and_applies_overrides() -> None:
    assert resolve_profile("youtube") == PRESETS["youtube"]
    profile = resolve_profile("youtube", cell_size=12, fps=24)
    assert (profile.cell_size, profile.fps) == (12, 24)
    assert profile.repeat == PRESETS["youtube"].repeat  # untouched values stay


def test_resolve_ignores_missing_overrides() -> None:
    assert resolve_profile("bw-hd", cell_size=None, fps=None) == PRESETS["bw-hd"]


def test_unknown_preset_lists_the_valid_ones() -> None:
    with pytest.raises(InvalidParameterError, match="bw-hd.*youtube"):
        resolve_profile("nope")


def test_override_is_validated() -> None:
    with pytest.raises(InvalidParameterError):
        resolve_profile("bw-hd", fps=0)


@pytest.mark.parametrize(
    ("text", "size"),
    [("1920x1080", (1920, 1080)), ("1280X720", (1280, 720)), (" 640x480 ", (640, 480))],
)
def test_parse_resolution(text: str, size: tuple[int, int]) -> None:
    assert parse_resolution(text) == size


@pytest.mark.parametrize("text", ["1920", "1920x", "x1080", "axb", "1920x1080x3", "", "-1x5"])
def test_parse_resolution_rejects_garbage(text: str) -> None:
    with pytest.raises(InvalidParameterError, match="WxH"):
        parse_resolution(text)
