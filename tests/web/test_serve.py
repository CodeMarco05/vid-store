"""Spec 09: `vidstore serve` starts the app on localhost and removes the workspace afterwards."""

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from vidstore.cli.app import app as cli
from vidstore.web.server import serve


def test_serve_runs_the_app_and_removes_the_workspace_afterwards() -> None:
    seen: dict[str, Any] = {}

    def fake_run(app: FastAPI, host: str, port: int, log_level: str) -> None:
        client = TestClient(app)
        stored = client.post("/api/files", files={"file": ("a.txt", b"hello")}).json()
        presets = client.get("/api/presets").json()
        seen.update(host=host, port=port, presets=presets, stored=stored)
        seen["root"] = _workspace_of(client)
        assert seen["root"].is_dir()

    serve(host="127.0.0.1", port=3123, max_upload_mb=1, max_workspace_mb=2, run=fake_run)
    assert (seen["host"], seen["port"]) == ("127.0.0.1", 3123)
    assert seen["presets"]["max_upload_bytes"] == 1024 * 1024
    assert seen["presets"]["max_total_bytes"] == 2 * 1024 * 1024
    assert not seen["root"].exists()


def test_workspace_is_removed_even_if_the_server_crashes() -> None:
    roots: list[Path] = []

    def crash(app: FastAPI, **options: Any) -> None:
        roots.append(_workspace_of(TestClient(app)))
        raise RuntimeError("server died")

    with pytest.raises(RuntimeError):
        serve(run=crash)
    assert not roots[0].exists()


def _workspace_of(client: TestClient) -> Path:
    """The workspace folder, found through an uploaded file's location on disk."""
    stored = client.post("/api/files", files={"file": ("probe.txt", b"x")}).json()
    folder = Path(client.app.state.workspace_root)  # type: ignore[attr-defined]
    assert (folder / stored["id"]).is_file()
    return folder


def test_cli_serve_help_shows_the_defaults() -> None:
    result = CliRunner().invoke(cli, ["serve", "--help"], terminal_width=200)
    assert result.exit_code == 0
    for text in ["--port", "3000", "--host", "127.0.0.1", "--max-upload-mb", "1024", "2048"]:
        assert text in result.output


def test_cli_serve_passes_the_options(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    import vidstore.web.server as server

    monkeypatch.setattr(server, "serve", lambda **options: calls.append(options))
    result = CliRunner().invoke(cli, ["serve", "--port", "8080", "--max-upload-mb", "10"])
    assert result.exit_code == 0, result.output
    assert calls == [
        {
            "host": "127.0.0.1",
            "port": 8080,
            "max_upload_mb": 10,
            "max_workspace_mb": 2048,
            "max_disk_mb": 8192,  # spec 11 S2: new option, passed on like the others
        }
    ]


@pytest.mark.parametrize(
    ("option", "value"), [("--port", "0"), ("--port", "70000"), ("--max-upload-mb", "0")]
)
def test_cli_serve_rejects_invalid_values(option: str, value: str) -> None:
    result = CliRunner().invoke(cli, ["serve", option, value])
    assert result.exit_code != 0
