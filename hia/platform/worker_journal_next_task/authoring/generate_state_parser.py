"""Author genuine HIA for the exact WorkerState / IgnoredAny visitor.

This authoring program emits HIA control flow, scalar operations and buffer
accesses. It neither parses product inputs nor supplies runtime results.
"""
from pathlib import Path
import argparse
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TARGET = ROOT / "hia/src/worker_agent/journal_state_parse.hepta"
FIELDS = {name: 256+8*i for i, name in enumerate((
    "cursor", "found", "value", "code", "position", "kind", "bits", "begin", "end",
    "positive", "significand", "exponent", "string_len", "depth", "enclosing",
    "exp_positive", "string_mode", "container", "expected", "literal", "count",
    "scalar", "utf_at", "utf_remaining", "utf_min", "utf_max", "utf_byte",
    "high_surrogate", "seen", "decimal_delta",
))}
U64 = (1 << 64)-1
SOURCE = []


class Fn:
    def __init__(self, name, result="u64"):
        self.name, self.result, self.n = name, result, 0
        self.lines = []
        self.params = {}
        self._block("entry", (), first=True)

    def new(self):
        value = "v"+str(self.n)
        self.n += 1
        return value

    def _block(self, name, extra, first=False):
        self.params = {}
        signature = []
        for key, ty in (("raw", "readbuf"), ("ctx", "mutbuf"), ("scratch", "mutbuf"),
                        *((key, "u64") for key in extra)):
            value = self.new()
            self.params[key] = value
            signature.append(value+":"+ty)
        arguments = ",".join(signature)
        if first:
            self.lines.append(f"fn {self.name}({arguments}) -> ({self.result}) effects(read,write,trap) entry(entry)")
        self.lines.append(f"block {name}({arguments})")

    def block(self, name, *extra):
        self._block(name, extra)

    def v(self, name):
        return self.params[name]

    def emit(self, ty, op, args=(), attrs=None):
        value = self.new()
        line = f"  {value}:{ty} = {op}("+",".join(args)+")"
        if attrs is not None:
            line += " "+json.dumps(attrs, separators=(",", ":"))
        self.lines.append(line)
        return value

    def c(self, value, ty="u64"):
        return self.emit(ty, "const", attrs={"value": value})

    def arg(self, value):
        return value if isinstance(value, str) else self.c(value)

    def op(self, op, *args, ty="u64"):
        return self.emit(ty, op, tuple(self.arg(x) for x in args))

    def cast(self, value, ty="u64"):
        return self.emit(ty, "int.cast", (value,), {"mode": "wrap"})

    def call(self, name, *args):
        return self.emit("u64", "call", args, {"function": name})

    def base(self):
        return tuple(self.v(k) for k in ("raw", "ctx", "scratch"))

    def callp(self, name):
        return self.call(name, *self.base())

    def get(self, field):
        return self.call("sp_get", self.v("ctx"), self.c(FIELDS[field]))

    def put(self, field, value):
        return self.call("sp_put", self.v("ctx"), self.c(FIELDS[field]), self.arg(value))

    def output(self, offset, value):
        return self.call("sp_put", self.v("ctx"), self.c(offset), self.arg(value))

    def length(self, which="raw"):
        return self.cast(self.emit("usize", "buffer.len", (self.v(which),)))

    def load(self, which, index):
        return self.cast(self.emit("u8", "buffer.load", (self.v(which), self.cast(index, "usize"))))

    def store(self, which, index, value):
        self.lines.append("  _ = buffer.store("+",".join(
            (self.v(which), self.cast(index, "usize"), self.cast(value, "u8")))+")")

    def cmp(self, name, left, right):
        return self.op("compare."+name, left, right, ty="bool")

    def eq(self, left, right):
        return self.cmp("eq", left, right)

    def add(self, left, right):
        return self.op("int.add.wrap", left, right)

    def sub(self, left, right):
        return self.op("int.sub.wrap", left, right)

    def mul(self, left, right):
        return self.op("int.mul.wrap", left, right)

    def both(self, left, right):
        return self.emit("bool", "bool.and", (left, right))

    def either(self, left, right):
        return self.emit("bool", "bool.or", (left, right))

    def select(self, condition, yes, no):
        return self.emit("u64", "select", (condition, self.arg(yes), self.arg(no)))

    def jump(self, label, *extra):
        self.lines.append("  jump "+label+"("+",".join((*self.base(), *extra))+")")

    def branch(self, condition, yes, no, yes_args=(), no_args=()):
        self.lines.append("  branch "+condition+" "+yes+"("+
            ",".join((*self.base(), *yes_args))+") "+no+"("+
            ",".join((*self.base(), *no_args))+")")

    def switch(self, value, cases, default):
        for index, (number, target) in enumerate(cases):
            follow = "switch_"+str(self.n)
            self.branch(self.eq(value, number), target, follow, no_args=(value,))
            self.block(follow, "switch_value")
            value = self.v("switch_value")
        self.jump(default)

    def eat(self):
        return self.put("cursor", self.add(self.get("cursor"), 1))

    def error(self, code, peek=False):
        code = self.arg(code)
        self.put("code", code)
        cursor = self.get("cursor")
        if peek:
            cursor = self.select(self.cmp("lt", cursor, self.length()), self.add(cursor, 1), cursor)
        self.put("position", cursor)
        return code

    def ret(self, value=0):
        value = self.arg(value)
        if self.result == "u32":
            value = self.cast(value, "u32")
        self.lines.append("  ret("+value+")")

    def finish(self):
        self.lines.append("end\n")
        SOURCE.append("\n".join(self.lines))


def primitive_buffers():
    SOURCE.append("""fn sp_get(buf:mutbuf,at:u64) -> (u64) effects(read,trap) entry(entry)
block entry(buf:mutbuf,at:u64)
  zero:u64 = const() {"value":0}
  jump loop(buf,at,zero,zero)
block loop(loop_buf:mutbuf,loop_at:u64,loop_i:u64,loop_value:u64)
  eight:u64 = const() {"value":8}
  done:bool = compare.eq(loop_i,eight)
  branch done finish(loop_value) read(loop_buf,loop_at,loop_i,loop_value)
block read(read_buf:mutbuf,read_at:u64,read_i:u64,read_value:u64)
  off:u64 = int.add.wrap(read_at,read_i)
  idx:usize = int.cast(off) {"mode":"wrap"}
  byte:u8 = buffer.load(read_buf,idx)
  wide:u64 = int.cast(byte) {"mode":"wrap"}
  factor:u64 = const() {"value":8}
  shift:u64 = int.mul.wrap(read_i,factor)
  part:u64 = int.shl.checked(wide,shift)
  joined:u64 = bit.or(read_value,part)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(read_i,one)
  jump loop(read_buf,read_at,next,joined)
block finish(value:u64)
  ret(value)
end

fn sp_put(buf:mutbuf,at:u64,value:u64) -> (u64) effects(write,trap) entry(entry)
block entry(buf:mutbuf,at:u64,value:u64)
  zero:u64 = const() {"value":0}
  jump loop(buf,at,value,zero)
block loop(loop_buf:mutbuf,loop_at:u64,loop_value:u64,loop_i:u64)
  eight:u64 = const() {"value":8}
  done:bool = compare.eq(loop_i,eight)
  branch done finish() write(loop_buf,loop_at,loop_value,loop_i)
block write(write_buf:mutbuf,write_at:u64,write_value:u64,write_i:u64)
  factor:u64 = const() {"value":8}
  shift:u64 = int.mul.wrap(write_i,factor)
  shifted:u64 = int.shr.checked(write_value,shift)
  byte:u8 = int.cast(shifted) {"mode":"wrap"}
  off:u64 = int.add.wrap(write_at,write_i)
  idx:usize = int.cast(off) {"mode":"wrap"}
  _ = buffer.store(write_buf,idx,byte)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(write_i,one)
  jump loop(write_buf,write_at,write_value,next)
block finish()
  finish_zero:u64 = const() {"value":0}
  ret(finish_zero)
end
""")


def entry_and_finish():
    f = Fn("f0", "u32")
    enough = f.both(f.cmp("ge", f.length("ctx"), 512),
                    f.cmp("ge", f.length("scratch"), f.length()))
    f.branch(enough, "init", "short")
    f.block("short"); f.ret(100)
    f.block("init"); f.jump("zero", f.c(0))
    f.block("zero", "at")
    f.branch(f.eq(f.v("at"), 512), "parse", "zero_byte", no_args=(f.v("at"),))
    f.block("zero_byte", "at")
    f.store("ctx", f.v("at"), f.c(0))
    f.jump("zero", f.add(f.v("at"), 1))
    f.block("parse")
    result = f.callp("sp_state")
    f.callp("sp_finish")
    f.ret(result); f.finish()

    f = Fn("sp_finish")
    for offset in range(0, 80, 8):
        f.output(offset, 0)
    f.output(0, int.from_bytes(b"WJSTATE1", "little"))
    f.branch(f.eq(f.get("code"), 0), "success", "failure")
    f.block("success"); f.output(8, f.get("value")); f.ret()
    f.block("failure"); f.jump("position", f.c(0), f.c(1), f.c(0))
    f.block("position", "at", "line", "column")
    f.branch(f.cmp("ge", f.v("at"), f.get("position")), "position_done", "position_byte",
             yes_args=(f.v("line"), f.v("column")),
             no_args=(f.v("at"), f.v("line"), f.v("column")))
    f.block("position_byte", "at", "line", "column")
    newline = f.eq(f.load("raw", f.v("at")), 10)
    line = f.select(newline, f.add(f.v("line"), 1), f.v("line"))
    column = f.select(newline, 0, f.add(f.v("column"), 1))
    f.jump("position", f.add(f.v("at"), 1), line, column)
    f.block("position_done", "line", "column")
    f.output(16, f.v("line")); f.output(24, f.v("column"))
    code = f.get("code")
    category = f.select(f.cmp("le", code, 4), 3, 1)
    category = f.select(f.cmp("ge", code, 40), 2, category)
    f.output(32, category); f.output(40, code)
    f.branch(f.cmp("ge", code, 43), "unexpected", "done")
    f.block("unexpected")
    for offset, field in ((48, "kind"), (56, "bits"), (64, "begin"), (72, "end")):
        f.output(offset, f.get(field))
    f.jump("done")
    f.block("done"); f.ret(); f.finish()


def lexical():
    f = Fn("sp_peek")
    cursor, length = f.get("cursor"), f.length()
    f.branch(f.cmp("ge", cursor, length), "eof", "byte", no_args=(cursor,))
    f.block("eof"); f.ret(U64)
    f.block("byte", "at"); f.ret(f.load("raw", f.v("at"))); f.finish()

    f = Fn("sp_ws"); f.jump("loop")
    f.block("loop")
    ch = f.callp("sp_peek")
    white = f.either(f.either(f.eq(ch, 32), f.eq(ch, 10)),
                    f.either(f.eq(ch, 9), f.eq(ch, 13)))
    f.branch(white, "eat", "done", no_args=(ch,))
    f.block("eat"); f.eat(); f.jump("loop")
    f.block("done", "ch"); f.ret(f.v("ch")); f.finish()

    f = Fn("sp_colon")
    ch = f.callp("sp_ws")
    f.switch(ch, [(58, "yes"), (U64, "eof")], "bad")
    f.block("yes"); f.eat(); f.ret()
    f.block("eof"); f.ret(f.error(2, True))
    f.block("bad"); f.ret(f.error(5, True)); f.finish()

    f = Fn("sp_ident")
    f.jump("loop", f.c(0))
    f.block("loop", "index")
    f.branch(f.cmp("ge", f.v("index"), f.get("count")), "done", "read",
             no_args=(f.v("index"),))
    f.block("read", "index")
    f.branch(f.cmp("ge", f.get("cursor"), f.length()), "eof", "compare",
             no_args=(f.v("index"),))
    f.block("compare", "index")
    ch = f.callp("sp_peek"); f.eat()
    expected = f.op("int.shr.checked", f.get("literal"), f.mul(f.v("index"), 8))
    expected = f.op("bit.and", expected, 255)
    f.branch(f.eq(ch, expected), "loop", "bad", yes_args=(f.add(f.v("index"), 1),))
    f.block("done"); f.ret()
    f.block("eof"); f.ret(f.error(4))
    f.block("bad"); f.ret(f.error(8)); f.finish()


def scalar_and_utf8():
    f = Fn("sp_scalar")
    scalar = f.get("scalar")
    f.branch(f.cmp("lt", scalar, 128), "one", "wide")
    f.block("wide")
    scalar = f.get("scalar")
    f.branch(f.cmp("lt", scalar, 2048), "two", "wider")
    f.block("wider")
    f.branch(f.cmp("lt", f.get("scalar"), 65536), "three", "four")
    for label, shifts, headers in (("one", (0,), (0,)), ("two", (6, 0), (192, 128)),
                                   ("three", (12, 6, 0), (224, 128, 128)),
                                   ("four", (18, 12, 6, 0), (240, 128, 128, 128))):
        f.block(label)
        scalar, at = f.get("scalar"), f.get("string_len")
        for i, (shift, header) in enumerate(zip(shifts, headers)):
            value = f.op("int.shr.checked", scalar, shift) if shift else scalar
            if i:
                value = f.op("bit.and", value, 63)
            value = f.op("bit.or", value, header) if header else value
            f.store("scratch", f.add(at, i), value)
        f.put("string_len", f.add(at, len(shifts)))
        f.ret()
    f.finish()

    f = Fn("sp_utf8")
    f.put("utf_at", 0); f.jump("loop")
    f.block("loop")
    at, length = f.get("utf_at"), f.get("string_len")
    f.branch(f.cmp("ge", at, length), "good", "lead", no_args=(at, length))
    f.block("lead", "at", "length")
    ch = f.load("scratch", f.v("at"))
    f.branch(f.cmp("lt", ch, 128), "ascii_scan", "nonascii_commit",
             yes_args=(f.add(f.v("at"), 1), ch, f.v("length")), no_args=(f.v("at"), ch))
    f.block("ascii_scan", "at", "last", "length")
    f.branch(f.cmp("ge", f.v("at"), f.v("length")), "ascii_commit", "ascii_read",
             yes_args=(f.v("at"), f.v("last")), no_args=(f.v("at"), f.v("last"), f.v("length")))
    f.block("ascii_read", "at", "last", "length")
    ch = f.load("scratch", f.v("at"))
    f.branch(f.cmp("lt", ch, 128), "ascii_scan", "ascii_commit",
             yes_args=(f.add(f.v("at"), 1), ch, f.v("length")), no_args=(f.v("at"), f.v("last")))
    f.block("ascii_commit", "at", "last")
    f.put("utf_at", f.v("at")); f.put("utf_byte", f.v("last")); f.jump("loop")
    f.block("nonascii_commit", "at", "ch")
    f.put("utf_at", f.add(f.v("at"), 1)); f.put("utf_byte", f.v("ch")); f.jump("nonascii")
    f.block("nonascii")
    f.branch(f.cmp("lt", f.get("utf_byte"), 194), "bad", "uptwo")
    f.block("uptwo")
    f.branch(f.cmp("le", f.get("utf_byte"), 223), "two", "upthree")
    f.block("upthree")
    f.branch(f.cmp("le", f.get("utf_byte"), 239), "three", "upfour")
    f.block("upfour")
    f.branch(f.cmp("gt", f.get("utf_byte"), 244), "bad", "four")
    f.block("two")
    f.put("utf_remaining", 1); f.put("utf_min", 128); f.put("utf_max", 191); f.jump("tail")
    f.block("three")
    ch = f.get("utf_byte")
    f.put("utf_remaining", 2)
    f.put("utf_min", f.select(f.eq(ch, 224), 160, 128))
    f.put("utf_max", f.select(f.eq(ch, 237), 159, 191))
    f.jump("tail")
    f.block("four")
    ch = f.get("utf_byte")
    f.put("utf_remaining", 3)
    f.put("utf_min", f.select(f.eq(ch, 240), 144, 128))
    f.put("utf_max", f.select(f.eq(ch, 244), 143, 191))
    f.jump("tail")
    f.block("tail")
    f.branch(f.cmp("lt", f.sub(f.get("string_len"), f.get("utf_at")), f.get("utf_remaining")),
             "bad", "first")
    f.block("first")
    at = f.get("utf_at"); ch = f.load("scratch", at)
    okay = f.both(f.cmp("ge", ch, f.get("utf_min")), f.cmp("le", ch, f.get("utf_max")))
    f.branch(okay, "consume", "bad")
    f.block("consume")
    f.put("utf_at", f.add(f.get("utf_at"), 1))
    f.put("utf_remaining", f.sub(f.get("utf_remaining"), 1))
    f.jump("rest")
    f.block("rest")
    f.branch(f.eq(f.get("utf_remaining"), 0), "loop", "continuation")
    f.block("continuation")
    byte = f.load("scratch", f.get("utf_at"))
    f.branch(f.eq(f.op("bit.and", byte, 192), 128), "consume", "bad")
    f.block("good"); f.ret()
    f.block("bad"); f.ret(1); f.finish()


def strings():
    f = Fn("sp_hex")
    f.branch(f.cmp("lt", f.sub(f.length(), f.get("cursor")), 4), "eof", "start")
    f.block("eof")
    f.put("cursor", f.length()); f.ret(f.error(3))
    f.block("start")
    at = f.get("cursor")
    f.put("cursor", f.add(at, 4))
    f.jump("loop", at, f.c(0), f.c(0))
    f.block("loop", "at", "count", "value")
    f.branch(f.eq(f.v("count"), 4), "done", "read",
             yes_args=(f.v("value"),), no_args=(f.v("at"), f.v("count"), f.v("value")))
    f.block("read", "at", "count", "value")
    ch = f.load("raw", f.add(f.v("at"), f.v("count")))
    decimal = f.sub(ch, 48)
    alpha = f.sub(f.op("bit.or", ch, 32), 97)
    valid = f.either(f.cmp("le", decimal, 9), f.cmp("le", alpha, 5))
    digit = f.select(f.cmp("le", decimal, 9), decimal, f.add(alpha, 10))
    joined = f.op("bit.or", f.op("int.shl.checked", f.v("value"), 4), digit)
    f.branch(valid, "loop", "bad",
             yes_args=(f.v("at"), f.add(f.v("count"), 1), joined))
    f.block("done", "value"); f.put("scalar", f.v("value")); f.ret()
    f.block("bad"); f.ret(f.error(10)); f.finish()

    f = Fn("sp_string")
    f.put("string_len", 0); f.jump("loop")
    f.block("loop")
    ch = f.callp("sp_peek")
    f.switch(ch, [(U64, "eof"), (34, "close"), (92, "escape")], "ordinary")
    f.block("ordinary")
    ch = f.callp("sp_peek")
    f.branch(f.cmp("lt", ch, 32), "control", "raw_byte", no_args=(ch,))
    f.block("raw_byte", "ch")
    # Keep the scan cursor in HIA block parameters across an ordinary run.
    # UTF-8 validation stays after the closing quote, preserving error order
    # and IgnoredAny's deliberately different string semantics.
    begin = f.get("cursor")
    f.jump("run_scan", begin, f.add(begin, 1))
    f.block("run_scan", "begin", "end")
    f.branch(f.cmp("ge", f.v("end"), f.length()), "run_ready", "run_byte",
             yes_args=(f.v("begin"), f.v("end")), no_args=(f.v("begin"), f.v("end")))
    f.block("run_byte", "begin", "end")
    ch = f.load("raw", f.v("end"))
    ordinary = f.both(f.cmp("ge", ch, 32), f.both(f.cmp("ne", ch, 34), f.cmp("ne", ch, 92)))
    f.branch(ordinary, "run_scan", "run_ready",
             yes_args=(f.v("begin"), f.add(f.v("end"), 1)),
             no_args=(f.v("begin"), f.v("end")))
    f.block("run_ready", "begin", "end")
    f.put("cursor", f.v("end"))
    f.branch(f.eq(f.get("string_mode"), 0), "loop", "run_copy",
             no_args=(f.v("begin"), f.v("end")))
    f.block("run_copy", "begin", "end")
    at = f.get("string_len"); amount = f.sub(f.v("end"), f.v("begin"))
    target, source, count = f.cast(at, "usize"), f.cast(f.v("begin"), "usize"), f.cast(amount, "usize")
    f.lines.append("  _ = buffer.copy_range(" + ",".join(
        (f.v("scratch"), f.v("raw"), target, source, count)) + ")")
    f.put("string_len", f.add(at, amount)); f.jump("loop")
    f.block("control")
    f.branch(f.eq(f.get("string_mode"), 0), "control_error", "control_eat")
    f.block("control_eat"); f.eat(); f.jump("control_error")
    f.block("control_error"); f.ret(f.error(14))
    f.block("close")
    f.eat()
    f.branch(f.eq(f.get("string_mode"), 0), "good", "utf8")
    f.block("utf8")
    f.branch(f.eq(f.callp("sp_utf8"), 0), "good", "unicode_error")
    f.block("escape")
    f.eat()
    f.branch(f.eq(f.callp("sp_peek"), U64), "eof", "escape_read")
    f.block("escape_read")
    ch = f.callp("sp_peek"); f.eat(); f.put("scalar", ch)
    f.switch(ch, [(34, "emit"), (92, "emit"), (47, "emit"), (98, "backspace"),
                  (102, "formfeed"), (110, "newline"), (114, "carriage"),
                  (116, "tab"), (117, "unicode")], "escape_error")
    for label, value in (("backspace", 8), ("formfeed", 12), ("newline", 10),
                         ("carriage", 13), ("tab", 9)):
        f.block(label); f.put("scalar", value); f.jump("emit")
    f.block("emit")
    f.branch(f.eq(f.get("string_mode"), 0), "loop", "scalar_emit")
    f.block("scalar_emit"); f.callp("sp_scalar"); f.jump("loop")
    f.block("unicode")
    f.branch(f.eq(f.callp("sp_hex"), 0), "unicode_mode", "error_return")
    f.block("unicode_mode")
    f.branch(f.eq(f.get("string_mode"), 0), "loop", "unicode_check")
    f.block("unicode_check")
    cp = f.get("scalar")
    low = f.both(f.cmp("ge", cp, 0xdc00), f.cmp("le", cp, 0xdfff))
    f.branch(low, "lone", "unicode_high")
    f.block("unicode_high")
    cp = f.get("scalar")
    high = f.both(f.cmp("ge", cp, 0xd800), f.cmp("le", cp, 0xdbff))
    f.branch(high, "pair", "scalar_emit")
    f.block("pair")
    f.put("high_surrogate", f.get("scalar"))
    f.branch(f.eq(f.callp("sp_peek"), U64), "eof", "pair_slash")
    f.block("pair_slash")
    ch = f.callp("sp_peek"); f.eat()
    f.branch(f.eq(ch, 92), "pair_u_check", "hex_end")
    f.block("pair_u_check")
    f.branch(f.eq(f.callp("sp_peek"), U64), "eof", "pair_u")
    f.block("pair_u")
    ch = f.callp("sp_peek"); f.eat()
    f.branch(f.eq(ch, 117), "pair_hex", "hex_end")
    f.block("pair_hex")
    f.branch(f.eq(f.callp("sp_hex"), 0), "pair_low", "error_return")
    f.block("pair_low")
    cp = f.get("scalar")
    low = f.both(f.cmp("ge", cp, 0xdc00), f.cmp("le", cp, 0xdfff))
    f.branch(low, "pair_combine", "lone")
    f.block("pair_combine")
    high = f.op("int.shl.checked", f.sub(f.get("high_surrogate"), 0xd800), 10)
    joined = f.op("bit.or", high, f.sub(f.get("scalar"), 0xdc00))
    f.put("scalar", f.add(joined, 0x10000)); f.jump("scalar_emit")
    f.block("good"); f.ret()
    f.block("eof"); f.ret(f.error(3))
    f.block("unicode_error"); f.ret(f.error(13))
    f.block("escape_error"); f.ret(f.error(10))
    f.block("lone"); f.ret(f.error(16))
    f.block("hex_end"); f.ret(f.error(19))
    f.block("error_return"); f.ret(f.get("code")); f.finish()


def typed_numbers():
    f = Fn("sp_number")
    f.put("begin", f.get("cursor")); f.put("positive", 1)
    f.branch(f.eq(f.callp("sp_peek"), 45), "negative", "first")
    f.block("negative"); f.eat(); f.put("positive", 0); f.jump("first")
    f.block("first")
    f.branch(f.eq(f.callp("sp_peek"), U64), "eof_current", "first_read")
    f.block("first_read")
    ch = f.callp("sp_peek"); f.eat()
    f.put("significand", f.sub(ch, 48))
    f.branch(f.eq(ch, 48), "zero", "first_nonzero", no_args=(ch,))
    f.block("first_nonzero", "ch")
    valid = f.both(f.cmp("ge", f.v("ch"), 49), f.cmp("le", f.v("ch"), 57))
    f.branch(valid, "integer_loop", "bad_current")
    f.block("zero")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "bad_peek", "integer_end")
    f.block("integer_loop")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "integer_check", "integer_end", yes_args=(digit,))
    f.block("integer_check", "digit")
    sig = f.get("significand")
    overflow = f.either(f.cmp("gt", sig, 1844674407370955161),
                        f.both(f.eq(sig, 1844674407370955161), f.cmp("gt", f.v("digit"), 5)))
    f.branch(overflow, "long_start", "integer_digit", no_args=(f.v("digit"),))
    f.block("integer_digit", "digit")
    f.put("significand", f.add(f.mul(f.get("significand"), 10), f.v("digit")))
    f.eat(); f.jump("integer_loop")
    f.block("integer_end")
    f.put("exponent", 0)
    f.switch(f.callp("sp_peek"), [(46, "decimal"), (101, "exponent"), (69, "exponent")],
             "integer_sign")
    f.block("integer_sign")
    f.branch(f.eq(f.get("positive"), 1), "unsigned", "negative_integer")
    f.block("unsigned")
    f.put("kind", 3); f.put("bits", f.get("significand")); f.jump("success")
    f.block("negative_integer")
    sig = f.get("significand")
    valid = f.both(f.cmp("gt", sig, 0), f.cmp("le", sig, 9223372036854775808))
    f.branch(valid, "signed", "float")
    f.block("signed")
    f.put("kind", 4); f.put("bits", f.sub(0, f.get("significand"))); f.jump("success")
    f.block("long_start"); f.put("exponent", 0); f.jump("long_loop")
    f.block("long_loop")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "long_digit", "long_end")
    f.block("long_digit")
    f.eat(); f.put("exponent", f.add(f.get("exponent"), 1)); f.jump("long_loop")
    f.block("long_end")
    f.switch(f.callp("sp_peek"), [(46, "decimal"), (101, "exponent"), (69, "exponent")], "float")

    f.block("decimal")
    f.eat(); f.put("decimal_delta", 0); f.jump("decimal_loop")
    f.block("decimal_loop")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "decimal_check", "decimal_end", yes_args=(digit,))
    f.block("decimal_check", "digit")
    sig = f.get("significand")
    overflow = f.either(f.cmp("gt", sig, 1844674407370955161),
                        f.both(f.eq(sig, 1844674407370955161), f.cmp("gt", f.v("digit"), 5)))
    f.branch(overflow, "decimal_overflow", "decimal_digit", no_args=(f.v("digit"),))
    f.block("decimal_digit", "digit")
    f.put("significand", f.add(f.mul(f.get("significand"), 10), f.v("digit")))
    f.eat(); f.put("decimal_delta", f.sub(f.get("decimal_delta"), 1)); f.jump("decimal_loop")
    f.block("decimal_overflow")
    f.put("exponent", f.add(f.get("exponent"), f.get("decimal_delta")))
    f.jump("decimal_discard")
    f.block("decimal_discard")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "decimal_discard_byte", "decimal_tail")
    f.block("decimal_discard_byte"); f.eat(); f.jump("decimal_discard")
    f.block("decimal_end")
    f.branch(f.eq(f.get("decimal_delta"), 0), "decimal_missing", "decimal_complete")
    f.block("decimal_complete")
    f.put("exponent", f.add(f.get("exponent"), f.get("decimal_delta"))); f.jump("decimal_tail")
    f.block("decimal_missing")
    f.branch(f.eq(f.callp("sp_peek"), U64), "eof_peek", "bad_peek")
    f.block("decimal_tail")
    f.switch(f.callp("sp_peek"), [(101, "exponent"), (69, "exponent")], "float")

    f.block("exponent")
    f.eat(); f.put("exp_positive", 1)
    f.switch(f.callp("sp_peek"), [(43, "exponent_sign"), (45, "exponent_negative")], "exponent_first")
    f.block("exponent_negative"); f.put("exp_positive", 0); f.jump("exponent_sign")
    f.block("exponent_sign"); f.eat(); f.jump("exponent_first")
    f.block("exponent_first")
    f.branch(f.eq(f.callp("sp_peek"), U64), "eof_current", "exponent_first_read")
    f.block("exponent_first_read")
    digit = f.sub(f.callp("sp_peek"), 48); f.eat(); f.put("count", digit)
    f.branch(f.cmp("le", digit, 9), "exponent_loop", "bad_current")
    f.block("exponent_loop")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "exponent_check", "exponent_end", yes_args=(digit,))
    f.block("exponent_check", "digit")
    f.eat()
    acc = f.get("count")
    overflow = f.either(f.cmp("gt", acc, 214748364),
                        f.both(f.eq(acc, 214748364), f.cmp("gt", f.v("digit"), 7)))
    f.branch(overflow, "exponent_overflow", "exponent_digit", no_args=(f.v("digit"),))
    f.block("exponent_digit", "digit")
    f.put("count", f.add(f.mul(f.get("count"), 10), f.v("digit"))); f.jump("exponent_loop")
    f.block("exponent_end")
    acc = f.get("count")
    signed = f.select(f.eq(f.get("exp_positive"), 1), acc, f.sub(0, acc))
    f.put("exponent", f.add(f.get("exponent"), signed)); f.jump("float")
    f.block("exponent_overflow")
    fails = f.both(f.cmp("ne", f.get("significand"), 0), f.eq(f.get("exp_positive"), 1))
    f.branch(fails, "range", "zero_tail")
    f.block("zero_tail")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "zero_tail_byte", "float_zero")
    f.block("zero_tail_byte"); f.eat(); f.jump("zero_tail")
    f.block("float_zero"); f.put("bits", 0); f.jump("float_sign")

    f.block("float")
    # Clamp the signed decimal exponent only at binary64 conversion. Beyond
    # i32 the original outcome is already either signed zero or range refusal.
    exponent = f.get("exponent")
    signed = f.cast(exponent, "i64")
    high = f.emit("bool", "compare.gt", (signed, f.c(2147483647, "i64")))
    exponent = f.select(high, 2147483647, exponent)
    signed = f.cast(exponent, "i64")
    low = f.emit("bool", "compare.lt", (signed, f.c(-2147483648, "i64")))
    exponent = f.select(low, U64-2147483647, exponent)
    biased = f.add(exponent, 2147483648)
    bits = f.call("jn_parts", f.v("ctx"), f.get("significand"), biased)
    f.put("bits", bits)
    f.branch(f.eq(bits, U64), "range", "float_sign")
    f.block("float_sign")
    bits = f.get("bits")
    signed = f.op("bit.xor", bits, 9223372036854775808)
    f.put("bits", f.select(f.eq(f.get("positive"), 1), bits, signed))
    f.put("kind", 5); f.jump("success")
    f.block("success"); f.put("end", f.get("cursor")); f.ret()
    for label, code, peek in (("bad_current", 11, False), ("bad_peek", 11, True),
                              ("eof_current", 4, False), ("eof_peek", 4, True),
                              ("range", 12, False)):
        f.block(label); f.ret(f.error(code, peek))
    f.finish()


def ignored_values():
    f = Fn("sp_ignore_number")
    f.branch(f.eq(f.callp("sp_peek"), 45), "minus", "first")
    f.block("minus"); f.eat(); f.jump("first")
    f.block("first")
    f.branch(f.eq(f.callp("sp_peek"), U64), "bad_current", "first_read")
    f.block("first_read")
    ch = f.callp("sp_peek"); f.eat()
    f.branch(f.eq(ch, 48), "zero", "nonzero", no_args=(ch,))
    f.block("nonzero", "ch")
    valid = f.both(f.cmp("ge", f.v("ch"), 49), f.cmp("le", f.v("ch"), 57))
    f.branch(valid, "integer_loop", "bad_current")
    f.block("zero")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "bad_peek", "tail")
    f.block("integer_loop")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "integer_digit", "tail")
    f.block("integer_digit"); f.eat(); f.jump("integer_loop")
    f.block("tail")
    f.switch(f.callp("sp_peek"), [(46, "decimal"), (101, "exponent"), (69, "exponent")], "good")
    f.block("decimal"); f.eat(); f.put("count", 0); f.jump("decimal_loop")
    f.block("decimal_loop")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "decimal_digit", "decimal_end")
    f.block("decimal_digit"); f.eat(); f.put("count", 1); f.jump("decimal_loop")
    f.block("decimal_end"); f.branch(f.eq(f.get("count"), 0), "bad_peek", "decimal_tail")
    f.block("decimal_tail")
    f.switch(f.callp("sp_peek"), [(101, "exponent"), (69, "exponent")], "good")
    f.block("exponent"); f.eat()
    f.switch(f.callp("sp_peek"), [(43, "exponent_sign"), (45, "exponent_sign")], "exponent_first")
    f.block("exponent_sign"); f.eat(); f.jump("exponent_first")
    f.block("exponent_first")
    f.branch(f.eq(f.callp("sp_peek"), U64), "bad_current", "exponent_first_read")
    f.block("exponent_first_read")
    digit = f.sub(f.callp("sp_peek"), 48); f.eat()
    f.branch(f.cmp("le", digit, 9), "exponent_loop", "bad_current")
    f.block("exponent_loop")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "exponent_digit", "good")
    f.block("exponent_digit"); f.eat(); f.jump("exponent_loop")
    f.block("good"); f.ret()
    f.block("bad_current"); f.ret(f.error(11))
    f.block("bad_peek"); f.ret(f.error(11, True)); f.finish()

    f = Fn("sp_ignore")
    f.put("depth", 0); f.put("enclosing", 0); f.jump("value")
    f.block("value")
    ch = f.callp("sp_ws")
    f.switch(ch, [(U64, "value_eof"), (110, "null"), (116, "true"), (102, "false"),
                  (45, "number"), (34, "string"), (91, "new_frame"), (123, "new_frame")],
             "maybe_number")
    f.block("maybe_number")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "number", "value_bad")
    for label, tail in (("null", b"ull"), ("true", b"rue"), ("false", b"alse")):
        f.block(label)
        f.eat(); f.put("literal", int.from_bytes(tail, "little")); f.put("count", len(tail))
        f.branch(f.eq(f.callp("sp_ident"), 0), "scalar_done", "error_return")
    f.block("number")
    f.branch(f.eq(f.callp("sp_ignore_number"), 0), "scalar_done", "error_return")
    f.block("string")
    f.eat(); f.put("string_mode", 0)
    f.branch(f.eq(f.callp("sp_string"), 0), "scalar_done", "error_return")
    f.block("scalar_done")
    enclosing = f.get("enclosing"); f.put("enclosing", 0)
    f.branch(f.cmp("ne", enclosing, 0), "accept_enclosing", "pop",
             yes_args=(enclosing,))
    f.block("accept_enclosing", "frame")
    f.put("container", f.v("frame")); f.put("seen", 1); f.jump("inner")
    f.block("pop")
    f.branch(f.eq(f.get("depth"), 0), "good", "pop_frame")
    f.block("pop_frame")
    depth = f.sub(f.get("depth"), 1); f.put("depth", depth)
    f.put("container", f.load("scratch", depth)); f.put("seen", 1); f.jump("inner")
    f.block("new_frame")
    f.put("container", f.callp("sp_peek"))
    f.branch(f.eq(f.get("enclosing"), 0), "new_ready", "push")
    f.block("push")
    depth = f.get("depth")
    f.store("scratch", depth, f.get("enclosing")); f.put("depth", f.add(depth, 1))
    f.put("enclosing", 0); f.jump("new_ready")
    f.block("new_ready")
    f.eat(); f.put("seen", 0); f.jump("inner")
    f.block("inner")
    ch = f.callp("sp_ws")
    f.switch(ch, [(U64, "frame_eof"), (44, "comma")], "check_close")
    f.block("comma")
    f.branch(f.eq(f.get("seen"), 0), "content", "comma_eat")
    f.block("comma_eat"); f.eat(); f.jump("content")
    f.block("check_close")
    ch, frame = f.callp("sp_peek"), f.get("container")
    closes = f.either(f.both(f.eq(ch, 93), f.eq(frame, 91)),
                      f.both(f.eq(ch, 125), f.eq(frame, 123)))
    f.branch(closes, "close", "not_close")
    f.block("close"); f.eat(); f.jump("pop")
    f.block("not_close")
    f.branch(f.eq(f.get("seen"), 0), "content", "comma_error")
    f.block("comma_error")
    code = f.select(f.eq(f.get("container"), 91), 6, 7); f.ret(f.error(code, True))
    f.block("frame_eof")
    code = f.select(f.eq(f.get("container"), 91), 1, 2); f.ret(f.error(code, True))
    f.block("content")
    frame = f.get("container"); f.put("enclosing", frame)
    f.branch(f.eq(frame, 123), "key", "value")
    f.block("key")
    f.switch(f.callp("sp_ws"), [(34, "key_string"), (U64, "key_eof")], "key_bad")
    f.block("key_string")
    f.eat(); f.put("string_mode", 0)
    f.branch(f.eq(f.callp("sp_string"), 0), "key_colon", "error_return")
    f.block("key_colon")
    f.branch(f.eq(f.callp("sp_colon"), 0), "value", "error_return")
    for label, code in (("value_eof", 4), ("value_bad", 9), ("key_eof", 2), ("key_bad", 15)):
        f.block(label); f.ret(f.error(code, True))
    f.block("good"); f.ret()
    f.block("error_return"); f.ret(f.get("code")); f.finish()


def state_visitor():
    f = Fn("sp_invalid")
    f.put("begin", f.get("cursor"))
    ch = f.callp("sp_peek")
    f.switch(ch, [(110, "null"), (116, "true"), (102, "false"), (45, "number"),
                  (34, "string"), (91, "sequence"), (123, "map")], "maybe_number")
    f.block("maybe_number")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "number", "bad")
    for label, tail, kind, bits in (("null", b"ull", 1, 0), ("true", b"rue", 2, 1),
                                    ("false", b"alse", 2, 0)):
        f.block(label)
        f.eat(); f.put("literal", int.from_bytes(tail, "little")); f.put("count", len(tail))
        f.branch(f.eq(f.callp("sp_ident"), 0), label+"_done", "error_return")
        f.block(label+"_done")
        f.put("kind", kind); f.put("bits", bits); f.jump("consumed")
    f.block("number")
    f.branch(f.eq(f.callp("sp_number"), 0), "consumed", "error_return")
    f.block("string")
    f.eat(); f.put("string_mode", 1)
    f.branch(f.eq(f.callp("sp_string"), 0), "string_done", "error_return")
    f.block("string_done")
    f.put("kind", 6); f.put("bits", f.get("string_len")); f.jump("consumed")
    f.block("sequence"); f.put("kind", 7); f.jump("container")
    f.block("map"); f.put("kind", 8); f.jump("container")
    f.block("container")
    f.put("bits", 0); f.put("end", f.add(f.get("cursor"), 1))
    f.ret(f.error(f.get("expected")))
    f.block("consumed")
    f.put("end", f.get("cursor")); f.ret(f.error(f.get("expected")))
    f.block("bad"); f.ret(f.error(9, True))
    f.block("error_return"); f.ret(f.get("code")); f.finish()

    f = Fn("sp_typed_u64")
    ch = f.callp("sp_ws")
    f.switch(ch, [(U64, "eof"), (45, "number")], "maybe_number")
    f.block("maybe_number")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "number", "invalid")
    f.block("number")
    f.branch(f.eq(f.callp("sp_number"), 0), "kind", "error_return")
    f.block("kind")
    f.branch(f.eq(f.get("kind"), 3), "unsigned", "bad_number")
    f.block("unsigned"); f.put("value", f.get("bits")); f.ret()
    f.block("bad_number")
    code = f.select(f.eq(f.get("kind"), 4), 45, 44); f.ret(f.error(code))
    f.block("invalid"); f.put("expected", 44); f.ret(f.callp("sp_invalid"))
    f.block("eof"); f.ret(f.error(4, True))
    f.block("error_return"); f.ret(f.get("code")); f.finish()

    f = Fn("sp_state")
    ch = f.callp("sp_ws")
    f.switch(ch, [(U64, "value_eof"), (123, "object"), (91, "sequence")], "invalid")
    f.block("invalid"); f.put("expected", 43); f.ret(f.callp("sp_invalid"))

    f.block("sequence"); f.eat()
    f.switch(f.callp("sp_ws"), [(U64, "sequence_eof"), (93, "sequence_missing")],
             "sequence_value")
    f.block("sequence_missing"); f.eat(); f.ret(f.error(42))
    f.block("sequence_value")
    f.branch(f.eq(f.callp("sp_typed_u64"), 0), "sequence_after", "error_return")
    f.block("sequence_after")
    f.switch(f.callp("sp_ws"), [(93, "sequence_done"), (44, "sequence_comma"),
                               (U64, "sequence_eof")], "trailing")
    f.block("sequence_done"); f.eat(); f.jump("end")
    f.block("sequence_comma"); f.eat()
    code = f.select(f.eq(f.callp("sp_ws"), 93), 17, 18); f.ret(f.error(code, True))
    f.block("sequence_eof"); f.ret(f.error(1, True))

    f.block("object"); f.eat()
    f.switch(f.callp("sp_ws"), [(125, "object_end"), (U64, "object_eof"), (34, "object_key")],
             "bad_key")
    f.block("object_key")
    f.eat(); f.put("string_mode", 1)
    f.branch(f.eq(f.callp("sp_string"), 0), "key_length", "error_return")
    f.block("key_length")
    f.branch(f.eq(f.get("string_len"), 12), "key_compare", "unknown")
    f.block("key_compare")
    # The decoded field name is compared byte-for-byte; this admits all JSON
    # escape spellings which deserialize to the same original derived field.
    matched = f.eq(f.load("scratch", f.c(0)), ord("l"))
    for at, ch in enumerate(b"last_task_id"[1:], 1):
        matched = f.both(matched, f.eq(f.load("scratch", f.c(at)), ch))
    f.branch(matched, "known", "unknown")
    f.block("known")
    f.branch(f.eq(f.get("found"), 0), "known_colon", "duplicate")
    f.block("known_colon")
    f.branch(f.eq(f.callp("sp_colon"), 0), "known_value", "error_return")
    f.block("known_value")
    f.branch(f.eq(f.callp("sp_typed_u64"), 0), "known_done", "error_return")
    f.block("known_done"); f.put("found", 1); f.jump("object_next")
    f.block("unknown")
    f.branch(f.eq(f.callp("sp_colon"), 0), "unknown_value", "error_return")
    f.block("unknown_value")
    f.branch(f.eq(f.callp("sp_ignore"), 0), "object_next", "error_return")
    f.block("object_next")
    f.switch(f.callp("sp_ws"), [(125, "object_end"), (U64, "object_eof"), (44, "object_comma")],
             "bad_comma")
    f.block("object_comma"); f.eat()
    f.switch(f.callp("sp_ws"), [(34, "object_key"), (125, "trailing_comma"), (U64, "value_eof")],
             "bad_key")
    f.block("duplicate")
    f.branch(f.eq(f.callp("sp_ws"), 125), "duplicate_close", "duplicate_error")
    f.block("duplicate_close"); f.eat(); f.jump("duplicate_error")
    f.block("duplicate_error"); f.ret(f.error(41))
    f.block("object_end"); f.eat()
    f.branch(f.eq(f.get("found"), 0), "missing", "end")
    f.block("missing"); f.ret(f.error(40))
    f.block("end")
    f.branch(f.eq(f.callp("sp_ws"), U64), "good", "trailing")
    for label, code in (("value_eof", 4), ("object_eof", 2), ("bad_key", 15),
                         ("bad_comma", 7), ("trailing_comma", 17), ("trailing", 18)):
        f.block(label); f.ret(f.error(code, True))
    f.block("good"); f.ret()
    f.block("error_return"); f.ret(f.get("code")); f.finish()


def generate():
    SOURCE.clear()
    entry_and_finish()
    primitive_buffers()
    lexical()
    scalar_and_utf8()
    strings()
    typed_numbers()
    ignored_values()
    state_visitor()
    return "hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_state_parse_v1\n" + "\n".join(SOURCE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generated = generate()
    if args.check:
        if not TARGET.is_file() or TARGET.read_text() != generated:
            raise SystemExit("WorkerState HIA authoring output differs")
        print("WorkerState HIA authoring output exact")
    else:
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        TARGET.write_text(generated)
        print(f"Wrote {TARGET.relative_to(ROOT)}: {len(generated.encode())} bytes")


if __name__ == "__main__":
    main()
