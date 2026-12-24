"""Ordinary live-buffer comparisons for the original borrowed parser limits.

These additional inputs address the private HIA buffer bridge, independently
of next_task_id's separate 4096-byte file admission. Expected semantics come
only from the freshly built original WorkerState derive.
"""
from pathlib import Path
import json

from hia.platform.worker_journal_next_task.observe import (
    Calls, core_result, diagnostic_result, require, save, sha,
)


def cases():
    large = (1 << 20) + 257
    return [
        ("ignored-array-depth-10000",
         b'{"x":' + b'[' * 10000 + b'0' + b']' * 10000 + b',"last_task_id":7}'),
        ("ignored-object-depth-3000-surrogate",
         b'{"x":' + b'{"k":' * 3000 + b'"\\ud800"' + b'}' * 3000 + b',"last_task_id":7}'),
        ("ignored-invalid-utf8-string-over-mib",
         b'{"x":"' + b'\xff' * large + b'","last_task_id":7}'),
        ("ignored-unbounded-exponent-over-mib",
         b'{"x":1e' + b'9' * large + b',"last_task_id":7}'),
        ("leading-whitespace-over-mib", b' ' * large + b'[9]'),
        ("strict-string-escape-before-invalid-utf8-over-mib",
         b'{"last_task_id":"' + b'\xff' * large + b'\\q"}'),
    ]


def compare(original_artifact, native_artifact, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    original = Calls("original", original_artifact)
    native = Calls("native", native_artifact)
    names = []
    with (directory / "rows.jsonl").open("w", buffering=1) as output:
        for name, raw in cases():
            a, b = original.call(raw, parse=True), native.call(raw, parse=True)
            diagnostic = original.observe_diagnostic(raw)
            expected = diagnostic_result(diagnostic["value"])
            actual = core_result(b)
            same = (a["status"], a["words"][:6]) == (b["status"], b["words"][:6])
            same = same and all(actual[key] == value for key, value in expected.items())
            row = {"name": name, "input_hex": raw.hex(), "original": a, "native": b,
                   "diagnostic": diagnostic, "matched": same}
            output.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
            require(same, "Original borrowed-span or IgnoredAny behavior differs: " + name)
            names.append(name)
    original.finish()
    native.finish()
    proof = {"schema": "trnm.worker-state-hia-boundaries.v1", "status": "PASS",
             "cases": len(names), "names": names,
             "rows_sha256": sha((directory / "rows.jsonl").read_bytes()),
             "original": original.runtime, "native": native.runtime,
             "over_one_mib_calls": 4, "deepest_ignored_array": 10000,
             "deepest_ignored_object": 3000, "ordinary_live_disjoint_buffers": True,
             "fault_injection": False, "illegal_memory_write_probe": False,
             "independent_dynamic_loader_gate_closed": False, "production_activation": False}
    save(directory / "report.json", proof)
    return proof
