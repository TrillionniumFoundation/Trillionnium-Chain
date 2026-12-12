"""Author the exact active Worker commitment as genuine HIA source.

The generator is a development tool. UTF-8 admission, full unsigned decimal
formatting, literal framing, SHA-256 and lowercase hex run in native HIA.
"""
from pathlib import Path
import argparse
import json

MAX = (1 << 64) - 1
SHA_LIMIT = (1 << 61) - 1
WORK_BYTES = 1229


class Function:
    def __init__(self, program, name, types, result="u64"):
        self.program, self.result, self.count = program, result, 0
        self.input = self.args(types)
        signature = self.signature(self.input, types)
        self.lines = [f"fn {name}({signature}) -> ({result}) effects(read,write,trap) entry(entry)",
                      f"block entry({signature})"]

    def args(self, types):
        values = [f"v{i}" for i in range(self.count, self.count + len(types))]
        self.count += len(types)
        return values

    @staticmethod
    def signature(values, types):
        return ",".join(f"{value}:{kind}" for value, kind in zip(values, types, strict=True))

    def block(self, label, types):
        values = self.args(types)
        self.lines.append(f"block {label}({self.signature(values, types)})")
        return values

    def op(self, kind, instruction, *values, **attributes):
        result, = self.args([kind])
        suffix = " " + json.dumps(attributes, separators=(",", ":")) if attributes else ""
        self.lines.append(f"  {result}:{kind} = {instruction}({','.join(values)}){suffix}")
        return result

    def const(self, value, kind="u64"):
        return self.op(kind, "const", value=value)

    def call(self, name, *values, kind="u64"):
        return self.op(kind, "call", *values, function=name)

    def cast(self, value, kind):
        return self.op(kind, "int.cast", value, mode="wrap")

    def add(self, left, right):
        return self.op("u64", "int.add.wrap", left, right)

    def sub(self, left, right):
        return self.op("u64", "int.sub.wrap", left, right)

    def compare(self, operation, left, right):
        return self.op("bool", "compare." + operation, left, right)

    def length(self, value):
        return self.cast(self.op("usize", "buffer.len", value), "u64")

    def read(self, value, offset):
        return self.call("tr_read", value, self.const(offset))

    def store(self, value, offset, byte):
        self.lines.append(f"  _ = buffer.store({value},{self.cast(offset, 'usize')},{byte})")

    def branch(self, condition, yes, values, no="bad", others=()):
        self.lines.append(f"  branch {condition} {yes}({','.join(values)}) {no}({','.join(others)})")

    def jump(self, label, *values):
        self.lines.append(f"  jump {label}({','.join(values)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def finish(self):
        self.program.extend(self.lines + ["end"])


def generate():
    program = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_commitment_hash_v1"]
    f = Function(program, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    raw, out, work = f.input
    f.branch(f.compare("ge", f.length(raw), f.const(40)), "header", [raw, out, work])
    raw, out, work = f.block("header", ["readbuf", "mutbuf", "mutbuf"])
    first, second, third = (f.read(raw, offset) for offset in (16, 24, 32))
    valid = f.op("bool", "bool.and",
                 f.compare("eq", f.read(raw, 0), f.const(int.from_bytes(b"WCMTH001", "little"))),
                 f.compare("le", first, f.sub(f.length(raw), f.const(40))))
    types = ["readbuf", "mutbuf", "mutbuf"] + ["u64"] * 3
    f.branch(valid, "second_extent", [raw, out, work, first, second, third])
    raw, out, work, first, second, third = f.block("second_extent", types)
    remainder = f.sub(f.sub(f.length(raw), f.const(40)), first)
    f.branch(f.compare("le", second, remainder), "third_extent", [raw, out, work, first, second, third])
    raw, out, work, first, second, third = f.block("third_extent", types)
    remainder = f.sub(f.sub(f.sub(f.length(raw), f.const(40)), first), second)
    f.branch(f.compare("eq", third, remainder), "utf8", [raw, out, work, first, second, third])
    raw, out, work, first, second, third = f.block("utf8", types)
    second_at = f.add(f.const(40), first)
    third_at = f.add(second_at, second)
    valid = f.compare("eq", f.call("value_utf8", raw, f.const(40), first), f.const(1))
    for at, size in ((second_at, second), (third_at, third)):
        valid = f.op("bool", "bool.and", valid,
                     f.compare("eq", f.call("value_utf8", raw, at, size), f.const(1)))
    f.branch(valid, "domain", [raw, out, work, first, second, third])
    raw, out, work, first, second, third = f.block("domain", types)
    decimal = f.call("wft_decimal_size", f.read(raw, 8))
    total = f.call("wcm_total", first, second, third, decimal)
    f.branch(f.compare("ne", total, f.const(MAX)), "output_capacity",
             [raw, out, work, first, second, third], "overflow")
    raw, out, work, first, second, third = f.block("output_capacity", types)
    f.branch(f.compare("ge", f.length(out), f.const(64)), "work_capacity",
             [raw, out, work, first, second, third], "short_output")
    raw, out, work, first, second, third = f.block("work_capacity", types)
    f.branch(f.compare("ge", f.length(work), f.const(WORK_BYTES)), "initialize",
             [raw, out, work, first, second, third], "short_work")
    raw, out, work, first, second, third = f.block("initialize", types)
    status = f.call("tr_sha_init", work)
    f.branch(f.compare("eq", status, f.const(0)), "decimal",
             [raw, out, work, first, second, third], "hash_failure")
    raw, out, work, first, second, third = f.block("decimal", types)
    separator = f.call("wft_decimal_write", work, f.const(1208), f.read(raw, 8))
    f.store(work, separator, f.const(124, "u8"))
    status = f.call("tr_sha_update_work_full", work, f.const(1208),
                    f.add(f.sub(separator, f.const(1208)), f.const(1)))
    segment_types = types + ["u64"]
    f.branch(f.compare("eq", status, f.const(0)), "first",
             [raw, out, work, first, second, third, separator], "hash_failure")
    for label, next_label in (("first", "separator_one"), ("separator_one", "second"),
                              ("second", "separator_two"), ("separator_two", "third"),
                              ("third", "finalize")):
        raw, out, work, first, second, third, separator = f.block(label, segment_types)
        if label.startswith("separator"):
            status = f.call("tr_sha_update_work_full", work, separator, f.const(1))
        else:
            at = f.const(40)
            if label in ("second", "third"):
                at = f.add(at, first)
            if label == "third":
                at = f.add(at, second)
            size = {"first": first, "second": second, "third": third}[label]
            status = f.call("tr_sha_update_full", raw, at, size, work)
        f.branch(f.compare("eq", status, f.const(0)), next_label,
                 [raw, out, work, first, second, third, separator], "hash_failure")
    raw, out, work, first, second, third, separator = f.block("finalize", segment_types)
    status = f.call("tr_sha_final_full", work)
    f.branch(f.compare("eq", status, f.const(0)), "hex", [out, work], "hash_failure")
    out, work = f.block("hex", ["mutbuf", "mutbuf"])
    f.call("wcm_hex", out, work)
    f.jump("done")
    for label, status in (("done", 0), ("bad", 100), ("short_work", 101),
                          ("short_output", 102), ("overflow", 103), ("hash_failure", 104)):
        f.block(label, [])
        f.ret(f.const(status, "u32"))
    f.finish()

    # Scalar admission can be checked at the complete SHA length boundary
    # without passing synthetic extents or invalid pointers to native code.
    f = Function(program, "wcm_total", ["u64"] * 4)
    first, second, third, decimal = f.input
    valid = f.op("bool", "bool.and", f.compare("ge", decimal, f.const(1)),
                 f.compare("le", decimal, f.const(20)))
    f.branch(valid, "first", [first, second, third, f.add(decimal, f.const(3))], "overflow")
    for label, following in (("first", "second"), ("second", "third"), ("third", "sum")):
        first, second, third, total = f.block(label, ["u64"] * 4)
        value = {"first": first, "second": second, "third": third}[label]
        fits = f.compare("le", value, f.sub(f.const(SHA_LIMIT), total))
        f.branch(fits, following, [first, second, third, f.add(total, value)], "overflow")
    first, second, third, total = f.block("sum", ["u64"] * 4)
    f.ret(total)
    f.block("overflow", [])
    f.ret(f.const(MAX))
    f.finish()

    f = Function(program, "wcm_hex", ["mutbuf", "mutbuf"])
    out, work = f.input
    f.jump("loop", out, work, f.const(0))
    out, work, index = f.block("loop", ["mutbuf", "mutbuf", "u64"])
    at = f.cast(f.add(f.const(1168), index), "usize")
    byte = f.cast(f.op("u8", "buffer.load", work, at), "u64")
    high = f.op("u64", "int.shr.checked", byte, f.const(4))
    low = f.op("u64", "bit.and", byte, f.const(15))
    target = f.op("u64", "int.mul.wrap", index, f.const(2))
    f.store(out, target, f.call("worker_hex_digit", high, kind="u8"))
    f.store(out, f.add(target, f.const(1)), f.call("worker_hex_digit", low, kind="u8"))
    following = f.add(index, f.const(1))
    f.branch(f.compare("eq", following, f.const(32)), "done", [], "loop", [out, work, following])
    f.block("done", [])
    f.ret(f.const(0))
    f.finish()
    return "\n".join(program) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / "src/worker_agent/commitment_hash.hepta"
    source = generate()
    if arguments.check:
        if path.read_text() != source:
            raise SystemExit("Commitment HIA source differs from its authoring generator")
    else:
        path.write_text(source)


if __name__ == "__main__":
    main()
