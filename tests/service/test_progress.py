"""Spec 09 (progress): the service reports (phase, done, total) while encoding and decoding."""

from pathlib import Path

import pytest

from vidstore.domain.profiles import Profile
from vidstore.service.transcoder import VideoTranscoder

SMALL = Profile(width=480, height=320, cell_size=8)
Calls = list[tuple[str, int, int | None]]


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "data.bin"
    path.write_bytes(bytes(range(256)) * 8)
    return path


def record(calls: Calls):  # type: ignore[no-untyped-def]
    return lambda phase, done, total: calls.append((phase, done, total))


def test_encode_with_self_check_counts_both_passes(tmp_path: Path, source: Path) -> None:
    calls: Calls = []
    VideoTranscoder().encode(source, tmp_path / "v.mp4", SMALL, True, progress=record(calls))
    phases = [phase for phase, _, _ in calls]
    assert phases[0] == "encoding" and phases[-1] == "checking"
    assert phases == sorted(phases, key=["encoding", "checking"].index)  # no going back
    total = calls[0][2]
    assert total is not None and total % 2 == 0
    assert {t for _, _, t in calls} == {total}
    assert [done for _, done, _ in calls] == list(range(1, total + 1))


def test_encode_without_self_check_counts_one_pass(tmp_path: Path, source: Path) -> None:
    calls: Calls = []
    VideoTranscoder().encode(source, tmp_path / "v.mp4", SMALL, False, progress=record(calls))
    assert {phase for phase, _, _ in calls} == {"encoding"}
    assert calls[-1][1] == calls[-1][2] == len(calls)


def test_decode_and_verify_report_decoding(tmp_path: Path, source: Path) -> None:
    transcoder = VideoTranscoder()
    transcoder.encode(source, tmp_path / "v.mp4", SMALL, False)
    for run in (
        lambda p: transcoder.decode_to(tmp_path / "v.mp4", tmp_path / "out", progress=p),
        lambda p: transcoder.verify(source, tmp_path / "v.mp4", progress=p),
    ):
        calls: Calls = []
        run(record(calls))
        assert {phase for phase, _, _ in calls} == {"decoding"}
        assert calls[-1][1] == calls[-1][2]


def test_progress_is_optional(tmp_path: Path, source: Path) -> None:
    transcoder = VideoTranscoder()
    transcoder.encode(source, tmp_path / "v.mp4", SMALL, True)
    assert transcoder.verify(source, tmp_path / "v.mp4") is True
