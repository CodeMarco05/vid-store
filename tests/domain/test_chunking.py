import io

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vidstore.domain.chunking import Chunk, Chunker, FixedSizeChunker, chunk_count
from vidstore.domain.errors import ChunkSequenceError, InvalidParameterError


class ShortReadStream(io.RawIOBase):
    """Returns at most ``step`` bytes per read call without being at the end."""

    def __init__(self, data: bytes, step: int) -> None:
        self._data, self._pos, self._step = data, 0, step

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        take = min(size if size >= 0 else self._step, self._step)
        out = self._data[self._pos : self._pos + take]
        self._pos += len(out)
        return out


def split(data: bytes, size: int) -> list[Chunk]:
    return list(FixedSizeChunker(size).split(io.BytesIO(data)))


@given(data=st.binary(max_size=600), size=st.integers(min_value=1, max_value=64))
def test_split_then_join_returns_the_input(data: bytes, size: int) -> None:
    chunker = FixedSizeChunker(size)
    chunks = list(chunker.split(io.BytesIO(data)))
    assert b"".join(chunker.join(chunks)) == data


@given(data=st.binary(max_size=600), size=st.integers(min_value=1, max_value=64))
def test_chunk_shape_and_count(data: bytes, size: int) -> None:
    chunks = split(data, size)
    assert len(chunks) == chunk_count(len(data), size)
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(len(c.data) == size for c in chunks[:-1])
    if chunks:
        assert 1 <= len(chunks[-1].data) <= size


def test_empty_input_has_no_chunks() -> None:
    assert split(b"", 8) == []
    assert chunk_count(0, 8) == 0
    assert list(FixedSizeChunker(8).join([])) == []


def test_one_byte_is_one_chunk() -> None:
    assert split(b"x", 8) == [Chunk(0, b"x")]


def test_exactly_one_chunk_has_no_empty_follower() -> None:
    assert split(b"a" * 8, 8) == [Chunk(0, b"a" * 8)]


def test_one_more_byte_makes_a_second_chunk() -> None:
    assert split(b"a" * 9, 8) == [Chunk(0, b"a" * 8), Chunk(1, b"a")]


def test_chunk_size_one_gives_one_chunk_per_byte() -> None:
    assert split(b"abc", 1) == [Chunk(0, b"a"), Chunk(1, b"b"), Chunk(2, b"c")]


def test_short_reads_still_fill_chunks() -> None:
    data = bytes(range(20))
    chunks = list(FixedSizeChunker(8).split(ShortReadStream(data, step=3)))  # type: ignore[arg-type]
    assert [len(c.data) for c in chunks] == [8, 8, 4]
    assert b"".join(c.data for c in chunks) == data


def test_split_is_lazy() -> None:
    stream = io.BytesIO(b"a" * 100)
    iterator = FixedSizeChunker(10).split(stream)
    next(iterator)
    assert stream.tell() == 10


@pytest.mark.parametrize(
    "chunks",
    [
        [Chunk(1, b"aaaa")],  # does not start at 0
        [Chunk(0, b"aaaa"), Chunk(2, b"aaaa")],  # gap
        [Chunk(0, b"aaaa"), Chunk(0, b"aaaa")],  # duplicate
        [Chunk(1, b"aaaa"), Chunk(0, b"aaaa")],  # wrong order
        [Chunk(0, b"aa"), Chunk(1, b"aaaa")],  # short chunk in the middle
        [Chunk(0, b"aaaaa")],  # too long
        [Chunk(0, b"")],  # empty chunk
    ],
)
def test_join_rejects_broken_sequences(chunks: list[Chunk]) -> None:
    with pytest.raises(ChunkSequenceError):
        b"".join(FixedSizeChunker(4).join(chunks))


def test_join_error_names_the_expected_index() -> None:
    with pytest.raises(ChunkSequenceError, match="expected chunk 1"):
        b"".join(FixedSizeChunker(4).join([Chunk(0, b"aaaa"), Chunk(2, b"aaaa")]))


@pytest.mark.parametrize("size", [0, -1])
def test_invalid_chunk_size_is_rejected(size: int) -> None:
    with pytest.raises(InvalidParameterError):
        FixedSizeChunker(size)
    with pytest.raises(InvalidParameterError):
        chunk_count(10, size)


def test_chunker_can_be_swapped_via_protocol() -> None:
    class WholeFileChunker:
        def split(self, source: io.BufferedIOBase | io.BytesIO) -> list[Chunk]:
            return [Chunk(0, source.read())]

        def join(self, chunks: list[Chunk]) -> list[bytes]:
            return [c.data for c in chunks]

    def roundtrip(chunker: Chunker, data: bytes) -> bytes:
        return b"".join(chunker.join(list(chunker.split(io.BytesIO(data)))))

    assert roundtrip(FixedSizeChunker(3), b"hello") == b"hello"
    assert roundtrip(WholeFileChunker(), b"hello") == b"hello"  # type: ignore[arg-type]
