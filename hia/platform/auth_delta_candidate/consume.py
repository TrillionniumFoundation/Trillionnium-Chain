"""Execute the exact packaged Auth pair on a fixed, offline synthetic input."""
from contextlib import ExitStack
import ctypes as c
import fcntl
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

from .build import PARTS, STOCKS, binding, build, image_name, need, read

ROWS = (
    (b"a", None, b"1", b'["a",null,[49]]'),
    (b"b", b"2", None, b'["b",[50],null]'),
    (b"c", b"", b"3", b'["c",[],[51]]'),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pon_hash(tag, *parts):
    payload = b"TRNM-PON1\0" + struct.pack("<H", len(tag)) + tag
    return hashlib.sha256(payload + b"".join(struct.pack("<I", len(p)) + p for p in parts)).digest()


def sealed_entry(stack, raw, spec):
    size, want = spec["bytes"], spec["sha256"]
    need((len(raw), digest(raw)) == (size, want), "wrong captured image")
    fd = os.memfd_create("trnm-fixed-auth-image", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    stack.callback(os.close, fd)
    offset = 0
    while offset < size:
        n = os.write(fd, raw[offset:])
        need(0 < n <= size - offset, "short image capture")
        offset += n
    # Linux UAPI values; some Python builds omit the fcntl aliases.
    seals = 0x0f  # SEAL | SHRINK | GROW | WRITE
    fcntl.fcntl(fd, 1033, seals)  # F_ADD_SEALS
    need(fcntl.fcntl(fd, 1034) == seals, "incorrect image seals")  # F_GET_SEALS
    need(os.fstat(fd).st_size == size and os.pread(fd, size, 0) == raw,
         "sealed image does not match captured bytes")
    lib = c.CDLL(f"/proc/self/fd/{fd}", mode=os.RTLD_LOCAL | os.RTLD_NOW)
    entry = lib.f0
    entry.argtypes = [c.POINTER(c.c_uint8), c.c_uint64] * 3
    entry.restype = c.c_uint64
    return entry


def buffer(raw):
    return (c.c_uint8 * len(raw)).from_buffer_copy(raw)


def invoke(entry, raw, out, scratch):
    source = buffer(raw)
    status = entry(source, len(source), out, len(out), scratch, len(scratch))
    need(bytes(source) == raw, "native changed read loan")
    return status


def exercise(adf, dtr2):
    leaf = b"native-authenticated-deltas-v1-leaf"
    node = b"native-authenticated-deltas-v1-node"
    leaves = [pon_hash(leaf, struct.pack("<Q", i), row[-1]) for i, row in enumerate(ROWS)]
    expected_root = pon_hash(node, pon_hash(node, leaves[0], leaves[1]),
                             pon_hash(node, leaves[2], leaves[2]))
    work_tail = b"\x7d" * 4
    work = buffer(bytes(2064) + work_tail)

    def frontier(raw, payload=b""):
        initial = b"\xa5" * 36
        out = buffer(initial)
        need(invoke(adf, raw, out, work) == 0, "unexpected ADF status")
        need(bytes(out) == payload + initial[len(payload):] and bytes(work[2064:]) == work_tail,
             "unexpected ADF bytes or canary")

    frontier(b"\x00")
    for key, before, after, expected in ROWS:
        length = lambda value: 0xffffffff if value is None else len(value)
        frame = struct.pack("<4sIIII", b"ABR1", 1, len(key), length(before), length(after))
        frame += key + (before or b"") + (after or b"")
        initial = b"\xa5" * 33740
        scratch_bytes = b"\x7d" * 17
        out, scratch = buffer(initial), buffer(scratch_bytes)
        n = invoke(dtr2, frame, out, scratch)
        need(n == len(expected) and bytes(out) == expected + initial[len(expected):]
             and bytes(scratch) == scratch_bytes, "unexpected DTR2 bytes or canary")
        frontier(b"\x01" + bytes(out[:n]))
    frontier(b"\x02", expected_root)
    return expected_root.hex()


def main():
    need(len(sys.argv) == 1, "this standalone executable accepts no arguments")
    pin = binding()
    with tempfile.TemporaryDirectory(prefix="trnm-fixed-auth-", dir="/tmp") as root, ExitStack() as stack:
        directory = Path(root) / "pair"
        receipt = build(directory)  # Builds and independently verifies exact tree, ELF and manifest.
        entries = {}
        for stock in STOCKS:
            for piece in PARTS:
                name = image_name(piece, stock)
                spec = pin["pieces"][piece][stock]
                need(receipt["images"][name] == spec, "unexpected packaged image")
                entries[piece, stock] = sealed_entry(stack, read(directory / name, spec["bytes"]), spec)
        results = {stock: exercise(entries["adf", stock], entries["dtr2", stock]) for stock in STOCKS}
    print(json.dumps({"schema": "trnm.fixed-auth-standalone.v1", "build": receipt,
                      "standalone_roots": results, "sqlite_executed": False,
                      "node_integration": False, "production": False}, sort_keys=True))


if __name__ == "__main__":
    main()
