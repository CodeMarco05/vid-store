"""Spec 06: the CLI without a fake really encodes, decodes and verifies."""

import time
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from vidstore.cli.app import app

runner = CliRunner()
SMALL = ["--resolution", "480x320", "--cell-size", "8"]


@pytest.fixture
def data_file(tmp_path: Path) -> Path:
    path = tmp_path / "data.bin"
    path.write_bytes(np.random.default_rng(3).integers(0, 256, 3000, np.uint8).tobytes())
    return path


def test_encode_decode_verify_round_trip(tmp_path: Path, data_file: Path) -> None:
    video = tmp_path / "v.mp4"
    out = tmp_path / "restored.bin"
    encoded = runner.invoke(app, ["encode", str(data_file), str(video), *SMALL])
    assert encoded.exit_code == 0, encoded.output
    assert "Done" in encoded.output
    decoded = runner.invoke(app, ["decode", str(video), str(out)])
    assert decoded.exit_code == 0, decoded.output
    assert out.read_bytes() == data_file.read_bytes()
    verified = runner.invoke(app, ["verify", str(data_file), str(video)])
    assert verified.exit_code == 0
    assert "matches" in verified.output


def test_verify_of_another_file_fails(tmp_path: Path, data_file: Path) -> None:
    video = tmp_path / "v.mp4"
    assert runner.invoke(app, ["encode", str(data_file), str(video), *SMALL]).exit_code == 0
    other = tmp_path / "other.bin"
    other.write_bytes(b"something else")
    result = runner.invoke(app, ["verify", str(other), str(video)])
    assert result.exit_code == 1
    assert "does not contain this file" in result.output


def test_decode_without_output_restores_the_stored_name(
    tmp_path: Path, data_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    video = tmp_path / "v.mp4"
    assert runner.invoke(app, ["encode", str(data_file), str(video), *SMALL]).exit_code == 0
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    result = runner.invoke(app, ["decode", str(video)])
    assert result.exit_code == 0, result.output
    assert (work / "data.bin").read_bytes() == data_file.read_bytes()


def test_not_a_video_gives_a_short_error(tmp_path: Path, data_file: Path) -> None:
    fake = tmp_path / "fake.mp4"
    fake.write_text("not a video")
    commands = [
        ["decode", str(fake), str(tmp_path / "o.bin")],
        ["verify", str(data_file), str(fake)],
    ]
    for args in commands:
        result = runner.invoke(app, args)
        assert result.exit_code == 1
        assert "not a readable video" in result.output
        assert "Traceback" not in result.output


def test_foreign_video_is_named_as_such(tmp_path: Path) -> None:
    from vidstore.video.writer import write_video

    foreign = tmp_path / "holiday.mp4"
    write_video([np.full((320, 480, 3), 128, np.uint8)] * 4, foreign, fps=30)
    result = runner.invoke(app, ["decode", str(foreign), str(tmp_path / "o.bin")])
    assert result.exit_code == 1
    assert "no vidstore header found" in result.output


@pytest.mark.slow
def test_one_megabyte_with_the_default_preset_within_a_minute(tmp_path: Path) -> None:
    source = tmp_path / "big.bin"
    source.write_bytes(np.random.default_rng(9).integers(0, 256, 1_000_000, np.uint8).tobytes())
    video = tmp_path / "big.mp4"
    start = time.perf_counter()
    assert runner.invoke(app, ["encode", str(source), str(video)]).exit_code == 0
    encoded = time.perf_counter()
    assert runner.invoke(app, ["decode", str(video), str(tmp_path / "back.bin")]).exit_code == 0
    done = time.perf_counter()
    print(f"\n1 MB bw-hd: encode+self-check {encoded - start:.1f} s, decode {done - encoded:.1f} s")
    assert (tmp_path / "back.bin").read_bytes() == source.read_bytes()
    assert done - start < 60
