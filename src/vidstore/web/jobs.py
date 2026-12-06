"""Background jobs of the web UI: one worker thread, one job at a time, in submission order.

A job is a function returning a ``JobOutcome``. Expected errors (``VidstoreError``) fail the
job with their message; anything else fails it with a short "internal error" (no details).
The worker keeps running either way. Spec: docs/specs/09-weboberflaeche.md
"""

import logging
import queue
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from vidstore.domain.errors import InvalidParameterError, VidstoreError

JobKind = Literal["encode", "decode", "verify"]
JobStatus = Literal["queued", "running", "done", "failed", "cancelled"]
Report = Callable[[str, int, int | None], None]  # (phase, done, total) while a job runs

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class JobOutcome:
    result_id: str | None = None  # new file in the workspace (encode/decode)
    matches: bool | None = None  # verify


@dataclass
class Job:
    id: str
    kind: JobKind
    label: str  # what the job works on, for the UI
    status: JobStatus
    created: float
    started: float | None = None
    finished: float | None = None
    error: str | None = None
    result_id: str | None = None
    matches: bool | None = None
    phase: str | None = None  # e.g. encoding, checking, decoding
    done: int = 0  # frames processed
    total: int | None = None  # frames expected, None while unknown
    cancel_requested: bool = False  # a running job stops at its next progress report


def estimate_remaining(elapsed: float, done: int, total: int | None) -> float | None:
    """Seconds left, extrapolated linearly from the time the ``done`` frames took."""
    if total is None or done <= 0:
        return None
    done = min(done, total)
    return elapsed * (total - done) / done


_Work = Callable[[Report], JobOutcome]
_FINISHED: tuple[JobStatus, ...] = ("done", "failed", "cancelled")


class QueueFullError(VidstoreError):
    """Too many jobs are waiting; a new one is refused (spec 11, S4)."""


class JobAlreadyFinishedError(VidstoreError):
    """The job has ended already and cannot be cancelled (spec 11, S7)."""


class JobCancelledError(VidstoreError):
    """Raised inside a running job at a progress report after it was cancelled."""


class JobRunner:
    """One worker thread. At most ``max_queued`` jobs wait; only the newest ``max_finished``
    finished jobs are kept (waiting and running jobs are never removed)."""

    def __init__(self, max_queued: int = 20, max_finished: int = 50) -> None:
        for name, value in (("max_queued", max_queued), ("max_finished", max_finished)):
            if value < 1:
                raise InvalidParameterError(f"{name} must be at least 1, got {value}")
        self.max_queued = max_queued
        self.max_finished = max_finished
        self._jobs: dict[str, Job] = {}
        self._queue: queue.Queue[tuple[Job, _Work] | None] = queue.Queue()
        self._lock = threading.Lock()
        self._stopped = False
        self._thread = threading.Thread(target=self._work, name="vidstore-jobs", daemon=True)
        self._thread.start()

    def submit(self, kind: JobKind, label: str, work: Callable[[], JobOutcome]) -> Job:
        """A job that reports no progress."""
        return self.submit_with_progress(kind, label, lambda report: work())

    def submit_with_progress(self, kind: JobKind, label: str, work: _Work) -> Job:
        """``work`` receives a ``report(phase, done, total)`` function for its progress."""
        with self._lock:
            if self._stopped:
                raise RuntimeError("job runner is stopped")
            waiting = sum(1 for other in self._jobs.values() if other.status == "queued")
            if waiting >= self.max_queued:
                raise QueueFullError(
                    f"too many waiting jobs ({self.max_queued}); wait until some have finished"
                )
            job = Job(uuid.uuid4().hex, kind, label, "queued", time.time())
            self._jobs[job.id] = job
        self._queue.put((job, work))
        return self.get(job.id)

    def get(self, job_id: str) -> Job:
        with self._lock:
            job = self._jobs[job_id]
            return Job(**vars(job))  # a copy: the worker keeps changing the original

    def list(self) -> list[Job]:
        with self._lock:  # one locked step: a job may be pruned right after
            jobs = sorted(self._jobs.values(), key=lambda job: job.created)
            return [Job(**vars(job)) for job in jobs]

    def cancel(self, job_id: str) -> Job:
        """Cancel a job: a waiting job at once, a running one at its next progress report.

        Raises ``KeyError`` for an unknown id and ``JobAlreadyFinishedError`` for a job that
        has ended. Returns a copy of the job.
        """
        with self._lock:
            job = self._jobs[job_id]
            if job.status in _FINISHED:
                raise JobAlreadyFinishedError(f"the job already finished ({job.status})")
            if job.status == "queued":
                job.status = "cancelled"
                job.finished = time.time()
            else:
                job.cancel_requested = True
            snapshot = Job(**vars(job))
        self._prune()
        return snapshot

    def _start(self, job: Job) -> bool:
        """Mark a waiting job as running; False if it was cancelled in the meantime."""
        with self._lock:
            if job.status != "queued":
                return False
            job.status = "running"
            job.started = time.time()
            return True

    def _prune(self) -> None:
        """Forget the oldest finished jobs beyond ``max_finished``."""
        with self._lock:
            done = sorted(
                (job for job in self._jobs.values() if job.status in _FINISHED),
                key=lambda job: job.created,
            )
            for job in done[: max(0, len(done) - self.max_finished)]:
                del self._jobs[job.id]

    def stop(self) -> None:
        """Finish the running job, drop the rest, end the worker thread."""
        with self._lock:
            if self._stopped:
                return
            self._stopped = True
        self._queue.put(None)
        self._thread.join(timeout=60)

    def _update(self, job: Job, **changes: object) -> None:
        with self._lock:
            for name, value in changes.items():
                setattr(job, name, value)

    def _work(self) -> None:
        while (item := self._queue.get()) is not None:
            job, work = item
            if self._stopped:
                break
            if not self._start(job):
                continue  # cancelled while it waited

            def report(phase: str, done: int, total: int | None, job: Job = job) -> None:
                self._update(job, phase=phase, done=done, total=total)
                if job.cancel_requested:
                    raise JobCancelledError("cancelled")

            try:
                outcome = work(report)
            except JobCancelledError:
                self._update(job, status="cancelled", finished=time.time())
            except VidstoreError as error:
                self._update(job, status="failed", error=str(error), finished=time.time())
            except Exception as error:  # keep the worker alive, never leak details
                _log.exception("job %s crashed", job.id)
                message = f"internal error ({type(error).__name__})"
                self._update(job, status="failed", error=message, finished=time.time())
            else:
                self._update(
                    job,
                    status="done",
                    result_id=outcome.result_id,
                    matches=outcome.matches,
                    finished=time.time(),
                )
            self._prune()
