"""Author genuine HIA private-frame, metadata-capacity and UTF-8 diagnostics.

All decisions execute in HIA. This generator is not part of the runtime owner.
The UTF-8 lead classification is copied from the frozen manual HIA policy with
only its function name changed; the diagnostic loop is owned by this component.
"""
from pathlib import Path
import argparse
import hashlib
import re
from hia.tools.generate_worker_commitment_hash import Function

HERE = Path(__file__).resolve().parents[1]
MANUAL = HERE.parent / "worker_private_manual_append/policy.hepta"
MANUAL_SHA = "3f837c262fb43a53367e084a7292648459b0ebc3c9ea8f6a419b07de5becdfdb"


def generate():
    program = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_private_automatic_policy_v1"]
    f = Function(program, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    raw, out, state = f.input
    f.branch(f.compare("ge", f.length(state), f.const(96)), "dispatch", [raw, out, state])
    raw, out, state = f.block("dispatch", ["readbuf", "mutbuf", "mutbuf"])
    op = f.call("pa_mread", state, f.const(0))
    f.branch(f.compare("eq", op, f.const(0)), "admit", [raw], "capacity_kind", [raw, out, state, op])
    raw, = f.block("admit", ["readbuf"])
    f.branch(f.compare("ge", f.length(raw), f.const(48)), "empty_history", [raw])
    raw, = f.block("empty_history", ["readbuf"])
    history = f.call("pa_read", raw, f.const(40))
    f.branch(f.compare("eq", history, f.const(0)), "good", [])
    raw, out, state, op = f.block("capacity_kind", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.branch(f.compare("eq", op, f.const(1)), "capacity", [state], "diagnostic_kind", [raw, out, op])
    state, = f.block("capacity", ["mutbuf"])
    size = f.call("pa_mread", state, f.const(40))
    f.branch(f.compare("le", size, f.const(64 << 20)), "good", [], "large")
    raw, out, op = f.block("diagnostic_kind", ["readbuf", "mutbuf", "u64"])
    is_diagnostic = f.compare("eq", op, f.const(2))
    sufficient = f.compare("ge", f.length(out), f.const(16))
    f.branch(f.op("bool", "bool.and", is_diagnostic, sufficient), "diagnostic", [raw, out])
    raw, out = f.block("diagnostic", ["readbuf", "mutbuf"])
    value = f.call("pa_utf8_diagnostic", raw, out)
    f.ret(f.cast(value, "u32"))
    for label, code in (("good", 0), ("large", 4), ("bad", 100)):
        f.block(label, [])
        f.ret(f.const(code, "u32"))
    f.finish()

    for name, kind in (("pa_read", "readbuf"), ("pa_mread", "mutbuf")):
        f = Function(program, name, [kind, "u64"])
        raw, at = f.input
        f.jump("loop", raw, at, f.const(0), f.const(0))
        raw, at, index, value = f.block("loop", [kind, "u64", "u64", "u64"])
        f.branch(f.compare("eq", index, f.const(8)), "done", [value], "byte", [raw, at, index, value])
        raw, at, index, value = f.block("byte", [kind, "u64", "u64", "u64"])
        byte = f.cast(f.op("u8", "buffer.load", raw, f.cast(f.add(at, index), "usize")), "u64")
        shift = f.op("u64", "int.mul.wrap", index, f.const(8))
        shifted = f.op("u64", "int.shl.checked", byte, shift)
        joined = f.op("u64", "bit.or", value, shifted)
        f.jump("loop", raw, at, f.add(index, f.const(1)), joined)
        value, = f.block("done", ["u64"])
        f.ret(value)
        f.finish()

    f = Function(program, "pa_write", ["mutbuf", "u64", "u64"])
    out, at, value = f.input
    f.jump("loop", out, at, value, f.const(0))
    out, at, value, index = f.block("loop", ["mutbuf", "u64", "u64", "u64"])
    f.branch(f.compare("eq", index, f.const(8)), "done", [], "byte", [out, at, value, index])
    out, at, value, index = f.block("byte", ["mutbuf", "u64", "u64", "u64"])
    shift = f.op("u64", "int.mul.wrap", index, f.const(8))
    shifted = f.op("u64", "int.shr.checked", value, shift)
    f.store(out, f.add(at, index), f.cast(shifted, "u8"))
    f.jump("loop", out, at, value, f.add(index, f.const(1)))
    f.block("done", [])
    f.ret(f.const(0))
    f.finish()

    f = Function(program, "pa_utf8_diagnostic", ["readbuf", "mutbuf"])
    raw, out = f.input
    types = ["readbuf", "mutbuf"] + ["u64"] * 7
    f.jump("loop", raw, out, f.length(raw), f.const(0), f.const(0), f.const(0), f.const(0), f.const(0), f.const(0))
    raw, out, size, index, need, low, high, start, consumed = f.block("loop", types)
    f.branch(f.compare("eq", index, size), "end", [out, need, start], "byte",
             [raw, out, size, index, need, low, high, start, consumed])
    raw, out, size, index, need, low, high, start, consumed = f.block("byte", types)
    byte = f.cast(f.op("u8", "buffer.load", raw, f.cast(index, "usize")), "u64")
    f.branch(f.compare("ne", need, f.const(0)), "continuation",
             [raw, out, size, index, need, low, high, start, consumed, byte], "lead",
             [raw, out, size, index, byte])
    raw, out, size, index, need, low, high, start, consumed, byte = f.block("continuation", types + ["u64"])
    above, below = f.compare("ge", byte, low), f.compare("le", byte, high)
    f.branch(f.op("bool", "bool.and", above, below), "consume",
             [raw, out, size, index, need, start, consumed], "invalid", [out, start, consumed])
    raw, out, size, index, need, start, consumed = f.block("consume", ["readbuf", "mutbuf"] + ["u64"] * 5)
    f.jump("loop", raw, out, size, f.add(index, f.const(1)), f.sub(need, f.const(1)),
           f.const(128), f.const(191), start, f.add(consumed, f.const(1)))
    raw, out, size, index, byte = f.block("lead", ["readbuf", "mutbuf"] + ["u64"] * 3)
    f.branch(f.compare("lt", byte, f.const(128)), "ascii", [raw, out, size, index],
             "multiple", [raw, out, size, index, byte])
    raw, out, size, index = f.block("ascii", ["readbuf", "mutbuf", "u64", "u64"])
    f.jump("loop", raw, out, size, f.add(index, f.const(1)), f.const(0), f.const(0), f.const(0), f.const(0), f.const(0))
    raw, out, size, index, byte = f.block("multiple", ["readbuf", "mutbuf"] + ["u64"] * 3)
    need, low, high = f.args(["u64"] * 3)
    f.lines.append(f'  {need}:u64,{low}:u64,{high}:u64 = call({byte}) {{"function":"pa_utf8_lead"}}')
    f.branch(f.compare("lt", need, f.const(4)), "multibyte", [raw, out, size, index, need, low, high],
             "invalid", [out, index, f.const(1)])
    raw, out, size, index, need, low, high = f.block("multibyte", ["readbuf", "mutbuf"] + ["u64"] * 5)
    f.jump("loop", raw, out, size, f.add(index, f.const(1)), need, low, high, index, f.const(1))
    out, need, start = f.block("end", ["mutbuf", "u64", "u64"])
    f.branch(f.compare("eq", need, f.const(0)), "valid", [], "invalid", [out, start, f.const(0)])
    out, start, length = f.block("invalid", ["mutbuf", "u64", "u64"])
    f.call("pa_write", out, f.const(0), start)
    f.call("pa_write", out, f.const(8), length)
    f.ret(f.const(1))
    f.block("valid", [])
    f.ret(f.const(0))
    f.finish()

    source = MANUAL.read_bytes()
    if hashlib.sha256(source).hexdigest() != MANUAL_SHA:
        raise ValueError("Frozen manual HIA UTF-8 lead source changed")
    original, = re.findall(rb"(?ms)^fn mp_utf8_lead\([^\n]*\n.*?^end(?:\n|$)", source)
    program.append(original.replace(b"fn mp_utf8_lead(", b"fn pa_utf8_lead(", 1).decode().rstrip())
    return "\n".join(program) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = generate()
    if args.check:
        if (HERE / "policy.hepta").read_text() != source:
            raise SystemExit("Automatic private policy differs from canonical HIA authoring")
    else:
        (HERE / "policy.hepta").write_text(source)
