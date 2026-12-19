"""Generate the genuine HIA snapshot digest comparison kernel.

Authoring emits syntax. All SHA-256 operations, comparisons, bounds checks,
and output writes execute in HIA with full-length SHA helpers.
"""
from pathlib import Path
import json
PROGRAM = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_snapshot_digest_v1"]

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

f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
raw, result, work = f.input
rlen = f.cast(f.op("usize", "buffer.len", result), "u64")
wlen = f.cast(f.op("usize", "buffer.len", work), "u64")
bad = f.op("bool", "bool.or", f.cmp("lt", rlen, f.c(64)), f.cmp("lt", wlen, f.c(1208)))
f.branch(bad, "workspace", [], "extent", [raw, result, work])
f.block("workspace", [])
f.ret(f.c(100, "u32"))
raw, result, work = f.block("extent", ["readbuf", "mutbuf", "mutbuf"])
length = f.cast(f.op("usize", "buffer.len", raw), "u64")
f.branch(f.cmp("gt", length, f.c(67108864)), "capacity", [], "initialize", [raw, result, work, length])
f.block("capacity", [])
f.ret(f.c(101, "u32"))
raw, result, work, length = f.block("initialize", ["readbuf", "mutbuf", "mutbuf", "u64"])
status = f.call("tr_sha_init", work)
f.branch(f.cmp("ne", status, f.c(0)), "failure", [status], "update", [raw, result, work, length])
raw, result, work, length = f.block("update", ["readbuf", "mutbuf", "mutbuf", "u64"])
status = f.call("tr_sha_update_full", raw, f.c(0), length, work)
f.branch(f.cmp("ne", status, f.c(0)), "failure", [status], "finalize", [result, work])
result, work = f.block("finalize", ["mutbuf", "mutbuf"])
status = f.call("tr_sha_final_full", work)
f.branch(f.cmp("ne", status, f.c(0)), "failure", [status], "compare", [result, work, f.c(0), f.c(0)])
result, work, index, different = f.block("compare", ["mutbuf", "mutbuf", "u64", "u64"])
expected = f.cast(f.load(result, index), "u64")
observed = f.load(work, f.add(f.c(1168), index))
f.store(result, f.add(f.c(32), index), observed)
mask = f.op("u64", "bit.xor", expected, f.cast(observed, "u64"))
different = f.op("u64", "bit.or", different, mask)
next_ = f.add(index, f.c(1))
f.branch(f.cmp("lt", next_, f.c(32)), "compare", [result, work, next_, different], "done", [different])
different, = f.block("done", ["u64"])
changed = f.cmp("ne", different, f.c(0))
answer = f.op("u64", "select", changed, f.c(1), f.c(0))
f.ret(f.cast(answer, "u32"))
status, = f.block("failure", ["u64"])
f.ret(f.cast(status, "u32"))
f.finish()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    Path(args.output).write_text("\n".join(PROGRAM) + "\n")
