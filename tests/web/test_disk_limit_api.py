"""Spec 11 S2: jobs that would fill the workspace stop; uploads need a Content-Length."""

import shutil
import time
from collections import namedtuple
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from vidstore.domain.errors import VideoError
from vidstore.domain.profiles import Profile
from vidstore.domain.records import FileInfo
from vidstore.service.pipeline import Carrier
from vidstore.service.transcoder import VideoTranscoder
from vidstore.web.jobs import JobRunner
from vidstore.web.server import create_app
from vidstore.web.workspace import Workspace

SMALL = {"preset": "bw-hd", "width": 480, "height": 320, "cell_size": 8}
DATA = np.random.default_rng(5).integers(0, 256, 20_000, np.uint8).tobytes()
Usage = namedtuple("Usage", "total used free")


def client_for(max_disk: int | None, min_free: int = 0) -> Iterator[tuple[TestClient, Workspace]]:
    with Workspace(
        max_upload_bytes=500_000,
        max_total_bytes=1_000_000,
        max_disk_bytes=max_disk,
        min_free_bytes=min_free,
    ) as workspace:
        runner = JobRunner()
        try:
            # check at every progress call, so that a short test job is checked while it runs
            yield TestClient(create_app(workspace, runner, check_interval=0)), workspace
        finally:
            runner.stop()


@pytest.fixture
def tight() -> Iterator[tuple[TestClient, Workspace]]:
    yield from client_for(max_disk=40_000)  # the source needs 20,000; the video needs much more


@pytest.fixture
def roomy() -> Iterator[tuple[TestClient, Workspace]]:
    yield from client_for(max_disk=5_000_000)


def upload(client: TestClient, name: str, data: bytes) -> dict[str, Any]:
    response = client.post("/api/files", files={"file": (name, data)})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def run_job(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/api/jobs", json=body)
    assert response.status_code == 202, response.text
    job_id = response.json()["id"]
    end = time.monotonic() + 60
    while time.monotonic() < end:
        job: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in {"done", "failed"}:
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def only_files(ws: Workspace, ids: list[str]) -> bool:
    return sorted(p.name for p in ws.root.iterdir()) == sorted(ids)


@pytest.mark.parametrize("verify", [True, False], ids=["with self-check", "without self-check"])
def test_an_encode_that_would_fill_the_workspace_fails_and_cleans_up(
    tight: tuple[TestClient, Workspace], verify: bool
) -> None:
    client, ws = tight
    source = upload(client, "data.bin", DATA)
    job = run_job(client, {"kind": "encode", "file_id": source["id"], "verify": verify, **SMALL})
    assert job["status"] == "failed", job
    assert "workspace is full" in job["error"]
    assert only_files(ws, [source["id"]])  # no result, no .part
    assert client.get(f"/api/files/{source['id']}").content == DATA


def test_a_decode_that_would_fill_the_workspace_fails_and_cleans_up(
    roomy: tuple[TestClient, Workspace],
) -> None:
    big_client, _ = roomy
    source = upload(big_client, "data.bin", DATA)
    encoded = run_job(big_client, {"kind": "encode", "file_id": source["id"], **SMALL})
    assert encoded["status"] == "done", encoded
    video = big_client.get(f"/api/files/{encoded['result_id']}").content
    for client, ws in client_for(max_disk=len(video) + 3_000):  # room for only 3,000 bytes more
        stored = upload(client, "video.mp4", video)
        job = run_job(client, {"kind": "decode", "file_id": stored["id"]})
        assert job["status"] == "failed", job
        assert "workspace is full" in job["error"]
        assert only_files(ws, [stored["id"]])


def test_jobs_under_the_limit_run_as_before(roomy: tuple[TestClient, Workspace]) -> None:
    client, _ = roomy
    source = upload(client, "data.bin", DATA)
    encoded = run_job(client, {"kind": "encode", "file_id": source["id"], **SMALL})
    decoded = run_job(client, {"kind": "decode", "file_id": encoded["result_id"]})
    assert decoded["status"] == "done", decoded
    assert client.get(f"/api/files/{decoded['result_id']}").content == DATA


def test_a_job_stops_when_the_disk_is_almost_full(monkeypatch: pytest.MonkeyPatch) -> None:
    for client, ws in client_for(max_disk=None, min_free=1_000):
        source = upload(client, "data.bin", DATA)
        monkeypatch.setattr(shutil, "disk_usage", lambda path: Usage(10**12, 10**12 - 999, 999))
        job = run_job(client, {"kind": "encode", "file_id": source["id"], **SMALL})
        assert job["status"] == "failed", job
        assert "disk is almost full" in job["error"]
        assert only_files(ws, [source["id"]])


def test_an_upload_to_an_almost_full_disk_gets_413(monkeypatch: pytest.MonkeyPatch) -> None:
    for client, ws in client_for(max_disk=None, min_free=1_000):
        monkeypatch.setattr(shutil, "disk_usage", lambda path: Usage(10**12, 10**12 - 5, 5))
        response = client.post("/api/files", files={"file": ("a.bin", b"data")})
        assert response.status_code == 413
        assert "disk is almost full" in response.json()["error"]
        assert list(ws.root.iterdir()) == []


def test_an_upload_over_the_disk_limit_gets_413() -> None:
    for client, ws in client_for(max_disk=1_000):
        response = client.post("/api/files", files={"file": ("a.bin", bytes(1_001))})
        assert response.status_code == 413
        assert "all files together" in response.json()["error"]
        assert list(ws.root.iterdir()) == []


# --- uploads without a Content-Length -------------------------------------------------------


def chunked_upload() -> Iterator[bytes]:
    yield b'--B\r\nContent-Disposition: form-data; name="file"; filename="a.bin"\r\n\r\n'
    yield b"data"
    yield b"\r\n--B--\r\n"


def test_an_upload_without_content_length_is_refused(roomy: tuple[TestClient, Workspace]) -> None:
    client, ws = roomy
    response = client.post(
        "/api/files",
        content=chunked_upload(),
        headers={"Content-Type": "multipart/form-data; boundary=B"},
    )
    assert response.status_code == 411
    assert "Content-Length" in response.json()["error"]
    assert list(ws.root.iterdir()) == []


def test_an_ordinary_upload_still_works(roomy: tuple[TestClient, Workspace]) -> None:
    client, _ = roomy
    assert upload(client, "a.bin", b"data")["size"] == 4


def test_the_presets_endpoint_shows_the_disk_limit(roomy: tuple[TestClient, Workspace]) -> None:
    client, _ = roomy
    assert client.get("/api/presets").json()["max_disk_bytes"] == 5_000_000


class SlowGrowingService(VideoTranscoder):
    """Writes a temporary file frame by frame and reports progress, like a real encode."""

    FRAMES = 50
    CHUNK = 1_000

    def __init__(self) -> None:
        super().__init__()
        self.reported = 0

    def encode(
        self,
        source: Path,
        target: Path,
        profile: Profile,
        verify: bool,
        carrier: Carrier | None = None,
        stored_name: str | None = None,
        progress: Callable[[str, int, int | None], None] | None = None,
    ) -> None:
        part = target.with_name(target.name + ".part")
        with part.open("wb") as handle:
            for frame in range(1, self.FRAMES + 1):
                handle.write(bytes(self.CHUNK))
                handle.flush()
                self.reported = frame
                assert progress is not None
                progress("encoding", frame, self.FRAMES)
        part.replace(target)

    def decode_to(
        self,
        video: Path,
        target: Path,
        progress: Callable[[str, int, int | None], None] | None = None,
    ) -> FileInfo:
        with target.open("wb") as handle:
            for frame in range(1, self.FRAMES + 1):
                handle.write(bytes(self.CHUNK))
                handle.flush()
                self.reported = frame
                assert progress is not None
                progress("decoding", frame, self.FRAMES)
        return FileInfo(name="restored.bin", size=self.FRAMES * self.CHUNK, sha256="0" * 64)


def growing_client(
    max_disk: int, interval: float
) -> Iterator[tuple[TestClient, Workspace, SlowGrowingService]]:
    service = SlowGrowingService()
    with Workspace(10_000, 20_000, max_disk_bytes=max_disk) as workspace:
        runner = JobRunner()
        try:
            yield (
                TestClient(create_app(workspace, runner, service, check_interval=interval)),
                workspace,
                service,
            )
        finally:
            runner.stop()


def test_a_job_is_stopped_while_it_runs_not_only_at_the_end() -> None:
    # the source needs 100 bytes; the job may write about 10,000 more of the 50,000 it intends
    for client, ws, service in growing_client(max_disk=10_100, interval=0):
        source = upload(client, "data.bin", bytes(100))
        job = run_job(client, {"kind": "encode", "file_id": source["id"], **SMALL})
        assert job["status"] == "failed" and "workspace is full" in job["error"]
        assert 10 <= service.reported < SlowGrowingService.FRAMES  # stopped early, not at frame 50
        assert only_files(ws, [source["id"]])


class LeakyDecodeService(VideoTranscoder):
    """Fails after leaving its temporary file behind, as a crashing process would."""

    def decode_to(
        self,
        video: Path,
        target: Path,
        progress: Callable[[str, int, int | None], None] | None = None,
    ) -> FileInfo:
        (target.parent / f".{video.name}.vidstore.part").write_bytes(b"half a file")
        raise VideoError("the process died")


def test_the_temporary_decode_file_is_removed_even_if_the_service_leaves_it() -> None:
    with Workspace(10_000, 20_000) as ws:
        runner = JobRunner()
        try:
            client = TestClient(create_app(ws, runner, LeakyDecodeService(), check_interval=0))
            video = upload(client, "video.mp4", bytes(100))
            job = run_job(client, {"kind": "decode", "file_id": video["id"]})
            assert job["status"] == "failed" and "the process died" in job["error"]
            assert only_files(ws, [video["id"]])  # the hidden .part file is gone, too
        finally:
            runner.stop()


def test_a_decode_is_stopped_while_it_runs_not_only_at_the_end() -> None:
    for client, ws, service in growing_client(max_disk=10_100, interval=0):
        video = upload(client, "video.mp4", bytes(100))
        job = run_job(client, {"kind": "decode", "file_id": video["id"]})
        assert job["status"] == "failed" and "workspace is full" in job["error"]
        assert 10 <= service.reported < SlowGrowingService.FRAMES
        assert only_files(ws, [video["id"]])


def test_the_limit_check_is_throttled_by_the_interval_but_the_end_is_always_checked() -> None:
    # a very long interval: only the first progress call is checked (nothing written yet)
    for client, ws, service in growing_client(max_disk=10_100, interval=3_600):
        source = upload(client, "data.bin", bytes(100))
        job = run_job(client, {"kind": "encode", "file_id": source["id"], **SMALL})
        assert service.reported == SlowGrowingService.FRAMES  # ran to the end
        assert job["status"] == "failed" and "workspace is full" in job["error"]  # final check
        assert only_files(ws, [source["id"]])


def test_a_job_that_stays_below_the_limit_completes_with_the_checks_running() -> None:
    for client, ws, _service in growing_client(max_disk=100 + 50_000, interval=0):
        source = upload(client, "data.bin", bytes(100))
        job = run_job(client, {"kind": "encode", "file_id": source["id"], **SMALL})
        assert job["status"] == "done", job  # exactly 50,100 bytes: at the limit, allowed
        assert ws.disk_used() == 50_100


# --- the upload guard: exact boundary of the declared size -----------------------------------

MULTIPART = {"Content-Type": "multipart/form-data; boundary=B"}


def test_a_huge_declared_upload_is_refused_before_the_body_is_read(
    roomy: tuple[TestClient, Workspace],
) -> None:
    client, ws = roomy
    response = client.post(
        "/api/files", content=b"x", headers={**MULTIPART, "Content-Length": str(10**9)}
    )
    assert response.status_code == 413
    assert response.json()["error"] == "file is larger than the limit of 500000 bytes"
    assert list(ws.root.iterdir()) == []


@pytest.mark.parametrize(("extra", "refused"), [(0, False), (1, True)])
def test_the_declared_size_limit_includes_a_little_multipart_overhead(
    roomy: tuple[TestClient, Workspace], extra: int, refused: bool
) -> None:
    client, _ = roomy
    declared = 500_000 + 64 * 1024 + extra
    response = client.post(
        "/api/files", content=b"x", headers={**MULTIPART, "Content-Length": str(declared)}
    )
    assert (response.status_code == 413) is refused


def test_a_content_length_that_is_not_a_number_is_a_400(
    roomy: tuple[TestClient, Workspace],
) -> None:
    client, _ = roomy
    response = client.post(
        "/api/files", content=b"x", headers={**MULTIPART, "Content-Length": "abc"}
    )
    assert response.status_code == 400
    assert "Content-Length" in response.json()["error"]
