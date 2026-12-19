"""Author the genuine HIA value part of Worker now_ms on GNU/Linux.

The platform supplies one successful CLOCK_REALTIME timespec. This generator
does not acquire time or participate in runtime conversion.
"""
from pathlib import Path
import argparse

from hia.tools.generate_worker_commitment_hash import Function

SOURCE = Path(__file__).resolve().parents[1] / "src/worker_agent/clock_millis.hepta"


def read_word(f, source, start):
    value = f.const(0)
    for i in range(8):
        byte = f.op("u8", "buffer.load", source, f.const(start + i, "usize"))
        part = f.op("u64", "int.shl.checked", f.cast(byte, "u64"), f.const(i * 8))
        value = f.op("u64", "bit.or", value, part)
    return value


def write_word(f, target, start, value):
    for i in range(8):
        part = f.op("u64", "int.shr.checked", value, f.const(i * 8))
        f.store(target, f.const(start + i), f.cast(part, "u8"))


def generate():
    p = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_clock_millis_v1"]
    f = Function(p, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    raw, out, scratch = f.input
    f.branch(f.compare("eq", f.length(raw), f.const(16)), "timespec", [raw, out], "frame")
    raw, out = f.block("timespec", ["readbuf", "mutbuf"])
    sec, nano = read_word(f, raw, 0), read_word(f, raw, 8)
    f.branch(f.compare("lt", nano, f.const(1000000000)), "capacity", [out, sec, nano], "invalid")
    out, sec, nano = f.block("capacity", ["mutbuf", "u64", "u64"])
    f.branch(f.compare("ge", f.length(out), f.const(16)), "epoch", [out, sec, nano], "short")
    out, sec, nano = f.block("epoch", ["mutbuf", "u64", "u64"])
    f.branch(f.compare("lt", sec, f.const(1 << 63)), "positive", [out, sec, nano], "negative", [out])
    out, = f.block("negative", ["mutbuf"])
    f.jump("publish", out, f.const(0), f.const(0))
    out, sec, nano = f.block("positive", ["mutbuf", "u64", "u64"])
    # Exact 64-by-1000 multiplication as two 32-bit limbs. All individual
    # products fit u64; explicit carries preserve the complete u128 result.
    mask = f.const((1 << 32) - 1)
    low_product = f.op("u64", "int.mul.wrap", f.op("u64", "bit.and", sec, mask), f.const(1000))
    high_product = f.op("u64", "int.mul.wrap", f.op("u64", "int.shr.checked", sec, f.const(32)), f.const(1000))
    shifted = f.op("u64", "int.shl.checked", f.op("u64", "bit.and", high_product, mask), f.const(32))
    low = f.add(low_product, shifted)
    carry = f.op("u64", "select", f.compare("lt", low, low_product), f.const(1), f.const(0))
    high = f.add(f.op("u64", "int.shr.checked", high_product, f.const(32)), carry)
    fraction = f.op("u64", "int.div.checked", nano, f.const(1000000))
    rounded = f.add(low, fraction)
    carry = f.op("u64", "select", f.compare("lt", rounded, low), f.const(1), f.const(0))
    f.jump("publish", out, rounded, f.add(high, carry))
    out, low, high = f.block("publish", ["mutbuf", "u64", "u64"])
    write_word(f, out, 0, low)
    write_word(f, out, 8, high)
    f.ret(f.const(0, "u32"))
    for label, status in (("frame", 100), ("short", 101), ("invalid", 102)):
        f.block(label, [])
        f.ret(f.const(status, "u32"))
    f.finish()
    return "\n".join(p) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generated = generate()
    if args.check:
        if SOURCE.read_text() != generated:
            raise SystemExit("Clock millis HIA source differs from its authoring input")
    else:
        SOURCE.write_text(generated)
