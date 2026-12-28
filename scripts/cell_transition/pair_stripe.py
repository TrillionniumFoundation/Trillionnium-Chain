"""Local two-out-of-three byte stripes over one immutable byte stream.

Callers provide the approved content order, offsets, read function and checks.
There is no networking, authorization or hashing in this helper.
"""
from bisect import bisect_right


def _xor(a, b):
    if len(a) != len(b):
        raise ValueError("equal stripe lengths required")
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(len(a), "little")


def encode(data):
    """Even positions, odd positions, and XOR. The final odd byte can be virtual."""
    x, y = data[::2], data[1::2]
    return x, y, _xor(x, y.ljust(len(x), b"\0"))


def plan(size, start, stop, missing):
    """Return one half-open range per domain. Empty ranges do not cause reads."""
    if not 0 <= start <= stop <= size or missing not in (0, 1, 2):
        raise ValueError("expected a valid range and one omitted domain")
    if start == stop:
        return ((0, 0),) * 3
    xl, xh = (start+1)//2, (stop+1)//2
    yl, yh = start//2, stop//2
    if missing == 0:
        return (0, 0), (yl, min(xh, size//2)), (xl, xh)
    if missing == 1:
        return (yl, xh), (0, 0), (yl, yh)
    return (xl, xh), (yl, yh), (0, 0)


def collect(requests, fetch):
    """Read overlapping or adjacent ranges once per domain and restore input order.

    Each request is (domain, start, stop). fetch(domain, start, length)
    must return exactly length bytes.
    """
    requests = list(requests)
    result = [b""] * len(requests)
    for d in range(3):
        ranges = sorted((a,b,i) for i,(k,a,b) in enumerate(requests) if k == d and b > a)
        starts, ends = [], []
        for a,b,_ in ranges:
            if not starts or ends[-1] < a:
                starts.append(a)
                ends.append(b)
            else:
                ends[-1] = max(ends[-1], b)
        values = []
        for a,b in zip(starts, ends):
            data = fetch(d, a, b-a)
            if len(data) != b-a:
                raise ValueError("incomplete extent")
            values.append(data)
        for a,b,i in ranges:
            j = bisect_right(starts, a) - 1
            result[i] = values[j][a-starts[j]:b-starts[j]]
    return result


def restore(size, spans, missing, fetch):
    """Restore requested half-open spans from the two surviving domains."""
    spans = list(spans)
    lookups = [plan(size, a, b, missing) for a,b in spans]
    parts = collect(((d, a, b) for items in lookups for d,(a,b) in enumerate(items)), fetch)
    result = []
    for i,(a,b) in enumerate(spans):
        x, y, z = parts[3*i:3*i+3]
        if a == b:
            result.append(b"")
            continue
        if missing == 0:
            x = _xor(z, y[a%2:].ljust(len(z), b"\0"))
            y = y[:b//2-a//2]
        elif missing == 1:
            y = _xor(z, x[:len(z)])
            x = x[a%2:]
        data = bytearray(b-a)
        data[a%2::2] = x
        data[1-a%2::2] = y
        result.append(bytes(data))
    return result
