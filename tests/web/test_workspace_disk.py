"""Spec 11 S2: one limit for everything in the workspace, and a minimum of free disk space."""

import io
import shutil
import threading
from collections import namedtuple
from pathlib import Path

import pytest

from vidstore.web.workspace import TooLargeError, Workspace

Usage = namedtuple("Usage", "total used free")


def make(max_disk: int | None = None, min_free: int = 0) -> Workspace:
    return Workspace(800, 5000, max_disk_bytes=max_disk, min_free_bytes=min_free)


def loose(ws: Workspace, name: str, size: int) -> Path:
    """A file that is not registered: a running job's temporary file."""
    path = ws.root / name
    path.write_bytes(bytes(size))
    return path


def free_space(monkeypatch: pytest.MonkeyPatch, free: int) -> None:
    monkeypatch.setattr(shutil, "disk_usage", lambda path: Usage(10**12, 10**12 - free, free))


def test_disk_used_counts_every_file_in_the_folder() -> None:
    with make() as ws:
        assert ws.disk_used() == 0
        ws.add_upload("upload", io.BytesIO(bytes(300)))
        file_id, path = ws.new_result_path()
        path.write_bytes(bytes(200))
        ws.register_result(file_id, "result.mp4")
        loose(ws, "result.mp4.part", 70)  # not registered yet
        assert ws.disk_used() == 570


def test_the_limit_is_inclusive() -> None:
    with make(max_disk=1000) as ws:
        loose(ws, "a", 1000)
        ws.check_room()  # exactly the limit is fine
        loose(ws, "b", 1)
        with pytest.raises(TooLargeError, match="workspace is full: all files together"):
            ws.check_room()


def test_the_message_names_the_limit() -> None:
    with make(max_disk=1000) as ws:
        loose(ws, "a", 1001)
        with pytest.raises(TooLargeError, match="at most 1000 bytes"):
            ws.check_room()


def test_without_a_limit_nothing_is_checked() -> None:
    with make() as ws:
        loose(ws, "big", 50_000)
        ws.check_room()


@pytest.mark.parametrize(("free", "fails"), [(199, True), (200, False), (201, False)])
def test_minimum_free_disk_space_boundary(
    monkeypatch: pytest.MonkeyPatch, free: int, fails: bool
) -> None:
    free_space(monkeypatch, free)
    with make(min_free=200) as ws:
        if fails:
            with pytest.raises(TooLargeError, match="disk is almost full.*200 bytes"):
                ws.check_room()
        else:
            ws.check_room()


def test_the_disk_is_not_asked_when_no_minimum_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(path: object) -> None:
        raise AssertionError("disk_usage must not be called")

    monkeypatch.setattr(shutil, "disk_usage", forbidden)
    with make(min_free=0) as ws:
        ws.check_room()


# --- uploads count against the same limit ---------------------------------------------------


def test_uploads_and_results_share_the_disk_limit() -> None:
    with make(max_disk=1000) as ws:
        file_id, path = ws.new_result_path()
        path.write_bytes(bytes(500))
        ws.register_result(file_id, "result.mp4")  # results are not counted as uploads...
        with pytest.raises(TooLargeError, match="all files together"):
            ws.add_upload("too much", io.BytesIO(bytes(600)))  # ...but they count for the disk
        ws.add_upload("exactly", io.BytesIO(bytes(500)))
        assert ws.disk_used() == 1000


def test_two_uploads_may_not_pass_the_disk_limit_together() -> None:
    with make(max_disk=1000) as ws:
        ws.add_upload("first", io.BytesIO(bytes(600)))
        with pytest.raises(TooLargeError, match="all files together"):
            ws.add_upload("second", io.BytesIO(bytes(600)))
        assert sorted(p.name for p in ws.root.iterdir()) == [ws.list()[0].id]


def test_the_disk_limit_does_not_change_the_other_limits() -> None:
    with (
        make(max_disk=10_000) as ws,
        pytest.raises(TooLargeError, match="file is larger than the limit of 800 bytes"),
    ):
        ws.add_upload("big", io.BytesIO(bytes(801)))


def test_an_upload_is_refused_when_the_disk_is_almost_full(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with make(min_free=100) as ws:
        free_space(monkeypatch, 99)
        with pytest.raises(TooLargeError, match="disk is almost full"):
            ws.add_upload("a", io.BytesIO(b"data"))
        assert list(ws.root.iterdir()) == []
        free_space(monkeypatch, 100)
        ws.add_upload("a", io.BytesIO(b"data"))  # nothing stayed counted


class Gate(io.BytesIO):
    """Delivers a first piece, then holds the upload open until it is released."""

    def __init__(self, first: bytes) -> None:
        super().__init__()
        self.first = first
        self.delivered = False
        self.holding = threading.Event()
        self.release = threading.Event()

    def read(self, size: int | None = -1) -> bytes:
        if not self.delivered:
            self.delivered = True
            return self.first
        self.holding.set()
        assert self.release.wait(timeout=10)
        return b""


def test_a_running_upload_counts_against_the_disk_limit() -> None:
    with make(max_disk=1000) as ws:
        first = Gate(bytes(600))
        thread = threading.Thread(target=lambda: ws.add_upload("first", first))
        thread.start()
        assert first.holding.wait(timeout=10)
        try:
            with pytest.raises(TooLargeError, match="all files together"):
                ws.add_upload("second", io.BytesIO(bytes(600)))
            ws.add_upload("small", io.BytesIO(bytes(400)))
        finally:
            first.release.set()
            thread.join(timeout=10)
        assert ws.disk_used() == 1000
