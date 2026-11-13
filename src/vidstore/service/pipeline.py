"""Use cases shared by the CLI and the web UI: path checks, output protection, transcoder port.

The real conversion (``service/transcoder.py``, codec + video) plugs in through ``Transcoder``;
tests replace it with a fake. Specs: docs/specs/03-cli.md, docs/specs/06-video-und-pipeline.md
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from vidstore.domain.errors import InputError
from vidstore.domain.profiles import Profile


@dataclass(frozen=True)
class Carrier:
    """Film to draw the data onto (spec 07) and how strongly the cell pairs differ."""

    path: Path
    strength: int


class Transcoder(Protocol):
    """Port for the actual file <-> video conversion (replaceable, faked in tests)."""

    def encode(
        self,
        source: Path,
        target: Path,
        profile: Profile,
        verify: bool,
        carrier: Carrier | None = None,
    ) -> None: ...

    def decode(self, video: Path, target: Path | None) -> Path:
        """Restore the file; ``target`` is None to use the stored file name. Returns the path."""
        ...

    def verify(self, source: Path, video: Path) -> bool: ...


def _same_file(first: Path, second: Path) -> bool:
    """True if both paths lead to the same file (symlinks, ``.`` and ``..`` resolved)."""
    return first.resolve() == second.resolve()


def _require_file(path: Path, what: str) -> None:
    if not path.exists():
        raise InputError(f"{what} not found: {path}")
    if not path.is_file():
        raise InputError(f"{what} is not a file: {path}")


def _check_output(target: Path, force: bool) -> None:
    if not target.parent.exists():
        raise InputError(f"output folder does not exist: {target.parent}")
    if target.is_dir():
        raise InputError(f"output is a folder, not a file: {target}")
    if target.exists() and not force:
        raise InputError(f"output already exists: {target} (use --force to overwrite)")


def check_encode_paths(
    source: Path, target: Path, force: bool, carrier: Path | None = None
) -> None:
    """Validate before any work. Input and carrier film are never overwritten, not even with
    --force."""
    _require_file(source, "input file")
    if carrier is not None:
        _require_file(carrier, "carrier film")
    if target.suffix.lower() != ".mp4":
        raise InputError(f"output must end in .mp4 (arguments swapped?): {target}")
    if _same_file(source, target):
        raise InputError(f"output must not be the input file: {target}")
    if carrier is not None and _same_file(carrier, target):
        raise InputError(f"output must not be the carrier film: {target}")
    _check_output(target, force)


def check_decode_paths(video: Path, target: Path | None, force: bool) -> None:
    """Validate before any work. The video is never overwritten, not even with --force."""
    _require_file(video, "video")
    if target is None:
        return
    if _same_file(video, target):
        raise InputError(f"output must not be the video itself: {target}")
    _check_output(target, force)


def check_verify_paths(source: Path, video: Path) -> None:
    _require_file(source, "input file")
    _require_file(video, "video")
