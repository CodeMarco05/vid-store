"""Spec 11 S2: `serve --max-disk-mb` and its validation."""

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from vidstore.cli.app import app as cli
from vidstore.domain.errors import InvalidParameterError
from vidstore.web.server import serve

MB = 1024 * 1024


def test_serve_help_shows_the_disk_option_and_its_default() -> None:
    output = CliRunner().invoke(cli, ["serve", "--help"], terminal_width=200).output
    assert "--max-disk-mb" in output and "8192" in output


def test_the_cli_passes_the_disk_option(monkeypatch: pytest.MonkeyPatch) -> None:
    import vidstore.web.server as server

    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(server, "serve", lambda **options: calls.append(options))
    result = CliRunner().invoke(cli, ["serve", "--max-disk-mb", "4096"])
    assert result.exit_code == 0, result.output
    assert calls[0]["max_disk_mb"] == 4096


def test_the_disk_option_rejects_zero() -> None:
    assert CliRunner().invoke(cli, ["serve", "--max-disk-mb", "0"]).exit_code != 0


def test_serve_gives_the_workspace_its_limits() -> None:
    seen: dict[str, Any] = {}

    def fake_run(app: FastAPI, host: str, port: int, log_level: str) -> None:
        seen["presets"] = TestClient(app).get("/api/presets").json()

    serve(max_upload_mb=1, max_workspace_mb=2, max_disk_mb=5, run=fake_run)
    assert seen["presets"]["max_disk_bytes"] == 5 * MB
    assert seen["presets"]["max_total_bytes"] == 2 * MB


def test_serve_default_disk_limit_is_8192_mb() -> None:
    seen: dict[str, Any] = {}

    def fake_run(app: FastAPI, host: str, port: int, log_level: str) -> None:
        seen["presets"] = TestClient(app).get("/api/presets").json()

    serve(run=fake_run)
    assert seen["presets"]["max_disk_bytes"] == 8192 * MB


def test_a_disk_limit_below_the_upload_limit_is_refused_before_anything_starts() -> None:
    started: list[bool] = []
    with pytest.raises(InvalidParameterError, match="disk limit.*upload"):
        serve(max_workspace_mb=2048, max_disk_mb=100, run=lambda *a, **k: started.append(True))
    assert started == []


def test_the_cli_shows_that_refusal_as_one_line() -> None:
    result = CliRunner().invoke(cli, ["serve", "--max-disk-mb", "100"])
    assert result.exit_code == 1
    assert result.output.startswith("Error: ")
    assert len(result.output.strip().splitlines()) == 1


def test_the_temporary_folder_is_not_left_behind_after_a_refusal(tmp_path: Path) -> None:
    import tempfile

    before = set(Path(tempfile.gettempdir()).glob("vidstore-web-*"))
    with pytest.raises(InvalidParameterError):
        serve(max_workspace_mb=2048, max_disk_mb=100, run=lambda *a, **k: None)
    assert set(Path(tempfile.gettempdir()).glob("vidstore-web-*")) == before


def test_the_disk_limit_may_equal_the_upload_limit() -> None:
    serve(max_workspace_mb=100, max_disk_mb=100, run=lambda *a, **k: None)
    with pytest.raises(InvalidParameterError):
        serve(max_workspace_mb=100, max_disk_mb=99, run=lambda *a, **k: None)


def test_serve_keeps_256_mb_of_the_disk_free() -> None:
    seen: dict[str, Any] = {}

    def fake_run(app: FastAPI, host: str, port: int, log_level: str) -> None:
        seen["presets"] = TestClient(app).get("/api/presets").json()

    serve(run=fake_run)
    assert seen["presets"]["min_free_bytes"] == 256 * MB
