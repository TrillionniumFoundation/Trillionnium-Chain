"""Author genuine HIA for the complete typed ingress JSONL encoder.

This generator supplies source syntax only. All measurement, field dispatch,
UTF-8 admission, integer formatting, JSON escaping, and emission run in HIA.
"""
from pathlib import Path
import json

MAX_BYTES = 64 << 20
MAGIC = int.from_bytes(b"WJINGE01", "little")
FIELDS = [
    ("request_id", "string"), ("task_id", "u64"),
    ("channel", "string"), ("user_id", "string"),
    ("session_id", "string"), ("text", "string"),
    ("idempotency_key", "string"), ("status", "string"),
    ("created_at_unix_ms", "u128"), ("assigned_worker", "option_string"),
    ("assigned_at_unix_ms", "option_u128"), ("model_output", "option_string"),
    ("provider_request_id", "option_string"),
    ("provenance_schema_version", "option_string"),
    ("llm_provenance", "option_provenance"), ("result_hash", "option_string"),
    ("verifier_status", "option_string"), ("resolution_code", "option_string"),
    ("commit_tx_hash", "option_string"), ("reveal_tx_hash", "option_string"),
    ("adapter_error", "option_string"), ("reputation_delta", "option_i32"),
]
PROVENANCE = [(name, "option_string") for name in
              ("provider", "model", "adapter", "agent_protocol", "compliance_profile")]
PROGRAM = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ingress_encode_v1"]


class Function:
    def __init__(self, name, types, result="u64"):
        self.name, self.result, self.n = name, result, 0
        args = self.args(types)
        self.lines = [f"fn {name}({self.signature(args, types)}) -> ({result}) effects(read,write,trap) entry(entry)",
                      f"block entry({self.signature(args, types)})"]
        self.input = args

    def args(self, types):
        out = [f"v{i}" for i in range(self.n, self.n + len(types))]
        self.n += len(types)
        return out

    @staticmethod
    def signature(args, types):
        return ",".join(f"{a}:{t}" for a, t in zip(args, types, strict=True))

    def block(self, name, types):
        args = self.args(types)
        self.lines.append(f"block {name}({self.signature(args, types)})")
        return args

    def op(self, typ, opcode, *args, **attributes):
        value, = self.args([typ])
        suffix = " " + json.dumps(attributes, separators=(",", ":")) if attributes else ""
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

    def cmp(self, op, a, b):
        return self.op("bool", "compare." + op, a, b)

    def load(self, buf, at):
        return self.op("u8", "buffer.load", buf, self.cast(at, "usize"))

    def store(self, buf, at, value):
        offset = self.cast(at, "usize")
        self.lines.append(f"  _ = buffer.store({buf},{offset},{value})")

    def get(self, buf, at):
        return self.call("jie_mread", buf, self.c(at))

    def put(self, buf, at, value):
        return self.call("jie_mput", buf, self.c(at), value)

    def jump(self, block, *args):
        self.lines.append(f"  jump {block}({','.join(args)})")

    def branch(self, condition, yes, ya, no, na):
        self.lines.append(f"  branch {condition} {yes}({','.join(ya)}) {no}({','.join(na)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def finish(self):
        PROGRAM.extend(self.lines + ["end"])


for name, typ in (("jie_read", "readbuf"), ("jie_mread", "mutbuf")):
    f = Function(name, [typ, "u64"])
    buf, start = f.input
    f.jump("loop", buf, start, f.c(0), f.c(0))
    buf, start, index, word = f.block("loop", [typ, "u64", "u64", "u64"])
    byte = f.cast(f.load(buf, f.add(start, index)), "u64")
    shift = f.op("u64", "int.mul.wrap", index, f.c(8))
    part = f.op("u64", "int.shl.checked", byte, shift)
    merged = f.op("u64", "bit.or", word, part)
    next_ = f.add(index, f.c(1))
    f.branch(f.cmp("eq", next_, f.c(8)), "done", [merged], "loop", [buf, start, next_, merged])
    value, = f.block("done", ["u64"])
    f.ret(value)
    f.finish()

f = Function("jie_mput", ["mutbuf", "u64", "u64"])
buf, start, word = f.input
f.jump("loop", buf, start, word, f.c(0))
buf, start, word, index = f.block("loop", ["mutbuf", "u64", "u64", "u64"])
f.store(buf, f.add(start, index), f.cast(word, "u8"))
next_ = f.add(index, f.c(1))
rest = f.op("u64", "int.shr.checked", word, f.c(8))
f.branch(f.cmp("eq", next_, f.c(8)), "done", [], "loop", [buf, start, rest, next_])
f.block("done", [])
f.ret(f.c(0))
f.finish()

# Cursor admission is independent from value decoding. A refused span never
# supplies an index to buffer.load, and preserves the first failure category.
f = Function("jie_take", ["readbuf", "mutbuf", "u64"])
inp, state, count = f.input
f.branch(f.cmp("eq", f.get(state, 16), f.c(0)), "check", [inp, state, count], "bad", [])
inp, state, count = f.block("check", ["readbuf", "mutbuf", "u64"])
start = f.get(state, 0)
length = f.cast(f.op("usize", "buffer.len", inp), "u64")
f.branch(f.cmp("le", start, length), "remaining", [state, count, start, length], "malformed", [state])
state, count, start, length = f.block("remaining", ["mutbuf", "u64", "u64", "u64"])
f.branch(f.cmp("le", count, f.sub(length, start)), "admit", [state, count, start], "malformed", [state])
state, count, start = f.block("admit", ["mutbuf", "u64", "u64"])
f.put(state, 0, f.add(start, count))
f.ret(start)
state, = f.block("malformed", ["mutbuf"])
f.put(state, 16, f.c(1))
f.jump("bad")
f.block("bad", [])
f.ret(f.c((1 << 64) - 1))
f.finish()

# Reserve is used in both passes. No output byte is written during measurement.
f = Function("jie_reserve", ["mutbuf", "u64"])
state, count = f.input
f.branch(f.cmp("eq", f.get(state, 16), f.c(0)), "check", [state, count], "bad", [])
state, count = f.block("check", ["mutbuf", "u64"])
start = f.get(state, 8)
room = f.sub(f.c(MAX_BYTES), start)
f.branch(f.cmp("le", count, room), "admit", [state, count, start], "capacity", [state])
state, count, start = f.block("admit", ["mutbuf", "u64", "u64"])
f.put(state, 8, f.add(start, count))
f.ret(start)
state, = f.block("capacity", ["mutbuf"])
f.put(state, 16, f.c(4))
f.jump("bad")
f.block("bad", [])
f.ret(f.c((1 << 64) - 1))
f.finish()

f = Function("jie_word", ["mutbuf", "mutbuf", "u64", "u64"])
out, state, word, count = f.input
start = f.call("jie_reserve", state, count)
okay = f.cmp("ne", start, f.c((1 << 64) - 1))
writing = f.cmp("eq", f.get(state, 24), f.c(1))
f.branch(f.op("bool", "bool.and", okay, writing), "write", [out, start, word, count], "done", [])
out, start, word, count = f.block("write", ["mutbuf", "u64", "u64", "u64"])
f.call("value_word", out, start, count, word)
f.jump("done")
f.block("done", [])
f.ret(f.c(0))
f.finish()

LITERALS = {}
def literal(raw):
    raw = raw.encode() if isinstance(raw, str) else raw
    if raw in LITERALS:
        return LITERALS[raw]
    name = "jie_literal_" + str(len(LITERALS))
    LITERALS[raw] = name
    f = Function(name, ["mutbuf", "mutbuf"])
    out, state = f.input
    for at in range(0, len(raw), 8):
        block = raw[at:at + 8]
        f.call("jie_word", out, state, f.c(int.from_bytes(block, "little")), f.c(len(block)))
    f.ret(f.c(0))
    f.finish()
    return name

NULL = literal(b"null")

f = Function("jie_number_bytes", ["mutbuf", "mutbuf", "u64"])
out, state, count = f.input
start = f.call("jie_reserve", state, count)
okay = f.cmp("ne", start, f.c((1 << 64) - 1))
writing = f.cmp("eq", f.get(state, 24), f.c(1))
f.branch(f.op("bool", "bool.and", okay, writing), "loop", [out, state, start, count, f.c(0)], "done", [])
out, state, start, count, index = f.block("loop", ["mutbuf", "mutbuf", "u64", "u64", "u64"])
f.branch(f.cmp("lt", index, count), "byte", [out, state, start, count, index], "done", [])
out, state, start, count, index = f.block("byte", ["mutbuf", "mutbuf", "u64", "u64", "u64"])
f.store(out, f.add(start, index), f.load(state, f.add(f.c(64), index)))
f.jump("loop", out, state, start, count, f.add(index, f.c(1)))
f.block("done", [])
f.ret(f.c(0))
f.finish()

for kind, width in (("u64", 8), ("u128", 16), ("i32", 4)):
    f = Function("jie_" + kind, ["readbuf", "mutbuf", "mutbuf"])
    inp, out, state = f.input
    pos = f.call("jie_take", inp, state, f.c(width))
    f.branch(f.cmp("ne", pos, f.c((1 << 64) - 1)), "number", [inp, out, state, pos], "done", [])
    inp, out, state, pos = f.block("number", ["readbuf", "mutbuf", "mutbuf", "u64"])
    if kind == "i32":
        value = f.c(0)
        for at in range(4):
            byte = f.cast(f.load(inp, f.add(pos, f.c(at))), "u64")
            part = f.op("u64", "int.shl.checked", byte, f.c(at * 8))
            value = f.op("u64", "bit.or", value, part)
        negative = f.cmp("ge", value, f.c(1 << 31))
        f.branch(negative, "negative", [out, state, value], "positive", [out, state, value])
        out, state, value = f.block("negative", ["mutbuf", "mutbuf", "u64"])
        f.call("jie_word", out, state, f.c(45), f.c(1))
        f.jump("positive", out, state, f.sub(f.c(1 << 32), value))
        out, state, value = f.block("positive", ["mutbuf", "mutbuf", "u64"])
        count = f.call("bt_u64", state, f.c(64), value, f.c(0))
    else:
        lo = f.call("jie_read", inp, pos)
        if kind == "u128":
            hi = f.call("jie_read", inp, f.add(pos, f.c(8)))
            count = f.call("bt_u128", state, f.c(64), lo, hi, f.c(0))
        else:
            count = f.call("bt_u64", state, f.c(64), lo, f.c(0))
    f.call("jie_number_bytes", out, state, count)
    f.jump("done")
    f.block("done", [])
    f.ret(f.c(0))
    f.finish()

# This map exactly follows serde_json's compact string formatter: slash and
# non-ASCII UTF-8 are unchanged; five controls use short escapes; other C0
# bytes use lowercase hexadecimal.
f = Function("jie_escape", ["u64"])
byte, = f.input
for at, (value, escaped) in enumerate(((34, 34), (92, 92), (8, 98), (9, 116), (10, 110), (12, 102), (13, 114))):
    f.branch(f.cmp("eq", byte, f.c(value)), f"hit{at}", [], f"next{at}", [byte])
    f.block(f"hit{at}", [])
    f.ret(f.c(escaped))
    byte, = f.block(f"next{at}", ["u64"])
f.ret(f.c(0))
f.finish()

f = Function("jie_string", ["readbuf", "mutbuf", "mutbuf"])
inp, out, state = f.input
header = f.call("jie_take", inp, state, f.c(8))
f.branch(f.cmp("ne", header, f.c((1 << 64) - 1)), "length", [inp, out, state, header], "done", [])
inp, out, state, header = f.block("length", ["readbuf", "mutbuf", "mutbuf", "u64"])
length = f.call("jie_read", inp, header)
start = f.call("jie_take", inp, state, length)
f.branch(f.cmp("ne", start, f.c((1 << 64) - 1)), "utf8", [inp, out, state, start, length], "done", [])
inp, out, state, start, length = f.block("utf8", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
valid = f.call("value_utf8", inp, start, length)
f.branch(f.cmp("eq", valid, f.c(1)), "measure", [inp, out, state, start, length, f.c(0), f.c(2)], "malformed", [state])
inp, out, state, start, length, index, encoded = f.block("measure", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64"])
f.branch(f.cmp("lt", index, length), "measure_byte", [inp, out, state, start, length, index, encoded], "reserve", [inp, out, state, start, length, encoded])
inp, out, state, start, length, index, encoded = f.block("measure_byte", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64"])
byte = f.cast(f.load(inp, f.add(start, index)), "u64")
escape = f.call("jie_escape", byte)
plain_count = f.op("u64", "select", f.cmp("lt", byte, f.c(32)), f.c(6), f.c(1))
count = f.op("u64", "select", f.cmp("ne", escape, f.c(0)), f.c(2), plain_count)
total = f.add(encoded, count)
f.branch(f.cmp("le", total, f.c(MAX_BYTES)), "measure", [inp, out, state, start, length, f.add(index, f.c(1)), total], "capacity", [state])
inp, out, state, start, length, encoded = f.block("reserve", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64"])
position = f.call("jie_reserve", state, encoded)
okay = f.cmp("ne", position, f.c((1 << 64) - 1))
writing = f.cmp("eq", f.get(state, 24), f.c(1))
f.branch(f.op("bool", "bool.and", okay, writing), "quote", [inp, out, state, start, length, position], "done", [])
inp, out, state, start, length, position = f.block("quote", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64"])
f.store(out, position, f.c(34, "u8"))
f.jump("write", inp, out, state, start, length, f.c(0), f.add(position, f.c(1)))
inp, out, state, start, length, index, position = f.block("write", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64"])
f.branch(f.cmp("lt", index, length), "write_byte", [inp, out, state, start, length, index, position], "close", [out, position])
inp, out, state, start, length, index, position = f.block("write_byte", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64"])
byte = f.cast(f.load(inp, f.add(start, index)), "u64")
escape = f.call("jie_escape", byte)
f.branch(f.cmp("ne", escape, f.c(0)), "short", [inp, out, state, start, length, index, position, escape], "other", [inp, out, state, start, length, index, position, byte])
inp, out, state, start, length, index, position, escape = f.block("short", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64", "u64"])
f.store(out, position, f.c(92, "u8"))
f.store(out, f.add(position, f.c(1)), f.cast(escape, "u8"))
f.jump("write", inp, out, state, start, length, f.add(index, f.c(1)), f.add(position, f.c(2)))
inp, out, state, start, length, index, position, byte = f.block("other", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64", "u64"])
f.branch(f.cmp("lt", byte, f.c(32)), "hex", [inp, out, state, start, length, index, position, byte], "plain", [inp, out, state, start, length, index, position, byte])
inp, out, state, start, length, index, position, byte = f.block("hex", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64", "u64"])
for at, value in enumerate(b"\\u00"):
    f.store(out, f.add(position, f.c(at)), f.c(value, "u8"))
hi = f.op("u64", "int.shr.checked", byte, f.c(4))
lo = f.op("u64", "bit.and", byte, f.c(15))
hexlo = f.op("u64", "select", f.cmp("lt", lo, f.c(10)), f.add(lo, f.c(48)), f.add(lo, f.c(87)))
f.store(out, f.add(position, f.c(4)), f.cast(f.add(hi, f.c(48)), "u8"))
f.store(out, f.add(position, f.c(5)), f.cast(hexlo, "u8"))
f.jump("write", inp, out, state, start, length, f.add(index, f.c(1)), f.add(position, f.c(6)))
inp, out, state, start, length, index, position, byte = f.block("plain", ["readbuf", "mutbuf", "mutbuf", "u64", "u64", "u64", "u64", "u64"])
f.store(out, position, f.cast(byte, "u8"))
f.jump("write", inp, out, state, start, length, f.add(index, f.c(1)), f.add(position, f.c(1)))
out, position = f.block("close", ["mutbuf", "u64"])
f.store(out, position, f.c(34, "u8"))
f.jump("done")
state, = f.block("malformed", ["mutbuf"])
f.put(state, 16, f.c(1))
f.jump("done")
state, = f.block("capacity", ["mutbuf"])
f.put(state, 16, f.c(4))
f.jump("done")
f.block("done", [])
f.ret(f.c(0))
f.finish()

for kind in ("string", "u128", "i32", "provenance"):
    f = Function("jie_option_" + kind, ["readbuf", "mutbuf", "mutbuf"])
    inp, out, state = f.input
    pos = f.call("jie_take", inp, state, f.c(1))
    f.branch(f.cmp("ne", pos, f.c((1 << 64) - 1)), "tag", [inp, out, state, pos], "done", [])
    inp, out, state, pos = f.block("tag", ["readbuf", "mutbuf", "mutbuf", "u64"])
    tag = f.load(inp, pos)
    f.branch(f.cmp("eq", tag, f.c(0, "u8")), "none", [out, state], "some_check", [inp, out, state, tag])
    out, state = f.block("none", ["mutbuf", "mutbuf"])
    f.call(NULL, out, state)
    f.jump("done")
    inp, out, state, tag = f.block("some_check", ["readbuf", "mutbuf", "mutbuf", "u8"])
    f.branch(f.cmp("eq", tag, f.c(1, "u8")), "some", [inp, out, state], "malformed", [state])
    inp, out, state = f.block("some", ["readbuf", "mutbuf", "mutbuf"])
    f.call("jie_" + kind, inp, out, state)
    f.jump("done")
    state, = f.block("malformed", ["mutbuf"])
    f.put(state, 16, f.c(1))
    f.jump("done")
    f.block("done", [])
    f.ret(f.c(0))
    f.finish()

for name, fields in (("provenance", PROVENANCE), ("record", FIELDS)):
    headers = [literal(("{" if at == 0 else ",") + json.dumps(key) + ":")
               for at, (key, _) in enumerate(fields)]
    closing = literal("}" if name == "provenance" else "}\n")
    f = Function("jie_" + name, ["readbuf", "mutbuf", "mutbuf"])
    inp, out, state = f.input
    for header, (_, kind) in zip(headers, fields, strict=True):
        f.call(header, out, state)
        f.call("jie_" + kind, inp, out, state)
    f.call(closing, out, state)
    f.ret(f.c(0))
    f.finish()

f = Function("jie_run", ["readbuf", "mutbuf", "mutbuf", "u64"])
inp, out, state, count = f.input
f.jump("loop", inp, out, state, count, f.c(0))
inp, out, state, count, index = f.block("loop", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
f.branch(f.cmp("lt", index, count), "record", [inp, out, state, count, index], "end_input", [inp, state])
inp, out, state, count, index = f.block("record", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
f.call("jie_record", inp, out, state)
status = f.get(state, 16)
f.branch(f.cmp("eq", status, f.c(0)), "loop", [inp, out, state, count, f.add(index, f.c(1))], "done", [status])
inp, state = f.block("end_input", ["readbuf", "mutbuf"])
length = f.cast(f.op("usize", "buffer.len", inp), "u64")
status = f.op("u64", "select", f.cmp("eq", f.get(state, 0), length), f.c(0), f.c(1))
f.put(state, 16, status)
f.jump("done", status)
status, = f.block("done", ["u64"])
f.ret(status)
f.finish()

f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
inp, out, state = f.input
length = f.cast(f.op("usize", "buffer.len", inp), "u64")
valid_size = f.op("bool", "bool.and", f.cmp("ge", length, f.c(16)), f.cmp("le", length, f.c((1 << 63) - 1)))
f.branch(valid_size, "magic", [inp, out, state], "error", [f.c(1)])
inp, out, state = f.block("magic", ["readbuf", "mutbuf", "mutbuf"])
magic = f.call("jie_read", inp, f.c(0))
f.branch(f.cmp("eq", magic, f.c(MAGIC)), "count", [inp, out, state], "error", [f.c(1)])
inp, out, state = f.block("count", ["readbuf", "mutbuf", "mutbuf"])
count = f.call("jie_read", inp, f.c(8))
f.branch(f.cmp("le", count, f.c(100000)), "workspace", [inp, out, state, count], "error", [f.c(3)])
inp, out, state, count = f.block("workspace", ["readbuf", "mutbuf", "mutbuf", "u64"])
capacity = f.cast(f.op("usize", "buffer.len", state), "u64")
f.branch(f.cmp("ge", capacity, f.c(128)), "measure", [inp, out, state, count], "error", [f.c(5)])
inp, out, state, count = f.block("measure", ["readbuf", "mutbuf", "mutbuf", "u64"])
for offset, value in ((0, 16), (8, 0), (16, 0), (24, 0)):
    f.put(state, offset, f.c(value))
status = f.call("jie_run", inp, out, state, count)
f.branch(f.cmp("eq", status, f.c(0)), "capacity", [inp, out, state, count], "error", [status])
inp, out, state, count = f.block("capacity", ["readbuf", "mutbuf", "mutbuf", "u64"])
needed = f.get(state, 8)
capacity = f.cast(f.op("usize", "buffer.len", out), "u64")
f.branch(f.cmp("ge", capacity, needed), "emit", [inp, out, state, count, needed], "error", [f.c(2)])
inp, out, state, count, needed = f.block("emit", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
for offset, value in ((0, 16), (8, 0), (16, 0), (24, 1)):
    f.put(state, offset, f.c(value))
status = f.call("jie_run", inp, out, state, count)
f.branch(f.cmp("eq", status, f.c(0)), "success", [needed], "error", [status])
needed, = f.block("success", ["u64"])
f.ret(f.cast(needed, "u32"))
status, = f.block("error", ["u64"])
f.ret(f.cast(f.sub(f.c(1 << 32), status), "u32"))
f.finish()


if __name__ == "__main__":
    import sys
    destination = Path(sys.argv[1])
    # The stock Selfhost borrowed ABI admits f0 only as the first function.
    entry_index = next(i for i, line in enumerate(PROGRAM) if line.startswith("fn f0("))
    ordered = PROGRAM[:1] + PROGRAM[entry_index:] + PROGRAM[1:entry_index]
    destination.write_text("\n".join(ordered) + "\n")
    print(json.dumps({"path": str(destination), "bytes": destination.stat().st_size,
                      "functions": sum(line.startswith("fn ") for line in PROGRAM)}))
