"""The sample generator used by the showcase recipes (justfile)."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from vidstore.domain.capacity import payload_per_frame
from vidstore.domain.profiles import resolve_profile
from vidstore.video.reader import read_video


def load() -> ModuleType:
    path = Path(__file__).parents[2] / "scripts" / "make_sample.py"
    spec = importlib.util.spec_from_file_location("make_sample", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["make_sample"] = module
    spec.loader.exec_module(module)
    return module


sample = load()


@pytest.mark.parametrize("size", [1, 25, 1000, 54_321])
def test_text_has_exactly_the_size_and_is_ascii_markdown(size: int) -> None:
    text = sample.sample_text(size)
    assert len(text.encode("ascii")) == size
    if size >= 25:
        assert text.startswith("# vidstore sample text")


def test_text_is_deterministic() -> None:
    assert sample.sample_text(5000) == sample.sample_text(5000)


def test_text_size_fills_the_requested_seconds() -> None:
    profile = resolve_profile("bw-hd", carrier=True)
    assert sample.text_size(10, profile) == 10 * 30 * payload_per_frame(profile)
    youtube = resolve_profile("youtube")
    assert sample.text_size(2, youtube) == 2 * 30 // 2 * payload_per_frame(youtube)


def test_cli_writes_text_and_film(tmp_path: Path) -> None:
    sample.main(["text", "0.1", str(tmp_path / "t.md")])
    assert (tmp_path / "t.md").stat().st_size > 0
    film = tmp_path / "sub" / "film.mp4"
    sample.main(["film", str(film), "--seconds", "0.2", "--width", "96", "--height", "64"])
    frames = list(read_video(film))
    assert len(frames) == 6
    assert frames[0].shape == (64, 96, 3)
    assert not np.array_equal(frames[0], frames[-1])  # it moves
