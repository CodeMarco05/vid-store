"""Spec 11 S4: at most 20 waiting jobs, and only the last 50 finished jobs are kept."""

import threading
import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from vidstore.domain.errors import InvalidParameterError, VidstoreError
from vidstore.web.jobs import JobOutcome, JobRunner, QueueFullError
from vidstore.web.server import create_app
from vidstore.web.workspace import Workspace


def wait_for(condition, timeout: float = 10) -> None:  # type: ignore[no-untyped-def]
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("condition not reached")


class Blocker:
    """A job that stays running until released."""

    def __init__(self) -> None:
        self.release = threading.Event()

    def __call__(self) -> JobOutcome:
        assert self.release.wait(timeout=20)
        return JobOutcome()


@pytest.fixture
def small() -> Iterator[JobRunner]:
    runner = JobRunner(max_queued=3, max_finished=5)
    yield runner
    runner.stop()


def start_blocked(runner: JobRunner) -> Blocker:
    blocker = Blocker()
    job = runner.submit("encode", "blocker", blocker)
    wait_for(lambda: runner.get(job.id).status == "running")
    return blocker


def test_the_defaults_are_20_waiting_and_50_finished() -> None:
    runner = JobRunner()
    try:
        assert (runner.max_queued, runner.max_finished) == (20, 50)
    finally:
        runner.stop()


def test_exactly_the_limit_of_waiting_jobs_is_accepted_and_one_more_is_not(
    small: JobRunner,
) -> None:
    blocker = start_blocked(small)
    for number in range(3):
        small.submit("encode", f"waiting {number}", lambda: JobOutcome())
    with pytest.raises(QueueFullError, match="too many waiting jobs.*3"):
        small.submit("encode", "one too many", lambda: JobOutcome())
    assert [j.status for j in small.list()].count("queued") == 3
    blocker.release.set()


def test_the_running_job_does_not_count_as_waiting(small: JobRunner) -> None:
    start_blocked(small).release.set()  # one job runs and ends: nothing is waiting
    wait_for(lambda: small.list()[0].status == "done")
    for number in range(3):
        small.submit("encode", f"job {number}", lambda: JobOutcome())


def test_submitting_works_again_when_jobs_have_left_the_queue(small: JobRunner) -> None:
    blocker = start_blocked(small)
    for number in range(3):
        small.submit("encode", f"waiting {number}", lambda: JobOutcome())
    blocker.release.set()
    wait_for(lambda: all(j.status == "done" for j in small.list()))
    small.submit("encode", "after the rush", lambda: JobOutcome())


def test_the_error_is_a_vidstore_error() -> None:
    assert issubclass(QueueFullError, VidstoreError)


# --- finished jobs are pruned -------------------------------------------------------------


def finished(runner: JobRunner, count: int) -> list[str]:
    ids = []
    for number in range(count):
        job = runner.submit("encode", f"job {number}", lambda: JobOutcome())
        wait_for(lambda job=job: runner.get(job.id).status == "done")
        ids.append(job.id)
    return ids


def test_only_the_newest_finished_jobs_are_kept(small: JobRunner) -> None:
    ids = finished(small, 8)
    wait_for(lambda: [j.id for j in small.list()] == ids[-5:])  # the pruning runs just after
    for old in ids[:3]:
        with pytest.raises(KeyError):
            small.get(old)


def test_exactly_the_limit_of_finished_jobs_is_kept(small: JobRunner) -> None:
    ids = finished(small, 5)
    assert [j.id for j in small.list()] == ids


def test_failed_jobs_count_as_finished_too(small: JobRunner) -> None:
    def fail() -> JobOutcome:
        raise VidstoreError("no")

    ids = []
    for number in range(7):
        job = small.submit("encode", f"job {number}", fail if number % 2 else lambda: JobOutcome())
        wait_for(lambda job=job: small.get(job.id).status in {"done", "failed"})
        ids.append(job.id)
    wait_for(lambda: [j.id for j in small.list()] == ids[-5:])


def test_waiting_and_running_jobs_are_never_pruned(small: JobRunner) -> None:
    ids = finished(small, 6)  # one more than kept: the oldest is gone
    blocker = start_blocked(small)
    waiting = small.submit("encode", "waiting", lambda: JobOutcome())
    listed = [j.id for j in small.list()]
    assert waiting.id in listed
    assert any(j.status == "running" for j in small.list())
    assert ids[0] not in listed
    blocker.release.set()


def test_waiting_jobs_survive_the_pruning_when_the_running_job_finishes() -> None:
    runner = JobRunner(max_queued=5, max_finished=1)
    try:
        blocker = start_blocked(runner)
        second_blocker = Blocker()
        first = runner.submit("encode", "first waiting", second_blocker)
        second = runner.submit("encode", "second waiting", lambda: JobOutcome())
        blocker.release.set()  # it finishes and the pruning runs while two jobs are waiting
        wait_for(lambda: runner.get(first.id).status == "running")
        assert runner.get(second.id).status == "queued"  # neither waiting job was pruned
        second_blocker.release.set()
        wait_for(lambda: [j.id for j in runner.list()] == [second.id])  # only the newest finished
    finally:
        runner.stop()


def test_the_list_never_fails_while_jobs_are_pruned(small: JobRunner) -> None:
    errors: list[BaseException] = []
    stop = threading.Event()

    def reader() -> None:
        while not stop.is_set():
            try:
                small.list()
            except BaseException as error:  # noqa: BLE001
                errors.append(error)
                return

    thread = threading.Thread(target=reader)
    thread.start()
    try:
        finished(small, 40)
    finally:
        stop.set()
        thread.join(timeout=10)
    assert errors == []


# --- through the API ----------------------------------------------------------------------


@pytest.fixture
def api() -> Iterator[tuple[TestClient, Workspace, JobRunner]]:
    with Workspace(max_upload_bytes=100_000, max_total_bytes=200_000) as workspace:
        runner = JobRunner(max_queued=1, max_finished=3)
        try:
            yield TestClient(create_app(workspace, runner)), workspace, runner
        finally:
            runner.stop()


def test_a_full_queue_gives_429_with_a_message(
    api: tuple[TestClient, Workspace, JobRunner],
) -> None:
    client, _, runner = api
    blocker = start_blocked(runner)
    source = client.post("/api/files", files={"file": ("a.bin", b"data")}).json()
    body = {"kind": "encode", "file_id": source["id"], "width": 480, "height": 320, "cell_size": 8}
    assert client.post("/api/jobs", json=body).status_code == 202  # the one waiting place
    refused = client.post("/api/jobs", json=body)
    assert refused.status_code == 429
    assert "too many waiting jobs" in refused.json()["error"]
    blocker.release.set()


def test_a_pruned_job_gives_404_and_the_list_is_bounded(
    api: tuple[TestClient, Workspace, JobRunner],
) -> None:
    client, _, runner = api
    ids = finished(runner, 6)
    wait_for(lambda: [job["id"] for job in client.get("/api/jobs").json()] == ids[-3:])
    assert client.get(f"/api/jobs/{ids[0]}").status_code == 404
    assert client.get(f"/api/jobs/{ids[-1]}").status_code == 200


def test_many_threads_submitting_at_once_cannot_exceed_the_waiting_limit() -> None:
    runner = JobRunner(max_queued=5, max_finished=50)
    try:
        blocker = start_blocked(runner)
        accepted: list[str] = []
        refused: list[str] = []
        start = threading.Barrier(60)

        def submit(number: int) -> None:
            start.wait(timeout=10)
            try:
                accepted.append(runner.submit("encode", f"job {number}", lambda: JobOutcome()).id)
            except QueueFullError:
                refused.append(str(number))

        threads = [threading.Thread(target=submit, args=(n,)) for n in range(60)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        assert len(accepted) == 5 and len(refused) == 55
        blocker.release.set()
    finally:
        runner.stop()


@pytest.mark.parametrize(
    "arguments", [{"max_queued": 0}, {"max_queued": -1}, {"max_finished": 0}, {"max_finished": -3}]
)
def test_nonsensical_limits_are_refused(arguments: dict[str, int]) -> None:
    with pytest.raises(InvalidParameterError, match="at least 1"):
        JobRunner(**arguments)


def test_a_limit_of_one_is_allowed() -> None:
    JobRunner(max_queued=1, max_finished=1).stop()
