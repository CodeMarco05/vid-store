"""Spec 09: HTTP API of the web UI (files, presets, info, jobs) and the page itself."""

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from vidstore.domain.capacity import plan
from vidstore.domain.profiles import PRESETS, resolve_profile
from vidstore.video.writer import write_video
from vidstore.web.jobs import JobRunner
from vidstore.web.server import create_app
from vidstore.web.workspace import Workspace

SMALL = {"preset": "bw-hd", "width": 480, "height": 320, "cell_size": 8}


@pytest.fixture
def setup() -> Iterator[tuple[TestClient, Workspace]]:
    with Workspace(max_upload_bytes=200_000, max_total_bytes=300_000) as workspace:
        runner = JobRunner()
        try:
            yield TestClient(create_app(workspace, runner)), workspace
        finally:
            runner.stop()


@pytest.fixture
def client(setup: tuple[TestClient, Workspace]) -> TestClient:
    return setup[0]


def upload(client: TestClient, name: str, data: bytes) -> dict[str, Any]:
    response = client.post("/api/files", files={"file": (name, data)})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def finish(client: TestClient, job_id: str, timeout: float = 30) -> dict[str, Any]:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        job: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in {"done", "failed"}:
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def start(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/api/jobs", json=body)
    assert response.status_code == 202, response.text
    return finish(client, response.json()["id"])


# --- page and static files -----------------------------------------------------------------


def test_page_has_the_controls(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    for text in ["vidstore", "Encode", "Decode", "Verify", "Upload", "carrier", "strength"]:
        assert text.lower() in page.text.lower()


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("/static/fonts/CourierPrime-Regular.ttf", "font"),
        ("/static/style.css", "text/css"),
        ("/static/app.js", "javascript"),
    ],
)
def test_static_files_are_served(client: TestClient, path: str, kind: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert kind in response.headers["content-type"]


def test_presets_and_limits_for_the_form(client: TestClient) -> None:
    body = client.get("/api/presets").json()
    assert body["default"] == "bw-hd"
    names = [p["name"] for p in body["presets"]]
    assert names == list(PRESETS)
    youtube = next(p for p in body["presets"] if p["name"] == "youtube")
    assert (youtube["cell_size"], youtube["repeat"], youtube["nsym"]) == (16, 2, 64)
    assert body["limits"]["strength"] == {"min": 8, "max": 120, "default": 32}
    assert body["limits"]["cell_size"] == {"min": 4, "max": 64}
    assert body["max_upload_bytes"] == 200_000


# --- files ---------------------------------------------------------------------------------


def test_upload_list_download_delete(setup: tuple[TestClient, Workspace]) -> None:
    client, workspace = setup
    stored = upload(client, "notes.txt", b"hello vidstore")
    assert (stored["name"], stored["size"], stored["kind"], stored["origin"]) == (
        "notes.txt",
        14,
        "file",
        "upload",
    )
    assert [f["id"] for f in client.get("/api/files").json()] == [stored["id"]]
    download = client.get(f"/api/files/{stored['id']}")
    assert download.content == b"hello vidstore"
    assert 'filename="notes.txt"' in download.headers["content-disposition"]
    assert client.delete(f"/api/files/{stored['id']}").status_code == 204
    assert client.get("/api/files").json() == []
    assert list(workspace.root.iterdir()) == []


@pytest.mark.parametrize(
    "name", ["../../etc/passwd", '<img src=x onerror=alert(1)>".txt', "evil\r\nX-Header: 1.txt"]
)
def test_dangerous_names_stay_data_and_headers_stay_safe(
    setup: tuple[TestClient, Workspace], name: str
) -> None:
    client, workspace = setup
    stored = upload(client, name, b"x")
    assert [p.name for p in workspace.root.iterdir()] == [stored["id"]]
    disposition = client.get(f"/api/files/{stored['id']}").headers["content-disposition"]
    assert "\r" not in disposition and "\n" not in disposition
    assert "X-Header" not in client.get(f"/api/files/{stored['id']}").headers


@pytest.mark.parametrize("bad", ["abc", "0" * 32, "Z" * 32, "%2e%2e", "..%2f..%2fetc"])
def test_unknown_or_malformed_ids_give_404(client: TestClient, bad: str) -> None:
    for method in (client.get, client.delete):
        response = method(f"/api/files/{bad}")
        assert response.status_code == 404
        assert "error" in response.json()


def test_too_large_upload_gives_413_and_leaves_nothing(
    setup: tuple[TestClient, Workspace],
) -> None:
    client, workspace = setup
    response = client.post("/api/files", files={"file": ("big.bin", bytes(200_001))})
    assert response.status_code == 413
    assert "limit" in response.json()["error"]
    assert list(workspace.root.iterdir()) == []


def test_full_workspace_gives_413(client: TestClient) -> None:
    upload(client, "a.bin", bytes(200_000))
    response = client.post("/api/files", files={"file": ("b.bin", bytes(150_000))})
    assert response.status_code == 413
    assert "workspace is full" in response.json()["error"]


def test_upload_without_file_or_name_is_a_400(client: TestClient) -> None:
    assert client.post("/api/files").status_code == 400
    response = client.post("/api/files", files={"file": ("", b"x")})
    assert response.status_code == 400


# --- info ----------------------------------------------------------------------------------


def test_info_matches_the_cli_estimate(client: TestClient) -> None:
    stored = upload(client, "a.bin", bytes(10_000))
    body = client.post("/api/info", json={"file_id": stored["id"], "preset": "youtube"}).json()
    expected = plan(PRESETS["youtube"], 10_000)
    assert body["payload_per_frame"] == expected.payload_per_frame
    assert body["video_frames"] == expected.video_frames
    assert body["duration_seconds"] == pytest.approx(expected.duration_seconds)
    assert body["profile"]["cell_size"] == 16


def test_info_with_carrier_halves_the_payload(client: TestClient) -> None:
    stored = upload(client, "a.bin", bytes(1000))
    body = client.post("/api/info", json={"file_id": stored["id"], "carrier": True}).json()
    carried = resolve_profile("bw-hd", carrier=True)
    assert body["payload_per_frame"] == plan(carried, 1000).payload_per_frame


@pytest.mark.parametrize(
    ("settings", "word"),
    [
        ({"cell_size": 3}, "cell size"),
        ({"preset": "nope"}, "unknown preset"),
        ({"color_bits": 2, "carrier": True}, "gray"),
        ({"width": 1921}, "even"),
        ({"fps": "fast"}, "fps"),
    ],
)
def test_invalid_settings_give_400_with_a_message(
    client: TestClient, settings: dict[str, Any], word: str
) -> None:
    stored = upload(client, "a.bin", b"x")
    response = client.post("/api/info", json={"file_id": stored["id"], **settings})
    assert response.status_code == 400
    assert word in response.json()["error"]
    assert "Traceback" not in response.text


# --- jobs ----------------------------------------------------------------------------------


def test_encode_decode_verify_round_trip(client: TestClient) -> None:
    data = np.random.default_rng(1).integers(0, 256, 3000, np.uint8).tobytes()
    source = upload(client, "data.bin", data)
    encoded = start(client, {"kind": "encode", "file_id": source["id"], **SMALL})
    assert encoded["status"] == "done", encoded
    video = client.get(f"/api/files/{encoded['result_id']}")
    assert video.headers["content-disposition"].endswith('"data.bin.mp4"')
    decoded = start(client, {"kind": "decode", "file_id": encoded["result_id"]})
    assert decoded["status"] == "done", decoded
    restored = client.get(f"/api/files/{decoded['result_id']}")
    assert restored.content == data
    assert 'filename="data.bin"' in restored.headers["content-disposition"]
    same = start(
        client, {"kind": "verify", "file_id": source["id"], "video_id": encoded["result_id"]}
    )
    assert same["matches"] is True
    other = upload(client, "other.bin", b"different")
    differs = start(
        client, {"kind": "verify", "file_id": other["id"], "video_id": encoded["result_id"]}
    )
    assert differs["matches"] is False
    kinds = {f["id"]: (f["kind"], f["origin"]) for f in client.get("/api/files").json()}
    assert kinds[encoded["result_id"]] == ("video", "result")


def test_output_names_can_be_chosen(client: TestClient) -> None:
    source = upload(client, "data.bin", b"abc")
    encoded = start(
        client, {"kind": "encode", "file_id": source["id"], "output_name": "mine.mp4", **SMALL}
    )
    decoded = start(
        client, {"kind": "decode", "file_id": encoded["result_id"], "output_name": "back.bin"}
    )
    names = {f["id"]: f["name"] for f in client.get("/api/files").json()}
    assert names[encoded["result_id"]] == "mine.mp4"
    assert names[decoded["result_id"]] == "back.bin"


def test_upload_name_with_path_parts_is_stored_as_its_base_name(client: TestClient) -> None:
    source = upload(client, "../../docs/report.txt", b"abc")
    encoded = start(client, {"kind": "encode", "file_id": source["id"], **SMALL})
    decoded = start(client, {"kind": "decode", "file_id": encoded["result_id"]})
    names = {f["id"]: f["name"] for f in client.get("/api/files").json()}
    assert names[decoded["result_id"]] == "report.txt"


def test_encode_with_a_carrier_film(client: TestClient, tmp_path: Path) -> None:
    rng = np.random.default_rng(3)
    write_video(
        [rng.integers(0, 256, (120, 160, 3), np.uint8) for _ in range(4)], tmp_path / "f.mp4", 10
    )
    film = upload(client, "film.mp4", (tmp_path / "f.mp4").read_bytes())
    source = upload(client, "data.bin", b"hidden in a film")
    body = {
        "kind": "encode",
        "file_id": source["id"],
        "carrier_id": film["id"],
        "strength": 40,
        **SMALL,
    }
    encoded = start(client, body)
    assert encoded["status"] == "done", encoded
    decoded = start(client, {"kind": "decode", "file_id": encoded["result_id"]})
    assert client.get(f"/api/files/{decoded['result_id']}").content == b"hidden in a film"


def test_invalid_job_settings_give_400_and_no_job(client: TestClient) -> None:
    source = upload(client, "a.bin", b"x")
    for body in (
        {"kind": "encode", "file_id": source["id"], "cell_size": 3},
        {"kind": "encode", "file_id": source["id"], "strength": 40},  # strength needs a carrier
        {"kind": "encode", "file_id": source["id"], "carrier_id": source["id"], "strength": 7},
        {"kind": "transcode", "file_id": source["id"]},
        {"kind": "verify", "file_id": source["id"]},
    ):
        response = client.post("/api/jobs", json=body)
        assert response.status_code == 400, body
        assert "error" in response.json()
    assert client.get("/api/jobs").json() == []


def test_unknown_files_in_a_job_give_404(client: TestClient) -> None:
    response = client.post("/api/jobs", json={"kind": "decode", "file_id": "0" * 32})
    assert response.status_code == 404


def test_failing_job_reports_its_error_and_the_next_one_runs(
    client: TestClient, tmp_path: Path
) -> None:
    write_video([np.full((320, 480, 3), 255, np.uint8)] * 3, tmp_path / "w.mp4", 30)
    foreign = upload(client, "holiday.mp4", (tmp_path / "w.mp4").read_bytes())
    failed = start(client, {"kind": "decode", "file_id": foreign["id"]})
    assert failed["status"] == "failed"
    assert "no vidstore header found" in failed["error"]
    source = upload(client, "a.bin", b"x")
    assert start(client, {"kind": "encode", "file_id": source["id"], **SMALL})["status"] == "done"
    assert all(not f["name"].endswith(".part") for f in client.get("/api/files").json())


def test_unknown_job_gives_404(client: TestClient) -> None:
    assert client.get("/api/jobs/" + "0" * 32).status_code == 404


def test_half_written_result_of_a_failed_job_is_removed() -> None:
    """The web layer cleans up even if the service leaves something behind."""
    from vidstore.domain.errors import VideoError
    from vidstore.service.transcoder import VideoTranscoder

    class Leaky(VideoTranscoder):
        def encode(self, source: Path, target: Path, *args: Any, **kwargs: Any) -> None:
            target.write_bytes(b"half a video")
            target.with_name(target.name + ".part").write_bytes(b"partial")
            raise VideoError("disk full (simulated)")

    with Workspace(max_upload_bytes=10_000, max_total_bytes=10_000) as workspace:
        runner = JobRunner()
        try:
            client = TestClient(create_app(workspace, runner, Leaky()))
            source = upload(client, "a.bin", b"x")
            failed = start(client, {"kind": "encode", "file_id": source["id"], **SMALL})
            assert failed["status"] == "failed" and "disk full" in failed["error"]
            assert sorted(p.name for p in workspace.root.iterdir()) == [source["id"]]
        finally:
            runner.stop()
