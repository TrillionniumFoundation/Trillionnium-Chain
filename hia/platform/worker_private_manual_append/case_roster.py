"""Source-owned ordinary evidence rosters shared by qualification and readback."""
import struct


def policy_cases():
    rows = []
    def state(operation, fields=None):
        raw = bytearray(96)
        struct.pack_into("<Q", raw, 0, operation)
        for at, value in (fields or {}).items():
            struct.pack_into("<Q", raw, at, value)
        return bytes(raw)
    def check(name, line, request, expected):
        rows.append({"name": name, "line": line.hex(), "state": request.hex(),
                     "expected": expected})
    samples = [b"", b"not-json", b"\x00", b"a\rb", b"\n", b"\r\n",
               "中文\u0085\u2028\u2029\U0010ffff".encode(), b"\xed\xa0\x80",
               b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80", b"\xe2\x82", b"\xc0\x80",
               b"\xe0\xa0\x80", b"\xed\x9f\xbf", b"\xf0\x90\x80\x80", bytes(range(128))]
    for index, line in enumerate(samples):
        try:
            text = line.decode("utf8")
            expected = int("\n" in text or "\r" in text)
        except UnicodeDecodeError:
            expected = 101
        check("line-" + str(index), line, state(0), expected)
    private = {8: 17, 16: 0o100600, 24: 1, 32: 17}
    for name, changed, expected in (
        ("valid", {}, 0), ("other-permissions", {16: 0o100601}, 2),
        ("not-writable", {16: 0o100400}, 2), ("not-regular", {16: 0o040600}, 2),
        ("hard-link", {24: 2}, 2), ("wrong-owner", {32: 18}, 2)):
        check("privacy-" + name, b"", state(1, {**private, **changed}), expected)
    for initial, expected in ((0, 0), (67108863, 256), (67108864, 4), ((1 << 64) - 1, 4)):
        check("capacity-" + str(initial), b"", state(2, {40: initial}), expected)
    for byte in (0, 10, 13, 255):
        check("tail-" + str(byte), b"", state(3, {80: byte}), 0 if byte == 10 else 5)
    for delta, expected in ((0, 0), (1, 6)):
        check("full-u64-inode-" + str(delta), b"", state(4, {
            48: (1 << 64) - 1, 56: (1 << 63) + 3,
            64: (1 << 64) - 1, 72: (1 << 63) + 3 + delta}), expected)
    check("unknown-operation", b"", state(99), 101)
    return rows


def consumer_codes():
    from . import cases
    return [cases.domain(1), 0, 0, cases.domain(5), 0, cases.domain(2), 0, cases.domain(4), 0,
                cases.rustix(40), 0, cases.rustix(22), 0]
