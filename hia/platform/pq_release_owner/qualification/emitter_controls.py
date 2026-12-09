"""Ordinary native emitter ABI observations, including atomic refusal."""
from pathlib import Path
import ctypes as C
import fcntl
import hashlib
import json
import os

def run(build, output):
    build, out = Path(build), Path(output)
    out.mkdir(mode=0o700)
    raw = (build / "release-owned-emitter.so").read_bytes()
    descriptor = os.memfd_create("release-emitter-controls", os.MFD_ALLOW_SEALING)
    try:
        at = 0
        while at < len(raw):
            count = os.write(descriptor, raw[at:])
            assert count > 0
            at += count
        fcntl.fcntl(descriptor, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        library = C.CDLL("/proc/self/fd/" + str(descriptor))
    finally:
        os.close(descriptor)
    function = library.f0
    function.argtypes = [C.c_void_p, C.c_uint64] * 3
    function.restype = C.c_uint64
    expected = (build / "release-owned.o").read_bytes()
    needed = len(expected) + 8
    rows = []
    for name, incoming, capacity, code in (
        ("empty", b"", needed, 100), ("short", b"RLSOWN0", needed, 100),
        ("long", b"RLSOWN011", needed, 100), ("wrong-magic", b"RLSOWN00", needed, 100),
        ("invalid-before-capacity", b"wrong", 0, 100),
        ("no-output", b"RLSOWN01", 0, 101), ("prefix-only", b"RLSOWN01", 8, 101),
        ("one-byte-short", b"RLSOWN01", needed - 1, 101),
        ("exact", b"RLSOWN01", needed, 0), ("spare-tail", b"RLSOWN01", needed + 16, 0),
    ):
        request = C.create_string_buffer(incoming, max(len(incoming), 1))
        output_buffer = C.create_string_buffer(b"\xa5" * (needed + 16))
        work = C.create_string_buffer(b"\x5a" * 64)
        before_output, before_work, before_request = bytes(output_buffer), bytes(work), bytes(request)
        actual = function(request, len(incoming), output_buffer, capacity, work, 64)
        assert actual == code and bytes(work) == before_work and bytes(request) == before_request
        after = bytes(output_buffer)
        if code:
            assert after == before_output
        else:
            assert int.from_bytes(after[:8], "little") == len(expected)
            assert after[8:needed] == expected and after[needed:] == before_output[needed:]
        for label, data in (("input", before_request), ("output-before", before_output),
                            ("output-after", after), ("work-after", bytes(work))):
            (out / (name + "." + label + ".raw")).write_bytes(data)
        rows.append({"name": name, "status": actual, "atomic_refusal_or_exact_output": True})
    report = {"status": "PASS", "controls": 10, "rows": rows,
              "emitter_sha256": hashlib.sha256(raw).hexdigest()}
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report
