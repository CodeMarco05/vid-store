"""Spec 11 S6: operating system errors become one short message, not a traceback."""

import errno
import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from vidstore.cli.app import app
from vidstore.domain.profiles import Profile
from vidstore.service.pipeline import Carrier

runner = CliRunner()


class BrokenTranscoder:
    """A conversion that fails with the given exception."""

    def __init__(self, error: BaseException) -> None:
        self.error = error

    def encode(
        self,
        source: Path,
        target: Path,
        profile: Profile,
        verify: bool,
        carrier: Carrier | None = None,
    ) -> None:
        raise self.error

    def decode(self, video: Path, target: Path | None) -> Path:
        raise self.error

    def verify(self, source: Path, video: Path) -> bool:
        raise self.error


@pytest.fixture
def files(tmp_path: Path) -> Path:
    (tmp_path / "in.bin").write_bytes(b"data")
    (tmp_path / "v.mp4").write_bytes(b"not a real video")
    return tmp_path


def error_lines(output: str) -> list[str]:
    """What the user sees, without the normal status line that `encode` prints first."""
    return [line for line in output.strip().splitlines() if not line.startswith("Encoding ")]


def commands(folder: Path) -> list[list[str]]:
    return [
        ["encode", str(folder / "in.bin"), str(folder / "out.mp4")],
        ["decode", str(folder / "v.mp4"), str(folder / "out.bin")],
        ["verify", str(folder / "in.bin"), str(folder / "v.mp4")],
    ]


@pytest.mark.parametrize("index", [0, 1, 2], ids=["encode", "decode", "verify"])
def test_disk_full_is_a_short_message(files: Path, index: int) -> None:
    error = OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), "/some/folder/out.mp4")
    result = runner.invoke(app, commands(files)[index], obj=BrokenTranscoder(error))
    assert result.exit_code == 1
    assert error_lines(result.output) == ["Error: No space left on device: /some/folder/out.mp4"]
    assert "Traceback" not in result.output


def test_an_os_error_without_a_path_through_a_command(files: Path) -> None:
    error = OSError(errno.EACCES, os.strerror(errno.EACCES))
    result = runner.invoke(app, commands(files)[0], obj=BrokenTranscoder(error))
    assert result.exit_code == 1
    assert error_lines(result.output) == ["Error: Permission denied"]


def test_control_characters_in_a_path_are_shown_escaped(files: Path) -> None:
    error = OSError(errno.ENOENT, os.strerror(errno.ENOENT), "a\x1b]0;PWNED\x07b")
    result = runner.invoke(app, commands(files)[1], obj=BrokenTranscoder(error))
    assert result.exit_code == 1
    assert "\x1b" not in result.output and "\x07" not in result.output
    assert result.output.strip() == "Error: No such file or directory: a\\x1b]0;PWNED\\x07b"


def test_ordinary_non_ascii_paths_stay_readable(files: Path) -> None:
    error = OSError(errno.ENOENT, os.strerror(errno.ENOENT), "Größe 😀.mp4")
    result = runner.invoke(app, commands(files)[1], obj=BrokenTranscoder(error))
    assert result.output.strip() == "Error: No such file or directory: Größe 😀.mp4"


def test_both_paths_of_a_rename_error_are_shown(files: Path) -> None:
    error = OSError(errno.EXDEV, os.strerror(errno.EXDEV), "/a/src", None, "/b/dst")
    result = runner.invoke(app, commands(files)[1], obj=BrokenTranscoder(error))
    reason = os.strerror(errno.EXDEV)  # the wording differs between Linux and macOS
    assert result.output.strip() == f"Error: {reason}: /a/src -> /b/dst"


def test_the_second_path_of_a_rename_error_is_escaped_too(files: Path) -> None:
    error = OSError(errno.EXDEV, os.strerror(errno.EXDEV), "/a/src", None, "/b/d\x1b[0mst")
    result = runner.invoke(app, commands(files)[1], obj=BrokenTranscoder(error))
    assert "\x1b" not in result.output
    assert result.output.strip().endswith("/a/src -> /b/d\\x1b[0mst")


def test_free_text_without_an_error_number_is_escaped_too(files: Path) -> None:
    error = OSError("broken\x1b[31m pipe")
    result = runner.invoke(app, commands(files)[1], obj=BrokenTranscoder(error))
    assert "\x1b" not in result.output
    assert result.output.strip() == "Error: broken\\x1b[31m pipe"


def test_a_real_os_error_decode_into_a_folder_that_is_a_file(files: Path) -> None:
    """Works as root too: the parent of the output is a regular file."""
    (files / "not-a-folder").write_text("I am a file")
    result = runner.invoke(
        app, ["decode", str(files / "v.mp4"), str(files / "not-a-folder" / "out.bin")]
    )
    assert result.exit_code == 1
    assert result.output.startswith("Error: Not a directory: ")
    assert len(result.output.strip().splitlines()) == 1
    assert "Traceback" not in result.output


def test_programming_errors_are_not_swallowed(files: Path) -> None:
    result = runner.invoke(app, commands(files)[0], obj=BrokenTranscoder(RuntimeError("bug")))
    assert isinstance(result.exception, RuntimeError)
    assert "Error:" not in result.output


def test_serve_reports_a_port_in_use_as_a_short_message(monkeypatch: pytest.MonkeyPatch) -> None:
    import vidstore.web.server as server

    def busy(**options: object) -> None:
        raise OSError(errno.EADDRINUSE, os.strerror(errno.EADDRINUSE))

    monkeypatch.setattr(server, "serve", busy)
    result = runner.invoke(app, ["serve", "--port", "3000"])
    assert result.exit_code == 1
    assert result.output.strip() == "Error: Address already in use"


def test_unexpected_errors_do_not_print_variable_values() -> None:
    assert app.pretty_exceptions_show_locals is False
