"""Author genuine HIA Path, UTF-8 fallback and full unsigned task formatting.

This development generator does not execute in the owner. Every decision and
every output byte is computed by the compiled HIA functions below.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re

from hia.tools.generate_worker_automatic_submission_replay import Function

HERE = Path(__file__).resolve().parents[1]
HIA = HERE.parents[1]
OUTPUT = HIA / "src/worker_agent/task_lock_path.hepta"
MAX = (1 << 64) - 1
FALLBACK = b"trnm-worker-agent-acks.jsonl"
HELPERS = {
    "src/codec/json_primitives.hepta": ("value_utf8",),
    "src/crypto/sha256_stream.hepta": ("tr_read", "tr_put"),
    "src/bench/text.hepta": ("bt_u64",),
}


def helpers():
    pins = json.loads((HERE / "authoring/path_helpers.json").read_text())
    result = []
    for name, functions in HELPERS.items():
        raw = (HIA / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pins[name]:
            raise ValueError("Pinned genuine HIA helper changed: " + name)
        for function in functions:
            found = re.findall(rb"(?ms)^fn " + function.encode() + rb"\([^\n]*\n.*?^end(?:\n|$)", raw)
            if len(found) != 1:
                raise ValueError("Ambiguous genuine HIA helper: " + function)
            result.append(found[0].decode().rstrip())
    return result


def byte(f, raw, at):
    return f.byte(raw, f.add(f.const(24), at))


def literal(f, out, at, value):
    for index, value_byte in enumerate(value):
        f.store(out, f.add(at, f.const(index)), f.const(value_byte, "u8"))


def generate():
    program = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_task_lock_path_v1"]
    f = Function(program, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    raw, out, scratch = f.input
    f.branch(f.compare("ge", f.length(raw), f.const(24)), "frame", [raw, out])
    raw, out = f.block("frame", ["readbuf", "mutbuf"])
    valid = f.both(f.compare("eq", f.read(raw, 0), f.const(int.from_bytes(b"WTLPATH1", "little"))),
                   f.compare("eq", f.read(raw, 16), f.sub(f.length(raw), f.const(24))))
    f.branch(valid, "extent", [raw, out])
    raw, out = f.block("extent", ["readbuf", "mutbuf"])
    f.branch(f.compare("le", f.read(raw, 16), f.const(MAX - 128)), "parts", [raw, out], "overflow")
    raw, out = f.block("parts", ["readbuf", "mutbuf"])
    floor = f.call("wtl_floor", raw)
    end = f.call("wtl_trim", raw, f.read(raw, 16), floor)
    start = f.call("wtl_start", raw, end, floor)
    parent = f.select(f.compare("gt", end, floor), f.call("wtl_trim", raw, start, floor), f.const(MAX))
    base_length = f.sub(end, start)
    named = f.call("wtl_named", raw, start, base_length)
    selected_length = f.select(f.compare("eq", named, f.const(1)), base_length, f.const(len(FALLBACK)))
    parent_length = f.select(f.compare("eq", parent, f.const(MAX)), f.const(1), parent)
    separator = f.call("wtl_separator", raw, parent)
    total = f.add(f.add(parent_length, separator), f.add(selected_length, f.const(12)))
    total = f.add(total, f.call("wtl_decimal_size", f.read(raw, 8)))
    fields = [raw, out, parent, start, base_length, named, total]
    types = ["readbuf", "mutbuf"] + ["u64"] * 5
    f.branch(f.compare("ge", f.length(out), f.add(total, f.const(16))), "publish", fields, "short")
    raw, out, parent, start, base_length, named, total = f.block("publish", types)
    f.put(out, 0, f.const(int.from_bytes(b"WTLPO001", "little")))
    f.put(out, 8, total)
    at = f.call("wtl_prefix", raw, out, parent)
    f.branch(f.compare("eq", named, f.const(1)), "raw_base", [raw, out, start, base_length, at],
             "fallback", [raw, out, at])
    raw, out, start, base_length, at = f.block("raw_base", ["readbuf", "mutbuf", "u64", "u64", "u64"])
    f.copy(out, raw, at, f.add(f.const(24), start), base_length)
    f.jump("suffix", raw, out, f.add(at, base_length))
    raw, out, at = f.block("fallback", ["readbuf", "mutbuf", "u64"])
    literal(f, out, at, FALLBACK)
    f.jump("suffix", raw, out, f.add(at, f.const(len(FALLBACK))))
    raw, out, at = f.block("suffix", ["readbuf", "mutbuf", "u64"])
    literal(f, out, at, b".task-")
    at = f.add(at, f.const(6))
    digits = f.call("bt_u64", out, at, f.read(raw, 8), f.const(0))
    literal(f, out, f.add(at, digits), b".lock")
    f.ret(f.const(0, "u32"))
    f.returns([("bad", 100), ("short", 102), ("overflow", 103)])
    f.finish()

    f = Function(program, "wtl_floor", ["readbuf"])
    raw, = f.input
    f.branch(f.compare("eq", f.read(raw, 16), f.const(0)), "empty", [], "nonempty", [raw])
    raw, = f.block("nonempty", ["readbuf"])
    f.ret(f.select(f.compare("eq", byte(f, raw, f.const(0)), f.const(47, "u8")), f.const(1), f.const(0)))
    f.returns([("empty", 0)])
    f.finish()

    # Unix Path components discard trailing separators and non-leading CurDir;
    # an initial CurDir and every ParentDir remain real components.
    f = Function(program, "wtl_trim", ["readbuf", "u64", "u64"])
    raw, at, floor = f.input
    f.jump("loop", raw, at, floor)
    raw, at, floor = f.block("loop", ["readbuf", "u64", "u64"])
    f.branch(f.compare("gt", at, floor), "last", [raw, at, floor], "done", [at])
    raw, at, floor = f.block("last", ["readbuf", "u64", "u64"])
    last = byte(f, raw, f.sub(at, f.const(1)))
    f.branch(f.compare("eq", last, f.const(47, "u8")), "trim", [raw, at, floor], "dot", [raw, at, floor, last])
    raw, at, floor, last = f.block("dot", ["readbuf", "u64", "u64", "u8"])
    dot = f.both(f.compare("eq", last, f.const(46, "u8")), f.compare("gt", at, f.const(1)))
    f.branch(dot, "dot_separator", [raw, at, floor], "done", [at])
    raw, at, floor = f.block("dot_separator", ["readbuf", "u64", "u64"])
    f.branch(f.compare("eq", byte(f, raw, f.sub(at, f.const(2))), f.const(47, "u8")),
             "trim", [raw, at, floor], "done", [at])
    raw, at, floor = f.block("trim", ["readbuf", "u64", "u64"])
    f.jump("loop", raw, f.sub(at, f.const(1)), floor)
    at, = f.block("done", ["u64"])
    f.ret(at)
    f.finish()

    f = Function(program, "wtl_start", ["readbuf", "u64", "u64"])
    raw, at, floor = f.input
    f.jump("loop", raw, at, floor)
    raw, at, floor = f.block("loop", ["readbuf", "u64", "u64"])
    f.branch(f.compare("gt", at, floor), "previous", [raw, at, floor], "done", [at])
    raw, at, floor = f.block("previous", ["readbuf", "u64", "u64"])
    f.branch(f.compare("eq", byte(f, raw, f.sub(at, f.const(1))), f.const(47, "u8")),
             "done", [at], "advance", [raw, at, floor])
    raw, at, floor = f.block("advance", ["readbuf", "u64", "u64"])
    f.jump("loop", raw, f.sub(at, f.const(1)), floor)
    at, = f.block("done", ["u64"])
    f.ret(at)
    f.finish()

    f = Function(program, "wtl_named", ["readbuf", "u64", "u64"])
    raw, at, size = f.input
    f.branch(f.compare("eq", size, f.const(0)), "unnamed", [], "first", [raw, at, size])
    raw, at, size = f.block("first", ["readbuf", "u64", "u64"])
    f.branch(f.compare("eq", byte(f, raw, at), f.const(46, "u8")), "dot", [raw, at, size], "utf8", [raw, at, size])
    raw, at, size = f.block("dot", ["readbuf", "u64", "u64"])
    f.branch(f.compare("eq", size, f.const(1)), "unnamed", [], "two", [raw, at, size])
    raw, at, size = f.block("two", ["readbuf", "u64", "u64"])
    f.branch(f.compare("eq", size, f.const(2)), "second", [raw, at, size], "utf8", [raw, at, size])
    raw, at, size = f.block("second", ["readbuf", "u64", "u64"])
    f.branch(f.compare("eq", byte(f, raw, f.add(at, f.const(1))), f.const(46, "u8")),
             "unnamed", [], "utf8", [raw, at, size])
    raw, at, size = f.block("utf8", ["readbuf", "u64", "u64"])
    f.ret(f.call("value_utf8", raw, f.add(f.const(24), at), size))
    f.returns([("unnamed", 0)])
    f.finish()

    f = Function(program, "wtl_separator", ["readbuf", "u64"])
    raw, parent = f.input
    f.branch(f.compare("eq", parent, f.const(MAX)), "yes", [], "some", [raw, parent])
    raw, parent = f.block("some", ["readbuf", "u64"])
    f.branch(f.compare("eq", parent, f.const(0)), "no", [], "last", [raw, parent])
    raw, parent = f.block("last", ["readbuf", "u64"])
    f.ret(f.select(f.compare("eq", byte(f, raw, f.sub(parent, f.const(1))), f.const(47, "u8")), f.const(0), f.const(1)))
    f.returns([("yes", 1), ("no", 0)])
    f.finish()

    f = Function(program, "wtl_prefix", ["readbuf", "mutbuf", "u64"])
    raw, out, parent = f.input
    f.branch(f.compare("eq", parent, f.const(MAX)), "dot", [raw, out, parent], "copy", [raw, out, parent])
    raw, out, parent = f.block("dot", ["readbuf", "mutbuf", "u64"])
    f.store(out, f.const(16), f.const(46, "u8"))
    f.jump("separator", raw, out, parent, f.const(17))
    raw, out, parent = f.block("copy", ["readbuf", "mutbuf", "u64"])
    f.copy(out, raw, f.const(16), f.const(24), parent)
    f.jump("separator", raw, out, parent, f.add(f.const(16), parent))
    raw, out, parent, at = f.block("separator", ["readbuf", "mutbuf", "u64", "u64"])
    f.branch(f.compare("eq", f.call("wtl_separator", raw, parent), f.const(1)), "slash", [out, at], "dot_base", [out, at])
    out, at = f.block("slash", ["mutbuf", "u64"])
    f.store(out, at, f.const(47, "u8"))
    f.jump("dot_base", out, f.add(at, f.const(1)))
    out, at = f.block("dot_base", ["mutbuf", "u64"])
    f.store(out, at, f.const(46, "u8"))
    f.ret(f.add(at, f.const(1)))
    f.finish()

    f = Function(program, "wtl_decimal_size", ["u64"])
    value, = f.input
    f.jump("loop", value, f.const(1))
    value, digits = f.block("loop", ["u64", "u64"])
    f.branch(f.compare("lt", value, f.const(10)), "done", [digits], "more", [value, digits])
    value, digits = f.block("more", ["u64", "u64"])
    f.jump("loop", f.op("u64", "int.div.checked", value, f.const(10)), f.add(digits, f.const(1)))
    digits, = f.block("done", ["u64"])
    f.ret(digits)
    f.finish()
    program.extend(helpers())
    return ("\n".join(program).rstrip() + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = generate()
    if args.check:
        if OUTPUT.read_bytes() != source:
            raise ValueError("Task lock path HIA differs from its authoring source")
    else:
        with OUTPUT.open("xb") as stream:
            stream.write(source)
