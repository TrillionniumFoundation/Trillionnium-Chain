"""Lossless experimental frames for fixed-coordinate QR readouts, off chain."""
import math
import struct

D, V = 49, 10
FULL = struct.Struct("<8sIIII32sd")
PACK = struct.Struct("<8sIIII32sdI")
PAIR = struct.Struct("<qq")
U64 = struct.Struct("<Q")
I64 = struct.Struct("<q")
LIMIT = 1 << 20  # Local study bound on a decoded row table
SIGN = 1 << 63
RAW_TAG, PACK_TAG = b"TRIALQR1", b"STUDYQR2"


def size(n, runs, packed):
    if type(n) is not int or type(runs) is not int or not 1 <= runs <= n <= LIMIT:
        raise ValueError("expected 1 <= runs <= rows <= local study bound")
    m = min(n, D)
    if not packed:
        return FULL.size + 8 * (n + m * (D + V))
    lower = m * (m - 1) // 2
    return (PACK.size + min(8 * n, 16 * runs) + (lower + 7) // 8
            + 8 * (m * (D + V) - lower))


def _dimensions(buf, tag):
    if not isinstance(buf, bytes) or len(buf) < (PACK.size if tag == PACK_TAG else FULL.size):
        raise ValueError("missing frame header")
    code, n, m, d, v, key, residual = FULL.unpack_from(buf)
    if code != tag or not 1 <= n <= LIMIT or (m, d, v) != (min(n, D), D, V):
        raise ValueError("frame tag or dimensions")
    if not math.isfinite(residual) or residual < 0:
        raise ValueError("invalid residual")
    return n, m


def _ranges(ids):
    start = prev = ids[0]
    if start < 0:
        raise ValueError("negative row ID")
    for cur in ids[1:]:
        if cur <= prev:
            raise ValueError("row IDs must increase strictly")
        if cur != prev + 1:
            yield start, prev - start + 1
            start = cur
        prev = cur
    yield start, prev - start + 1


def pack(raw):
    """Validate the frame and retain the exact bits of both signs of zero."""
    n, m = _dimensions(raw, RAW_TAG)
    if len(raw) != size(n, 1, False):
        raise ValueError("wrong full frame length")
    start = FULL.size
    end = start + 8 * n
    ids = [i for i, in I64.iter_unpack(raw[start:end])]
    spans = list(_ranges(ids))
    if 2 * len(spans) < n:
        count = len(spans)
        table = b"".join(PAIR.pack(*p) for p in spans)
    else:
        count, table = 0, raw[start:end]
    if any(not math.isfinite(x) for x, in struct.iter_unpack("<d", raw[end:])):
        raise ValueError("nonfinite matrix")
    flags = bytearray((m * (m - 1) // 2 + 7) // 8)
    body = bytearray()
    k = 0
    for i in range(m):
        for j in range(i):
            word, = U64.unpack_from(raw, end + 8 * j)
            if word not in (0, SIGN):
                raise ValueError("expected upper trapezoidal R")
            if word:
                flags[k // 8] |= 1 << (k % 8)
            k += 1
        body.extend(raw[end + 8 * i:end + 8 * D])
        end += 8 * D
    return PACK_TAG + raw[8:start] + struct.pack("<I", count) + table + flags + body + raw[end:]


def unpack(buf):
    """Return the exact full frame. This function does not certify a QR fit."""
    n, m = _dimensions(buf, PACK_TAG)
    count = PACK.unpack_from(buf)[-1]
    words = 2 * count if count else n
    zeros = m * (m - 1) // 2
    width = (zeros + 7) // 8
    end = PACK.size + words * 8
    if ((count and words >= n)
            or len(buf) != end + width + 8 * (m * (D + V) - zeros)):
        raise ValueError("wrong packed length or span count")
    raw = bytearray(RAW_TAG + buf[8:FULL.size])
    if count:
        remaining = n
        last = -2
        for start, length in PAIR.iter_unpack(buf[PACK.size:end]):
            if not (start > last + 1 and 1 <= length <= remaining and start + length <= SIGN):
                raise ValueError("inconsistent row spans")
            raw.extend(struct.pack(f"<{length}q", *range(start, start + length)))
            remaining -= length
            last = start + length - 1
        if remaining:
            raise ValueError("incomplete row table")
    else:
        raw.extend(buf[PACK.size:end])
    flags = buf[end:end + width]
    end += width
    k = 0
    for i in range(m):
        for _ in range(i):
            raw.extend(U64.pack(SIGN if flags[k // 8] & (1 << (k % 8)) else 0))
            k += 1
        stop = end + 8 * (D - i)
        raw.extend(buf[end:stop])
        end = stop
    raw.extend(buf[end:])
    decoded = bytes(raw)
    if pack(decoded) != buf:
        raise ValueError("noncanonical packed frame")
    return decoded
