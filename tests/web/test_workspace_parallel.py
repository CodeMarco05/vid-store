"""Spec 11 S3: the total upload limit holds when uploads run in parallel."""

import io
import threading
from collections.abc import Iterable

import pytest

from vidstore.web.workspace import TooLargeError, Workspace

SINGLE, TOTAL = 1000, 1500


class Slow(io.BytesIO):
    """Waits at a barrier before the first data arrives, so that all parallel uploads overlap."""

    def __init__(self, data: bytes, barrier: threading.Barrier) -> None:
        super().__init__(data)
        self.barrier = barrier
        self.arrived = False

    def read(self, size: int | None = -1) -> bytes:
        if not self.arrived:
            self.arrived = True
            self.barrier.wait(timeout=10)  # nobody continues before every upload is running
        return super().read(size)


class Gate(io.BytesIO):
    """Delivers a first piece, then holds the upload open until it is released."""

    def __init__(self, first: bytes) -> None:
        super().__init__()
        self.first = first
        self.delivered = False
        self.holding = threading.Event()  # set when the upload waits for more data
        self.release = threading.Event()

    def read(self, size: int | None = -1) -> bytes:
        if not self.delivered:
            self.delivered = True
            return self.first
        self.holding.set()
        assert self.release.wait(timeout=10)
        return b""


class Pieces(io.BytesIO):
    """A source that hands out the given pieces one by one, whatever size is asked for."""

    def __init__(self, pieces: Iterable[bytes], then_fail: bool = False) -> None:
        super().__init__()
        self.pieces = list(pieces)
        self.then_fail = then_fail

    def read(self, size: int | None = -1) -> bytes:
        if self.pieces:
            return self.pieces.pop(0)
        if self.then_fail:
            raise OSError("connection lost")
        return b""


@pytest.fixture
def workspace():  # type: ignore[no-untyped-def]
    with Workspace(max_upload_bytes=SINGLE, max_total_bytes=TOTAL) as ws:
        yield ws


def upload_in_parallel(ws: Workspace, sizes: list[int]) -> tuple[list[int], list[str]]:
    accepted: list[int] = []
    refused: list[str] = []
    barrier = threading.Barrier(len(sizes))

    def run(index: int, size: int) -> None:
        try:
            ws.add_upload(f"f{index}", Slow(bytes(size), barrier))
            accepted.append(index)
        except TooLargeError as error:
            refused.append(str(error))

    threads = [threading.Thread(target=run, args=(i, s)) for i, s in enumerate(sizes)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return accepted, refused


def stored_bytes(ws: Workspace) -> int:
    return sum(f.size for f in ws.list())


def test_five_parallel_uploads_cannot_exceed_the_total(workspace: Workspace) -> None:
    accepted, refused = upload_in_parallel(workspace, [900] * 5)
    assert len(accepted) == 1
    assert len(refused) == 4 and all("workspace is full" in text for text in refused)
    assert stored_bytes(workspace) == 900 <= TOTAL


def test_stored_and_running_uploads_count_together(workspace: Workspace) -> None:
    workspace.add_upload("first", io.BytesIO(bytes(900)))
    accepted, refused = upload_in_parallel(workspace, [600, 600, 600])
    assert len(accepted) == 1  # 900 + 600 = 1500 fits, a second 600 would not
    assert len(refused) == 2
    assert stored_bytes(workspace) == 1500


def test_uploads_that_fit_together_all_succeed(workspace: Workspace) -> None:
    accepted, refused = upload_in_parallel(workspace, [500, 500, 500])
    assert len(accepted) == 3 and refused == []
    assert stored_bytes(workspace) == 1500  # exactly the limit is allowed


def test_a_rejected_upload_gives_its_bytes_back(workspace: Workspace) -> None:
    # 600 + 600 is over the single-file limit: refused after 600 bytes were counted
    with pytest.raises(TooLargeError, match="1000 bytes"):
        workspace.add_upload("too-big", Pieces([bytes(600), bytes(600)]))
    workspace.add_upload("fits", io.BytesIO(bytes(1000)))
    assert stored_bytes(workspace) == 1000


def test_a_failed_upload_gives_its_bytes_back(workspace: Workspace) -> None:
    with pytest.raises(OSError, match="connection lost"):
        workspace.add_upload("broken", Pieces([bytes(800)], then_fail=True))
    workspace.add_upload("fits", io.BytesIO(bytes(1000)))
    workspace.add_upload("fits too", io.BytesIO(bytes(500)))
    assert stored_bytes(workspace) == 1500
    assert sorted(p.name for p in workspace.root.iterdir()) == sorted(
        f.id for f in workspace.list()
    )


def test_nothing_stays_counted_after_parallel_uploads(workspace: Workspace) -> None:
    accepted, _ = upload_in_parallel(workspace, [900] * 5)
    assert len(accepted) == 1
    workspace.delete(workspace.list()[0].id)
    workspace.add_upload("full size", io.BytesIO(bytes(1000)))  # would fail if bytes leaked
    workspace.add_upload("rest", io.BytesIO(bytes(500)))
    assert stored_bytes(workspace) == 1500


def test_a_running_upload_blocks_others_at_once_not_only_when_it_finishes(
    workspace: Workspace,
) -> None:
    """The first upload is held open mid-stream; the second must be refused right away.

    An implementation that checks the total only when an upload finishes would accept the
    second one here (the first has stored nothing yet).
    """
    first = Gate(bytes(900))
    results: list[object] = []

    def run_first() -> None:
        results.append(workspace.add_upload("first", first))

    thread = threading.Thread(target=run_first)
    thread.start()
    assert first.holding.wait(timeout=10)  # its 900 bytes are written and counted
    try:
        with pytest.raises(TooLargeError, match="workspace is full"):
            workspace.add_upload("second", io.BytesIO(bytes(900)))
        workspace.add_upload("small", io.BytesIO(bytes(600)))  # 900 + 600 = the limit: fits
    finally:
        first.release.set()
        thread.join(timeout=10)
    assert len(results) == 1
    assert stored_bytes(workspace) == 1500
