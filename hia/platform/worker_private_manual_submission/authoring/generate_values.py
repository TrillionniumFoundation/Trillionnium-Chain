"""Author the typed manual-submission value boundaries in genuine HIA.

Templates, clocks, JSON and filesystem effects use separately admitted native
objects. This authoring tool runs only during development and qualification.
"""
from pathlib import Path
import argparse
import hashlib
import re
from hia.tools.generate_worker_automatic_submission_replay import Function

HERE = Path(__file__).resolve().parents[1]
HIA = HERE.parents[1]
MAX = (1 << 64) - 1
HELPERS = (("src/codec/json_primitives.hepta", ("value_utf8",)),
           ("src/crypto/sha256_stream.hepta", ("tr_read", "tr_put")))


def helper_bodies():
    pins = __import__("json").loads((HERE / "value-helper-pins.json").read_bytes())
    bodies = []
    for name, functions in HELPERS:
        raw = (HIA / name).read_bytes()
        if pins[name] != {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}:
            raise ValueError("Fixed genuine HIA helper source changed: " + name)
        for function in functions:
            rows = re.findall(rb"(?ms)^fn " + function.encode() + rb"\([^\n]*\n.*?^end(?:\n|$)", raw)
            if len(rows) != 1:
                raise ValueError("Ambiguous original helper: " + function)
            bodies.append(rows[0].decode().rstrip())
    return bodies


def admission(program, name, tag, header, offsets):
    f = Function(program, name, ["readbuf"])
    raw, = f.input
    f.branch(f.compare("ge", f.length(raw), f.const(header)), "tag", [raw])
    raw, = f.block("tag", ["readbuf"])
    f.branch(f.compare("eq", f.read(raw, 0), f.const(int.from_bytes(tag, "little"))), "extent0", [raw])
    for index, offset in enumerate(offsets):
        raw, = f.block("extent" + str(index), ["readbuf"])
        remaining = f.sub(f.length(raw), f.const(header))
        for previous in offsets[:index]:
            remaining = f.sub(remaining, f.read(raw, previous))
        condition = f.compare("eq" if index == len(offsets) - 1 else "le", f.read(raw, offset), remaining)
        f.branch(condition, "utf8" if index == len(offsets) - 1 else "extent" + str(index + 1), [raw])
    raw, = f.block("utf8", ["readbuf"])
    at = f.const(header); valid = f.const(True, "bool")
    for offset in offsets:
        size = f.read(raw, offset)
        good = f.call("value_utf8", raw, at, size)
        valid = f.both(valid, f.compare("eq", good, f.const(1)))
        at = f.add(at, size)
    f.branch(valid, "accepted", [])
    f.returns([("accepted", 0), ("bad", 100)])
    f.finish()


def prepare():
    p = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_manual_submission_prepare_v1"]
    f = Function(p, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    raw, out, _ = f.input
    status = f.call("manual_arguments", raw)
    f.branch(f.compare("eq", status, f.const(0)), "extent", [raw, out], "bad")
    raw, out = f.block("extent", ["readbuf", "mutbuf"])
    f.branch(f.compare("le", f.length(raw), f.const(MAX - 72)), "capacity", [raw, out], "overflow")
    raw, out = f.block("capacity", ["readbuf", "mutbuf"])
    f.branch(f.compare("ge", f.length(out), f.add(f.length(raw), f.const(72))), "publish", [raw, out], "short")
    raw, out = f.block("publish", ["readbuf", "mutbuf"])
    first = f.add(f.const(48), f.add(f.read(raw, 16), f.read(raw, 24)))
    second = f.add(f.const(48), f.add(f.read(raw, 32), f.read(raw, 40)))
    for offset, value in ((0, f.const(int.from_bytes(b"WPMTPL01", "little"))), (8, first), (16, second)):
        f.put(out, offset, value)
    base = f.const(24)
    for kind, a, b, offset in ((1, 16, 24, 48), (2, 32, 40, None)):
        values = (f.const(int.from_bytes(b"WFTMPL01", "little")), f.const(kind), f.read(raw, 8),
                  f.read(raw, 8) if kind == 1 else f.const(0), f.read(raw, a), f.read(raw, b))
        for word, value in enumerate(values):
            f.call("tr_put", out, f.add(base, f.const(word * 8)), value)
        source_at = f.const(offset) if offset else f.add(f.const(48), f.add(f.read(raw, 16), f.read(raw, 24)))
        f.copy(out, raw, f.add(base, f.const(48)), source_at, f.add(f.read(raw, a), f.read(raw, b)))
        base = f.add(base, first)
    f.ret(f.const(0, "u32"))
    f.returns([("bad", 100), ("short", 102), ("overflow", 103)])
    f.finish()
    admission(p, "manual_arguments", b"WPMREQ01", 48, (16, 24, 32, 40))
    p.extend(helper_bodies())
    return "\n".join(p) + "\n"


def record():
    p = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_manual_submission_record_v1"]
    f = Function(p, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    raw, out, _ = f.input
    status = f.call("manual_record_arguments", raw)
    f.branch(f.compare("eq", status, f.const(0)), "extent", [raw, out], "bad")
    raw, out = f.block("extent", ["readbuf", "mutbuf"])
    f.branch(f.compare("le", f.length(raw), f.const(MAX - 176)), "capacity", [raw, out], "overflow")
    raw, out = f.block("capacity", ["readbuf", "mutbuf"])
    needed = f.add(f.length(raw), f.const(176))
    f.branch(f.compare("ge", f.length(out), needed), "zero", [raw, out, f.const(0)], "short")
    raw, out, at = f.block("zero", ["readbuf", "mutbuf", "u64"])
    f.branch(f.compare("eq", at, f.const(256)), "publish", [raw, out], "byte", [raw, out, at])
    raw, out, at = f.block("byte", ["readbuf", "mutbuf", "u64"])
    f.store(out, at, f.const(0, "u8"))
    f.jump("zero", raw, out, f.add(at, f.const(1)))
    raw, out = f.block("publish", ["readbuf", "mutbuf"])
    body = f.sub(f.length(raw), f.const(80))
    for offset, value in ((0, f.const(int.from_bytes(b"WJLOGR01", "little"))),
                          (8, f.add(body, f.const(256))), (16, f.const(3)),
                          (40, f.const(1)), (48, f.read(raw, 8)), (96, f.read(raw, 16)),
                          (104, f.read(raw, 24)), (112, f.read(raw, 8)), (120, f.const(63)), (224, body)):
        f.put(out, offset, value)
    at = f.const(0)
    for slot in range(6):
        length = f.read(raw, 32 + slot * 8)
        f.put(out, 128 + slot * 16, at)
        f.put(out, 136 + slot * 16, length)
        at = f.add(at, length)
    f.copy(out, raw, f.const(256), f.const(80), body)
    f.ret(f.const(0, "u32"))
    f.returns([("bad", 100), ("short", 102), ("overflow", 103)])
    f.finish()
    admission(p, "manual_record_arguments", b"WPMREC01", 80, (32, 40, 48, 56, 64, 72))
    p.extend(helper_bodies())
    return "\n".join(p) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, source in (("prepare.hepta", prepare()), ("record.hepta", record())):
        path = HERE / name
        if args.check:
            if path.read_text() != source:
                raise SystemExit("Genuine manual value authoring differs: " + name)
        else:
            path.write_text(source)
