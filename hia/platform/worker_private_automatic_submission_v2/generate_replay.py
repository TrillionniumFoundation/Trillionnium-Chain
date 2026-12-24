"""Retain the first genuine SubmissionRecord diagnostic during automatic replay.

The v1 component and every selected helper body remain immutable. Only the four
ownership/propagation functions are replaced, and one diagnostic copier is
added. No record is reopened, reparsed, or formatted by this build-time tool.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re

from hia.tools.generate_worker_automatic_submission_replay import Function
from hia.tools.toolchain import HIA_ROOT, checked_source

HERE = Path(__file__).resolve().parent
SOURCE = HIA_ROOT / "src/worker_agent/automatic_submission_replay.hepta"
TARGET = HERE / "replay_v2.hepta"
V1_SHA256 = "14009b8fe812ebedb46302fc3c60d5c7b03d7c6c3c6a191d8fa95c85ead4cb07"
HEADER = 320
U64 = (1 << 64) - 1


def functions(raw):
    matches = list(re.finditer(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)", raw))
    names = re.findall(rb"(?m)^fn ([A-Za-z_][A-Za-z_0-9]*)\(", raw)
    result = {m.group(1).decode(): m.group(0).rstrip() + b"\n" for m in matches}
    if len(names) != len(result) or set(names) != {x.encode() for x in result}:
        raise ValueError("Ambiguous admitted HIA function boundaries")
    return result


def replacement_functions():
    p = []
    f = Function(p, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32", alloc=True)
    raw, out, unused = f.input
    status = f.call("war_admit", raw)
    f.branch(f.compare("eq", status, f.const(0)), "capacity", [raw, out], "refused", [status])
    raw, out = f.block("capacity", ["readbuf", "mutbuf"])
    required = f.add(f.read(raw, 40), f.const(HEADER))
    f.branch(f.compare("ge", f.length(out), required), "allocate", [raw, out], "short")
    raw, out = f.block("allocate", ["readbuf", "mutbuf"])
    owner, got = f.allocate(f.const(176))
    f.branch(got, "scan", [raw, out, owner], "allocation_failed", [owner])
    raw, out, owner = f.block("scan", ["readbuf", "mutbuf", "buffer"])
    state = f.borrow(owner, True)
    status = f.call("war_scan", raw, state, out)
    f.end(state)
    f.branch(f.compare("eq", status, f.const(0)), "publish", [out, owner], "cleanup", [owner, status])
    out, owner = f.block("publish", ["mutbuf", "buffer"])
    state = f.borrow(owner)
    f.copy(out, state, f.const(0), f.const(0), f.const(80))
    f.end(state)
    f.jump("cleanup", owner, f.const(0))
    owner, status = f.block("cleanup", ["buffer", "u64"])
    f.drop(owner)
    f.ret(f.cast(status, "u32"))
    owner, = f.block("allocation_failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104, "u32"))
    status, = f.block("refused", ["u64"])
    f.ret(f.cast(status, "u32"))
    f.returns([("short", 102)])
    f.finish()

    f = Function(p, "war_scan", ["readbuf", "mutbuf", "mutbuf"], alloc=True)
    raw, state, out = f.input
    f.put(state, 0, f.const(int.from_bytes(b"WARPD002", "little")))
    f.jump("loop", raw, state, out, f.sub(f.length(raw), f.read(raw, 40)))
    raw, state, out, at = f.block("loop", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.branch(f.compare("eq", at, f.length(raw)), "done", [], "line", [raw, state, out, at])
    raw, state, out, at = f.block("line", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.put(state, 144, f.add(f.call("tr_get", state, f.const(144)), f.const(1)))
    begin = f.sub(f.length(raw), f.read(raw, 40))
    f.put(state, 152, f.sub(at, begin))
    end = f.call("war_line_end", raw, at)
    status = f.call("war_row_span", raw, state, out, at, end)
    f.branch(f.compare("eq", status, f.const(0)), "loop", [raw, state, out, f.add(end, f.const(1))],
             "refused", [status])
    status, = f.block("refused", ["u64"])
    f.ret(status)
    f.returns([("done", 0)])
    f.finish()

    f = Function(p, "war_row_span", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"], alloc=True)
    raw, state, out, start, end = f.input
    f.branch(f.compare("gt", end, start), "cr", [raw, state, out, start, end], "empty")
    raw, state, out, start, end = f.block("cr", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
    cr = f.compare("eq", f.byte(raw, f.sub(end, f.const(1))), f.const(13, "u8"))
    length = f.sub(f.sub(end, start), f.select(cr, f.const(1), f.const(0)))
    f.branch(f.compare("gt", length, f.const(0)), "allocate", [raw, state, out, start, length], "empty")
    raw, state, out, start, length = f.block("allocate", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
    f.put(state, 160, length)
    owner, got = f.allocate(length)
    f.branch(got, "copy", [raw, state, out, start, length, owner], "failed", [owner])
    raw, state, out, start, length, owner = f.block("copy", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "buffer"])
    target = f.borrow(owner, True)
    f.copy(target, raw, f.const(0), start, length)
    f.end(target)
    line = f.borrow(owner)
    status = f.call("war_row", raw, line, state, out)
    f.end(line)
    f.drop(owner)
    f.ret(status)
    owner, = f.block("failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104))
    f.returns([("empty", 7)])
    f.finish()

    f = Function(p, "war_row", ["readbuf", "readbuf", "mutbuf", "mutbuf"], alloc=True)
    raw, line, state, out = f.input
    owned, got = f.allocate(f.add(f.length(line), f.const(1024)))
    f.branch(got, "workspace", [raw, line, state, out, owned], "first_failed", [owned])
    raw, line, state, out, owned = f.block("workspace", ["readbuf", "readbuf", "mutbuf", "mutbuf", "buffer"])
    size = f.length(line)
    work_owner, got = f.allocate(f.select(f.compare("ge", size, f.const(1229)), size, f.const(1229)))
    f.branch(got, "decode", [raw, line, state, out, owned, work_owner], "second_failed", [owned, work_owner])
    raw, line, state, out, owned, work_owner = f.block("decode", ["readbuf", "readbuf", "mutbuf", "mutbuf", "buffer", "buffer"])
    decoded, work = f.borrow(owned, True), f.borrow(work_owner, True)
    status = f.call("war_decode", line, decoded, work, kind="u32")
    f.end(decoded, work)
    f.branch(f.compare("eq", status, f.const(0, "u32")), "record", [raw, state, owned, work_owner],
             "decode_failed", [raw, state, out, owned, work_owner, status])
    raw, state, owned, work_owner = f.block("record", ["readbuf", "mutbuf", "buffer", "buffer"])
    record, work = f.borrow(owned), f.borrow(work_owner, True)
    status = f.call("war_record", raw, record, state, work)
    f.end(record, work)
    f.jump("cleanup", owned, work_owner, status)
    raw, state, out, owned, work_owner, code = f.block("decode_failed", ["readbuf", "mutbuf", "mutbuf", "buffer", "buffer", "u32"])
    good = f.both(f.compare("gt", code, f.const(0, "u32")), f.compare("lt", code, f.const(100, "u32")))
    f.branch(good, "capture", [raw, state, out, owned, work_owner], "invariant", [owned, work_owner])
    raw, state, out, owned, work_owner = f.block("capture", ["readbuf", "mutbuf", "mutbuf", "buffer", "buffer"])
    record, work = f.borrow(owned), f.borrow(work_owner)
    status = f.call("war_capture", raw, state, out, record, work)
    f.end(record, work)
    f.jump("cleanup", owned, work_owner, status)
    owned, work_owner = f.block("invariant", ["buffer", "buffer"])
    f.jump("cleanup", owned, work_owner, f.const(105))
    owned, work_owner, status = f.block("cleanup", ["buffer", "buffer", "u64"])
    f.drop(work_owner, owned)
    f.ret(status)
    owned, = f.block("first_failed", ["buffer"])
    f.drop(owned)
    f.ret(f.const(104))
    owned, work_owner = f.block("second_failed", ["buffer", "buffer"])
    f.drop(work_owner, owned)
    f.ret(f.const(104))
    f.finish()

    f = Function(p, "war_capture", ["readbuf", "mutbuf", "mutbuf", "readbuf", "readbuf"])
    raw, state, out, record, work = f.input
    code, kind = f.read(record, 40), f.read(record, 48)
    is_string = f.both(f.compare("ge", code, f.const(43)), f.compare("eq", kind, f.const(6)))
    length = f.select(is_string, f.read(record, 56), f.const(0))
    used = f.add(f.const(HEADER), length)
    good = f.both(f.compare("eq", f.read(record, 0), f.const(int.from_bytes(b"WJSUBD01", "little"))),
                  f.compare("eq", f.read(record, 8), f.const(256)))
    good = f.both(good, f.compare("le", length, f.length(work)))
    good = f.both(good, f.compare("le", length, f.call("tr_get", state, f.const(160))))
    good = f.both(good, f.compare("le", used, f.length(out)))
    f.branch(good, "publish", [raw, state, out, record, work, length], "invariant")
    raw, state, out, record, work, length = f.block("publish", ["readbuf", "mutbuf", "mutbuf", "readbuf", "readbuf", "u64"])
    f.put(out, 0, f.const(int.from_bytes(b"WARDS002", "little")))
    f.put(out, 8, f.add(f.const(HEADER), length))
    for target, source in ((16, 144), (24, 152), (32, 160)):
        f.put(out, target, f.call("tr_get", state, f.const(source)))
    f.put(out, 40, f.read(raw, 40))
    f.put(out, 48, length)
    code = f.read(record, 40)
    field = f.select(f.compare("ge", code, f.const(44)), f.read(record, 776), f.read(record, 80))
    f.put(out, 56, field)
    f.copy(out, record, f.const(64), f.const(0), f.const(256))
    f.copy(out, work, f.const(HEADER), f.const(0), length)
    f.ret(f.const(8))
    f.returns([("invariant", 105)])
    f.finish()
    return functions(("\n".join(p) + "\n").encode())


def frozen_v1(path=SOURCE):
    path = Path(path)
    if not path.is_file() or any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Frozen v1 automatic replay source is missing or linked")
    original = path.read_bytes()
    if hashlib.sha256(original).hexdigest() != V1_SHA256:
        raise ValueError("Frozen v1 automatic replay source changed")
    return original


def generate():
    frozen_v1()
    _, combined, _, _, captured = checked_source(SOURCE)
    captured_identities = {p.relative_to(HIA_ROOT.parent).as_posix():
        {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for p, raw in captured}
    if captured_identities != json.loads((HERE / "replay-source-pins.json").read_bytes()):
        raise ValueError("Frozen complete v1 replay dependency closure changed")
    baseline = functions(combined)
    replacements = replacement_functions()
    expected = {"f0", "war_scan", "war_row_span", "war_row", "war_capture"}
    if set(replacements) != expected or not (expected - {"war_capture"}) <= set(baseline):
        raise ValueError("Unexpected v2 diagnostic replacement roster")
    source = b"hia-asm.v1 hepta.hia.program.v8 trnm_worker_automatic_submission_replay_v2\n"
    source += b"".join(replacements.get(name, body) for name, body in baseline.items())
    source += replacements["war_capture"]
    fresh = functions(source)
    retained = set(baseline) - set(replacements)
    if any(fresh[name] != baseline[name] for name in retained):
        raise ValueError("A retained v1 helper instruction changed")
    metadata = {
        "schema": "trnm.worker-automatic-replay-diagnostic-authoring.v2",
        "replaced": sorted(expected - {"war_capture"}),
        "new": ["war_capture"],
        "retained_exact_functions": sorted(retained),
        "source_inputs": captured_identities,
        "source_sha256": hashlib.sha256(source).hexdigest(),
    }
    return source, metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--receipt")
    args = parser.parse_args()
    raw, metadata = generate()
    if args.check:
        if TARGET.read_bytes() != raw:
            raise SystemExit("Automatic diagnostic v2 HIA authoring differs")
    else:
        TARGET.write_bytes(raw)
    if args.receipt:
        Path(args.receipt).write_text(json.dumps(metadata, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status":"PASS", "bytes":len(raw), **metadata}, sort_keys=True))


if __name__ == "__main__":
    main()
