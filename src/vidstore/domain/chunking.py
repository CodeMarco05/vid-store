"""Split a binary stream into fixed-size chunks and join them again.

Standalone and interchangeable: depends only on the standard library. Callers use the
``Chunker`` protocol, so another splitting strategy can replace ``FixedSizeChunker``
without changing them. Spec: docs/specs/01-chunking-und-framing.md
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import BinaryIO, Protocol

from vidstore.domain.errors import ChunkSequenceError, InvalidParameterError


@dataclass(frozen=True)
class Chunk:
    """One piece of the input. ``index`` counts from 0."""

    index: int
    data: bytes


class Chunker(Protocol):
    """Strategy for turning a stream into chunks and back."""

    def split(self, source: BinaryIO) -> Iterable[Chunk]: ...

    def join(self, chunks: Iterable[Chunk]) -> Iterable[bytes]: ...


def _check_chunk_size(chunk_size: int) -> None:
    if chunk_size < 1:
        raise InvalidParameterError(f"chunk size must be at least 1, got {chunk_size}")


def chunk_count(file_size: int, chunk_size: int) -> int:
    """Number of chunks needed for ``file_size`` bytes (0 for an empty file)."""
    _check_chunk_size(chunk_size)
    if file_size < 0:
        raise InvalidParameterError(f"file size must not be negative, got {file_size}")
    return -(-file_size // chunk_size)


class FixedSizeChunker:
    """All chunks have ``chunk_size`` bytes except the last (1..chunk_size)."""

    def __init__(self, chunk_size: int) -> None:
        _check_chunk_size(chunk_size)
        self.chunk_size = chunk_size

    def split(self, source: BinaryIO) -> Iterator[Chunk]:
        """Read lazily: only one chunk is held in memory at a time."""
        index = 0
        while data := self._read_full(source):
            yield Chunk(index, data)
            index += 1

    def join(self, chunks: Iterable[Chunk]) -> Iterator[bytes]:
        """Yield the data again, rejecting gaps, duplicates, wrong order and bad sizes."""
        previous_was_short = False
        for expected, chunk in enumerate(chunks):
            if chunk.index != expected:
                raise ChunkSequenceError(f"expected chunk {expected}, got chunk {chunk.index}")
            if previous_was_short:
                raise ChunkSequenceError(
                    f"chunk {expected - 1} is shorter than {self.chunk_size} bytes but not last"
                )
            if not 1 <= len(chunk.data) <= self.chunk_size:
                raise ChunkSequenceError(
                    f"chunk {chunk.index} has {len(chunk.data)} bytes, "
                    f"expected 1 to {self.chunk_size}"
                )
            previous_was_short = len(chunk.data) < self.chunk_size
            yield chunk.data

    def _read_full(self, source: BinaryIO) -> bytes:
        """Read up to ``chunk_size`` bytes, tolerating short reads before the end."""
        parts: list[bytes] = []
        missing = self.chunk_size
        while missing:
            part = source.read(missing)
            if not part:
                break
            parts.append(part)
            missing -= len(part)
        return b"".join(parts)
