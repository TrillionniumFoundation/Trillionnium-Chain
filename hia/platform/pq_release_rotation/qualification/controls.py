"""Ordinary ABI, complete refusal state, owned results and actual C callers."""
from pathlib import Path
import argparse
import concurrent.futures
import ctypes as C
import hashlib
import json
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_rotation.qualification.api import Api, Event, Result, Signature, View, buffer, data, signatures
from hia.platform.pq_release_rotation.qualification.session import Session
from hia.platform.pq_release_transition.qualification.api import metadata_wire


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def owned_state(owner):
    """Observation only, never a way to construct or inject native state."""
    inner = C.c_void_p.from_address(owner + 32).value
    initial = C.c_void_p.from_address(inner + 32).value
    root = C.c_void_p.from_address(initial + 32).value
    prepared = C.c_void_p.from_address(initial + 40).value
    root_size = C.c_uint64.from_address(root + 16).value
    assert 256 < root_size < 200000
    return (C.string_at(owner, 131136) + C.string_at(inner, 164352) + C.string_at(initial, 256)
            + C.string_at(root, root_size) + C.string_at(prepared, 3328))


def run(image, corpus, output):
    out = Path(output)
    out.mkdir()
    source = []
    with Path(corpus).open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["id"] == "complete-retired-key-history":
                break
            source.append(row)
    assert len(source) == 64
    by_id = {row["id"]: row for row in source}
    initial = by_id["functional-initial"]
    publication = by_id["before-role-move-release"]
    rotated = by_id["same-global-keys-may-move-roles"]
    api = Api(image)
    rows, stages = [], []
    def record(name, **details):
        rows.append({"name": name, "status": "PASS", **details})
    def command(name, argv):
        argv = list(map(str, argv))
        started = time.monotonic()
        with (out / (name + ".stdout.raw")).open("xb") as stdout, (out / (name + ".stderr.raw")).open("xb") as stderr:
            result = subprocess.run(argv, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=120)
        receipt = {"label": name, "argv": argv, "cwd": str(ROOT), "timeout_seconds": 120,
                   "returncode": result.returncode, "seconds": time.monotonic() - started,
                   "stdout": identity(out / (name + ".stdout.raw")), "stderr": identity(out / (name + ".stderr.raw"))}
        (out / (name + ".receipt.json")).write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
        stages.append(receipt)
        assert result.returncode == 0, (name, (out / (name + ".stderr.raw")).read_text())
    assert (C.sizeof(Event), C.sizeof(Signature), C.sizeof(Result), C.sizeof(View)) == (56, 48, 16, 16)
    assert api.r["drop"](None) == 0 and api.r["kind"](None) == 0
    record("ordinary-sysv-event-result-layout", event_bytes=56, signature_bytes=48, result_bytes=16, view_bytes=16)

    owner = api.bootstrap(bytes.fromhex(initial["root"]), bytes.fromhex(initial["pin"]), initial["at"])
    root = api.root(bytes.fromhex(rotated["root"]))
    meta = api.metadata(publication["metadata"])
    old, old_keep = signatures(rotated["old_signatures"])
    new, new_keep = signatures(rotated["new_signatures"])
    before = owned_state(owner)
    wrong = [
        api.r["rotate_root"](None, root, old, len(old), new, len(new), 20),
        api.r["rotate_root"](meta, root, old, len(old), new, len(new), 20),
        api.r["rotate_root"](owner, None, old, len(old), new, len(new), 20),
        api.r["rotate_root"](owner, meta, old, len(old), new, len(new), 20),
        api.r["rotate_root"](owner, root, None, len(old), new, len(new), 20),
        api.r["rotate_root"](owner, root, old, len(old), None, len(new), 20),
        api.r["accept"](meta, meta, None, 0, 20),
        api.r["check_current"](meta, 2, buffer(bytes(32)), buffer(bytes(32)), 20),
        api.r["recover_pinned"](None, buffer(bytes(32)), 10, None, 0, buffer(bytes(32))),
        api.r["recover_pinned"](root, buffer(bytes(32)), 10, None, 1, buffer(bytes(32))),
    ]
    assert all(value.status == 104 and not value.value for value in wrong)
    assert owned_state(owner) == before
    assert api.r["drop"](meta) == 104 and api.t["kind"](meta) == 2
    assert api.r["authority_root_generation"](meta) == 0
    assert not data(api.r["authority_checkpoint"](meta))
    assert not data(api.r["bytes"](owner))
    assert api.release["drop"](root) == 0
    api.drop(meta)
    api.drop_rotation(owner)
    record("argument-refusals-preserve-entire-owned-state", cases=10)
    record("wrong-live-handle-kind-is-not-consumed")

    session = Session(image, api.sha256)
    refusals = []
    rotation_observation = None
    refusal_dir = out / "refusal-state"
    refusal_dir.mkdir()
    try:
        for row in source:
            previous = owned_state(session.owner) if session.owner is not None else None
            observed = session.apply(row)
            if row.get("expected_error") is not None:
                after = owned_state(session.owner)
                assert previous == after and observed["result"]["error"] == row["expected_error"]
                prefix = str(len(refusals)).zfill(2)
                (refusal_dir / (prefix + ".before.raw")).write_bytes(previous)
                (refusal_dir / (prefix + ".after.raw")).write_bytes(after)
                refusals.append({"id": row["id"], "error": row["expected_error"],
                    "before": identity(refusal_dir / (prefix + ".before.raw")),
                    "after": identity(refusal_dir / (prefix + ".after.raw"))})
            if row["id"] == rotated["id"]:
                rotation_observation = observed
        assert len(refusals) == 48
    finally:
        session.close()
    (out / "refusals.json").write_text(json.dumps(refusals, sort_keys=True, indent=2) + "\n")
    record("all-functional-refusals-preserve-wrapper-inner-root-and-map", cases=48)

    root = api.root(bytes.fromhex(initial["root"]))
    empty_checkpoint = bytes.fromhex(publication["metadata"]["checkpoint"])
    events = (Event * 1)(Event(99, 10, None, None, 0, None, 0))
    malformed = api.r["recover_pinned"](root, buffer(bytes.fromhex(initial["pin"])), 10,
                                       events, 1, buffer(empty_checkpoint))
    assert malformed.status == 104 and not malformed.value
    meta = api.metadata(publication["metadata"])
    batch, keep = signatures(publication["signatures"])
    for second, count in ((C.cast(batch, C.c_void_p), 0), (None, 1)):
        events[0] = Event(2, 20, meta, C.cast(batch, C.c_void_p), len(batch), second, count)
        malformed = api.r["recover_pinned"](root, buffer(bytes.fromhex(initial["pin"])), 10,
                                           events, 1, buffer(empty_checkpoint))
        assert malformed.status == 104 and not malformed.value
    api.drop(meta)
    assert api.release["drop"](root) == 0
    bounded = api.own_rotation(api.r["recover_pinned"](None, None, 0, None, 8193, None), 255)
    assert api.r["error_code"](bounded) == 18
    text = api.own_rotation(api.r["error_display"](bounded), 3)
    api.drop_rotation(bounded)
    assert data(api.r["bytes"](text)) == b"PQ release rejected: HistoryFull"
    api.drop_rotation(text)
    record("typed-event-refusal-and-count-before-bootstrap", malformed_events=3, excessive_events=8193)
    record("error-text-outlives-its-owned-error")

    # Actual independent native owner operations; no shared mutable authority.
    def independent(index):
        local = Session(image, api.sha256)
        try:
            local.apply(initial)
            local.apply(publication)
            observed = local.apply(rotated)
            assert observed == rotation_observation
            return {"index": index, "result": observed}
        finally:
            local.close()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        concurrent_rows = list(pool.map(independent, range(32)))
    assert len(concurrent_rows) == 32
    (out / "concurrent.json").write_text(json.dumps(concurrent_rows, sort_keys=True) + "\n")
    record("independent-owner-concurrency", threads=8, authorities=32)

    def signature_frame(values):
        return struct.pack("<Q", len(values)) + b"".join(
            bytes.fromhex(value["key_id"]) + bytes.fromhex(value["signature"]) for value in values)
    initial_bytes, next_bytes = bytes.fromhex(initial["root"]), bytes.fromhex(rotated["root"])
    fixture = (struct.pack("<Q", len(initial_bytes)) + initial_bytes + bytes.fromhex(initial["pin"])
        + metadata_wire(publication["metadata"]) + signature_frame(publication["signatures"])
        + struct.pack("<Q", len(next_bytes)) + next_bytes
        + signature_frame(rotated["old_signatures"]) + signature_frame(rotated["new_signatures"])
        + bytes.fromhex(rotation_observation["state"]["checkpoint"])
        + bytes.fromhex(rotation_observation["state"]["root_digest"])
        + bytes.fromhex(publication["metadata"]["content"]))
    (out / "c-fixture.bin").write_bytes(fixture)
    (out / "caller.c").write_bytes((HERE / "consumer.c").read_bytes())
    command("c-compile", ["/usr/bin/cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
        "-I", HERE.parent, out / "caller.c", image, "-Wl,-rpath," + str(Path(image).parent), "-o", out / "caller"])
    command("c-execute", [out / "caller", out / "c-fixture.bin"])
    assert (out / "c-execute.stdout.raw").read_bytes() == b"C rotation and recovery ownership PASS\n"
    record("ordinary-c11-rotation-recovery-and-independent-checkpoint")
    record("recovered-owner-outlives-all-event-inputs")
    record("checkpoint-and-error-text-outlive-authorities")
    cpp = '#include "pq_release_rotation.h"\nstatic_assert(sizeof(trnm_pq_rotation_event)==56);\nint main(){return 0;}\n'
    (out / "caller.cpp").write_text(cpp)
    command("cxx-header", ["/usr/bin/c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only",
                           "-I", HERE.parent, out / "caller.cpp"])
    record("ordinary-cxx17-header")
    loader = r'''from pathlib import Path
import sys
sys.path.insert(0,sys.argv[1])
from hia.platform.pq_release_transition.qualification.api import load_image
a=load_image(Path(sys.argv[2]).read_bytes(),"rotation-emitter-control")
b=load_image(Path(sys.argv[3]).read_bytes(),"rotation-owner-control")
assert a._handle != b._handle and hasattr(a,"f0") and hasattr(b,"trnm_pq_rotation_recover_pinned")
assert load_image(Path(sys.argv[3]).read_bytes())._handle == b._handle
print("distinct sealed rotation loader PASS")
'''
    (out / "loader.py").write_text(loader)
    command("distinct-loader", [sys.executable, "-I", "-S", "-B", out / "loader.py", ROOT,
                                 Path(image).parent / "rotation-emitter.so", image])
    record("distinct-sealed-images-retain-descriptor-lifetimes")
    assert not api.live and not api.rotation_live
    report = {"status": "PASS", "controls": len(rows), "rows": rows, "stages": stages,
              "image_sha256": api.sha256, "owned_handles_remaining": 0, "runtime_fault_injection": False}
    (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("image", "corpus", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.image, args.corpus, args.output), sort_keys=True))
