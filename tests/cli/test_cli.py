from pathlib import Path

import pytest
from typer.testing import CliRunner

from vidstore.cli.app import app
from vidstore.domain.capacity import payload_per_frame, plan
from vidstore.domain.errors import VidstoreError
from vidstore.domain.profiles import PRESETS, Profile

runner = CliRunner()


class FakeTranscoder:
    """Records calls instead of transcoding (the real pipeline does not exist yet)."""

    def __init__(self, *, matches: bool = True, error: VidstoreError | None = None) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []
        self.matches = matches
        self.error = error

    def encode(self, source: Path, target: Path, profile: Profile, verify: bool) -> None:
        self.calls.append(("encode", (source, target, profile, verify)))
        if self.error:
            raise self.error

    def decode(self, video: Path, target: Path | None) -> Path:
        self.calls.append(("decode", (video, target)))
        if self.error:
            raise self.error
        return target or Path("restored.bin")

    def verify(self, source: Path, video: Path) -> bool:
        self.calls.append(("verify", (source, video)))
        if self.error:
            raise self.error
        return self.matches


@pytest.fixture
def files(tmp_path: Path) -> Path:
    (tmp_path / "data.bin").write_bytes(b"x" * 5000)
    (tmp_path / "film.mp4").write_bytes(b"not really a video")
    return tmp_path


def run(args: list[str], backend: FakeTranscoder | None = None, cwd: Path | None = None):  # type: ignore[no-untyped-def]
    return runner.invoke(app, args, obj=backend)


# --- help and version ------------------------------------------------------------------


def test_root_help_lists_all_commands() -> None:
    result = run(["--help"])
    assert result.exit_code == 0
    for command in ["encode", "decode", "verify", "info", "presets"]:
        assert command in result.output


def test_no_arguments_shows_usage() -> None:
    assert "Usage" in run([]).output


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (
            "encode",
            [
                "--preset",
                "--color",
                "--cell-size",
                "--resolution",
                "--fps",
                "--repeat",
                "--fec",
                "--force",
                "--no-verify",
                "INPUT",
                "OUTPUT",
                "Example",
            ],
        ),
        ("decode", ["VIDEO", "[OUTPUT]", "--force", "Example"]),
        ("verify", ["FILE", "VIDEO", "Example"]),
        ("info", ["FILE", "--preset", "--cell-size", "Example"]),
        ("presets", ["preset"]),
    ],
)
def test_command_help_describes_arguments_options_and_example(
    command: str, expected: list[str]
) -> None:
    result = runner.invoke(app, [command, "--help"], terminal_width=200)
    assert result.exit_code == 0
    for text in expected:
        assert text in result.output


def test_encode_help_shows_value_ranges() -> None:
    output = runner.invoke(app, ["encode", "--help"], terminal_width=200).output
    for text in ["4-64", "1-60", "1-10", "2-254", "1-3", "bw-hd"]:
        assert text in output


def test_version_is_printed() -> None:
    result = run(["--version"])
    assert result.exit_code == 0
    assert "vidstore" in result.output


# --- encode ----------------------------------------------------------------------------


def test_encode_passes_the_default_preset(files: Path) -> None:
    backend = FakeTranscoder()
    result = run(["encode", str(files / "data.bin"), str(files / "out.mp4")], backend)
    assert result.exit_code == 0, result.output
    assert backend.calls == [
        ("encode", (files / "data.bin", files / "out.mp4", PRESETS["bw-hd"], True))
    ]


def test_encode_applies_preset_and_overrides(files: Path) -> None:
    backend = FakeTranscoder()
    result = run(
        [
            "encode",
            str(files / "data.bin"),
            str(files / "out.mp4"),
            "--preset",
            "youtube",
            "--cell-size",
            "12",
            "--resolution",
            "1280x720",
            "--fps",
            "24",
            "--repeat",
            "3",
            "--fec",
            "48",
            "--color",
            "2",
            "--no-verify",
        ],
        backend,
    )
    assert result.exit_code == 0, result.output
    ((_, (_, _, profile, verify)),) = backend.calls
    assert profile == Profile(
        color_bits=2, cell_size=12, width=1280, height=720, fps=24, repeat=3, nsym=48
    )
    assert verify is False


def test_encode_prints_the_plan_before_working(files: Path) -> None:
    result = run(["encode", str(files / "data.bin"), str(files / "out.mp4")], FakeTranscoder())
    expected = plan(PRESETS["bw-hd"], 5000)
    assert str(expected.data_frames) in result.output
    assert "s" in result.output and "out.mp4" in result.output


@pytest.mark.parametrize(
    "option",
    [
        ["--cell-size", "3"],
        ["--cell-size", "65"],
        ["--fps", "0"],
        ["--fps", "61"],
        ["--repeat", "0"],
        ["--repeat", "11"],
        ["--fec", "1"],
        ["--fec", "255"],
        ["--color", "0"],
        ["--color", "4"],
        ["--resolution", "1921x1080"],
        ["--resolution", "1920"],
        ["--resolution", "axb"],
        ["--resolution", "1920x"],
        ["--preset", "nope"],
    ],
)
def test_invalid_options_are_rejected_before_any_work(files: Path, option: list[str]) -> None:
    backend = FakeTranscoder()
    result = run(["encode", str(files / "data.bin"), str(files / "out.mp4"), *option], backend)
    assert result.exit_code in (1, 2)
    assert backend.calls == []
    assert "Traceback" not in result.output


def test_error_message_names_value_and_range(files: Path) -> None:
    result = run(
        ["encode", str(files / "data.bin"), str(files / "out.mp4"), "--cell-size", "3"],
        FakeTranscoder(),
    )
    assert result.exit_code == 1
    assert "Error:" in result.output
    assert "cell size" in result.output and "got 3" in result.output


@pytest.mark.parametrize(
    "option",
    [
        ["--cell-size", "4"],
        ["--cell-size", "64"],
        ["--fps", "1"],
        ["--fps", "60"],
        ["--repeat", "10"],
        ["--fec", "2"],
        ["--fec", "254"],
        ["--color", "1"],
    ],
)
def test_boundary_values_are_accepted(files: Path, option: list[str]) -> None:
    # a small payload may be unusable at some boundaries; those must fail with a clear
    # message, never with a traceback
    result = run(
        ["encode", str(files / "data.bin"), str(files / "o.mp4"), *option], FakeTranscoder()
    )
    assert result.exit_code in (0, 1)
    assert "Traceback" not in result.output


def test_profile_without_room_for_payload_is_rejected_with_a_hint(files: Path) -> None:
    backend = FakeTranscoder()
    result = run(
        [
            "encode",
            str(files / "data.bin"),
            str(files / "o.mp4"),
            "--resolution",
            "64x64",
            "--cell-size",
            "64",
        ],
        backend,
    )
    assert result.exit_code == 1
    assert "smaller cells" in result.output
    assert backend.calls == []


@pytest.mark.parametrize("case", ["missing", "directory", "exists", "no-mp4", "no-folder"])
def test_encode_path_problems_are_reported(files: Path, case: str) -> None:
    source, target = files / "data.bin", files / "out.mp4"
    if case == "missing":
        source = files / "nope.bin"
    elif case == "directory":
        source = files
    elif case == "exists":
        target.write_bytes(b"old")
    elif case == "no-mp4":
        target = files / "out.avi"
    elif case == "no-folder":
        target = files / "missing-dir" / "out.mp4"
    backend = FakeTranscoder()
    result = run(["encode", str(source), str(target)], backend)
    assert result.exit_code == 1
    assert result.output.count("Error:") == 1
    assert backend.calls == []
    assert target.read_bytes() == b"old" if case == "exists" else True


def test_encode_overwrites_an_existing_output_only_with_force(files: Path) -> None:
    target = files / "out.mp4"
    target.write_bytes(b"old")
    backend = FakeTranscoder()
    result = run(["encode", str(files / "data.bin"), str(target), "--force"], backend)
    assert result.exit_code == 0
    assert len(backend.calls) == 1


def test_swapped_arguments_do_not_destroy_the_film(files: Path) -> None:
    backend = FakeTranscoder()
    result = run(["encode", str(files / "film.mp4"), str(files / "data.bin"), "--force"], backend)
    assert result.exit_code == 1  # output is not an .mp4
    assert backend.calls == []
    assert (files / "data.bin").read_bytes() == b"x" * 5000


@pytest.mark.parametrize("force", [[], ["--force"]])
def test_output_may_never_be_the_input_even_with_force(files: Path, force: list[str]) -> None:
    backend = FakeTranscoder()
    video = files / "film.mp4"
    result = run(["encode", str(video), str(video), *force], backend)
    assert result.exit_code == 1
    assert backend.calls == []
    assert video.read_bytes() == b"not really a video"


def test_same_file_via_another_path_or_symlink_is_detected(files: Path) -> None:
    link = files / "link.mp4"
    link.symlink_to(files / "film.mp4")
    for alias in [link, files / "." / "film.mp4", files / "sub" / ".." / "film.mp4"]:
        (files / "sub").mkdir(exist_ok=True)
        backend = FakeTranscoder()
        result = run(["encode", str(files / "film.mp4"), str(alias), "--force"], backend)
        assert result.exit_code == 1, alias
        assert backend.calls == []


# --- decode ----------------------------------------------------------------------------


def test_decode_without_output_lets_the_backend_choose_the_name(files: Path) -> None:
    backend = FakeTranscoder()
    result = run(["decode", str(files / "film.mp4")], backend)
    assert result.exit_code == 0, result.output
    assert backend.calls == [("decode", (files / "film.mp4", None))]
    assert "restored.bin" in result.output


def test_decode_with_explicit_output(files: Path) -> None:
    backend = FakeTranscoder()
    result = run(["decode", str(files / "film.mp4"), str(files / "back.bin")], backend)
    assert result.exit_code == 0
    assert backend.calls == [("decode", (files / "film.mp4", files / "back.bin"))]


@pytest.mark.parametrize("force", [[], ["--force"]])
def test_decode_output_may_never_be_the_video(files: Path, force: list[str]) -> None:
    backend = FakeTranscoder()
    video = files / "film.mp4"
    result = run(["decode", str(video), str(video), *force], backend)
    assert result.exit_code == 1
    assert backend.calls == []
    assert video.read_bytes() == b"not really a video"


def test_decode_existing_output_needs_force(files: Path) -> None:
    (files / "back.bin").write_bytes(b"old")
    backend = FakeTranscoder()
    assert run(["decode", str(files / "film.mp4"), str(files / "back.bin")], backend).exit_code == 1
    assert backend.calls == []
    forced = run(["decode", str(files / "film.mp4"), str(files / "back.bin"), "--force"], backend)
    assert forced.exit_code == 0


def test_decode_missing_video(files: Path) -> None:
    result = run(["decode", str(files / "nope.mp4")], FakeTranscoder())
    assert result.exit_code == 1
    assert "not found" in result.output


# --- verify ----------------------------------------------------------------------------


def test_verify_reports_a_match(files: Path) -> None:
    backend = FakeTranscoder(matches=True)
    result = run(["verify", str(files / "data.bin"), str(files / "film.mp4")], backend)
    assert result.exit_code == 0
    assert "match" in result.output.lower()


def test_verify_reports_a_mismatch_with_exit_1(files: Path) -> None:
    result = run(
        ["verify", str(files / "data.bin"), str(files / "film.mp4")], FakeTranscoder(matches=False)
    )
    assert result.exit_code == 1
    assert "does not" in result.output.lower()


def test_verify_missing_files(files: Path) -> None:
    for args in (["nope.bin", "film.mp4"], ["data.bin", "nope.mp4"]):
        result = run(["verify", *(str(files / a) for a in args)], FakeTranscoder())
        assert result.exit_code == 1
        assert "not found" in result.output


# --- info and presets ------------------------------------------------------------------


def test_info_prints_the_calculated_plan(files: Path) -> None:
    profile = PRESETS["youtube"]
    result = run(["info", str(files / "data.bin"), "--preset", "youtube"])
    expected = plan(profile, 5000)
    assert result.exit_code == 0, result.output
    assert str(payload_per_frame(profile)) in result.output
    assert str(expected.data_frames) in result.output
    assert f"{expected.duration_seconds:.1f}" in result.output
    assert "5000" in result.output
    assert "Profile: 1920x1080, 1 bit/cell, cell 16px, 30 fps, repeat 2, fec 64" in result.output


def test_info_of_an_empty_file_has_zero_data_frames(files: Path) -> None:
    (files / "empty.bin").write_bytes(b"")
    result = run(["info", str(files / "empty.bin")])
    assert result.exit_code == 0
    assert "data frames: 0" in result.output.lower()


@pytest.mark.parametrize("case", ["missing", "directory", "bad-option"])
def test_info_errors(files: Path, case: str) -> None:
    args = {
        "missing": [str(files / "nope.bin")],
        "directory": [str(files)],
        "bad-option": [str(files / "data.bin"), "--fps", "0"],
    }[case]
    result = run(["info", *args])
    assert result.exit_code == 1
    assert "Error:" in result.output


def test_presets_lists_every_preset_with_values_and_capacity() -> None:
    result = runner.invoke(app, ["presets"], terminal_width=200)
    assert result.exit_code == 0
    for name, profile in PRESETS.items():
        assert name in result.output
        assert str(payload_per_frame(profile)) in result.output
    assert "1920x1080" in result.output and "3840x2160" in result.output


# --- error handling and not-yet-available backend --------------------------------------


def test_backend_errors_become_a_short_message_without_traceback(files: Path) -> None:
    backend = FakeTranscoder(error=VidstoreError("checksum mismatch"))
    result = run(["encode", str(files / "data.bin"), str(files / "out.mp4")], backend)
    assert result.exit_code == 1
    assert "Error: checksum mismatch" in result.output
    assert "Traceback" not in result.output


def test_without_a_backend_the_commands_say_so_after_all_checks(files: Path) -> None:
    for args in (
        ["encode", str(files / "data.bin"), str(files / "out.mp4")],
        ["decode", str(files / "film.mp4")],
        ["verify", str(files / "data.bin"), str(files / "film.mp4")],
    ):
        result = run(args)
        assert result.exit_code == 1
        assert "not implemented yet" in result.output
        assert "Traceback" not in result.output
