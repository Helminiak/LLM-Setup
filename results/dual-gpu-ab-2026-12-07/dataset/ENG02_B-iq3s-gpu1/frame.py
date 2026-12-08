"""Wire-format codec: framing, CRC32, batch packing.

Frame layout:

    [4-byte big-endian unsigned length N][N payload bytes][4-byte big-endian CRC32 of payload]

CRC32 is the standard zlib CRC32 masked to 32 bits. The length field counts
payload bytes only; the 4-byte length header and 4-byte CRC trailer are not
included in N. The total frame overhead is 8 bytes.
"""

import struct
import zlib

#: Maximum allowed payload size, in bytes (16 MiB).
MAX_PAYLOAD = 16 * 1024 * 1024


def encode_frame(payload):
    """Encode one frame from ``payload`` (``bytes`` or ``bytearray``).

    Returns ``struct.pack(">I", len(payload)) + payload + crc32(payload)``.
    Raises ``ValueError`` for non-bytes/bytearray input or payloads larger
    than 16 MiB. An empty payload is legal and produces an 8-byte frame.
    """
    if not isinstance(payload, (bytes, bytearray)):
        raise ValueError("payload must be bytes or bytearray")
    data = bytes(payload)
    n = len(data)
    if n > MAX_PAYLOAD:
        raise ValueError("payload exceeds 16 MiB (%d bytes)" % MAX_PAYLOAD)
    crc = zlib.crc32(data) & 0xFFFFFFFF
    return struct.pack(">I", n) + data + struct.pack(">I", crc)


def decode_frames(buf):
    """Decode all complete frames from ``buf`` (``bytes`` or ``bytearray``).

    Returns ``(payloads, leftover)`` where ``payloads`` is the list of
    complete frame payloads in order and ``leftover`` is the trailing bytes
    that do not form a complete frame. A buffer shorter than a full frame is
    not an error.

    Raises ``ValueError`` if ``buf`` is not bytes/bytearray, if a declared
    length exceeds 16 MiB, or if a complete frame's CRC32 does not match
    its payload.
    """
    if not isinstance(buf, (bytes, bytearray)):
        raise ValueError("buf must be bytes or bytearray")
    data = bytes(buf)
    payloads = []
    pos = 0
    total = len(data)
    while total - pos >= 4:
        declared = struct.unpack(">I", data[pos:pos + 4])[0]
        if declared > MAX_PAYLOAD:
            raise ValueError(
                "declared frame length %d exceeds 16 MiB (%d bytes)"
                % (declared, MAX_PAYLOAD)
            )
        end = pos + 4 + declared
        if total < end + 4:
            # Incomplete frame (payload and/or CRC trailer missing): leftover.
            break
        payload = data[pos + 4:end]
        crc = struct.unpack(">I", data[end:end + 4])[0]
        if (zlib.crc32(payload) & 0xFFFFFFFF) != crc:
            raise ValueError("CRC mismatch in frame at offset %d" % pos)
        payloads.append(payload)
        pos = end + 4
    return payloads, data[pos:]


def split_batch(payloads, max_bytes):
    """Greedily pack ``payloads`` into batches of encoded size <= ``max_bytes``.

    The encoded size of a batch is ``sum(8 + len(p))`` over its payloads.
    Order is preserved; nothing is reordered or dropped.

    Raises ``ValueError`` if ``max_bytes`` is not a positive ``int`` (``bool``
    does not count as an ``int``), or if any single payload's encoded size
    (``8 + len(p)``) exceeds ``max_bytes``. ``split_batch([], max_bytes)``
    returns ``[]``.
    """
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int):
        raise ValueError("max_bytes must be a positive int")
    if max_bytes <= 0:
        raise ValueError("max_bytes must be a positive int")
    batches = []
    current = []
    current_size = 0
    for p in payloads:
        size = 8 + len(p)
        if size > max_bytes:
            raise ValueError(
                "payload encoded size %d exceeds max_bytes %d" % (size, max_bytes)
            )
        if current and current_size + size > max_bytes:
            batches.append(current)
            current = []
            current_size = 0
        current.append(bytes(p))
        current_size += size
    if current:
        batches.append(current)
    return batches