"""Forward error correction with Reed-Solomon codes over GF(2^8).

Standalone and interchangeable: callers use the ``ErrorCorrector`` protocol, so another
code (e.g. LDPC) can replace ``ReedSolomonCorrector``. ``reedsolo`` is imported only here.
Spec: docs/specs/02-fehlerkorrektur.md

Layout for ``D`` data bytes with ``nsym`` parity bytes per block (``k = 255 - nsym``):
``n = ceil(D / k)`` blocks, data spread evenly (sizes differ by at most 1, larger first),
each block gets ``nsym`` parity bytes, total ``T = D + n * nsym``. The blocks are
interleaved byte by byte, so a burst of damage hits many blocks a little instead of one
block a lot. ``T`` alone determines ``n = ceil(T / 255)`` and ``D``.
"""

from typing import Protocol

import reedsolo

from vidstore.domain.errors import FecError, InvalidParameterError

_BLOCK_MAX = 255
_NSYM_MIN = 2
_NSYM_MAX = 254


class ErrorCorrector(Protocol):
    """Strategy for protecting bytes against damage."""

    def encoded_size(self, data_size: int) -> int: ...

    def max_data_size(self, total_size: int) -> int: ...

    def encode(self, data: bytes) -> bytes: ...

    def decode(self, encoded: bytes) -> bytes: ...


class ReedSolomonCorrector:
    """Reed-Solomon blocks with ``nsym`` parity bytes each; corrects ``nsym // 2`` bytes/block."""

    def __init__(self, nsym: int = 32) -> None:
        if not _NSYM_MIN <= nsym <= _NSYM_MAX:
            raise InvalidParameterError(
                f"nsym must be between {_NSYM_MIN} and {_NSYM_MAX}, got {nsym}"
            )
        self.nsym = nsym
        self._data_per_block = _BLOCK_MAX - nsym
        self._codec = reedsolo.RSCodec(nsym)

    def encoded_size(self, data_size: int) -> int:
        """Bytes after encoding ``data_size`` data bytes."""
        if data_size < 0:
            raise InvalidParameterError(f"data size must not be negative, got {data_size}")
        return data_size + self._blocks_for_data(data_size) * self.nsym

    def max_data_size(self, total_size: int) -> int:
        """Largest data size whose encoding fits into ``total_size`` bytes."""
        if total_size <= self.nsym:
            raise InvalidParameterError(
                f"{total_size} bytes leave no room for data next to {self.nsym} parity bytes"
            )
        data = total_size - -(-total_size // _BLOCK_MAX) * self.nsym
        data = max(data, 1)
        while data > 1 and self.encoded_size(data) > total_size:
            data -= 1
        while self.encoded_size(data + 1) <= total_size:
            data += 1
        return data

    def encode(self, data: bytes) -> bytes:
        if not data:
            return b""
        blocks_count = self._blocks_for_data(len(data))
        base, extra = divmod(len(data), blocks_count)
        full_rows = base + self.nsym  # bytes every block has; the first `extra` have one more
        out = bytearray(len(data) + blocks_count * self.nsym)
        offset = 0
        for i in range(blocks_count):
            size = base + (1 if i < extra else 0)
            block = bytes(self._codec.encode(data[offset : offset + size]))
            offset += size
            out[i : blocks_count * full_rows : blocks_count] = block[:full_rows]
            if i < extra:
                out[blocks_count * full_rows + i] = block[full_rows]
        return bytes(out)

    def decode(self, encoded: bytes) -> bytes:
        """Repair and return the data. Raises ``FecError`` if a block is beyond repair."""
        total = len(encoded)
        if total == 0:
            return b""
        blocks_count = -(-total // _BLOCK_MAX)
        data_size = total - blocks_count * self.nsym
        if data_size < 1 or self.encoded_size(data_size) != total:
            raise FecError(
                f"encoded length {total} does not fit any block layout for nsym={self.nsym}"
            )
        base, extra = divmod(data_size, blocks_count)
        full_rows = base + self.nsym
        parts: list[bytes] = []
        for i in range(blocks_count):
            block = bytearray(encoded[i : blocks_count * full_rows : blocks_count])
            if i < extra:
                block.append(encoded[blocks_count * full_rows + i])
            try:
                repaired = bytes(self._codec.decode(bytes(block))[0])
            except reedsolo.ReedSolomonError:
                raise FecError(
                    f"block {i} of {blocks_count} has more than {self.nsym // 2} damaged bytes"
                ) from None
            parts.append(repaired)
        return b"".join(parts)

    def _blocks_for_data(self, data_size: int) -> int:
        return -(-data_size // self._data_per_block)
