"""Author the complete typed ingress mutation between snapshot read and CAS.

Python supplies HIA syntax only. The emitted native program checks the private
transport, visits every typed field, chooses matching records, executes the
original HIA state machine and emits complete updated wire or its first error.
The existing component manifest and every imported function remain unchanged.
"""
from __future__ import annotations
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
BAD = (1 << 64) - 1
MAX_SPAN = (1 << 63) - 1
MAGIC = int.from_bytes(b"WJIGFU01", "little")
WIRE = int.from_bytes(b"WJINGE01", "little")
RESULT = int.from_bytes(b"WJIGFR01", "little")
FIELDS = ("string", "u64", "string", "string", "string", "string", "string",
          "string", "u128", "option_string", "option_u128", "option_string",
          "option_string", "option_string", "option_provenance", "option_string",
          "option_string", "option_string", "option_string", "option_string",
          "option_string", "option_i32")
PROGRAM = []


class Function:
    def __init__(self, name, types, result="u64"):
        self.n = 0
        self.input = self.args(types)
        signature = self.signature(self.input, types)
        self.lines = [f"fn {name}({signature}) -> ({result}) effects(read,write,trap) entry(entry)",
                      f"block entry({signature})"]

    def args(self, types):
        names = [f"v{i}" for i in range(self.n, self.n + len(types))]
        self.n += len(types)
        return names

    @staticmethod
    def signature(names, types):
        return ",".join(f"{name}:{typ}" for name, typ in zip(names, types, strict=True))

    def block(self, name, types):
        names = self.args(types)
        self.lines.append(f"block {name}({self.signature(names, types)})")
        return names

    def op(self, typ, opcode, *args, **attributes):
        name, = self.args([typ])
        suffix = " " + json.dumps(attributes, separators=(",", ":")) if attributes else ""
        self.lines.append(f"  {name}:{typ} = {opcode}({','.join(args)}){suffix}")
        return name

    def c(self, value, typ="u64"):
        return self.op(typ, "const", value=value)

    def call(self, name, *args, result="u64"):
        return self.op(result, "call", *args, function=name)

    def cast(self, value, typ):
        return self.op(typ, "int.cast", value, mode="wrap")

    def add(self, left, right):
        return self.op("u64", "int.add.wrap", left, right)

    def sub(self, left, right):
        return self.op("u64", "int.sub.wrap", left, right)

    def cmp(self, op, left, right):
        return self.op("bool", "compare." + op, left, right)

    def load(self, buf, offset):
        return self.op("u8", "buffer.load", buf, self.cast(offset, "usize"))

    def store(self, buf, offset, value):
        index = self.cast(offset, "usize")
        self.lines.append(f"  _ = buffer.store({buf},{index},{value})")

    def read(self, buf, offset):
        return self.call("rs_read64", buf, self.c(offset) if isinstance(offset, int) else offset)

    def get(self, work, offset):
        return self.call("giu_mread", work, self.c(offset))

    def put(self, work, offset, value):
        return self.call("rs_write64", work, self.c(offset), value)

    def length(self, buf):
        return self.cast(self.op("usize", "buffer.len", buf), "u64")

    def jump(self, name, *args):
        self.lines.append(f"  jump {name}({','.join(args)})")

    def branch(self, condition, yes, yes_args, no, no_args):
        self.lines.append(f"  branch {condition} {yes}({','.join(yes_args)}) {no}({','.join(no_args)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def finish(self):
        PROGRAM.append("\n".join(self.lines + ["end"]) + "\n")


def all_of(f, conditions):
    value = conditions[0]
    for condition in conditions[1:]:
        value = f.op("bool", "bool.and", value, condition)
    return value


def any_of(f, conditions):
    value = conditions[0]
    for condition in conditions[1:]:
        value = f.op("bool", "bool.or", value, condition)
    return value


def emit_helpers():
    f = Function("giu_mread", ["mutbuf", "u64"])
    work, offset = f.input
    f.jump("loop", work, offset, f.c(0), f.c(0))
    work, offset, index, word = f.block("loop", ["mutbuf"] + ["u64"] * 3)
    byte = f.cast(f.load(work, f.add(offset, index)), "u64")
    shift = f.op("u64", "int.mul.wrap", index, f.c(8))
    merged = f.op("u64", "bit.or", word, f.op("u64", "int.shl.checked", byte, shift))
    next_ = f.add(index, f.c(1))
    f.branch(f.cmp("eq", next_, f.c(8)), "done", [merged], "loop", [work, offset, next_, merged])
    word, = f.block("done", ["u64"]); f.ret(word); f.finish()

    f = Function("giu_bad", ["mutbuf"])
    work, = f.input; f.put(work, 8, f.c(100)); f.ret(f.c(BAD)); f.finish()

    f = Function("giu_take", ["readbuf", "mutbuf", "u64"])
    inp, work, count = f.input
    f.branch(f.cmp("eq", f.get(work, 8), f.c(0)), "check", [inp, work, count], "bad", [])
    inp, work, count = f.block("check", ["readbuf", "mutbuf", "u64"])
    begin, size = f.get(work, 0), f.length(inp)
    f.branch(f.cmp("le", begin, size), "room", [work, count, begin, size], "invalid", [work])
    work, count, begin, size = f.block("room", ["mutbuf"] + ["u64"] * 3)
    f.branch(f.cmp("le", count, f.sub(size, begin)), "admit", [work, count, begin], "invalid", [work])
    work, count, begin = f.block("admit", ["mutbuf", "u64", "u64"])
    f.put(work, 0, f.add(begin, count)); f.ret(begin)
    work, = f.block("invalid", ["mutbuf"]); f.call("giu_bad", work); f.jump("bad")
    f.block("bad", []); f.ret(f.c(BAD)); f.finish()

    f = Function("giu_string", ["readbuf", "mutbuf"])
    inp, work = f.input; begin = f.call("giu_take", inp, work, f.c(8))
    f.branch(f.cmp("ne", begin, f.c(BAD)), "length", [inp, work, begin], "done", [])
    inp, work, begin = f.block("length", ["readbuf", "mutbuf", "u64"])
    size = f.read(inp, begin); payload = f.call("giu_take", inp, work, size)
    f.branch(f.cmp("ne", payload, f.c(BAD)), "utf8", [inp, work, payload, size], "done", [])
    inp, work, payload, size = f.block("utf8", ["readbuf", "mutbuf", "u64", "u64"])
    valid = f.call("value_utf8", inp, payload, size)
    f.branch(f.cmp("eq", valid, f.c(1)), "done", [], "invalid", [work])
    work, = f.block("invalid", ["mutbuf"]); f.call("giu_bad", work); f.jump("done")
    f.block("done", []); f.ret(f.c(0)); f.finish()

    for kind, width in (("u64", 8), ("u128", 16), ("i32", 4)):
        f = Function("giu_" + kind, ["readbuf", "mutbuf"])
        inp, work = f.input; f.call("giu_take", inp, work, f.c(width)); f.ret(f.c(0)); f.finish()
    for kind in ("string", "u128", "i32", "provenance"):
        f = Function("giu_option_" + kind, ["readbuf", "mutbuf"])
        inp, work = f.input; begin = f.call("giu_take", inp, work, f.c(1))
        f.branch(f.cmp("ne", begin, f.c(BAD)), "tag", [inp, work, begin], "done", [])
        inp, work, begin = f.block("tag", ["readbuf", "mutbuf", "u64"])
        tag = f.load(inp, begin)
        f.branch(f.cmp("eq", tag, f.c(0, "u8")), "done", [], "present", [inp, work, tag])
        inp, work, tag = f.block("present", ["readbuf", "mutbuf", "u8"])
        f.branch(f.cmp("eq", tag, f.c(1, "u8")), "value", [inp, work], "invalid", [work])
        inp, work = f.block("value", ["readbuf", "mutbuf"])
        f.call("giu_" + kind, inp, work); f.jump("done")
        work, = f.block("invalid", ["mutbuf"]); f.call("giu_bad", work); f.jump("done")
        f.block("done", []); f.ret(f.c(0)); f.finish()
    f = Function("giu_provenance", ["readbuf", "mutbuf"])
    inp, work = f.input
    for _ in range(5): f.call("giu_option_string", inp, work)
    f.ret(f.c(0)); f.finish()

    f = Function("giu_reserve", ["mutbuf", "u64"])
    work, count = f.input; begin = f.get(work, 16)
    valid = all_of(f, [f.cmp("eq", f.get(work, 8), f.c(0)), f.cmp("le", begin, f.c(MAX_SPAN))])
    f.branch(valid, "room", [work, count, begin], "invalid", [work])
    work, count, begin = f.block("room", ["mutbuf", "u64", "u64"])
    f.branch(f.cmp("le", count, f.sub(f.c(MAX_SPAN), begin)), "admit", [work, count, begin], "invalid", [work])
    work, count, begin = f.block("admit", ["mutbuf", "u64", "u64"])
    f.put(work, 16, f.add(begin, count)); f.ret(begin)
    work, = f.block("invalid", ["mutbuf"]); f.ret(f.call("giu_bad", work)); f.finish()

    f = Function("giu_word", ["mutbuf", "mutbuf", "u64", "u64"])
    out, work, word, count = f.input; begin = f.call("giu_reserve", work, count)
    writing = all_of(f, [f.cmp("ne", begin, f.c(BAD)), f.cmp("eq", f.get(work, 152), f.c(1))])
    f.branch(writing, "loop", [out, begin, word, count, f.c(0)], "done", [])
    out, begin, word, count, index = f.block("loop", ["mutbuf"] + ["u64"] * 4)
    f.branch(f.cmp("lt", index, count), "byte", [out, begin, word, count, index], "done", [])
    out, begin, word, count, index = f.block("byte", ["mutbuf"] + ["u64"] * 4)
    f.store(out, f.add(begin, index), f.cast(word, "u8"))
    f.jump("loop", out, begin, f.op("u64", "int.shr.checked", word, f.c(8)), count, f.add(index, f.c(1)))
    f.block("done", []); f.ret(f.c(0)); f.finish()

    f = Function("giu_copy", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
    inp, out, work, source, count = f.input; begin = f.call("giu_reserve", work, count)
    writing = all_of(f, [f.cmp("ne", begin, f.c(BAD)), f.cmp("eq", f.get(work, 152), f.c(1))])
    f.branch(writing, "loop", [inp, out, source, begin, count, f.c(0)], "done", [])
    inp, out, source, begin, count, index = f.block("loop", ["readbuf", "mutbuf"] + ["u64"] * 4)
    f.branch(f.cmp("lt", index, count), "byte", [inp, out, source, begin, count, index], "done", [])
    inp, out, source, begin, count, index = f.block("byte", ["readbuf", "mutbuf"] + ["u64"] * 4)
    f.store(out, f.add(begin, index), f.load(inp, f.add(source, index)))
    f.jump("loop", inp, out, source, begin, count, f.add(index, f.c(1)))
    f.block("done", []); f.ret(f.c(0)); f.finish()

    f = Function("giu_state", ["readbuf", "u64", "u64"])
    inp, begin, size = f.input; f.jump("loop", inp, begin, size, f.c(0))
    inp, begin, size, state = f.block("loop", ["readbuf"] + ["u64"] * 3)
    f.branch(f.cmp("le", state, f.c(6)), "match", [inp, begin, size, state], "unknown", [])
    inp, begin, size, state = f.block("match", ["readbuf"] + ["u64"] * 3)
    match = f.call("rs_matches", inp, begin, size, state)
    f.branch(f.cmp("eq", match, f.c(1)), "known", [state], "loop", [inp, begin, size, f.add(state, f.c(1))])
    state, = f.block("known", ["u64"]); f.ret(state)
    f.block("unknown", []); f.ret(f.c(255)); f.finish()

    f = Function("giu_decide", ["readbuf", "mutbuf", "u64", "u64"])
    inp, work, begin, size = f.input
    first = all_of(f, [f.cmp("eq", f.get(work, 152), f.c(0)), f.cmp("eq", f.get(work, 40), f.c(0))])
    f.branch(first, "trim", [inp, work, begin, size], "done", [])
    inp, work, begin, size = f.block("trim", ["readbuf", "mutbuf", "u64", "u64"])
    start = f.call("or_trim_start", inp, begin, size)
    end = f.call("or_trim_end", inp, start, f.sub(f.add(begin, size), start))
    size = f.sub(end, start); state = f.call("giu_state", inp, start, size)
    f.branch(f.cmp("ne", state, f.c(255)), "transition", [work, state], "unknown", [work, start, size])
    work, state = f.block("transition", ["mutbuf", "u64"])
    allowed = f.call("rs_can", state, f.get(work, 80))
    f.branch(f.cmp("eq", allowed, f.c(1)), "done", [], "illegal", [work, state])
    work, state = f.block("illegal", ["mutbuf", "u64"])
    f.put(work, 40, f.c(2)); f.put(work, 48, state); f.put(work, 72, f.get(work, 216)); f.jump("done")
    work, begin, size = f.block("unknown", ["mutbuf", "u64", "u64"])
    f.put(work, 40, f.c(1)); f.put(work, 48, f.c(255)); f.put(work, 56, begin)
    f.put(work, 64, size); f.put(work, 72, f.get(work, 216)); f.jump("done")
    f.block("done", []); f.ret(f.c(0)); f.finish()

    f = Function("giu_status_text", ["mutbuf", "mutbuf"])
    out, work = f.input; state = f.get(work, 80); size = f.call("rs_literal_len", state)
    f.call("giu_word", out, work, size, f.c(8)); begin = f.call("giu_reserve", work, size)
    writing = all_of(f, [f.cmp("ne", begin, f.c(BAD)), f.cmp("eq", f.get(work, 152), f.c(1))])
    f.branch(writing, "loop", [out, state, begin, size, f.c(0)], "done", [])
    out, state, begin, size, index = f.block("loop", ["mutbuf"] + ["u64"] * 4)
    f.branch(f.cmp("lt", index, size), "byte", [out, state, begin, size, index], "done", [])
    out, state, begin, size, index = f.block("byte", ["mutbuf"] + ["u64"] * 4)
    f.store(out, f.add(begin, index), f.call("rs_literal_byte", state, index, result="u8"))
    f.jump("loop", out, state, begin, size, f.add(index, f.c(1)))
    f.block("done", []); f.ret(f.c(0)); f.finish()

    f = Function("giu_verifier", ["mutbuf", "mutbuf"])
    out, work = f.input; state = f.get(work, 80)
    accepted = f.cmp("eq", state, f.c(3)); rejected = f.cmp("eq", state, f.c(4))
    size = f.op("u64", "select", f.cmp("eq", state, f.c(6)), f.c(6), f.c(8))
    failure = f.c(int.from_bytes(b"failed", "little"))
    value = f.op("u64", "select", rejected, f.c(int.from_bytes(b"rejected", "little")), failure)
    value = f.op("u64", "select", accepted, f.c(int.from_bytes(b"accepted", "little")), value)
    f.call("giu_word", out, work, f.c(1), f.c(1)); f.call("giu_word", out, work, size, f.c(8))
    f.call("giu_word", out, work, value, size); f.ret(f.c(0)); f.finish()

    f = Function("giu_put_option", ["readbuf", "mutbuf", "mutbuf"] + ["u64"] * 3)
    inp, out, work, begin, size, present = f.input
    f.call("giu_word", out, work, present, f.c(1))
    f.branch(f.cmp("eq", present, f.c(1)), "value", [inp, out, work, begin, size], "done", [])
    inp, out, work, begin, size = f.block("value", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
    f.call("giu_word", out, work, size, f.c(8)); f.call("giu_copy", inp, out, work, begin, size); f.jump("done")
    f.block("done", []); f.ret(f.c(0)); f.finish()


def emit_field(index, kind):
    f = Function("giu_field_" + str(index), ["readbuf", "mutbuf", "mutbuf"])
    inp, out, work = f.input
    f.branch(f.cmp("eq", f.get(work, 8), f.c(0)), "scan", [inp, out, work], "done", [])
    inp, out, work = f.block("scan", ["readbuf", "mutbuf", "mutbuf"])
    begin = f.get(work, 0); f.call("giu_" + kind, inp, work)
    f.branch(f.cmp("eq", f.get(work, 8), f.c(0)), "valid", [inp, out, work, begin], "done", [])
    inp, out, work, begin = f.block("valid", ["readbuf", "mutbuf", "mutbuf", "u64"])
    size = f.sub(f.get(work, 0), begin)
    if index == 1:
        matching = f.cmp("eq", f.read(inp, begin), f.get(work, 88))
        f.put(work, 168, f.op("u64", "select", matching, f.c(1), f.c(0)))
    if index in (7, 16, 17, 18, 19):
        f.branch(f.cmp("eq", f.get(work, 168), f.c(1)), "replace", [inp, out, work, begin], "copy", [inp, out, work, begin, size])
        inp, out, work, begin = f.block("replace", ["readbuf", "mutbuf", "mutbuf", "u64"])
        if index == 7:
            f.call("giu_decide", inp, work, f.add(begin, f.c(8)), f.read(inp, begin))
            f.call("giu_status_text", out, work)
        elif index == 16:
            f.call("giu_verifier", out, work)
        else:
            if index == 17:
                begin, size, present = f.get(work, 128), f.get(work, 136), f.c(1)
            else:
                offset = 96 if index == 18 else 112
                mask = f.get(work, 144)
                if index == 19: mask = f.op("u64", "int.shr.checked", mask, f.c(1))
                begin, size = f.get(work, offset), f.get(work, offset + 8)
                present = f.op("u64", "bit.and", mask, f.c(1))
            f.call("giu_put_option", inp, out, work, begin, size, present)
        f.jump("done")
        inp, out, work, begin, size = f.block("copy", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
    f.call("giu_copy", inp, out, work, begin, size); f.jump("done")
    f.block("done", []); f.ret(f.c(0)); f.finish()


def emit_run_and_header():
    f = Function("giu_run", ["readbuf", "mutbuf", "mutbuf"])
    inp, out, work = f.input
    f.put(work, 0, f.get(work, 224)); f.put(work, 16, f.c(0)); f.put(work, 32, f.c(0))
    f.call("giu_copy", inp, out, work, f.get(work, 232), f.c(16))
    f.jump("loop", inp, out, work, f.c(0))
    inp, out, work, index = f.block("loop", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.branch(f.cmp("lt", index, f.get(work, 24)), "record", [inp, out, work, index], "end", [inp, work])
    inp, out, work, index = f.block("record", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.put(work, 216, index); f.put(work, 168, f.c(0))
    for field in range(22): f.call("giu_field_" + str(field), inp, out, work)
    f.branch(f.cmp("eq", f.get(work, 8), f.c(0)), "next", [inp, out, work, index], "bad", [])
    inp, out, work, index = f.block("next", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.put(work, 32, f.add(f.get(work, 32), f.get(work, 168)))
    f.jump("loop", inp, out, work, f.add(index, f.c(1)))
    inp, work = f.block("end", ["readbuf", "mutbuf"])
    f.branch(f.cmp("eq", f.get(work, 0), f.length(inp)), "done", [work], "invalid", [work])
    work, = f.block("done", ["mutbuf"]); f.ret(f.get(work, 16))
    work, = f.block("invalid", ["mutbuf"]); f.call("giu_bad", work); f.jump("bad")
    f.block("bad", []); f.ret(f.c(BAD)); f.finish()

    f = Function("giu_patch_span", ["readbuf", "mutbuf", "u64", "u64"])
    inp, work, size, slot = f.input; begin = f.call("giu_take", inp, work, size)
    f.branch(f.cmp("ne", begin, f.c(BAD)), "valid", [inp, work, size, slot, begin], "done", [])
    inp, work, size, slot, begin = f.block("valid", ["readbuf", "mutbuf"] + ["u64"] * 3)
    valid = f.call("value_utf8", inp, begin, size)
    f.branch(f.cmp("eq", valid, f.c(1)), "store", [work, size, slot, begin], "invalid", [work])
    work, size, slot, begin = f.block("store", ["mutbuf"] + ["u64"] * 3)
    f.call("rs_write64", work, slot, begin); f.call("rs_write64", work, f.add(slot, f.c(8)), size); f.jump("done")
    work, = f.block("invalid", ["mutbuf"]); f.call("giu_bad", work); f.jump("done")
    f.block("done", []); f.ret(f.c(0)); f.finish()

    f = Function("giu_header", ["readbuf", "mutbuf"])
    inp, work = f.input; size = f.length(inp)
    f.branch(all_of(f, [f.cmp("ge", size, f.c(112)), f.cmp("le", size, f.c(MAX_SPAN))]), "header", [inp, work], "bad", [])
    inp, work = f.block("header", ["readbuf", "mutbuf"])
    target, mask = f.read(inp, 24), f.read(inp, 32)
    checks = [f.cmp("eq", f.read(inp, 0), f.c(MAGIC)), f.cmp("eq", f.read(inp, 8), f.c(96)),
              any_of(f, [f.cmp("eq", target, f.c(x)) for x in (3, 4, 6)]),
              f.cmp("le", mask, f.c(3)), f.cmp("ge", f.read(inp, 64), f.c(16))]
    for offset in (72, 80, 88): checks.append(f.cmp("eq", f.read(inp, offset), f.c(0)))
    for flag, offset in ((1, 40), (2, 48)):
        checks.append(any_of(f, [f.cmp("ne", f.op("u64", "bit.and", mask, f.c(flag)), f.c(0)),
                                  f.cmp("eq", f.read(inp, offset), f.c(0))]))
    f.branch(all_of(f, checks), "patch", [inp, work, target, mask], "bad", [])
    inp, work, target, mask = f.block("patch", ["readbuf", "mutbuf", "u64", "u64"])
    f.put(work, 0, f.c(96)); f.put(work, 80, target); f.put(work, 88, f.read(inp, 16)); f.put(work, 144, mask)
    for offset, slot in ((40, 96), (48, 112), (56, 128)):
        f.call("giu_patch_span", inp, work, f.read(inp, offset), f.c(slot))
    f.branch(f.cmp("eq", f.get(work, 8), f.c(0)), "wire", [inp, work], "bad", [])
    inp, work = f.block("wire", ["readbuf", "mutbuf"])
    begin = f.get(work, 0); size = f.sub(f.length(inp), begin)
    f.branch(all_of(f, [f.cmp("eq", size, f.read(inp, 64)), f.cmp("ge", size, f.c(16))]), "prefix", [inp, work, begin], "bad", [])
    inp, work, begin = f.block("prefix", ["readbuf", "mutbuf", "u64"])
    count = f.read(inp, f.add(begin, f.c(8)))
    f.branch(all_of(f, [f.cmp("eq", f.read(inp, begin), f.c(WIRE)), f.cmp("le", count, f.c(100000))]), "admit", [work, begin, count], "bad", [])
    work, begin, count = f.block("admit", ["mutbuf", "u64", "u64"])
    f.put(work, 24, count); f.put(work, 224, f.add(begin, f.c(16))); f.put(work, 232, begin); f.ret(f.c(0))
    f.block("bad", []); f.ret(f.c(BAD)); f.finish()

    f = Function("giu_finish", ["mutbuf", "u64", "u64"])
    work, kind, needed = f.input
    count, matched, index, state, target = [f.get(work, at) for at in (24, 32, 72, 48, 80)]
    for offset, value in ((0, f.c(RESULT)), (8, kind), (16, count), (24, matched),
                          (32, needed), (40, index), (48, state), (56, target)):
        f.put(work, offset, value)
    f.ret(f.c(0)); f.finish()


def emit_entry():
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    inp, out, work = f.input
    f.branch(f.cmp("ge", f.length(work), f.c(256)), "init", [inp, out, work], "short_work", [])
    f.block("short_work", []); f.ret(f.c(103, "u32"))
    inp, out, work = f.block("init", ["readbuf", "mutbuf", "mutbuf"])
    for offset in range(0, 256, 8): f.put(work, offset, f.c(0))
    f.put(work, 72, f.c(BAD)); f.put(work, 48, f.c(255))
    admitted = f.call("giu_header", inp, work)
    f.branch(f.cmp("eq", admitted, f.c(0)), "measure", [inp, out, work], "malformed", [])
    inp, out, work = f.block("measure", ["readbuf", "mutbuf", "mutbuf"])
    needed = f.call("giu_run", inp, out, work)
    f.branch(f.cmp("ne", needed, f.c(BAD)), "measured", [inp, out, work, needed], "malformed", [])
    inp, out, work, needed = f.block("measured", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.branch(f.cmp("eq", f.get(work, 40), f.c(0)), "ordinary", [inp, out, work, needed], "error", [inp, out, work])
    inp, out, work, needed = f.block("ordinary", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.branch(f.cmp("eq", f.get(work, 32), f.c(0)), "unchanged", [work], "capacity", [inp, out, work, needed])
    work, = f.block("unchanged", ["mutbuf"]); f.call("giu_finish", work, f.c(1), f.c(0)); f.ret(f.c(1, "u32"))
    inp, out, work, needed = f.block("capacity", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.branch(f.cmp("ge", f.length(out), needed), "emit", [inp, out, work, needed], "short_output", [work, needed, f.c(0)])
    inp, out, work, needed = f.block("emit", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.put(work, 152, f.c(1)); emitted = f.call("giu_run", inp, out, work)
    f.branch(f.cmp("eq", emitted, needed), "success", [work, needed], "malformed", [])
    work, needed = f.block("success", ["mutbuf", "u64"])
    f.call("giu_finish", work, f.c(0), needed); f.ret(f.c(0, "u32"))

    inp, out, work = f.block("error", ["readbuf", "mutbuf", "mutbuf"])
    f.branch(f.cmp("eq", f.get(work, 40), f.c(1)), "unknown", [inp, out, work], "transition", [out, work])
    inp, out, work = f.block("unknown", ["readbuf", "mutbuf", "mutbuf"])
    size = f.get(work, 64)
    f.branch(f.cmp("le", size, f.c((MAX_SPAN - 106) // 2)), "unknown_size", [inp, out, work, size], "malformed", [])
    inp, out, work, size = f.block("unknown_size", ["readbuf", "mutbuf", "mutbuf", "u64"])
    needed = f.add(f.c(106), f.op("u64", "int.mul.wrap", size, f.c(2)))
    f.branch(f.cmp("ge", f.length(out), needed), "unknown_write", [inp, out, work, size, needed], "short_output", [work, needed, f.c(2)])
    inp, out, work, size, needed = f.block("unknown_write", ["readbuf", "mutbuf", "mutbuf", "u64", "u64"])
    wrote = f.call("rs_write_unknown", inp, out, f.get(work, 56), size, result="u32")
    f.branch(f.cmp("eq", wrote, f.c(0, "u32")), "unknown_done", [work, needed], "malformed", [])
    work, needed = f.block("unknown_done", ["mutbuf", "u64"])
    f.call("giu_finish", work, f.c(2), needed); f.ret(f.c(2, "u32"))
    out, work = f.block("transition", ["mutbuf", "mutbuf"])
    before, after = f.get(work, 48), f.get(work, 80)
    needed = f.add(f.c(169), f.add(f.call("rs_literal_len", before), f.call("rs_literal_len", after)))
    f.branch(f.cmp("ge", f.length(out), needed), "transition_write", [out, work, before, after, needed], "short_output", [work, needed, f.c(3)])
    out, work, before, after, needed = f.block("transition_write", ["mutbuf", "mutbuf"] + ["u64"] * 3)
    wrote = f.call("rs_write_transition_error", out, before, after, result="u32")
    f.branch(f.cmp("eq", wrote, f.c(0, "u32")), "transition_done", [work, needed], "malformed", [])
    work, needed = f.block("transition_done", ["mutbuf", "u64"])
    f.call("giu_finish", work, f.c(3), needed); f.ret(f.c(3, "u32"))
    work, needed, kind = f.block("short_output", ["mutbuf", "u64", "u64"])
    f.call("giu_finish", work, kind, needed); f.ret(f.c(102, "u32"))
    f.block("malformed", []); f.ret(f.c(100, "u32")); f.finish()


def generate():
    from hia.tools.toolchain import HIA_ROOT, compose_source, pinned_toolchain
    pinned_toolchain()
    PROGRAM.clear()
    emit_helpers()
    for index, kind in enumerate(FIELDS): emit_field(index, kind)
    emit_run_and_header(); emit_entry()
    core, inputs = compose_source(HIA_ROOT / "src/types/request_status.hepta")
    blocks = list(re.finditer(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)", core))
    imported = [m.group(0) for m in blocks if m.group(1) != b"f0"]
    names = [m.group(1).decode() for m in blocks if m.group(1) != b"f0"]
    assert len(names) == len(set(names)) and not any(name.startswith("giu_") for name in names)
    authored = sorted(PROGRAM, key=lambda text: 0 if text.startswith("fn f0(") else 1)
    data = ("hia-asm.v1 hepta.hia.program.v8 trnm_worker_ingress_flush_update_v1\n" + "".join(authored)).encode() + b"".join(imported)
    receipt = {"schema": "trnm.worker-ingress-flush-update-authoring.v1",
               "source_bytes": len(data), "source_sha256": sha256(data).hexdigest(),
               "original_state_helpers_copied_byte_exact": names,
               "original_state_composed_sha256": sha256(core).hexdigest(),
               "inputs": {p.relative_to(HIA_ROOT).as_posix(): {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} for p, raw in inputs},
               "original_component_manifest_changed": False,
               "runtime_host_business_proxy": False,
               "whole_worker_native": False, "production_activation": False}
    return data, receipt


if __name__ == "__main__":
    data, receipt = generate()
    (HERE / "update.hepta").write_bytes(data)
    (HERE / "authoring/receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: receipt[key] for key in ("source_bytes", "source_sha256")}))
