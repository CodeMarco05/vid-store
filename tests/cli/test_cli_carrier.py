"""Spec 07: --carrier / --strength options, output protection and a real round trip."""

from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from tests.cli.test_cli import FakeTranscoder
from vidstore.cli.app import app
from vidstore.domain.capacity import payload_per_frame
from vidstore.domain.profiles import PRESETS, resolve_profile
from vidstore.service.pipeline import Carrier
from vidstore.video.writer import write_video

runner = CliRunner()
SMALL = ["--resolution", "480x320", "--cell-size", "8"]


@pytest.fixture
def files(tmp_path: Path) -> Path:
    (tmp_path / "data.bin").write_bytes(
        np.random.default_rng(1).integers(0, 256, 2000, np.uint8).tobytes()
    )
    rng = np.random.default_rng(2)
    film = [rng.integers(0, 256, (240, 320, 3), np.uint8) for _ in range(6)]
    write_video(film, tmp_path / "film.mp4", fps=12)
    return tmp_path


def encode_args(files: Path, *extra: str) -> list[str]:
    return ["encode", str(files / "data.bin"), str(files / "out.mp4"), *extra]


def test_help_lists_carrier_and_strength() -> None:
    output = runner.invoke(app, ["encode", "--help"], terminal_width=200).output
    assert "--carrier" in output and "--strength" in output and "8-120" in output


def test_carrier_and_strength_reach_the_transcoder(files: Path) -> None:
    backend = FakeTranscoder()
    args = encode_args(files, "--carrier", str(files / "film.mp4"), "--strength", "50")
    result = runner.invoke(app, args, obj=backend)
    assert result.exit_code == 0, result.output
    assert backend.carriers == [Carrier(files / "film.mp4", 50)]
    profile = backend.calls[0][1][2]
    assert profile == resolve_profile("bw-hd", carrier=True)


def test_default_strength_is_32_and_no_carrier_means_none(files: Path) -> None:
    backend = FakeTranscoder()
    runner.invoke(app, encode_args(files, "--carrier", str(files / "film.mp4")), obj=backend)
    runner.invoke(app, ["encode", str(files / "data.bin"), str(files / "o2.mp4")], obj=backend)
    assert backend.carriers == [Carrier(files / "film.mp4", 32), None]


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--strength", "7"], "strength must be between 8 and 120"),
        (["--strength", "121"], "strength must be between 8 and 120"),
        (["--color", "2"], "gray"),
    ],
)
def test_invalid_carrier_options_are_rejected(files: Path, extra: list[str], message: str) -> None:
    backend = FakeTranscoder()
    args = encode_args(files, "--carrier", str(files / "film.mp4"), *extra)
    result = runner.invoke(app, args, obj=backend)
    assert result.exit_code == 1
    assert message in result.output
    assert backend.calls == []


def test_strength_without_carrier_is_rejected(files: Path) -> None:
    backend = FakeTranscoder()
    result = runner.invoke(app, encode_args(files, "--strength", "40"), obj=backend)
    assert result.exit_code == 1
    assert "only with --carrier" in result.output
    assert backend.calls == []


def test_missing_carrier_is_rejected(files: Path) -> None:
    backend = FakeTranscoder()
    args = encode_args(files, "--carrier", str(files / "nope.mp4"))
    result = runner.invoke(app, args, obj=backend)
    assert result.exit_code == 1
    assert "carrier film not found" in result.output


@pytest.mark.parametrize("force", [[], ["--force"]])
def test_output_must_never_be_the_carrier(files: Path, force: list[str]) -> None:
    before = (files / "film.mp4").read_bytes()
    backend = FakeTranscoder()
    for target in (files / "film.mp4", files / "." / "film.mp4"):
        film = str(files / "film.mp4")
        args = ["encode", str(files / "data.bin"), str(target), "--carrier", film]
        result = runner.invoke(app, [*args, *force], obj=backend)
        assert result.exit_code == 1
        assert "must not be the carrier film" in result.output
    assert backend.calls == []
    assert (files / "film.mp4").read_bytes() == before


def test_info_with_carrier_shows_the_smaller_payload(files: Path) -> None:
    plain = runner.invoke(app, ["info", str(files / "data.bin")]).output
    carried = runner.invoke(
        app, ["info", str(files / "data.bin"), "--carrier", str(files / "film.mp4")]
    ).output
    assert f"Payload per frame: {payload_per_frame(PRESETS['bw-hd'])} bytes" in plain
    expected = payload_per_frame(resolve_profile("bw-hd", carrier=True))
    assert f"Payload per frame: {expected} bytes" in carried
    assert "carrier" in carried


def test_real_round_trip_with_a_carrier(files: Path) -> None:
    args = encode_args(files, *SMALL, "--carrier", str(files / "film.mp4"), "--repeat", "2")
    encoded = runner.invoke(app, args)
    assert encoded.exit_code == 0, encoded.output
    decoded = runner.invoke(app, ["decode", str(files / "out.mp4"), str(files / "back.bin")])
    assert decoded.exit_code == 0, decoded.output
    assert (files / "back.bin").read_bytes() == (files / "data.bin").read_bytes()
    verified = runner.invoke(app, ["verify", str(files / "data.bin"), str(files / "out.mp4")])
    assert verified.exit_code == 0


@pytest.mark.parametrize("bits", ["1", "3"])
def test_real_round_trip_for_both_colour_modes(files: Path, bits: str) -> None:
    args = encode_args(files, *SMALL, "--color", bits, "--carrier", str(files / "film.mp4"))
    assert runner.invoke(app, args).exit_code == 0
    decoded = runner.invoke(app, ["decode", str(files / "out.mp4"), str(files / "b.bin")])
    assert decoded.exit_code == 0
    assert (files / "b.bin").read_bytes() == (files / "data.bin").read_bytes()
