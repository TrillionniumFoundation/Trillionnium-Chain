"""Ordinary native emitter ABI observations, including atomic refusal."""
from pathlib import Path
import ctypes as C
import hashlib
import json
from hia.platform.pq_release_transition.qualification.api import load_image

def run(build, output):
    build, out = Path(build), Path(output)
    out.mkdir(mode=0o700)
    raw = (build / "transition-emitter.so").read_bytes()
    library = load_image(raw, "release-transition-emitter-controls")
    function = library.f0
    function.argtypes = [C.c_void_p, C.c_uint64] * 3
    function.restype = C.c_uint64
    expected = (build / "transition-owned.o").read_bytes()
    needed = len(expected) + 8
    rows = []
    for name, incoming, capacity, code in (
        ("empty", b"", needed, 100), ("short", b"RLSTRN0", needed, 100),
        ("long", b"RLSTRN011", needed, 100), ("wrong-magic", b"RLSTRN00", needed, 100),
        ("invalid-before-capacity", b"wrong", 0, 100),
        ("no-output", b"RLSTRN01", 0, 101), ("prefix-only", b"RLSTRN01", 8, 101),
        ("one-byte-short", b"RLSTRN01", needed - 1, 101),
        ("exact", b"RLSTRN01", needed, 0), ("spare-tail", b"RLSTRN01", needed + 16, 0),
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
