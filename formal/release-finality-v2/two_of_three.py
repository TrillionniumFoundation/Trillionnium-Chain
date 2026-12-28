"""Offline 2-of-3 XOR stripes for one content object with an independent SHA-256 pin."""
from hashlib import sha256


def _require(c, reason):
    if not c:
        raise ValueError(reason)


def _other(a, b):
    return bytes(x ^ y for x, y in zip(a, b, strict=True))


def encode(body):
    """Return left, right and parity. The final right byte is zero padding for odd lengths."""
    _require(type(body) is bytes and body, "nonempty bytes")
    width = (len(body)+1)//2
    a = body[:width]
    b = body[width:] + bytes(len(body)%2)
    return a, b, _other(a, b)


def rebuild(pair, size, expected):
    """Reconstruct and check a complete object from two indexed parts. Indices are 0, 1, 2."""
    _require(type(size) is int and size > 0, "positive original length")
    parts = {}
    for index, data in pair:
        _require(type(index) is int and index in (0, 1, 2) and index not in parts, "stripe identity")
        _require(type(data) is bytes and len(data) == (size+1)//2, "stripe bytes")
        parts[index] = data
    _require(len(parts) == 2, "exactly two distinct parts")
    if 0 not in parts:
        parts[0] = _other(parts[1], parts[2])
    if 1 not in parts:
        parts[1] = _other(parts[0], parts[2])
    if size % 2:
        _require(parts[1][-1] == 0, "right padding")
    body = (parts[0] + parts[1])[:size]
    _require(sha256(body).hexdigest() == expected, "original content")
    return body
