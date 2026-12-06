"""Spec 11 S7: jobs can be cancelled while they wait and while they run."""

import threading
import time
from collections.abc import Callable, Iterator
from functools import partial
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from vidstore.domain.errors import VidstoreError
from vidstore.web.jobs import (
    JobAlreadyFinishedError,
    JobOutcome,
    JobRunner,
    Report,
)
from vidstore.web.server import create_app
from vidstore.web.workspace import Workspace

SMALL = {"preset": "bw-hd", "width": 480, "height": 320, "cell_size": 8}


def wait_for(condition: Callable[[], bool], timeout: float = 10) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("condition not reached")


class Blocker:
    def __init__(self) -> None:
        self.release = threading.Event()

    def __call__(self) -> JobOutcome:
        assert self.release.wait(timeout=20)
        return JobOutcome()


def has_ended(jobs: JobRunner, job_id: str) -> bool:
    return jobs.get(job_id).status in {"done", "cancelled"}


def recording(ran: list[int]) -> Callable[[], JobOutcome]:
    """A job that notes that it ran."""

    def work() -> JobOutcome:
        ran.append(1)
        return JobOutcome()

    return work


@pytest.fixture
def runner() -> Iterator[JobRunner]:
    jobs = JobRunner(max_queued=5, max_finished=50)
    yield jobs
    jobs.stop()


def start_blocked(jobs: JobRunner) -> Blocker:
    blocker = Blocker()
    job = jobs.submit("encode", "blocker", blocker)
    wait_for(lambda: jobs.get(job.id).status == "running")
    return blocker


# --- waiting jobs --------------------------------------------------------------------------


def test_a_waiting_job_is_cancelled_at_once_and_never_runs(runner: JobRunner) -> None:
    blocker = start_blocked(runner)
    ran: list[int] = []
    waiting = runner.submit("encode", "waiting", recording(ran))
    cancelled = runner.cancel(waiting.id)
    assert cancelled.status == "cancelled"
    assert cancelled.finished is not None and cancelled.started is None
    blocker.release.set()
    later = runner.submit("encode", "later", lambda: JobOutcome())  # the queue keeps working
    wait_for(lambda: runner.get(later.id).status == "done")
    assert ran == []
    assert runner.get(waiting.id).status == "cancelled"  # nothing overwrote it


def test_cancelling_frees_a_waiting_place(runner: JobRunner) -> None:
    small = JobRunner(max_queued=1)
    try:
        blocker = start_blocked(small)
        waiting = small.submit("encode", "a", lambda: JobOutcome())
        small.cancel(waiting.id)
        small.submit("encode", "b", lambda: JobOutcome())  # would be refused if "a" still counted
        blocker.release.set()
    finally:
        small.stop()


# --- running jobs --------------------------------------------------------------------------


def looping(
    steps: int, reached: threading.Event, seen: list[int]
) -> Callable[[Report], JobOutcome]:
    def work(report: Report) -> JobOutcome:
        for step in range(1, steps + 1):
            seen.append(step)
            report("encoding", step, steps)
            reached.set()
            time.sleep(0.01)
        return JobOutcome()

    return work


def test_a_running_job_stops_at_its_next_progress_report(runner: JobRunner) -> None:
    reached = threading.Event()
    seen: list[int] = []
    job = runner.submit_with_progress("encode", "long", looping(1000, reached, seen))
    assert reached.wait(timeout=10)
    snapshot = runner.cancel(job.id)
    assert (
        snapshot.status == "running" and snapshot.cancel_requested
    )  # takes effect at the next report
    wait_for(lambda: runner.get(job.id).status == "cancelled")
    stopped_at = len(seen)
    assert stopped_at < 1000
    time.sleep(0.1)
    assert len(seen) == stopped_at  # it really stopped
    done = runner.get(job.id)
    assert done.finished is not None and done.error is None and done.result_id is None


def test_the_next_job_runs_after_a_cancelled_one(runner: JobRunner) -> None:
    reached = threading.Event()
    seen: list[int] = []
    job = runner.submit_with_progress("encode", "long", looping(1000, reached, seen))
    assert reached.wait(timeout=10)
    runner.cancel(job.id)
    follow = runner.submit("encode", "follow", lambda: JobOutcome())
    wait_for(lambda: runner.get(follow.id).status == "done")


def test_a_running_job_without_progress_reports_runs_to_its_end(runner: JobRunner) -> None:
    release = threading.Event()
    job = runner.submit("encode", "silent", lambda: (release.wait(10), JobOutcome())[1])
    wait_for(lambda: runner.get(job.id).status == "running")
    runner.cancel(job.id)
    time.sleep(0.1)
    assert runner.get(job.id).status == "running"  # no progress call: nothing to stop it
    release.set()
    wait_for(lambda: runner.get(job.id).status == "done")


def test_work_that_cleans_up_in_finally_runs_when_it_is_cancelled(runner: JobRunner) -> None:
    cleaned = threading.Event()
    reached = threading.Event()

    def work(report: Report) -> JobOutcome:
        try:
            for step in range(1000):
                report("encoding", step, 1000)
                reached.set()
                time.sleep(0.01)
            return JobOutcome()
        finally:
            cleaned.set()

    job = runner.submit_with_progress("encode", "cleaning", work)
    assert reached.wait(timeout=10)
    runner.cancel(job.id)
    assert cleaned.wait(timeout=10)
    wait_for(lambda: runner.get(job.id).status == "cancelled")


# --- errors and bookkeeping -----------------------------------------------------------------


@pytest.mark.parametrize("outcome", ["done", "failed", "cancelled"])
def test_a_finished_job_cannot_be_cancelled(runner: JobRunner, outcome: str) -> None:
    def fail() -> JobOutcome:
        raise VidstoreError("no")

    blocker = start_blocked(runner)
    job = runner.submit("encode", "x", fail if outcome == "failed" else (lambda: JobOutcome()))
    if outcome == "cancelled":
        runner.cancel(job.id)
    blocker.release.set()
    wait_for(lambda: runner.get(job.id).status == outcome)
    with pytest.raises(JobAlreadyFinishedError, match="already finished"):
        runner.cancel(job.id)
    assert runner.get(job.id).status == outcome  # unchanged


def test_an_unknown_job_cannot_be_cancelled(runner: JobRunner) -> None:
    with pytest.raises(KeyError):
        runner.cancel("0" * 32)


def test_cancelled_jobs_count_as_finished_for_the_list_limit() -> None:
    jobs = JobRunner(max_queued=10, max_finished=2)
    try:
        blocker = start_blocked(jobs)
        waiting = [jobs.submit("encode", f"j{n}", lambda: JobOutcome()) for n in range(4)]
        for job in waiting:
            jobs.cancel(job.id)
        blocker.release.set()
        wait_for(lambda: [j.id for j in jobs.list()] == [waiting[2].id, waiting[3].id])
    finally:
        jobs.stop()


def test_cancelling_and_starting_never_leave_an_inconsistent_job(runner: JobRunner) -> None:
    """A job that was reported as cancelled while waiting must never run."""
    for _ in range(150):
        ran: list[int] = []
        job_id = runner.submit("encode", "race", recording(ran)).id
        try:
            snapshot = runner.cancel(job_id)
        except JobAlreadyFinishedError:  # it was quicker than the cancel: nothing to check
            continue
        wait_for(partial(has_ended, runner, job_id))
        if snapshot.status == "cancelled":
            time.sleep(0.005)
            assert ran == [] and runner.get(job_id).status == "cancelled"


# --- through the API ----------------------------------------------------------------------


@pytest.fixture
def api() -> Iterator[tuple[TestClient, Workspace, JobRunner]]:
    with Workspace(max_upload_bytes=500_000, max_total_bytes=1_000_000) as workspace:
        jobs = JobRunner()
        try:
            yield TestClient(create_app(workspace, jobs)), workspace, jobs
        finally:
            jobs.stop()


def upload(client: TestClient, name: str, data: bytes) -> dict[str, Any]:
    response = client.post("/api/files", files={"file": (name, data)})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def test_the_api_cancels_a_waiting_job(api: tuple[TestClient, Workspace, JobRunner]) -> None:
    client, _, jobs = api
    blocker = start_blocked(jobs)
    source = upload(client, "a.bin", b"data")
    started = client.post("/api/jobs", json={"kind": "encode", "file_id": source["id"], **SMALL})
    job_id = started.json()["id"]
    response = client.post(f"/api/jobs/{job_id}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert client.get(f"/api/jobs/{job_id}").json()["status"] == "cancelled"
    blocker.release.set()


def test_the_api_answers_404_and_409(api: tuple[TestClient, Workspace, JobRunner]) -> None:
    client, _, jobs = api
    missing = client.post(f"/api/jobs/{'0' * 32}/cancel")
    assert missing.status_code == 404 and "error" in missing.json()
    quick = jobs.submit("encode", "quick", lambda: JobOutcome())
    wait_for(lambda: jobs.get(quick.id).status == "done")
    finished = client.post(f"/api/jobs/{quick.id}/cancel")
    assert finished.status_code == 409
    assert "already finished" in finished.json()["error"]


def test_a_real_encode_is_cancelled_and_leaves_nothing_behind(
    api: tuple[TestClient, Workspace, JobRunner],
) -> None:
    client, workspace, _ = api
    data = np.random.default_rng(8).integers(0, 256, 40_000, np.uint8).tobytes()
    source = upload(client, "data.bin", data)
    started = client.post("/api/jobs", json={"kind": "encode", "file_id": source["id"], **SMALL})
    job_id = started.json()["id"]
    wait_for(lambda: client.get(f"/api/jobs/{job_id}").json()["done"] >= 5)
    assert client.post(f"/api/jobs/{job_id}/cancel").status_code == 200
    wait_for(lambda: client.get(f"/api/jobs/{job_id}").json()["status"] == "cancelled", timeout=30)
    assert sorted(p.name for p in workspace.root.iterdir()) == [source["id"]]  # no .part, no result
    # the queue goes on: a small job still works
    small = upload(client, "small.bin", b"tiny")
    follow = client.post("/api/jobs", json={"kind": "encode", "file_id": small["id"], **SMALL})
    follow_id = follow.json()["id"]
    wait_for(lambda: client.get(f"/api/jobs/{follow_id}").json()["status"] == "done", timeout=30)


def job_state(client: TestClient, job_id: str) -> dict[str, Any]:
    state: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
    return state


@pytest.mark.parametrize("what", ["self-check", "decode", "verify"])
def test_real_jobs_are_cancelled_in_every_phase(
    api: tuple[TestClient, Workspace, JobRunner], what: str
) -> None:
    client, workspace, _ = api
    data = np.random.default_rng(9).integers(0, 256, 30_000, np.uint8).tobytes()
    source = upload(client, "data.bin", data)
    # a finished video to decode and verify (no self-check, so that this setup is quick)
    setup = client.post(
        "/api/jobs", json={"kind": "encode", "file_id": source["id"], "verify": False, **SMALL}
    ).json()["id"]
    wait_for(lambda: job_state(client, setup)["status"] == "done", timeout=60)
    video = job_state(client, setup)["result_id"]
    base = sorted([source["id"], video])

    bodies = {
        "self-check": {"kind": "encode", "file_id": source["id"], **SMALL},
        "decode": {"kind": "decode", "file_id": video},
        "verify": {"kind": "verify", "file_id": source["id"], "video_id": video},
    }
    job_id = client.post("/api/jobs", json=bodies[what]).json()["id"]
    phase = "checking" if what == "self-check" else "decoding"

    def in_phase() -> bool:
        state = job_state(client, job_id)
        return bool(state["phase"] == phase and state["done"] >= 3 and state["status"] == "running")

    wait_for(in_phase, timeout=60)
    assert client.post(f"/api/jobs/{job_id}/cancel").status_code == 200
    wait_for(lambda: job_state(client, job_id)["status"] == "cancelled", timeout=30)
    assert sorted(p.name for p in workspace.root.iterdir()) == base  # no .part, no half result


def test_the_page_offers_a_cancel_button() -> None:
    from pathlib import Path

    static = Path(__file__).parents[2] / "src" / "vidstore" / "web" / "static"
    script = (static / "app.js").read_text(encoding="utf-8")
    assert "/cancel" in script and "Cancel" in script
    assert ".status-cancelled" in (static / "style.css").read_text(encoding="utf-8")
