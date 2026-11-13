"""Spec 09: temporary workspace for uploads and results."""

import io
from pathlib import Path

import pytest

from vidstore.domain.errors import InvalidParameterError
from vidstore.web.workspace import TooLargeError, UnknownFileError, Workspace


@pytest.fixture
def workspace():  # type: ignore[no-untyped-def]
    with Workspace(max_upload_bytes=100, max_total_bytes=150) as ws:
        yield ws


def files_on_disk(root: Path) -> list[str]:
    return sorted(p.name for p in root.iterdir())


def test_folder_exists_while_open_and_is_removed_on_close() -> None:
    ws = Workspace(max_upload_bytes=100, max_total_bytes=100)
    root = ws.root
    assert root.is_dir()
    ws.add_upload("a.txt", io.BytesIO(b"hello"))
    ws.close()
    assert not root.exists()
    ws.close()  # closing twice is harmless


def test_context_manager_removes_the_folder() -> None:
    with Workspace(max_upload_bytes=10, max_total_bytes=10) as ws:
        root = ws.root
    assert not root.exists()


def test_upload_is_stored_under_its_id_and_listed(workspace: Workspace) -> None:
    stored = workspace.add_upload("report.pdf", io.BytesIO(b"%PDF-data"))
    assert len(stored.id) == 32 and set(stored.id) <= set("0123456789abcdef")
    assert (stored.name, stored.size, stored.kind, stored.origin) == (
        "report.pdf",
        9,
        "file",
        "upload",
    )
    assert workspace.path(stored.id).read_bytes() == b"%PDF-data"
    assert workspace.path(stored.id).parent == workspace.root
    assert workspace.list() == [stored]
    assert workspace.get(stored.id) == stored


@pytest.mark.parametrize("name", ["film.mp4", "CLIP.MOV", "x.mkv", "a.webm"])
def test_video_names_are_videos(workspace: Workspace, name: str) -> None:
    assert workspace.add_upload(name, io.BytesIO(b"v")).kind == "video"


@pytest.mark.parametrize(
    "name", ["../../etc/passwd", "a/b/c.txt", "<img src=x onerror=alert(1)>.txt", "..", "c:\\x"]
)
def test_dangerous_names_are_only_data(workspace: Workspace, name: str) -> None:
    stored = workspace.add_upload(name, io.BytesIO(b"x"))
    assert stored.name == name
    assert files_on_disk(workspace.root) == [stored.id]
    assert not (workspace.root.parent / "passwd").exists()


@pytest.mark.parametrize("name", ["", "   "])
def test_empty_names_are_rejected(workspace: Workspace, name: str) -> None:
    with pytest.raises(InvalidParameterError, match="name"):
        workspace.add_upload(name, io.BytesIO(b"x"))
    assert files_on_disk(workspace.root) == []


def test_upload_at_the_limit_is_accepted_one_byte_more_is_not(workspace: Workspace) -> None:
    workspace.add_upload("ok.bin", io.BytesIO(bytes(100)))
    with pytest.raises(TooLargeError, match="100 bytes"):
        workspace.add_upload("big.bin", io.BytesIO(bytes(101)))
    assert len(files_on_disk(workspace.root)) == 1


def test_total_of_uploads_is_limited_and_freed_by_delete(workspace: Workspace) -> None:
    first = workspace.add_upload("a.bin", io.BytesIO(bytes(100)))
    with pytest.raises(TooLargeError, match="workspace"):
        workspace.add_upload("b.bin", io.BytesIO(bytes(60)))
    assert files_on_disk(workspace.root) == [first.id]
    workspace.delete(first.id)
    workspace.add_upload("b.bin", io.BytesIO(bytes(60)))


def test_results_do_not_count_against_the_upload_limit(workspace: Workspace) -> None:
    file_id, path = workspace.new_result_path()
    path.write_bytes(bytes(500))
    result = workspace.register_result(file_id, "film.mp4")
    assert (result.size, result.kind, result.origin) == (500, "video", "result")
    workspace.add_upload("a.bin", io.BytesIO(bytes(100)))  # still allowed


def test_discarded_result_leaves_nothing(workspace: Workspace) -> None:
    file_id, path = workspace.new_result_path()
    path.write_bytes(b"half")
    workspace.discard(file_id)
    assert files_on_disk(workspace.root) == []
    workspace.discard(file_id)  # already gone: no error


def test_delete_removes_the_file_from_disk(workspace: Workspace) -> None:
    stored = workspace.add_upload("a.txt", io.BytesIO(b"x"))
    workspace.delete(stored.id)
    assert workspace.list() == []
    assert files_on_disk(workspace.root) == []
    with pytest.raises(UnknownFileError):
        workspace.get(stored.id)


@pytest.mark.parametrize("bad", ["..", "abc", "0" * 32, "A" * 32, "../" + "0" * 29, ""])
def test_unknown_or_malformed_ids_are_not_found(workspace: Workspace, bad: str) -> None:
    for call in (workspace.get, workspace.path, workspace.delete):
        with pytest.raises(UnknownFileError):
            call(bad)


def test_list_is_in_upload_order(workspace: Workspace) -> None:
    names = ["c.txt", "a.txt", "b.txt"]
    for name in names:
        workspace.add_upload(name, io.BytesIO(b"x"))
    assert [f.name for f in workspace.list()] == names


def test_upload_is_copied_in_chunks(workspace: Workspace) -> None:
    class Counting(io.BytesIO):
        largest = 0

        def read(self, size: int | None = -1) -> bytes:
            self.largest = max(self.largest, -1 if size is None else size)
            return super().read(size)

    source = Counting(bytes(90))
    workspace.add_upload("a.bin", source)
    assert 0 < source.largest <= 1024 * 1024
