"""Wire-format codec: length-prefixed framing with CRC32 and batch packing.

Wire format, one frame::

    [ 4-byte big-endian unsigned length N ][ N payload bytes ][ 4-byte big-endian CRC32 of payload ]

CRC32 is the standard zlib CRC32 masked to 32 bits. The header is 8 bytes
total (4-byte length + 4-byte CRC trailer); the length counts the payload
only.

Standard library only.
"""

import struct
import zlib

__all__ = ["encode_frame", "decode_frames", "split_batch"]

# Maximum payload size in bytes: 16 MiB. Payloads of exactly this size are
# legal; larger ones are rejected.
MAX_PAYLOAD_BYTES = 16 * 1024 * 1024

_HEADER_STRUCT = struct.Struct(">I")  # big-endian unsigned 32-bit
_HEADER_SIZE = _HEADER_STRUCT.size    # 4
_TRAILER_SIZE = 4                     # CRC32, big-endian unsigned 32-bit
_FRAME_OVERHEAD = _HEADER_SIZE + _TRAILER_SIZE  # 8 bytes per frame


def _crc32(data) -> int:
    """Standard zlib CRC32 masked to 32 bits."""
    return zlib.crc32(data) & 0xFFFFFFFF


def encode_frame(payload) -> bytes:
    """Encode *payload* into a single wire frame.

    Parameters
    ----------
    payload : bytes or bytearray
        The payload to frame. Empty payloads are legal.

    Returns
    -------
    bytes
        ``[4-byte BE length][payload][4-byte BE CRC32 of payload]``.

    Raises
    ------
    ValueError
        If *payload* is not ``bytes``/``bytearray``, or its length exceeds
        16 MiB (16 * 1024 * 1024).
    """
    if not isinstance(payload, (bytes, bytearray)):
        raise ValueError(
            "payload must be bytes or bytearray, got %s"
            % type(payload).__name__
        )
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError(
            "payload too large: %d bytes exceeds maximum of %d bytes"
            % (len(payload), MAX_PAYLOAD_BYTES)
        )
    body = bytes(payload)
    return (
        _HEADER_STRUCT.pack(len(body))
        + body
        + _HEADER_STRUCT.pack(_crc32(body))
    )


def decode_frames(buf):
    """Decode as many complete frames from *buf* as possible.

    Parameters
    ----------
    buf : bytes or bytearray
        The buffer to parse.

    Returns
    -------
    tuple[list[bytes], bytes]
        A 2-tuple ``(payloads, leftover)`` where *payloads* is the ordered
        list of complete decoded payloads and *leftover* is the trailing
        bytes that do not yet form a complete frame. A buffer shorter than
        one full frame is not an error; it is returned entirely as leftover.

    Raises
    ------
    ValueError
        If *buf* is not ``bytes``/``bytearray``, if a frame declares a
        payload length exceeding 16 MiB, or if a complete frame's CRC32
        does not match its payload.
    """
    if not isinstance(buf, (bytes, bytearray)):
        raise ValueError(
            "buf must be bytes or bytearray, got %s" % type(buf).__name__
        )
    data = bytes(buf)
    payloads = []
    pos = 0
    n = len(data)
    while True:
        if n - pos < _HEADER_SIZE:
            break  # not even a length header yet
        (length,) = _HEADER_STRUCT.unpack_from(data, pos)
        if length > MAX_PAYLOAD_BYTES:
            raise ValueError(
                "declared payload length %d exceeds maximum of %d bytes"
                % (length, MAX_PAYLOAD_BYTES)
            )
        frame_end = pos + _HEADER_SIZE + length + _TRAILER_SIZE
        if n < frame_end:
            break  # incomplete frame: everything remaining is leftover
        payload = data[pos + _HEADER_SIZE : pos + _HEADER_SIZE + length]
        (crc,) = _HEADER_STRUCT.unpack_from(data, pos + _HEADER_SIZE + length)
        if crc != _crc32(payload):
            raise ValueError(
                "CRC32 mismatch at offset %d: frame declares 0x%08x, "
                "computed 0x%08x" % (pos, crc, _crc32(payload))
            )
        payloads.append(payload)
        pos = frame_end
    return payloads, data[pos:]


def split_batch(payloads, max_bytes):
    """Greedily pack *payloads* into batches whose encoded size fits *max_bytes*.

    The encoded size of a batch is ``sum(8 + len(p) for p in batch)`` — the
    per-frame overhead (4-byte length + 4-byte CRC) plus payload bytes.
    Payloads are packed in order, never reordered or dropped.

    Parameters
    ----------
    payloads : iterable of bytes-like
        The payloads to pack. Order is preserved.
    max_bytes : int
        Maximum encoded size allowed per batch. Must be a positive ``int``;
        ``bool`` does not count as an ``int`` here.

    Returns
    -------
    list[list[bytes]]
        The batches, in order. ``split_batch([], max_bytes)`` returns ``[]``.

    Raises
    ------
    ValueError
        If *max_bytes* is not a positive ``int``, or if any single payload's
        encoded size (``8 + len(p)``) exceeds *max_bytes*.
    """
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int):
        raise ValueError(
            "max_bytes must be a positive int, got %s"
            % type(max_bytes).__name__
        )
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive, got %d" % max_bytes)

    batches = []
    current = None
    current_size = 0
    for payload in payloads:
        encoded_size = _FRAME_OVERHEAD + len(payload)
        if encoded_size > max_bytes:
            raise ValueError(
                "single payload encoded size %d exceeds max_bytes %d"
                % (encoded_size, max_bytes)
            )
        if current is None or current_size + encoded_size > max_bytes:
            current = []
            batches.append(current)
            current_size = 0
        current.append(payload)
        current_size += encoded_size
    return batches
