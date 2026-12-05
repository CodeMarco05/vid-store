"""Temporary workspace of the web UI: uploads and results, gone when it is closed.

Files are stored under a random id (32 hex characters); the original name is only data, so
no user input ever becomes a path. Uploads are limited per file and in total; results of
jobs are not counted. Thread-safe (the job thread adds results).
Spec: docs/specs/09-weboberflaeche.md
"""

import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import BinaryIO, Literal

from vidstore.domain.errors import InvalidParameterError, VidstoreError

_ID = re.compile(r"[0-9a-f]{32}")
_CHUNK = 1024 * 1024
_VIDEO_SUFFIXES = (".mp4", ".mov", ".mkv", ".webm", ".m4v")


class WorkspaceError(VidstoreError):
    """A request about the workspace cannot be fulfilled."""


class UnknownFileError(WorkspaceError):
    """No file with this id (or the id is malformed)."""


class TooLargeError(WorkspaceError):
    """An upload is larger than allowed, or the workspace is full."""


@dataclass(frozen=True)
class StoredFile:
    id: str
    name: str
    size: int
    kind: Literal["video", "file"]
    origin: Literal["upload", "result"]
    created: float


def _kind(name: str) -> Literal["video", "file"]:
    return "video" if name.lower().endswith(_VIDEO_SUFFIXES) else "file"


class Workspace:
    """``max_disk_bytes``: limit for all files in the folder (uploads, results, temporary files
    of running jobs); ``min_free_bytes``: free space the disk must keep. Both are off by default
    (``None`` / 0) so that existing callers behave as before (spec 11, S2)."""

    def __init__(
        self,
        max_upload_bytes: int,
        max_total_bytes: int,
        max_disk_bytes: int | None = None,
        min_free_bytes: int = 0,
    ) -> None:
        self.max_upload_bytes = max_upload_bytes
        self.max_total_bytes = max_total_bytes
        self.max_disk_bytes = max_disk_bytes
        self.min_free_bytes = min_free_bytes
        self._folder: tempfile.TemporaryDirectory[str] | None = tempfile.TemporaryDirectory(
            prefix="vidstore-web-"
        )
        self.root = Path(self._folder.name)
        self._files: dict[str, StoredFile] = {}
        self._in_flight = 0  # bytes of uploads that are still running (spec 11, S3)
        self._lock = threading.Lock()

    def __enter__(self) -> "Workspace":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Delete the folder with everything in it (safe to call twice)."""
        if self._folder is not None:
            self._folder.cleanup()
            self._folder = None

    # --- lookup ---------------------------------------------------------------------------

    def get(self, file_id: str) -> StoredFile:
        with self._lock:
            if not _ID.fullmatch(file_id) or file_id not in self._files:
                raise UnknownFileError(f"no such file: {file_id}")
            return self._files[file_id]

    def path(self, file_id: str) -> Path:
        return self.root / self.get(file_id).id

    def list(self) -> list[StoredFile]:
        with self._lock:
            return sorted(self._files.values(), key=lambda f: f.created)

    def delete(self, file_id: str) -> None:
        stored = self.get(file_id)
        with self._lock:
            self._files.pop(stored.id, None)
        (self.root / stored.id).unlink(missing_ok=True)

    # --- adding ---------------------------------------------------------------------------

    def _uploaded_bytes(self) -> int:
        return sum(f.size for f in self._files.values() if f.origin == "upload")

    def _registered_bytes(self) -> int:
        return sum(f.size for f in self._files.values())

    def disk_used(self) -> int:
        """Bytes of every file in the folder, including the temporary files of running jobs."""
        total = 0
        with os.scandir(self.root) as entries:
            for entry in entries:
                try:
                    if entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                except FileNotFoundError:  # deleted while we look
                    continue
        return total

    def check_room(self) -> None:
        """Raise ``TooLargeError`` if the folder is over its limit or the disk is almost full."""
        if self.max_disk_bytes is not None and self.disk_used() > self.max_disk_bytes:
            raise self._disk_limit_error()
        self._check_free_space()

    def _disk_limit_error(self) -> TooLargeError:
        return TooLargeError(
            f"workspace is full: all files together may use at most {self.max_disk_bytes} bytes "
            "(delete files to make room)"
        )

    def _check_free_space(self) -> None:
        if self.min_free_bytes and shutil.disk_usage(self.root).free < self.min_free_bytes:
            raise TooLargeError(
                f"the disk is almost full: less than {self.min_free_bytes} bytes are free"
            )

    def add_upload(self, name: str, source: BinaryIO) -> StoredFile:
        """Copy ``source`` into the workspace in chunks, enforcing both limits.

        Every chunk is counted under the lock before it is written, together with the stored
        uploads and the other uploads that are running, so parallel uploads cannot exceed the
        total limit. The counted bytes are released when the upload fails.
        """
        if not name.strip():
            raise InvalidParameterError("file name must not be empty")
        file_id = uuid.uuid4().hex
        target = self.root / file_id
        size = 0  # bytes of this upload that are counted in ``_in_flight``
        try:
            with target.open("wb") as handle:
                while chunk := source.read(_CHUNK):
                    self._reserve(size, len(chunk))
                    size += len(chunk)
                    handle.write(chunk)
            stored = StoredFile(file_id, name, size, _kind(name), "upload", time.time())
            with self._lock:  # one step: the bytes move from "running" to "stored"
                self._files[file_id] = stored  # first: a failure in between over-counts
                self._in_flight -= size
        except BaseException:
            with self._lock:
                if file_id not in self._files:
                    self._in_flight -= size
            target.unlink(missing_ok=True)
            raise
        return stored

    def _reserve(self, size: int, more: int) -> None:
        """Count ``more`` bytes for an upload that has ``size`` bytes so far, or refuse."""
        self._check_free_space()  # before anything is counted
        with self._lock:
            if size + more > self.max_upload_bytes:
                raise TooLargeError(
                    f"file is larger than the limit of {self.max_upload_bytes} bytes"
                )
            if self._uploaded_bytes() + self._in_flight + more > self.max_total_bytes:
                raise TooLargeError(
                    f"workspace is full: uploads may use at most {self.max_total_bytes} bytes "
                    "(delete files to make room)"
                )
            if (
                self.max_disk_bytes is not None
                and self._registered_bytes() + self._in_flight + more > self.max_disk_bytes
            ):
                raise self._disk_limit_error()
            self._in_flight += more

    def new_result_path(self) -> tuple[str, Path]:
        """A fresh id and path for a job result (registered only when the job succeeds)."""
        file_id = uuid.uuid4().hex
        return file_id, self.root / file_id

    def register_result(self, file_id: str, name: str) -> StoredFile:
        size = (self.root / file_id).stat().st_size
        stored = StoredFile(file_id, name, size, _kind(name), "result", time.time())
        with self._lock:
            self._files[file_id] = stored
        return stored

    def discard(self, file_id: str) -> None:
        """Remove an unregistered result (e.g. after a failed job)."""
        if _ID.fullmatch(file_id):
            (self.root / file_id).unlink(missing_ok=True)
            for leftover in self.root.glob(f"{file_id}*"):  # .part files of the transcoder
                if leftover.is_dir():
                    shutil.rmtree(leftover)
                else:
                    leftover.unlink(missing_ok=True)
