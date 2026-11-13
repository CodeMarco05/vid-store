"""Spec 09 (progress): jobs keep phase/done/total; the API adds progress and remaining time."""

import threading
import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from tests.web.test_api import SMALL, finish, upload
from vidstore.web.jobs import JobOutcome, JobRunner, Report, estimate_remaining
from vidstore.web.server import create_app
from vidstore.web.workspace import Workspace


@pytest.mark.parametrize(
    ("elapsed", "done", "total", "expected"),
    [
        (10.0, 25, 100, 30.0),  # a quarter took 10 s -> 30 s left
        (4.0, 50, 50, 0.0),
        (0.0, 0, 100, None),  # nothing done yet
        (5.0, 10, None, None),  # total unknown
        (5.0, 0, None, None),
    ],
)
def test_remaining_time_is_extrapolated_linearly(
    elapsed: float, done: int, total: int | None, expected: float | None
) -> None:
    assert estimate_remaining(elapsed, done, total) == expected


def test_done_above_total_is_clamped() -> None:
    assert estimate_remaining(9.0, 12, 10) == 0.0


@pytest.fixture
def runner() -> Iterator[JobRunner]:
    jobs = JobRunner()
    yield jobs
    jobs.stop()


def test_job_keeps_the_latest_progress(runner: JobRunner) -> None:
    reported = threading.Event()
    release = threading.Event()

    def work(report: Report) -> JobOutcome:
        report("encoding", 3, 12)
        reported.set()
        release.wait(5)
        return JobOutcome()

    job = runner.submit_with_progress("encode", "a", work)
    assert reported.wait(5)
    running = runner.get(job.id)
    assert (running.phase, running.done, running.total) == ("encoding", 3, 12)
    release.set()


def test_api_reports_progress_and_remaining_seconds(runner: JobRunner) -> None:
    release = threading.Event()
    reported = threading.Event()

    def work(report: Report) -> JobOutcome:
        time.sleep(0.2)
        report("decoding", 5, 20)
        reported.set()
        release.wait(5)
        return JobOutcome()

    with Workspace(max_upload_bytes=1000, max_total_bytes=1000) as workspace:
        client = TestClient(create_app(workspace, runner))
        job = runner.submit_with_progress("decode", "v.mp4", work)
        assert reported.wait(5)
        body = client.get(f"/api/jobs/{job.id}").json()
        assert (body["phase"], body["done"], body["total"]) == ("decoding", 5, 20)
        assert body["progress"] == pytest.approx(0.25)
        assert body["remaining_seconds"] == pytest.approx(3 * body["elapsed_seconds"], rel=0.2)
        release.set()


def test_queued_job_has_no_estimate(runner: JobRunner) -> None:
    release = threading.Event()
    first = runner.submit("encode", "a", lambda: (release.wait(5), JobOutcome())[1])
    second = runner.submit("encode", "b", lambda: JobOutcome())
    with Workspace(max_upload_bytes=10, max_total_bytes=10) as workspace:
        body = TestClient(create_app(workspace, runner)).get(f"/api/jobs/{second.id}").json()
    assert body["status"] == "queued"
    assert body["progress"] is None and body["remaining_seconds"] is None
    release.set()
    assert first.id != second.id


def test_real_encode_job_ends_at_full_progress(runner: JobRunner) -> None:
    with Workspace(max_upload_bytes=100_000, max_total_bytes=100_000) as workspace:
        client = TestClient(create_app(workspace, runner))
        source = upload(client, "a.bin", bytes(3000))
        job = client.post("/api/jobs", json={"kind": "encode", "file_id": source["id"], **SMALL})
        done = finish(client, job.json()["id"])
        assert done["status"] == "done"
        assert done["phase"] == "checking"
        assert done["done"] == done["total"] and done["progress"] == 1.0
        assert done["remaining_seconds"] == 0.0
