"""Profiles (cell size, resolution, colour depth, ...) and presets with validation.

Pure and standalone: standard library only. Spec: docs/specs/03-cli.md
"""

from dataclasses import dataclass, replace

from vidstore.domain.errors import InvalidParameterError


def _check_range(name: str, value: int, low: int, high: int) -> None:
    if not low <= value <= high:
        raise InvalidParameterError(f"{name} must be between {low} and {high}, got {value}")


def _check_even(name: str, value: int) -> None:
    if value % 2:
        raise InvalidParameterError(f"{name} must be an even number (video format), got {value}")


# Allowed ranges (inclusive), used for validation and shown in the CLI help and web UI.
LIMITS: dict[str, tuple[int, int]] = {
    "color_bits": (1, 3),
    "cell_size": (4, 64),
    "width": (64, 7680),
    "height": (64, 4320),
    "fps": (1, 60),
    "repeat": (1, 10),
    "nsym": (2, 254),
}


@dataclass(frozen=True)
class Profile:
    """How a file is drawn into video frames. Values are validated on creation."""

    color_bits: int = 1  # 1 = black/white, 2 = four grays, 3 = eight colours
    cell_size: int = 8  # pixels per cell edge
    width: int = 1920
    height: int = 1080
    fps: int = 30
    repeat: int = 1  # each logical frame is shown this many times
    nsym: int = 32  # Reed-Solomon parity bytes per block
    carrier: bool = False  # data drawn as cell pairs on top of a film (spec 07)

    def __post_init__(self) -> None:
        _check_range("color bits", self.color_bits, *LIMITS["color_bits"])
        _check_range("cell size", self.cell_size, *LIMITS["cell_size"])
        _check_range("width", self.width, *LIMITS["width"])
        _check_range("height", self.height, *LIMITS["height"])
        _check_even("width", self.width)
        _check_even("height", self.height)
        _check_range("fps", self.fps, *LIMITS["fps"])
        _check_range("repeat", self.repeat, *LIMITS["repeat"])
        _check_range("fec (nsym)", self.nsym, *LIMITS["nsym"])
        if self.carrier and self.color_bits == 2:
            raise InvalidParameterError(
                "gray (2 bits per cell) does not work with a carrier film; use 1 or 3 bits"
            )


STRENGTH_MIN, STRENGTH_MAX = 8, 120
DEFAULT_STRENGTH = 32


def check_strength(strength: int) -> None:
    """Carrier strength: how far the two cells of a pair differ from the film (spec 07)."""
    _check_range("strength", strength, STRENGTH_MIN, STRENGTH_MAX)


DEFAULT_PRESET = "bw-hd"

PRESETS: dict[str, Profile] = {
    "bw-hd": Profile(),
    "bw-4k": Profile(width=3840, height=2160),
    "color-hd": Profile(color_bits=3),
    "youtube": Profile(cell_size=16, repeat=2, nsym=64),
}


def resolve_profile(
    preset: str = DEFAULT_PRESET,
    *,
    color_bits: int | None = None,
    cell_size: int | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: int | None = None,
    repeat: int | None = None,
    nsym: int | None = None,
    carrier: bool | None = None,
) -> Profile:
    """Preset plus overrides; every given override replaces the preset's value."""
    try:
        base = PRESETS[preset]
    except KeyError:
        known = ", ".join(PRESETS)
        raise InvalidParameterError(f"unknown preset '{preset}', choose one of: {known}") from None
    return replace(
        base,
        color_bits=_given(color_bits, base.color_bits),
        cell_size=_given(cell_size, base.cell_size),
        width=_given(width, base.width),
        height=_given(height, base.height),
        fps=_given(fps, base.fps),
        repeat=_given(repeat, base.repeat),
        nsym=_given(nsym, base.nsym),
        carrier=_given(carrier, base.carrier),
    )


def _given[T](value: T | None, default: T) -> T:
    return default if value is None else value


def parse_resolution(text: str) -> tuple[int, int]:
    """Parse ``WxH`` (e.g. ``1920x1080``)."""
    parts = text.strip().lower().split("x")
    if len(parts) != 2 or not all(part.isdecimal() for part in parts):
        raise InvalidParameterError(f"resolution must look like WxH, e.g. 1920x1080, got '{text}'")
    return int(parts[0]), int(parts[1])
