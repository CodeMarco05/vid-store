"""Spec 11 S5: uploaded names with control characters become usable stored names."""

import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from vidstore.web.jobs import JobRunner
from vidstore.web.server import base_name, create_app
from vidstore.web.workspace import Workspace

SMALL = {"preset": "bw-hd", "width": 480, "height": 320, "cell_size": 8}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("report.pdf", "report.pdf"),
        ("a\x1b[31mb.txt", "a_[31mb.txt"),
        ("../../x\ty.txt", "x_y.txt"),
        ("a\u202eb", "a_b"),
        ("a\u2028b\u2029c", "a_b_c"),
        ("\x1b", "_"),
        ("tab\there", "tab_here"),
        ("Größe 😀.txt", "Größe 😀.txt"),
        ("   ", "file"),
        ("..", "file"),
        ("a\\b\x07c", "b_c"),
        ("dir/  b.txt  ", "b.txt"),
    ],
)
def test_base_name_keeps_the_last_part_and_replaces_control_characters(
    raw: str, expected: str
) -> None:
    assert base_name(raw) == expected


@pytest.fixture
def client() -> Iterator[TestClient]:
    with Workspace(max_upload_bytes=100_000, max_total_bytes=300_000) as workspace:
        runner = JobRunner()
        try:
            yield TestClient(create_app(workspace, runner))
        finally:
            runner.stop()


def finish(client: TestClient, job_id: str) -> dict[str, Any]:
    end = time.monotonic() + 30
    while time.monotonic() < end:
        job: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in {"done", "failed"}:
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_upload_with_escape_in_its_name_can_be_encoded_and_decoded(client: TestClient) -> None:
    uploaded = client.post("/api/files", files={"file": ("a\x1b[31mb.txt", b"payload")})
    assert uploaded.status_code == 201, uploaded.text
    start = client.post(
        "/api/jobs", json={"kind": "encode", "file_id": uploaded.json()["id"], **SMALL}
    )
    encoded = finish(client, start.json()["id"])
    assert encoded["status"] == "done", encoded
    decode = client.post("/api/jobs", json={"kind": "decode", "file_id": encoded["result_id"]})
    decoded = finish(client, decode.json()["id"])
    assert decoded["status"] == "done", decoded
    names = {f["id"]: f["name"] for f in client.get("/api/files").json()}
    assert names[decoded["result_id"]] == "a_[31mb.txt"
    assert client.get(f"/api/files/{decoded['result_id']}").content == b"payload"
