"""Generate independent dynamic HIA persisted-Ack value and selection kernels.

Only source construction occurs in Python. All runtime Unicode normalization,
receipt selection, descriptor construction and reverse record selection are HIA.
Frozen source donors are checked byte for byte; their files are never modified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

DONORS = {
    "src/worker_agent/adapter_tx_receipt.hepta": "edd9688dba9f630889789c11439d895d8ca1c5cc70c4ec1eef369bc2587575a6",
    "src/worker_agent/persisted_ack_span.hepta": "644f21933506fcade02b22b7b659e9f8f1317915c62ec26eae15da926c2cda93",
    "src/codec/json_primitives.hepta": "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
    "src/crypto/sha256_stream.hepta": "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
}
DESCRIPTOR = 160
TEMP = 2 * DESCRIPTOR
TABLE = 2120
SCALARS = TEMP + TABLE
U64 = (1 << 64) - 1
BAD, SHORT, WORKSPACE, UNQUALIFIED = 0xffffffff, 0xfffffffe, 0xfffffffb, 0xfffffffa
VIEW = int.from_bytes(b"WJTRD01\0", "little")
ACK = int.from_bytes(b"WJACKR01", "little")
RESULT = int.from_bytes(b"WJPAK02\0", "little")
MEASUREMENT = int.from_bytes(b"WJPAM02\0", "little")


class Function:
    def __init__(self, name, types, returns=("u64",)):
        self.n = 0
        self.input = self.args(types)
        signature = self.signature(self.input, types)
        self.lines = [
            f"fn {name}({signature}) -> ({','.join(returns)}) effects(read,write,trap) entry(entry)",
            f"block entry({signature})",
        ]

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

    def op(self, typ, opcode, *args, **attrs):
        name, = self.args([typ])
        suffix = " " + json.dumps(attrs, separators=(",", ":")) if attrs else ""
        self.lines.append(f"  {name}:{typ} = {opcode}({','.join(args)}){suffix}")
        return name

    def multi(self, types, name, *args):
        names = self.args(types)
        self.lines.append(f"  {self.signature(names, types)} = call({','.join(args)}) "
                          + json.dumps({"function": name}, separators=(",", ":")))
        return names

    def c(self, value, typ="u64"):
        return self.op(typ, "const", value=value)

    def call(self, name, *args, typ="u64"):
        return self.op(typ, "call", *args, function=name)

    def cast(self, value, typ):
        return self.op(typ, "int.cast", value, mode="wrap")

    def add(self, a, b):
        return self.op("u64", "int.add.wrap", a, b)

    def sub(self, a, b):
        return self.op("u64", "int.sub.wrap", a, b)

    def mul(self, a, b):
        return self.op("u64", "int.mul.wrap", a, b)

    def cmp(self, op, a, b):
        return self.op("bool", "compare." + op, a, b)

    def boolean(self, op, a, b):
        return self.op("bool", "bool." + op, a, b)

    def all(self, values):
        result = values[0]
        for value in values[1:]:
            result = self.boolean("and", result, value)
        return result

    def length(self, value):
        return self.cast(self.op("usize", "buffer.len", value), "u64")

    def read(self, blob, at):
        return self.call("tr_read", blob, self.c(at) if isinstance(at, int) else at)

    def get(self, work, at):
        return self.call("tr_get", work, self.c(at) if isinstance(at, int) else at)

    def put(self, work, at, value):
        return self.call("tr_put", work, self.c(at) if isinstance(at, int) else at, value)

    def jump(self, target, *args):
        self.lines.append(f"  jump {target}({','.join(args)})")

    def branch(self, condition, yes, yes_args, no, no_args):
        self.lines.append(f"  branch {condition} {yes}({','.join(yes_args)}) {no}({','.join(no_args)})")

    def ret(self, *values):
        self.lines.append(f"  ret({','.join(values)})")

    def finish(self):
        return "\n".join(self.lines + ["end"])


def extract(source, name):
    values = re.findall(r"(?ms)^fn " + re.escape(name) + r"\(.*?^end$", source)
    if len(values) != 1:
        raise ValueError("Ambiguous frozen function: " + name)
    return values[0]


def scalar_helpers(donors):
    receipt = donors["src/worker_agent/adapter_tx_receipt.hepta"]
    names = re.findall(r"(?m)^fn (\w+)\(", receipt)
    result = []
    for name in names:
        if name in ("f0", "wr_decode"):
            continue
        function = extract(receipt, name)
        if name in ("wr_set", "wr_scalar"):
            old = "  start:u64 = int.mul.wrap(p,stride)"
            new = ("  relative:u64 = int.mul.wrap(p,stride)\n"
                   f'  scalar_base:u64 = const() {{"value":{SCALARS}}}\n'
                   "  start:u64 = int.add.wrap(relative,scalar_base)")
            if function.count(old) != 1:
                raise ValueError("Frozen scalar addressing changed")
            function = function.replace(old, new)
        elif name == "wr_table":
            offsets = list(re.finditer(r'(p(\d+):u64 = const\(\) \{"value":)(\d+)(\})', function))
            if [int(m[2]) for m in offsets] != list(range(0, TABLE, 8)):
                raise ValueError("Frozen receipt table extent changed")
            if any(int(m[3]) != 32768 + int(m[2]) for m in offsets):
                raise ValueError("Frozen receipt table layout changed")
            function = re.sub(r'(p(\d+):u64 = const\(\) \{"value":)(\d+)(\})',
                              lambda m: m[1] + str(TEMP + int(m[2])) + m[4], function)
        elif name in ("wr_scan", "wr_fallback"):
            old = '{"value":32768}'
            if function.count(old) != 1:
                raise ValueError("Frozen receipt table reference changed")
            function = function.replace(old, f'{{"value":{TEMP}}}')
        elif name == "wr_norm":
            old = "  branch wrap right(ew,ep,at) min_raw(ew,ep,ee)"
            new = """  branch wrap right(ew,ep,at) ws_left(ew,ep,ee)
block ws_left(wl:mutbuf,wlp:u64,wle:u64)
  wl_room:bool = compare.lt(wlp,wle)
  branch wl_room ws_left_char(wl,wlp,wle) no()
block ws_left_char(wlc:mutbuf,wlcp:u64,wlce:u64)
  wl_char:u64 = call(wlc,wlcp) {"function":"wr_scalar"}
  wl_space:bool = call(wl_char) {"function":"wr_space"}
  wl_one:u64 = const() {"value":1}
  wl_next:u64 = int.add.wrap(wlcp,wl_one)
  branch wl_space ws_left(wlc,wl_next,wlce) ws_right(wlc,wlcp,wlce)
block ws_right(wr:mutbuf,wrp:u64,wre:u64)
  wr_room:bool = compare.lt(wrp,wre)
  branch wr_room ws_right_char(wr,wrp,wre) no()
block ws_right_char(wrc:mutbuf,wrcp:u64,wrce:u64)
  wr_one:u64 = const() {"value":1}
  wr_at:u64 = int.sub.wrap(wrce,wr_one)
  wr_char_value:u64 = call(wrc,wr_at) {"function":"wr_scalar"}
  wr_space_value:bool = call(wr_char_value) {"function":"wr_space"}
  branch wr_space_value ws_right(wrc,wrcp,wr_at) min_raw(wrc,wrcp,wrce)"""
            if function.count(old) != 1:
                raise ValueError("Frozen receipt candidate trim changed")
            function = function.replace(old, new)
        result.append(function)
    result += [extract(donors["src/worker_agent/persisted_ack_span.hepta"], "ack_prev_lead")]
    result += [extract(donors["src/codec/json_primitives.hepta"], "value_utf8")]
    result += [extract(donors["src/crypto/sha256_stream.hepta"], name)
               for name in ("tr_read", "tr_get", "tr_put")]
    return result


def helpers():
    result = []
    f = Function("pa_clear", ["mutbuf", "u64", "u64"])
    work, start, end = f.input
    f.jump("loop", work, start, end)
    work, at, end = f.block("loop", ["mutbuf", "u64", "u64"])
    f.branch(f.cmp("lt", at, end), "byte", [work, at, end], "done", [])
    work, at, end = f.block("byte", ["mutbuf", "u64", "u64"])
    f.call("wr_write_byte", work, at, f.c(0))
    f.jump("loop", work, f.add(at, f.c(1)), end)
    f.block("done", []); f.ret(f.c(0)); result.append(f.finish())

    f = Function("pa_copy", ["mutbuf", "mutbuf", "u64", "u64", "u64"])
    source, output, at, end, dest = f.input
    f.jump("loop", source, output, at, end, dest)
    types = ["mutbuf", "mutbuf", "u64", "u64", "u64"]
    source, output, at, end, dest = f.block("loop", types)
    f.branch(f.cmp("lt", at, end), "byte", [source, output, at, end, dest], "done", [])
    source, output, at, end, dest = f.block("byte", types)
    f.call("wr_write_byte", output, dest, f.call("wr_byte", source, at))
    f.jump("loop", source, output, f.add(at, f.c(1)), end, f.add(dest, f.c(1)))
    f.block("done", []); f.ret(f.c(0)); result.append(f.finish())

    f = Function("pa_span", ["readbuf", "u64", "u64"], ("u64", "u64", "u64"))
    blob, start, size = f.input
    end = f.add(start, size)
    f.jump("scan", blob, end, start, end, start)
    types = ["readbuf"] + ["u64"] * 4
    blob, end, pos, first, last = f.block("scan", types)
    f.branch(f.cmp("lt", pos, end), "classify", [blob, end, pos, first, last], "peel", [blob, first, last])
    blob, end, pos, first, last = f.block("classify", types)
    char, next_ = f.multi(["u64", "u64"], "wr_char", blob, pos)
    skip = f.boolean("or", f.call("wr_space", char, typ="bool"),
                     f.boolean("or", f.call("wr_control", char, typ="bool"),
                               f.call("wr_filler", char, typ="bool")))
    candidate = f.op("u64", "select", f.cmp("eq", first, end), pos, first)
    new_first = f.op("u64", "select", skip, first, candidate)
    new_last = f.op("u64", "select", skip, last, next_)
    f.jump("scan", blob, end, next_, new_first, new_last)
    blob, start, end = f.block("peel", ["readbuf", "u64", "u64"])
    f.branch(f.cmp("lt", start, end), "open", [blob, start, end], "absent", [])
    blob, start, end = f.block("open", ["readbuf", "u64", "u64"])
    quote_at = f.add(start, f.c(1))
    prefix = f.all([f.cmp("eq", f.call("wr_input", blob, start), f.c(92)), f.cmp("lt", quote_at, end)])
    f.branch(prefix, "left_quote", [blob, start, end, quote_at], "span", [start, end])
    blob, start, end, quote_at = f.block("left_quote", ["readbuf"] + ["u64"] * 3)
    quote, inner_start = f.multi(["u64", "u64"], "wr_char", blob, quote_at)
    f.branch(f.call("wr_quote", quote, typ="bool"), "right_quote", [blob, start, end, inner_start], "span", [start, end])
    blob, start, end, inner_start = f.block("right_quote", ["readbuf"] + ["u64"] * 3)
    at = f.call("ack_prev_lead", blob, end)
    quote, _ = f.multi(["u64", "u64"], "wr_char", blob, at)
    suffix = f.all([f.call("wr_quote", quote, typ="bool"), f.cmp("gt", at, start)])
    f.branch(suffix, "pair", [blob, start, end, inner_start, at], "span", [start, end])
    blob, start, end, inner_start, at = f.block("pair", ["readbuf"] + ["u64"] * 4)
    inner_end = f.sub(at, f.c(1))
    escaped = f.cmp("eq", f.call("wr_input", blob, inner_end), f.c(92))
    f.branch(escaped, "nonoverlap", [blob, inner_start, inner_end], "span", [start, end])
    blob, start, end = f.block("nonoverlap", ["readbuf", "u64", "u64"])
    f.branch(f.cmp("le", start, end), "peel", [blob, start, end], "unsupported", [])
    start, end = f.block("span", ["u64", "u64"]); f.ret(start, end, f.c(0))
    f.block("absent", []); zero = f.c(0); f.ret(zero, zero, f.c(1))
    f.block("unsupported", []); zero = f.c(0); f.ret(zero, zero, f.c(3))
    result.append(f.finish())

    f = Function("pa_decode", ["readbuf", "mutbuf", "u64", "u64"])
    blob, work, start, end = f.input
    f.jump("loop", blob, work, start, end, f.c(0))
    types = ["readbuf", "mutbuf"] + ["u64"] * 3
    blob, work, at, end, count = f.block("loop", types)
    f.branch(f.cmp("lt", at, end), "step", [blob, work, at, end, count], "done", [count])
    blob, work, at, end, count = f.block("step", types)
    char, next_ = f.multi(["u64", "u64"], "wr_char", blob, at)
    f.call("wr_set", work, count, char)
    f.jump("loop", blob, work, next_, end, f.add(count, f.c(1)))
    count, = f.block("done", ["u64"]); f.ret(count); result.append(f.finish())

    f = Function("pa_emit", ["mutbuf"] + ["u64"] * 3)
    work, slot, start, size = f.input
    f.put(work, slot, f.c(1)); f.put(work, f.add(slot, f.c(16)), size)
    f.jump("loop", work, start, size, f.add(slot, f.c(32)))
    work, at, left, dest = f.block("loop", ["mutbuf"] + ["u64"] * 3)
    char = f.call("wr_scalar", work, at)
    upper = f.all([f.cmp("ge", char, f.c(65)), f.cmp("le", char, f.c(70))])
    byte = f.op("u64", "select", upper, f.add(char, f.c(32)), char)
    f.call("wr_write_byte", work, dest, byte)
    f.branch(f.cmp("eq", left, f.c(1)), "done", [], "loop",
             [work, f.add(at, f.c(1)), f.sub(left, f.c(1)), f.add(dest, f.c(1))])
    f.block("done", []); f.ret(f.c(0)); result.append(f.finish())

    f = Function("pa_normalize", ["readbuf", "mutbuf"] + ["u64"] * 3)
    blob, work, raw_start, raw_size, slot = f.input
    start, end, status = f.multi(["u64"] * 3, "pa_span", blob, raw_start, raw_size)
    f.branch(f.cmp("eq", status, f.c(0)), "prepare", [blob, work, start, end, slot], "return", [status])
    status, = f.block("return", ["u64"]); f.ret(status)
    blob, work, start, end, slot = f.block("prepare", ["readbuf", "mutbuf"] + ["u64"] * 3)
    count = f.call("pa_decode", blob, work, start, end)
    f.jump("phases", blob, work, start, end, slot, count, f.c(0))
    types = ["readbuf", "mutbuf"] + ["u64"] * 5
    blob, work, start, end, slot, count, phase = f.block("phases", types)
    selected, size = f.multi(["u64", "u64"], "wr_scan", work, count)
    f.branch(f.cmp("gt", size, f.c(0)), "emit", [work, slot, selected, size], "next_phase",
             [blob, work, start, end, slot, count, phase])
    blob, work, start, end, slot, count, phase = f.block("next_phase", types)
    f.branch(f.cmp("eq", phase, f.c(4)), "fallback", [blob, work, start, end, slot], "transform",
             [blob, work, start, end, slot, count, phase])
    blob, work, start, end, slot, count, phase = f.block("transform", types)
    count = f.call("wr_transform", work, count, phase)
    f.jump("phases", blob, work, start, end, slot, count, f.add(phase, f.c(1)))
    blob, work, start, end, slot = f.block("fallback", ["readbuf", "mutbuf"] + ["u64"] * 3)
    count = f.call("pa_decode", blob, work, start, end)
    selected, size = f.multi(["u64", "u64"], "wr_fallback", work, f.c(0), count)
    f.branch(f.cmp("gt", size, f.c(0)), "emit", [work, slot, selected, size], "candidate",
             [work, start, end, slot, count])
    work, start, end, slot, count = f.block("candidate", ["mutbuf"] + ["u64"] * 4)
    selected, size = f.multi(["u64", "u64"], "wr_norm", work, f.c(0), count)
    f.branch(f.cmp("gt", size, f.c(0)), "emit", [work, slot, selected, size], "opaque",
             [work, start, end, slot])
    work, start, end, slot = f.block("opaque", ["mutbuf"] + ["u64"] * 3)
    f.put(work, slot, f.c(2)); f.put(work, f.add(slot, f.c(8)), start)
    f.put(work, f.add(slot, f.c(16)), f.sub(end, start)); f.ret(f.c(0))
    work, slot, start, size = f.block("emit", ["mutbuf"] + ["u64"] * 3)
    f.ret(f.call("pa_emit", work, slot, start, size)); result.append(f.finish())
    return result


def view_helpers():
    result = []
    f = Function("pa_padding", ["readbuf", "u64", "u64"])
    blob, at, end = f.input; f.jump("loop", blob, at, end)
    blob, at, end = f.block("loop", ["readbuf", "u64", "u64"])
    f.branch(f.cmp("lt", at, end), "byte", [blob, at, end], "yes", [])
    blob, at, end = f.block("byte", ["readbuf", "u64", "u64"])
    f.branch(f.cmp("eq", f.call("wr_input", blob, at), f.c(0)), "loop",
             [blob, f.add(at, f.c(1)), end], "no", [])
    f.block("yes", []); f.ret(f.c(1)); f.block("no", []); f.ret(f.c(0))
    result.append(f.finish())

    f = Function("pa_no_overlap", ["readbuf"] + ["u64"] * 4)
    blob, record, index, start, size = f.input
    f.jump("loop", blob, record, index, start, f.add(start, size), f.c(0))
    types = ["readbuf"] + ["u64"] * 5
    blob, record, index, start, end, previous = f.block("loop", types)
    f.branch(f.cmp("lt", previous, index), "field", [blob, record, index, start, end, previous], "yes", [])
    blob, record, index, start, end, previous = f.block("field", types)
    mask = f.op("u64", "int.shl.checked", f.c(1), previous)
    present = f.cmp("ne", f.op("u64", "bit.and", f.read(blob, f.add(record, f.c(120))), mask), f.c(0))
    f.branch(present, "compare", [blob, record, index, start, end, previous], "loop",
             [blob, record, index, start, end, f.add(previous, f.c(1))])
    blob, record, index, start, end, previous = f.block("compare", types)
    at = f.add(record, f.add(f.c(128), f.mul(previous, f.c(16))))
    other_start = f.read(blob, at); other_end = f.add(other_start, f.read(blob, f.add(at, f.c(8))))
    separate = f.boolean("or", f.cmp("le", end, other_start), f.cmp("le", other_end, start))
    f.branch(separate, "loop", [blob, record, index, start, end, f.add(previous, f.c(1))], "no", [])
    f.block("yes", []); f.ret(f.c(1)); f.block("no", []); f.ret(f.c(0))
    result.append(f.finish())

    f = Function("pa_fields", ["readbuf", "u64", "u64"])
    blob, record, arena = f.input
    f.jump("loop", blob, record, arena, f.c(0), f.c(0))
    types = ["readbuf"] + ["u64"] * 4
    blob, record, arena, index, total = f.block("loop", types)
    f.branch(f.cmp("lt", index, f.c(5)), "field", [blob, record, arena, index, total], "done", [arena, total])
    blob, record, arena, index, total = f.block("field", types)
    at = f.add(record, f.add(f.c(128), f.mul(index, f.c(16))))
    offset = f.read(blob, at); size = f.read(blob, f.add(at, f.c(8)))
    mask = f.op("u64", "int.shl.checked", f.c(1), index)
    present = f.cmp("ne", f.op("u64", "bit.and", f.read(blob, f.add(record, f.c(120))), mask), f.c(0))
    args = [blob, record, arena, index, total, offset, size]
    f.branch(present, "present", args, "absent", args)
    fields = ["readbuf"] + ["u64"] * 6
    blob, record, arena, index, total, offset, size = f.block("absent", fields)
    empty = f.all([f.cmp("eq", offset, f.c(0)), f.cmp("eq", size, f.c(0))])
    f.branch(empty, "loop", [blob, record, arena, f.add(index, f.c(1)), total], "no", [])
    blob, record, arena, index, total, offset, size = f.block("present", fields)
    f.branch(f.cmp("le", offset, arena), "bounds", [blob, record, arena, index, total, offset, size], "no", [])
    blob, record, arena, index, total, offset, size = f.block("bounds", fields)
    f.branch(f.cmp("le", size, f.sub(arena, offset)), "utf8",
             [blob, record, arena, index, total, offset, size], "no", [])
    blob, record, arena, index, total, offset, size = f.block("utf8", fields)
    at = f.add(f.add(record, f.c(256)), offset)
    valid = f.call("value_utf8", blob, at, size)
    separate = f.call("pa_no_overlap", blob, record, index, offset, size)
    f.branch(f.all([f.cmp("eq", valid, f.c(1)), f.cmp("eq", separate, f.c(1))]), "loop",
             [blob, record, arena, f.add(index, f.c(1)), f.add(total, size)], "no", [])
    arena, total = f.block("done", ["u64", "u64"])
    f.branch(f.cmp("eq", arena, total), "yes", [], "no", [])
    f.block("yes", []); f.ret(f.c(1)); f.block("no", []); f.ret(f.c(0))
    result.append(f.finish())

    f = Function("pa_record", ["readbuf"] + ["u64"] * 4)
    blob, at, previous, raw_end, line = f.input
    n = f.length(blob); raw = f.read(blob, 32); physical = f.read(blob, at)
    offset = f.read(blob, f.add(at, f.c(8))); size = f.read(blob, f.add(at, f.c(16)))
    encoded = f.read(blob, f.add(at, f.c(24))); encoded_size = f.read(blob, f.add(at, f.c(32)))
    aligned = f.op("u64", "bit.and", f.add(previous, f.c(7)), f.c(U64 - 7))
    conditions = [f.cmp("gt", physical, line), f.cmp("le", physical, f.read(blob, 40)),
                  f.cmp("ge", offset, raw_end), f.cmp("le", offset, raw), f.cmp("ge", size, f.c(1)),
                  f.cmp("eq", encoded, aligned), f.cmp("le", encoded, n), f.cmp("ge", encoded_size, f.c(256))]
    f.branch(f.all(conditions), "bounds", [blob, previous, offset, size, encoded, encoded_size], "no", [])
    blob, previous, offset, size, encoded, encoded_size = f.block("bounds", ["readbuf"] + ["u64"] * 5)
    conditions = [f.cmp("le", size, f.sub(f.read(blob, 32), offset)),
                  f.cmp("le", encoded_size, f.sub(f.length(blob), encoded)),
                  f.cmp("le", encoded_size, f.add(size, f.c(2048)))]
    f.branch(f.all(conditions), "header", [blob, previous, encoded, encoded_size], "no", [])
    blob, previous, encoded, encoded_size = f.block("header", ["readbuf"] + ["u64"] * 3)
    def field(at):
        return f.read(blob, f.add(encoded, f.c(at)))
    arena = field(208); presence = field(120)
    conditions = [f.cmp("eq", field(0), f.c(ACK)), f.cmp("eq", field(8), encoded_size),
                  f.cmp("eq", field(80), f.c(U64)),
                  f.cmp("eq", arena, f.sub(encoded_size, f.c(256))), f.cmp("le", presence, f.c(31)),
                  f.cmp("eq", f.op("u64", "bit.and", presence, f.c(1)), f.c(1)),
                  f.cmp("eq", f.call("pa_padding", blob, previous, encoded), f.c(1))]
    conditions += [f.cmp("eq", field(at), f.c(0)) for at in (*range(16, 80, 8), 88, *range(216, 256, 8))]
    f.branch(f.all(conditions), "fields", [blob, encoded, arena], "no", [])
    blob, encoded, arena = f.block("fields", ["readbuf", "u64", "u64"])
    f.ret(f.call("pa_fields", blob, encoded, arena))
    f.block("no", []); f.ret(f.c(0)); result.append(f.finish())

    f = Function("pa_validate", ["readbuf"])
    blob, = f.input; n = f.length(blob)
    f.branch(f.cmp("ge", n, f.c(160)), "header", [blob, n], "bad", [])
    blob, n = f.block("header", ["readbuf", "u64"])
    count = f.read(blob, 24); raw = f.read(blob, 32); physical = f.read(blob, 40)
    checks = [f.cmp("eq", f.read(blob, 0), f.c(VIEW)), f.cmp("eq", f.read(blob, 8), n),
              f.cmp("eq", f.read(blob, 16), f.c(1)), f.cmp("le", count, f.c(100000)),
              f.cmp("le", raw, f.c(64 << 20)), f.cmp("ge", physical, count), f.cmp("le", physical, raw),
              f.cmp("eq", f.read(blob, 48), f.c(160)), f.cmp("eq", f.read(blob, 56), f.c(40)),
              f.cmp("eq", f.read(blob, 72), f.c(256)), f.cmp("eq", f.read(blob, 80), f.c(64 << 20)),
              f.cmp("eq", f.read(blob, 88), f.c(100000)), f.cmp("eq", f.read(blob, 96), f.c(1)),
              f.cmp("ge", f.read(blob, 104), n), f.cmp("le", f.read(blob, 128), f.c(1))]
    checks += [f.cmp("eq", f.read(blob, at), f.c(0)) for at in (136, 144, 152)]
    f.branch(f.all(checks), "payload", [blob, n, count], "bad", [])
    blob, n, count = f.block("payload", ["readbuf", "u64", "u64"])
    payload = f.add(f.c(160), f.mul(count, f.c(40)))
    allocation_base = f.op("u64", "select", f.cmp("eq", count, f.c(0)), f.c(160),
                           f.add(f.add(f.c(160), f.mul(count, f.c(2095))), f.read(blob, 32)))
    allocation = f.op("u64", "bit.and", f.add(allocation_base, f.c(4095)), f.c(U64 - 4095))
    f.branch(f.all([f.cmp("eq", f.read(blob, 64), payload), f.cmp("le", payload, n),
                    f.cmp("eq", f.read(blob, 104), allocation)]), "loop",
             [blob, n, count, f.c(0), payload, f.c(0), f.c(0)], "bad", [])
    types = ["readbuf"] + ["u64"] * 6
    blob, n, count, index, previous, raw_end, line = f.block("loop", types)
    f.branch(f.cmp("lt", index, count), "record", [blob, n, count, index, previous, raw_end, line],
             "done", [n, count, previous])
    blob, n, count, index, previous, raw_end, line = f.block("record", types)
    at = f.add(f.c(160), f.mul(index, f.c(40)))
    valid = f.call("pa_record", blob, at, previous, raw_end, line)
    f.branch(f.cmp("eq", valid, f.c(1)), "next", [blob, n, count, index, at], "bad", [])
    blob, n, count, index, at = f.block("next", ["readbuf"] + ["u64"] * 4)
    encoded_end = f.add(f.read(blob, f.add(at, f.c(24))), f.read(blob, f.add(at, f.c(32))))
    raw_end = f.add(f.read(blob, f.add(at, f.c(8))), f.read(blob, f.add(at, f.c(16))))
    f.jump("loop", blob, n, count, f.add(index, f.c(1)), encoded_end, raw_end, f.read(blob, at))
    n, count, previous = f.block("done", ["u64"] * 3)
    f.branch(f.cmp("eq", previous, n), "yes", [count], "bad", [])
    count, = f.block("yes", ["u64"]); f.ret(count)
    f.block("bad", []); f.ret(f.c(U64)); result.append(f.finish())

    f = Function("pa_maximum", ["readbuf", "u64", "u64"])
    blob, count, task = f.input; f.jump("loop", blob, count, task, f.c(0), f.c(0))
    types = ["readbuf"] + ["u64"] * 4
    blob, count, task, index, maximum = f.block("loop", types)
    f.branch(f.cmp("lt", index, count), "record", [blob, count, task, index, maximum], "done", [maximum])
    blob, count, task, index, maximum = f.block("record", types)
    record = f.read(blob, f.add(f.c(184), f.mul(index, f.c(40))))
    same = f.cmp("eq", f.read(blob, f.add(record, f.c(112))), task)
    presence = f.read(blob, f.add(record, f.c(120)))
    for bit, at in ((2, 152), (4, 168)):
        size = f.read(blob, f.add(record, f.c(at)))
        present = f.cmp("ne", f.op("u64", "bit.and", presence, f.c(bit)), f.c(0))
        take = f.all([same, present, f.cmp("gt", size, maximum)])
        maximum = f.op("u64", "select", take, size, maximum)
    f.jump("loop", blob, count, task, f.add(index, f.c(1)), maximum)
    maximum, = f.block("done", ["u64"]); f.ret(maximum); result.append(f.finish())

    f = Function("pa_slot", ["readbuf", "mutbuf"] + ["u64"] * 4)
    blob, work, record, mask, field_at, slot = f.input
    filled = f.cmp("ne", f.get(work, slot), f.c(0))
    presence = f.read(blob, f.add(record, f.c(120)))
    missing = f.cmp("eq", f.op("u64", "bit.and", presence, mask), f.c(0))
    f.branch(f.boolean("or", filled, missing), "skip", [], "normalize", [blob, work, record, field_at, slot])
    f.block("skip", []); f.ret(f.c(0))
    blob, work, record, field_at, slot = f.block("normalize", ["readbuf", "mutbuf"] + ["u64"] * 3)
    field_at = f.add(record, field_at)
    start = f.add(f.add(record, f.c(256)), f.read(blob, field_at))
    size = f.read(blob, f.add(field_at, f.c(8)))
    status = f.call("pa_normalize", blob, work, start, size, slot)
    f.ret(f.op("u64", "select", f.cmp("eq", status, f.c(3)), f.c(3), f.c(0)))
    result.append(f.finish())
    return result


def entry_normalize():
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], ("u32",))
    blob, out, work = f.input
    f.branch(f.cmp("ge", f.length(out), f.c(DESCRIPTOR)), "extent", [blob, out, work], "short", [])
    blob, out, work = f.block("extent", ["readbuf", "mutbuf", "mutbuf"])
    n = f.length(blob)
    f.branch(f.cmp("le", n, f.c((U64 - SCALARS) // 4)), "workspace", [blob, out, work, n], "bad", [])
    blob, out, work, n = f.block("workspace", ["readbuf", "mutbuf", "mutbuf", "u64"])
    needed = f.add(f.c(SCALARS), f.mul(n, f.c(4)))
    f.branch(f.cmp("ge", f.length(work), needed), "utf8", [blob, out, work, n], "work_short", [])
    blob, out, work, n = f.block("utf8", ["readbuf", "mutbuf", "mutbuf", "u64"])
    valid = f.call("value_utf8", blob, f.c(0), n)
    f.branch(f.cmp("eq", valid, f.c(1)), "normalize", [blob, out, work, n], "bad", [])
    blob, out, work, n = f.block("normalize", ["readbuf", "mutbuf", "mutbuf", "u64"])
    f.call("pa_clear", work, f.c(0), f.c(TEMP)); f.call("wr_table", work)
    status = f.call("pa_normalize", blob, work, f.c(0), n, f.c(0))
    f.branch(f.cmp("eq", status, f.c(3)), "unqualified", [], "publish", [out, work])
    out, work = f.block("publish", ["mutbuf", "mutbuf"])
    f.call("pa_copy", work, out, f.c(0), f.c(DESCRIPTOR), f.c(0)); f.ret(f.c(0, "u32"))
    for block, code in (("short", SHORT), ("work_short", WORKSPACE), ("bad", BAD), ("unqualified", UNQUALIFIED)):
        f.block(block, []); f.ret(f.c(code, "u32"))
    return f.finish()


def entry_select():
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], ("u32",))
    blob, out, work = f.input
    f.branch(f.cmp("ge", f.length(out), f.c(336)), "validate", [blob, out, work], "short", [])
    blob, out, work = f.block("validate", ["readbuf", "mutbuf", "mutbuf"])
    count = f.call("pa_validate", blob)
    f.branch(f.cmp("ne", count, f.c(U64)), "measure", [blob, out, work, count], "bad", [])
    blob, out, work, count = f.block("measure", ["readbuf", "mutbuf", "mutbuf", "u64"])
    task = f.get(out, 0); maximum = f.call("pa_maximum", blob, count, task)
    f.branch(f.cmp("le", maximum, f.c((U64 - SCALARS) // 4)), "workspace",
             [blob, out, work, count, task, maximum], "bad", [])
    blob, out, work, count, task, maximum = f.block("workspace", ["readbuf", "mutbuf", "mutbuf"] + ["u64"] * 3)
    needed = f.add(f.c(SCALARS), f.mul(maximum, f.c(4)))
    f.branch(f.cmp("ge", f.length(work), needed), "prepare", [blob, out, work, count, task], "work_short", [])
    types = ["readbuf", "mutbuf", "mutbuf", "u64", "u64"]
    blob, out, work, count, task = f.block("prepare", types)
    f.call("pa_clear", work, f.c(0), f.c(TEMP)); f.call("wr_table", work)
    f.jump("loop", blob, out, work, count, task)
    blob, out, work, count, task = f.block("loop", types)
    both = f.all([f.cmp("ne", f.get(work, 0), f.c(0)), f.cmp("ne", f.get(work, 160), f.c(0))])
    done = f.boolean("or", both, f.cmp("eq", count, f.c(0)))
    f.branch(done, "publish", [out, work], "record", [blob, out, work, count, task])
    blob, out, work, count, task = f.block("record", types)
    index = f.sub(count, f.c(1)); at = f.add(f.c(184), f.mul(index, f.c(40))); record = f.read(blob, at)
    same = f.cmp("eq", f.read(blob, f.add(record, f.c(112))), task)
    f.branch(same, "commit", [blob, out, work, index, task, record], "loop", [blob, out, work, index, task])
    blob, out, work, index, task, record = f.block("commit", types + ["u64"])
    status = f.call("pa_slot", blob, work, record, f.c(2), f.c(144), f.c(0))
    f.branch(f.cmp("eq", status, f.c(0)), "reveal", [blob, out, work, index, task, record], "unqualified", [])
    blob, out, work, index, task, record = f.block("reveal", types + ["u64"])
    status = f.call("pa_slot", blob, work, record, f.c(4), f.c(160), f.c(160))
    f.branch(f.cmp("eq", status, f.c(0)), "loop", [blob, out, work, index, task], "unqualified", [])
    out, work = f.block("publish", ["mutbuf", "mutbuf"])
    f.put(out, 8, f.c(RESULT)); f.call("pa_copy", work, out, f.c(0), f.c(TEMP), f.c(16)); f.ret(f.c(0, "u32"))
    for block, code in (("short", SHORT), ("work_short", WORKSPACE), ("bad", BAD), ("unqualified", UNQUALIFIED)):
        f.block(block, []); f.ret(f.c(code, "u32"))
    return f.finish()


def entry_measure():
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], ("u32",))
    blob, out, _ = f.input
    f.branch(f.cmp("ge", f.length(out), f.c(32)), "validate", [blob, out], "short", [])
    blob, out = f.block("validate", ["readbuf", "mutbuf"])
    count = f.call("pa_validate", blob)
    f.branch(f.cmp("ne", count, f.c(U64)), "measure", [blob, out, count], "bad", [])
    blob, out, count = f.block("measure", ["readbuf", "mutbuf", "u64"])
    task = f.get(out, 0); maximum = f.call("pa_maximum", blob, count, task)
    f.branch(f.cmp("le", maximum, f.c((U64 - SCALARS) // 4)), "publish", [out, maximum], "bad", [])
    out, maximum = f.block("publish", ["mutbuf", "u64"])
    needed = f.add(f.c(SCALARS), f.mul(maximum, f.c(4)))
    f.put(out, 8, f.c(MEASUREMENT)); f.put(out, 16, maximum); f.put(out, 24, needed)
    f.ret(f.c(0, "u32"))
    f.block("short", []); f.ret(f.c(SHORT, "u32"))
    f.block("bad", []); f.ret(f.c(BAD, "u32"))
    return f.finish()


def generate(hia_root):
    donors = {}
    for name, expected in DONORS.items():
        path = hia_root / name
        if path.is_symlink():
            raise ValueError("Linked frozen source: " + name)
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Frozen source changed: " + name)
        donors[name] = raw.decode("utf-8")
    scalars = scalar_helpers(donors)
    shared = helpers() + scalars
    views = view_helpers()
    measurement_names = {"pa_padding", "pa_no_overlap", "pa_fields", "pa_record", "pa_validate", "pa_maximum",
                         "wr_input", "value_utf8", "tr_read", "tr_get", "tr_put"}
    measurement = [text for text in (*views, *scalars)
                   if re.match(r"fn (\w+)\(", text)[1] in measurement_names]
    return {
        "persisted_ack_normalize_v2.hepta": "\n".join([
            "hia-asm.v1 hepta.hia.program.v8 trnm_worker_persisted_ack_normalize_v2",
            entry_normalize(), *shared, ""]),
        "persisted_ack_select_v2.hepta": "\n".join([
            "hia-asm.v1 hepta.hia.program.v8 trnm_worker_persisted_ack_select_v2",
            entry_select(), *views, *shared, ""]),
        "persisted_ack_measure_v2.hepta": "\n".join([
            "hia-asm.v1 hepta.hia.program.v8 trnm_worker_persisted_ack_measure_v2",
            entry_measure(), *measurement, ""]),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hia-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    destination = args.output_dir or args.hia_root / "src/worker_agent"
    for name, text in generate(args.hia_root).items():
        path = destination / name
        if args.check:
            if path.read_bytes() != text.encode():
                raise SystemExit("Generated source differs: " + str(path))
        else:
            destination.mkdir(parents=True, exist_ok=True)
            path.write_text(text)


if __name__ == "__main__":
    main()
