"""Expected errors. Only the cli layer turns these into user messages."""


class VidstoreError(Exception):
    """Base class for all expected vidstore errors."""


class InvalidParameterError(VidstoreError):
    """A parameter is outside its valid range."""


class ChunkSequenceError(VidstoreError):
    """Chunks are missing, duplicated, out of order or have the wrong size."""


class FrameError(VidstoreError):
    """A message block is damaged, truncated or not a vidstore message."""


class FecError(VidstoreError):
    """Error correction failed: damage exceeds what the code can repair, or bad length."""


class StreamError(VidstoreError):
    """A frame sequence is not a complete, intact vidstore stream (no header, gap, checksum)."""


class InputError(VidstoreError):
    """A path or file given by the user cannot be used (missing, exists, same file, ...)."""


class NotImplementedYetError(VidstoreError):
    """The requested part of the pipeline is not implemented yet."""


class VideoError(VidstoreError):
    """A video file cannot be written or read (not a video, no video stream, damaged)."""
