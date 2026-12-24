"""Author the genuine HIA complete Worker display-template implementation.

This generator writes HIA source only. Runtime validation, quoting, unsigned
decimal formatting, measurement and complete template emission are HIA.
"""
from pathlib import Path
import json

PROGRAM = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_workflow_templates_v1"]
MAX = (1 << 64) - 1


class Function:
    def __init__(self, name, types, result="u64"):
        self.result, self.n = result, 0
        self.input = self.args(types)
        signature = self.signature(self.input, types)
        self.lines = [f"fn {name}({signature}) -> ({result}) effects(read,write,trap) entry(entry)",
                      f"block entry({signature})"]

    def args(self, types):
        args = [f"v{i}" for i in range(self.n, self.n + len(types))]
        self.n += len(types)
        return args

    @staticmethod
    def signature(args, types):
        return ",".join(f"{arg}:{typ}" for arg, typ in zip(args, types, strict=True))

    def block(self, name, types):
        args = self.args(types)
        self.lines.append(f"block {name}({self.signature(args, types)})")
        return args

    def op(self, typ, opcode, *args, **attrs):
        value, = self.args([typ])
        suffix = " " + json.dumps(attrs, separators=(",", ":")) if attrs else ""
        self.lines.append(f"  {value}:{typ} = {opcode}({','.join(args)}){suffix}")
        return value

    def c(self, value, typ="u64"):
        return self.op(typ, "const", value=value)

    def call(self, name, *args):
        return self.op("u64", "call", *args, function=name)

    def cast(self, value, typ):
        return self.op(typ, "int.cast", value, mode="wrap")

    def add(self, a, b):
        return self.op("u64", "int.add.wrap", a, b)

    def sub(self, a, b):
        return self.op("u64", "int.sub.wrap", a, b)

    def cmp(self, name, a, b):
        return self.op("bool", "compare." + name, a, b)

    def load(self, buf, at):
        return self.op("u8", "buffer.load", buf, self.cast(at, "usize"))

    def store(self, buf, at, byte):
        self.lines.append(f"  _ = buffer.store({buf},{self.cast(at, 'usize')},{byte})")

    def read(self, buf, at):
        return self.call("tr_read", buf, self.c(at))

    def jump(self, label, *args):
        self.lines.append(f"  jump {label}({','.join(args)})")

    def branch(self, condition, yes, ys, no, ns):
        self.lines.append(f"  branch {condition} {yes}({','.join(ys)}) {no}({','.join(ns)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def finish(self):
        PROGRAM.extend(self.lines + ["end"])


def length(f, buf):
    return f.cast(f.op("usize", "buffer.len", buf), "u64")


def all_of(f, values):
    result = values[0]
    for value in values[1:]:
        result = f.op("bool", "bool.and", result, value)
    return result


# Public ABI. No writable span is touched before complete validation and exact
# output-capacity admission. The third span is unused and always preserved.
f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
raw, out, work = f.input
f.branch(f.cmp("ge", length(f, raw), f.c(48)), "header", [raw, out], "bad", [])
raw, out = f.block("header", ["readbuf", "mutbuf"])
kind, nonce = f.read(raw, 8), f.read(raw, 24)
kind_ok = f.op("bool", "bool.or", f.cmp("eq", kind, f.c(1)), f.cmp("eq", kind, f.c(2)))
nonce_ok = f.op("bool", "bool.or", f.cmp("eq", kind, f.c(1)), f.cmp("eq", nonce, f.c(0)))
valid = all_of(f, [f.cmp("eq", f.read(raw, 0), f.c(int.from_bytes(b"WFTMPL01", "little"))),
                   kind_ok, nonce_ok, f.cmp("le", f.read(raw, 32), f.sub(length(f, raw), f.c(48)))])
f.branch(valid, "extent", [raw, out], "bad", [])
raw, out = f.block("extent", ["readbuf", "mutbuf"])
first, second = f.read(raw, 32), f.read(raw, 40)
remainder = f.sub(f.sub(length(f, raw), f.c(48)), first)
f.branch(f.cmp("eq", second, remainder), "utf8", [raw, out, first, second], "bad", [])
raw, out, first, second = f.block("utf8", ["readbuf", "mutbuf", "u64", "u64"])
second_at = f.add(f.c(48), first)
valid = all_of(f, [f.cmp("eq", f.call("value_utf8", raw, f.c(48), first), f.c(1)),
                   f.cmp("eq", f.call("value_utf8", raw, second_at, second), f.c(1))])
f.branch(valid, "measure", [raw, out, first, second], "bad", [])
raw, out, first, second = f.block("measure", ["readbuf", "mutbuf", "u64", "u64"])
one_size = f.call("wft_token_size", raw, f.c(48), first)
two_size = f.call("wft_token_size", raw, f.add(f.c(48), first), second)
task_size = f.call("wft_decimal_size", f.read(raw, 16))
nonce_size = f.call("wft_decimal_size", f.read(raw, 24))
commit_extra = f.add(f.c(1), nonce_size)
extra = f.op("u64", "select", f.cmp("eq", f.read(raw, 8), f.c(1)), commit_extra, f.c(0))
# 8-byte length prefix, 27-byte literal and two separating spaces.
needed = f.call("wft_checked_add", f.c(37), task_size)
for size in (one_size, two_size, extra):
    needed = f.call("wft_checked_add", needed, size)
f.branch(f.cmp("ne", needed, f.c(MAX)), "capacity", [raw, out, first, second, one_size, two_size, needed], "overflow", [])
types = ["readbuf", "mutbuf"] + ["u64"] * 5
raw, out, first, second, one_size, two_size, needed = f.block("capacity", types)
f.branch(f.cmp("ge", length(f, out), needed), "emit", [raw, out, first, second, one_size, two_size, needed], "short", [])
raw, out, first, second, one_size, two_size, needed = f.block("emit", types)
f.call("tr_put", out, f.c(0), f.sub(needed, f.c(8)))
position = f.call("wft_prefix", out, f.read(raw, 8))
position = f.call("wft_decimal_write", out, position, f.read(raw, 16))
f.store(out, position, f.c(32, "u8"))
position = f.call("wft_token_write", raw, f.c(48), first, out, f.add(position, f.c(1)), one_size)
f.store(out, position, f.c(32, "u8"))
position = f.call("wft_token_write", raw, f.add(f.c(48), first), second, out, f.add(position, f.c(1)), two_size)
f.branch(f.cmp("eq", f.read(raw, 8), f.c(1)), "nonce", [raw, out, position], "done", [])
raw, out, position = f.block("nonce", ["readbuf", "mutbuf", "u64"])
f.store(out, position, f.c(32, "u8"))
f.call("wft_decimal_write", out, f.add(position, f.c(1)), f.read(raw, 24))
f.jump("done")
for label, status in (("done", 0), ("bad", 100), ("short", 102), ("overflow", 103)):
    f.block(label, [])
    f.ret(f.c(status, "u32"))
f.finish()


f = Function("wft_checked_add", ["u64", "u64"])
a, b = f.input
limit = f.sub(f.c(MAX), a)
f.branch(all_of(f, [f.cmp("ne", a, f.c(MAX)), f.cmp("lt", b, limit)]), "good", [a, b], "bad", [])
a, b = f.block("good", ["u64", "u64"])
f.ret(f.add(a, b))
f.block("bad", [])
f.ret(f.c(MAX))
f.finish()


f = Function("wft_safe", ["u8"])
byte, = f.input
safe = f.cmp("eq", byte, f.c(95, "u8"))
for lo, hi in ((48, 57), (65, 90), (97, 122), (45, 47), (58, 58), (64, 64), (43, 43), (61, 61)):
    pair = all_of(f, [f.cmp("ge", byte, f.c(lo, "u8")), f.cmp("le", byte, f.c(hi, "u8"))])
    safe = f.op("bool", "bool.or", safe, pair)
f.ret(f.op("u64", "select", safe, f.c(1), f.c(0)))
f.finish()


f = Function("wft_token_size", ["readbuf", "u64", "u64"])
raw, start, count = f.input
empty = f.op("u64", "select", f.cmp("eq", count, f.c(0)), f.c(1), f.c(0))
f.jump("loop", raw, start, count, f.c(0), f.c(0), empty)
types = ["readbuf"] + ["u64"] * 5
raw, start, count, index, expansion, quoted = f.block("loop", types)
f.branch(f.cmp("lt", index, count), "byte", [raw, start, count, index, expansion, quoted], "finish", [count, expansion, quoted])
raw, start, count, index, expansion, quoted = f.block("byte", types)
byte = f.load(raw, f.add(start, index))
is_quote = f.cmp("eq", byte, f.c(39, "u8"))
delta = f.op("u64", "select", is_quote, f.c(3), f.c(0))
expansion = f.call("wft_checked_add", expansion, delta)
unsafe = f.cmp("eq", f.call("wft_safe", byte), f.c(0))
quoted = f.op("u64", "select", unsafe, f.c(1), quoted)
f.branch(f.cmp("ne", expansion, f.c(MAX)), "loop", [raw, start, count, f.add(index, f.c(1)), expansion, quoted], "overflow", [])
count, expansion, quoted = f.block("finish", ["u64", "u64", "u64"])
extra = f.op("u64", "select", f.cmp("eq", quoted, f.c(1)), f.call("wft_checked_add", expansion, f.c(2)), f.c(0))
f.ret(f.call("wft_checked_add", count, extra))
f.block("overflow", [])
f.ret(f.c(MAX))
f.finish()


f = Function("wft_decimal_size", ["u64"])
value, = f.input
f.jump("loop", value, f.c(1))
value, size = f.block("loop", ["u64", "u64"])
f.branch(f.cmp("ge", value, f.c(10)), "next", [value, size], "done", [size])
value, size = f.block("next", ["u64", "u64"])
f.jump("loop", f.op("u64", "int.div.checked", value, f.c(10)), f.add(size, f.c(1)))
size, = f.block("done", ["u64"])
f.ret(size)
f.finish()


f = Function("wft_decimal_write", ["mutbuf", "u64", "u64"])
out, start, value = f.input
end = f.add(start, f.call("wft_decimal_size", value))
f.jump("loop", out, value, end, end)
out, value, position, end = f.block("loop", ["mutbuf", "u64", "u64", "u64"])
position = f.sub(position, f.c(1))
digit = f.op("u64", "int.rem.checked", value, f.c(10))
f.store(out, position, f.cast(f.add(digit, f.c(48)), "u8"))
remaining = f.op("u64", "int.div.checked", value, f.c(10))
f.branch(f.cmp("ne", remaining, f.c(0)), "loop", [out, remaining, position, end], "done", [end])
end, = f.block("done", ["u64"])
f.ret(end)
f.finish()


f = Function("wft_prefix", ["mutbuf", "u64"])
out, kind = f.input
f.branch(f.cmp("eq", kind, f.c(1)), "commit", [out], "reveal", [out])
for label, literal in (("commit", b"trnm-node tx commit-result "), ("reveal", b"trnm-node tx reveal-result ")):
    assert len(literal) == 27
    out, = f.block(label, ["mutbuf"])
    for offset, byte in enumerate(literal, 8):
        f.store(out, f.c(offset), f.c(byte, "u8"))
    f.ret(f.c(35))
f.finish()


f = Function("wft_token_write", ["readbuf", "u64", "u64", "mutbuf", "u64", "u64"])
raw, start, count, out, position, measured = f.input
quoted = f.op("u64", "select", f.cmp("ne", measured, count), f.c(1), f.c(0))
f.branch(f.cmp("eq", quoted, f.c(1)), "opening", [raw, start, count, out, position, quoted], "loop", [raw, start, count, out, position, quoted, f.c(0)])
types = ["readbuf", "u64", "u64", "mutbuf", "u64", "u64"]
raw, start, count, out, position, quoted = f.block("opening", types)
f.store(out, position, f.c(39, "u8"))
f.jump("loop", raw, start, count, out, f.add(position, f.c(1)), quoted, f.c(0))
types += ["u64"]
raw, start, count, out, position, quoted, index = f.block("loop", types)
f.branch(f.cmp("lt", index, count), "byte", [raw, start, count, out, position, quoted, index], "end", [out, position, quoted])
raw, start, count, out, position, quoted, index = f.block("byte", types)
byte = f.load(raw, f.add(start, index))
f.branch(f.cmp("eq", byte, f.c(39, "u8")), "escape", [raw, start, count, out, position, quoted, index], "copy", [raw, start, count, out, position, quoted, index, byte])
raw, start, count, out, position, quoted, index = f.block("escape", types)
for offset, byte in enumerate(b"'\\''"):
    f.store(out, f.add(position, f.c(offset)), f.c(byte, "u8"))
f.jump("loop", raw, start, count, out, f.add(position, f.c(4)), quoted, f.add(index, f.c(1)))
raw, start, count, out, position, quoted, index, byte = f.block("copy", types + ["u8"])
f.store(out, position, byte)
f.jump("loop", raw, start, count, out, f.add(position, f.c(1)), quoted, f.add(index, f.c(1)))
out, position, quoted = f.block("end", ["mutbuf", "u64", "u64"])
f.branch(f.cmp("eq", quoted, f.c(1)), "closing", [out, position], "done", [position])
out, position = f.block("closing", ["mutbuf", "u64"])
f.store(out, position, f.c(39, "u8"))
f.jump("done", f.add(position, f.c(1)))
position, = f.block("done", ["u64"])
f.ret(position)
f.finish()


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    destination = root / "hia/src/worker_agent/workflow_templates.hepta"
    destination.write_text("\n".join(PROGRAM) + "\n")
