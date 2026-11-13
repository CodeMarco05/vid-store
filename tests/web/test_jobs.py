"""Spec 09: background jobs run one after the other; a failing job does not stop the queue."""

import threading
import time

import pytest

from vidstore.domain.errors import StreamError
from vidstore.web.jobs import JobOutcome, JobRunner


def wait(runner: JobRunner, job_id: str, timeout: float = 5) -> str:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        status = runner.get(job_id).status
        if status in {"done", "failed"}:
            return status
        time.sleep(0.01)
    raise AssertionError(f"job {job_id} did not finish")


@pytest.fixture
def runner():  # type: ignore[no-untyped-def]
    jobs = JobRunner()
    yield jobs
    jobs.stop()


def test_job_runs_and_reports_its_outcome(runner: JobRunner) -> None:
    job = runner.submit("encode", "a.txt", lambda: JobOutcome(result_id="r" * 32))
    assert job.status in {"queued", "running", "done"}
    assert wait(runner, job.id) == "done"
    done = runner.get(job.id)
    assert done.result_id == "r" * 32
    assert done.error is None
    assert done.started is not None and done.finished is not None


def test_jobs_run_one_after_the_other(runner: JobRunner) -> None:
    release = threading.Event()
    running: list[int] = []
    overlap: list[bool] = []

    def work(number: int):  # type: ignore[no-untyped-def]
        def run() -> JobOutcome:
            overlap.append(bool(running))
            running.append(number)
            if number == 1:
                release.wait(5)
            running.remove(number)
            return JobOutcome()

        return run

    first = runner.submit("encode", "one", work(1))
    second = runner.submit("decode", "two", work(2))
    time.sleep(0.1)
    assert runner.get(first.id).status == "running"
    assert runner.get(second.id).status == "queued"
    release.set()
    assert wait(runner, second.id) == "done"
    assert overlap == [False, False]


def test_expected_error_fails_the_job_with_its_message(runner: JobRunner) -> None:
    def boom() -> JobOutcome:
        raise StreamError("no vidstore header found")

    failed = runner.submit("decode", "x.mp4", boom)
    after = runner.submit("encode", "y", lambda: JobOutcome())
    assert wait(runner, failed.id) == "failed"
    assert runner.get(failed.id).error == "no vidstore header found"
    assert wait(runner, after.id) == "done"


def test_unexpected_error_is_reported_without_details(runner: JobRunner) -> None:
    def crash() -> JobOutcome:
        raise RuntimeError("secret internal detail")

    job = runner.submit("encode", "x", crash)
    assert wait(runner, job.id) == "failed"
    error = runner.get(job.id).error or ""
    assert "internal error" in error
    assert "secret" not in error and "Traceback" not in error


def test_verify_outcome_and_listing(runner: JobRunner) -> None:
    a = runner.submit("verify", "a / b", lambda: JobOutcome(matches=True))
    b = runner.submit("verify", "c / d", lambda: JobOutcome(matches=False))
    wait(runner, b.id)
    assert [j.id for j in runner.list()] == [a.id, b.id]
    assert runner.get(a.id).matches is True and runner.get(b.id).matches is False


def test_unknown_job_and_submit_after_stop(runner: JobRunner) -> None:
    with pytest.raises(KeyError):
        runner.get("nope")
    runner.stop()
    with pytest.raises(RuntimeError, match="stopped"):
        runner.submit("encode", "x", lambda: JobOutcome())
