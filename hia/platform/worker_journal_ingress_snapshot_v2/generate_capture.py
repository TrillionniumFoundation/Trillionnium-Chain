"""Author the same-invocation ingress diagnostic copy, without a parser call."""
from pathlib import Path
from hia.tools.generate_worker_automatic_submission_replay import Function

HERE = Path(__file__).resolve().parent
MAGIC = int.from_bytes(b"WJIDG002", "little")
DECODER_MAGIC = int.from_bytes(b"WJINGD01", "little")
HEADER_BYTES = 288


def generate():
    p = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_ingress_diagnostic_capture_v2"]
    f = Function(p, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    record, out, scratch = f.input
    types = ["readbuf", "mutbuf", "mutbuf"]
    f.branch(f.compare("ge", f.length(record), f.const(256)), "header", [record, out, scratch])
    record, out, scratch = f.block("header", types)
    code = f.read(record, 40)
    syntax = f.both(f.compare("ge", code, f.const(1)), f.compare("le", code, f.const(19)))
    data = f.both(f.compare("ge", code, f.const(40)), f.compare("le", code, f.const(49)))
    valid = f.op("bool", "bool.or", syntax, data)
    valid = f.both(valid, f.compare("eq", f.read(record, 0), f.const(DECODER_MAGIC)))
    valid = f.both(valid, f.compare("eq", f.read(record, 8), f.const(256)))
    f.branch(valid, "payload", [record, out, scratch])
    record, out, scratch = f.block("payload", types)
    present = f.both(f.compare("ge", f.read(record, 40), f.const(43)),
                     f.compare("eq", f.read(record, 48), f.const(6)))
    length = f.select(present, f.read(record, 56), f.const(0))
    valid = f.both(f.compare("le", length, f.length(scratch)),
                   f.compare("le", length, f.const((1 << 64) - 1 - HEADER_BYTES)))
    tail_types = types + ["u64", "bool"]
    f.branch(valid, "capacity", [record, out, scratch, length, present])
    record, out, scratch, length, present = f.block("capacity", tail_types)
    required = f.add(f.const(HEADER_BYTES), length)
    f.branch(f.compare("ge", f.length(out), required), "publish",
             [record, out, scratch, length, present], "short")
    record, out, scratch, length, present = f.block("publish", tail_types)
    f.put(out, 0, f.const(MAGIC))
    f.put(out, 8, f.add(f.const(HEADER_BYTES), length))
    f.put(out, 16, f.select(present, f.const(1), f.const(0)))
    f.put(out, 24, length)
    f.copy(out, record, f.const(32), f.const(0), f.const(256))
    f.call("wjd_copy_scratch", out, scratch, length)
    f.ret(f.const(0, "u32"))
    f.returns([("bad", 100), ("short", 102)])
    f.finish()

    # The retained foreign entry declares scratch as mutbuf. The Core type
    # rules do not permit re-labelling that span as readbuf for copy_range.
    # Read its bytes directly without acquiring a second loan or mutating it.
    f = Function(p, "wjd_copy_scratch", ["mutbuf", "mutbuf", "u64"])
    out, scratch, length = f.input
    f.jump("loop", out, scratch, length, f.const(0))
    out, scratch, length, at = f.block("loop", ["mutbuf", "mutbuf", "u64", "u64"])
    f.branch(f.compare("eq", at, length), "done", [], "copy", [out, scratch, length, at])
    out, scratch, length, at = f.block("copy", ["mutbuf", "mutbuf", "u64", "u64"])
    f.store(out, f.add(f.const(HEADER_BYTES), at), f.byte(scratch, at))
    f.jump("loop", out, scratch, length, f.add(at, f.const(1)))
    f.returns([("done", 0)])
    f.finish()

    f = Function(p, "tr_read", ["readbuf", "u64"])
    raw, at = f.input
    value = f.const(0)
    for i in range(8):
        byte = f.cast(f.byte(raw, f.add(at, f.const(i))), "u64")
        shifted = f.op("u64", "int.shl.checked", byte, f.const(i * 8))
        value = f.op("u64", "bit.or", value, shifted)
    f.ret(value)
    f.finish()

    f = Function(p, "tr_put", ["mutbuf", "u64", "u64"])
    out, at, value = f.input
    for i in range(8):
        byte = f.cast(f.op("u64", "int.shr.checked", value, f.const(i * 8)), "u8")
        f.store(out, f.add(at, f.const(i)), byte)
    f.ret(f.const(0))
    f.finish()
    return ("\n".join(p) + "\n").encode()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    path = HERE / "capture.hepta"
    expected = generate()
    if arguments.check:
        if path.read_bytes() != expected:
            raise ValueError("Ingress diagnostic capture differs from its authoring")
    else:
        path.write_bytes(expected)
