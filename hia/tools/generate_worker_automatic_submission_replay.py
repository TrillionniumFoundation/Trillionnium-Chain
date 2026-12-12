"""Author private automatic-submission admission and complete retained replay.

This development tool supplies no runtime parser, hash or business proxy.
Three entry aliases are pinned HIA bodies with only their names changed.
Their original helpers remain explicit component dependencies.
"""
from hashlib import sha256
from pathlib import Path
import argparse
import re
from hia.tools.generate_worker_commitment_hash import Function as BaseFunction

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/worker_agent/automatic_submission_replay.hepta"
REQUEST, DECISION, LIMIT = b"WARPQ001", b"WARPD001", 64 << 20
ALIASES = (
    ("src/worker_agent/journal_submission_record_decode.hepta", "war_decode",
     "b7bf2ff52bc648030bd3fa4280bffce52e374ce2bcd174f6657d22fe535a9919"),
    ("src/worker_agent/workflow_templates.hepta", "war_template",
     "b7e5812609637b76323100fb08d9ef509979ef60fbb1cb377f0de68b2090920d"),
    ("src/worker_agent/commitment_hash.hepta", "war_commitment",
     "6bb93a6a68d7d63dcff0c49f49a8d2faaa135cb999e6cc6502946c3bf333feda"),
)


class Function(BaseFunction):
    def __init__(self, *args, alloc=False, **kwargs):
        super().__init__(*args, **kwargs)
        if alloc:
            self.lines[0] = self.lines[0].replace("effects(read,", "effects(alloc,read,")

    def ignored(self, instruction, *values):
        self.lines.append(f"  _ = {instruction}({','.join(values)})")

    def allocate(self, size):
        converted = self.cast(size, "usize")
        owned, got = self.args(["buffer", "bool"])
        self.lines.append(f"  {owned}:buffer,{got}:bool = buffer.try_new({converted})")
        return owned, got

    def both(self, left, right):
        return self.op("bool", "bool.and", left, right)

    def select(self, condition, left, right):
        return self.op("u64", "select", condition, left, right)

    def put(self, value, offset, word):
        self.call("tr_put", value, self.const(offset), word)

    def byte(self, value, offset):
        return self.op("u8", "buffer.load", value, self.cast(offset, "usize"))

    def copy(self, target, source, target_at, source_at, size):
        self.ignored("buffer.copy_range", target, source, self.cast(target_at, "usize"),
                     self.cast(source_at, "usize"), self.cast(size, "usize"))

    def borrow(self, owner, mutable=False):
        return self.op("mutbuf" if mutable else "readbuf", "borrow.mut" if mutable else "borrow.read", owner)

    def end(self, *loans):
        for loan in loans:
            self.ignored("loan.end", loan)

    def drop(self, *owners):
        for owner in owners:
            self.ignored("owner.drop", owner)

    def returns(self, labels):
        for label, value in labels:
            self.block(label, [])
            self.ret(self.const(value, self.result))


def field_at(f, record, field):
    offset = f.add(f.const(128), f.op("u64", "int.mul.wrap", field, f.const(16)))
    return f.add(f.const(256), f.call("tr_read", record, offset))


def field_len(f, record, field):
    offset = f.add(f.const(136), f.op("u64", "int.mul.wrap", field, f.const(16)))
    return f.call("tr_read", record, offset)


def generation_aliases(root=ROOT):
    result = []
    for path, name, expected in ALIASES:
        raw = (root / path).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError("Pinned HIA entry source changed: " + path)
        blocks = re.findall(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", raw)
        if len(blocks) != 1 or raw.count(b"\nfn f0(") != 1:
            raise ValueError("Ambiguous HIA entry source: " + path)
        original, = blocks
        result.append(original.replace(b"fn f0(", b"fn " + name.encode() + b"(", 1).decode().rstrip())
    return result


def generate(root=ROOT):
    p = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_automatic_submission_replay_v1"]
    f = Function(p, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32", alloc=True)
    raw, out, unused = f.input
    status = f.call("war_admit", raw)
    f.branch(f.compare("eq", status, f.const(0)), "capacity", [raw, out], "refused", [status])
    raw, out = f.block("capacity", ["readbuf", "mutbuf"])
    f.branch(f.compare("ge", f.length(out), f.const(80)), "allocate", [raw, out], "short")
    raw, out = f.block("allocate", ["readbuf", "mutbuf"])
    owner, got = f.allocate(f.const(144))
    f.branch(got, "scan", [raw, out, owner], "allocation_failed", [owner])
    raw, out, owner = f.block("scan", ["readbuf", "mutbuf", "buffer"])
    state = f.borrow(owner, True)
    status = f.call("war_scan", raw, state)
    f.end(state)
    f.branch(f.compare("eq", status, f.const(0)), "publish", [out, owner], "cleanup", [owner, status])
    out, owner = f.block("publish", ["mutbuf", "buffer"])
    state = f.borrow(owner)
    f.copy(out, state, f.const(0), f.const(0), f.const(80))
    f.end(state)
    f.jump("cleanup", owner, f.const(0))
    owner, status = f.block("cleanup", ["buffer", "u64"])
    f.drop(owner)
    f.ret(f.cast(status, "u32"))
    owner, = f.block("allocation_failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104, "u32"))
    status, = f.block("refused", ["u64"])
    f.ret(f.cast(status, "u32"))
    f.returns([("short", 102)])
    f.finish()

    # Typed &str preconditions belong to the private transport. Then domain
    # guards run in the original active operation's exact order.
    f = Function(p, "war_admit", ["readbuf"])
    raw, = f.input
    f.branch(f.compare("ge", f.length(raw), f.const(48)), "header", [raw])
    raw, = f.block("header", ["readbuf"])
    f.branch(f.compare("eq", f.read(raw, 0), f.const(int.from_bytes(REQUEST, "little"))),
             "worker_extent", [raw])
    for label, offset, following, earlier in (
            ("worker_extent", 16, "result_extent", ()),
            ("result_extent", 24, "salt_extent", (16,)),
            ("salt_extent", 32, "history_extent", (16, 24)),
            ("history_extent", 40, "typed_utf8", (16, 24, 32))):
        raw, = f.block(label, ["readbuf"])
        remaining = f.sub(f.length(raw), f.const(48))
        for prior in earlier:
            remaining = f.sub(remaining, f.read(raw, prior))
        f.branch(f.compare("eq" if offset == 40 else "le", f.read(raw, offset), remaining),
                 following, [raw])
    raw, = f.block("typed_utf8", ["readbuf"])
    at, good = f.const(48), f.const(True, "bool")
    for offset in (16, 24, 32):
        size = f.read(raw, offset)
        valid = f.call("value_utf8", raw, at, size)
        good = f.both(good, f.compare("eq", valid, f.const(1)))
        at = f.add(at, size)
    f.branch(good, "worker", [raw])
    raw, = f.block("worker", ["readbuf"])
    size = f.read(raw, 16)
    good = f.both(f.compare("gt", size, f.const(0)), f.compare("le", size, f.const(4096)))
    f.branch(good, "result", [raw], "worker_invalid")
    raw, = f.block("result", ["readbuf"])
    f.branch(f.compare("eq", f.read(raw, 24), f.const(64)), "result_hex", [raw], "result_invalid")
    raw, = f.block("result_hex", ["readbuf"])
    valid = f.call("war_hex", raw, f.add(f.const(48), f.read(raw, 16)), f.const(64))
    f.branch(f.compare("eq", valid, f.const(1)), "salt", [raw], "result_invalid")
    raw, = f.block("salt", ["readbuf"])
    f.branch(f.compare("eq", f.read(raw, 32), f.const(64)), "salt_hex", [raw], "salt_invalid")
    raw, = f.block("salt_hex", ["readbuf"])
    at = f.add(f.add(f.const(48), f.read(raw, 16)), f.read(raw, 24))
    valid = f.call("war_hex", raw, at, f.const(64))
    f.branch(f.compare("eq", valid, f.const(1)), "history", [raw], "salt_invalid")
    raw, = f.block("history", ["readbuf"])
    f.branch(f.compare("le", f.read(raw, 40), f.const(LIMIT)), "empty", [raw], "history_large")
    raw, = f.block("empty", ["readbuf"])
    f.branch(f.compare("eq", f.read(raw, 40), f.const(0)), "accepted", [], "final_lf", [raw])
    raw, = f.block("final_lf", ["readbuf"])
    last = f.byte(raw, f.sub(f.length(raw), f.const(1)))
    f.branch(f.compare("eq", last, f.const(10, "u8")), "history_utf8", [raw], "incomplete")
    raw, = f.block("history_utf8", ["readbuf"])
    size = f.read(raw, 40)
    valid = f.call("value_utf8", raw, f.sub(f.length(raw), size), size)
    f.branch(f.compare("eq", valid, f.const(1)), "accepted", [], "invalid_utf8")
    f.returns([("accepted", 0), ("worker_invalid", 1), ("result_invalid", 2),
               ("salt_invalid", 3), ("history_large", 4), ("incomplete", 5),
               ("invalid_utf8", 6), ("bad", 100)])
    f.finish()

    f = Function(p, "war_hex", ["readbuf", "u64", "u64"])
    raw, at, length = f.input
    f.jump("loop", raw, at, length, f.const(0))
    raw, at, length, i = f.block("loop", ["readbuf"] + ["u64"] * 3)
    f.branch(f.compare("eq", i, length), "yes", [], "byte", [raw, at, length, i])
    raw, at, length, i = f.block("byte", ["readbuf"] + ["u64"] * 3)
    byte = f.cast(f.byte(raw, f.add(at, i)), "u64")
    valid = f.const(False, "bool")
    for first, last in ((48, 57), (65, 70), (97, 102)):
        interval = f.both(f.compare("ge", byte, f.const(first)), f.compare("le", byte, f.const(last)))
        valid = f.op("bool", "bool.or", valid, interval)
    f.branch(valid, "loop", [raw, at, length, f.add(i, f.const(1))], "no")
    f.returns([("yes", 1), ("no", 0)])
    f.finish()

    f = Function(p, "war_equal", ["readbuf", "u64", "readbuf", "u64", "u64"])
    first, first_at, second, second_at, length = f.input
    f.jump("loop", first, first_at, second, second_at, length, f.const(0))
    equal_types = ["readbuf", "u64", "readbuf", "u64", "u64", "u64"]
    first, first_at, second, second_at, length, i = f.block("loop", equal_types)
    f.branch(f.compare("eq", i, length), "yes", [], "byte", [first, first_at, second, second_at, length, i])
    first, first_at, second, second_at, length, i = f.block("byte", equal_types)
    same = f.compare("eq", f.byte(first, f.add(first_at, i)), f.byte(second, f.add(second_at, i)))
    f.branch(same, "loop", [first, first_at, second, second_at, length, f.add(i, f.const(1))], "no")
    f.returns([("yes", 1), ("no", 0)])
    f.finish()

    f = Function(p, "war_scan", ["readbuf", "mutbuf"], alloc=True)
    raw, state = f.input
    f.put(state, 0, f.const(int.from_bytes(DECISION, "little")))
    f.jump("loop", raw, state, f.sub(f.length(raw), f.read(raw, 40)))
    raw, state, at = f.block("loop", ["readbuf", "mutbuf", "u64"])
    f.branch(f.compare("eq", at, f.length(raw)), "done", [], "line", [raw, state, at])
    raw, state, at = f.block("line", ["readbuf", "mutbuf", "u64"])
    end = f.call("war_line_end", raw, at)
    status = f.call("war_row_span", raw, state, at, end)
    f.branch(f.compare("eq", status, f.const(0)), "loop", [raw, state, f.add(end, f.const(1))],
             "refused", [status])
    status, = f.block("refused", ["u64"])
    f.ret(status)
    f.returns([("done", 0)])
    f.finish()

    f = Function(p, "war_line_end", ["readbuf", "u64"])
    raw, at = f.input
    f.jump("loop", raw, at)
    raw, at = f.block("loop", ["readbuf", "u64"])
    f.branch(f.compare("eq", f.byte(raw, at), f.const(10, "u8")), "done", [at],
             "loop", [raw, f.add(at, f.const(1))])
    at, = f.block("done", ["u64"])
    f.ret(at)
    f.finish()

    f = Function(p, "war_row_span", ["readbuf", "mutbuf", "u64", "u64"], alloc=True)
    raw, state, start, end = f.input
    f.branch(f.compare("gt", end, start), "cr", [raw, state, start, end], "empty")
    raw, state, start, end = f.block("cr", ["readbuf", "mutbuf", "u64", "u64"])
    cr = f.compare("eq", f.byte(raw, f.sub(end, f.const(1))), f.const(13, "u8"))
    length = f.sub(f.sub(end, start), f.select(cr, f.const(1), f.const(0)))
    f.branch(f.compare("gt", length, f.const(0)), "allocate", [raw, state, start, length], "empty")
    raw, state, start, length = f.block("allocate", ["readbuf", "mutbuf", "u64", "u64"])
    owner, got = f.allocate(length)
    f.branch(got, "copy", [raw, state, start, length, owner], "failed", [owner])
    raw, state, start, length, owner = f.block("copy", ["readbuf", "mutbuf", "u64", "u64", "buffer"])
    target = f.borrow(owner, True)
    f.copy(target, raw, f.const(0), start, length)
    f.end(target)
    line = f.borrow(owner)
    status = f.call("war_row", raw, line, state)
    f.end(line)
    f.drop(owner)
    f.ret(status)
    owner, = f.block("failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104))
    f.returns([("empty", 7)])
    f.finish()

    f = Function(p, "war_row", ["readbuf", "readbuf", "mutbuf"], alloc=True)
    raw, line, state = f.input
    owned, got = f.allocate(f.add(f.length(line), f.const(1024)))
    f.branch(got, "workspace", [raw, line, state, owned], "first_failed", [owned])
    raw, line, state, owned = f.block("workspace", ["readbuf", "readbuf", "mutbuf", "buffer"])
    size = f.length(line)
    work_owner, got = f.allocate(f.select(f.compare("ge", size, f.const(1229)), size, f.const(1229)))
    f.branch(got, "decode", [raw, line, state, owned, work_owner], "second_failed", [owned, work_owner])
    raw, line, state, owned, work_owner = f.block("decode", ["readbuf", "readbuf", "mutbuf", "buffer", "buffer"])
    decoded, work = f.borrow(owned, True), f.borrow(work_owner, True)
    status = f.call("war_decode", line, decoded, work, kind="u32")
    f.end(decoded, work)
    f.branch(f.compare("eq", status, f.const(0, "u32")), "record", [raw, state, owned, work_owner],
             "decode_failed", [owned, work_owner, status])
    raw, state, owned, work_owner = f.block("record", ["readbuf", "mutbuf", "buffer", "buffer"])
    record, work = f.borrow(owned), f.borrow(work_owner, True)
    status = f.call("war_record", raw, record, state, work)
    f.end(record, work)
    f.jump("cleanup", owned, work_owner, status)
    owned, work_owner, code = f.block("decode_failed", ["buffer", "buffer", "u32"])
    status = f.select(f.compare("lt", code, f.const(100, "u32")), f.const(8), f.const(105))
    f.jump("cleanup", owned, work_owner, status)
    owned, work_owner, status = f.block("cleanup", ["buffer", "buffer", "u64"])
    f.drop(work_owner, owned)
    f.ret(status)
    owned, = f.block("first_failed", ["buffer"])
    f.drop(owned)
    f.ret(f.const(104))
    owned, work_owner = f.block("second_failed", ["buffer", "buffer"])
    f.drop(work_owner, owned)
    f.ret(f.const(104))
    f.finish()

    record_types = ["readbuf", "readbuf", "mutbuf", "mutbuf"]
    f = Function(p, "war_record", record_types, alloc=True)
    raw, record, state, work = f.input
    f.branch(f.compare("eq", f.read(record, 112), f.read(raw, 8)), "worker", [raw, record, state, work], "unrelated")
    for label, index, following in (("worker", 0, "result"), ("result", 2, "commit_cmd")):
        raw, record, state, work = f.block(label, record_types)
        length = f.read(raw, 16 if index == 0 else 24)
        f.branch(f.compare("eq", field_len(f, record, f.const(index)), length), label + "_bytes",
                 [raw, record, state, work], "identity")
        raw, record, state, work = f.block(label + "_bytes", record_types)
        length = f.read(raw, 16 if index == 0 else 24)
        at = f.const(48) if index == 0 else f.add(f.const(48), f.read(raw, 16))
        same = f.call("war_equal", raw, at, record, field_at(f, record, f.const(index)), length)
        f.branch(f.compare("eq", same, f.const(1)), following, [raw, record, state, work], "identity")
    for label, kind, following in (("commit_cmd", 1, "reveal_cmd"), ("reveal_cmd", 2, "nonce")):
        raw, record, state, work = f.block(label, record_types)
        status = f.call("war_check_template", raw, record, work, f.const(kind))
        f.branch(f.compare("eq", status, f.const(0)), following, [raw, record, state, work], "refused", [status])
    raw, record, state, work = f.block("nonce", record_types)
    good = f.both(f.compare("eq", f.read(record, 40), f.const(1)),
                  f.compare("eq", f.read(record, 48), f.read(raw, 8)))
    f.branch(good, "salt_length", [raw, record, state, work], "tampered")
    raw, record, state, work = f.block("salt_length", record_types)
    f.branch(f.compare("eq", field_len(f, record, f.const(3)), f.const(64)), "salt_hex",
             [raw, record, state, work], "tampered")
    raw, record, state, work = f.block("salt_hex", record_types)
    valid = f.call("war_hex", record, field_at(f, record, f.const(3)), f.const(64))
    f.branch(f.compare("eq", valid, f.const(1)), "commitment", [raw, record, state, work], "tampered")
    raw, record, state, work = f.block("commitment", record_types)
    status = f.call("war_check_commitment", raw, record, work)
    f.branch(f.compare("eq", status, f.const(0)), "retain", [record, state], "refused", [status])
    record, state = f.block("retain", ["readbuf", "mutbuf"])
    f.ret(f.call("war_retain", record, state))
    status, = f.block("refused", ["u64"])
    f.ret(status)
    f.returns([("unrelated", 0), ("identity", 9), ("tampered", 10)])
    f.finish()

    f = Function(p, "war_template_frame", ["readbuf", "readbuf", "mutbuf", "u64"])
    raw, record, target, kind = f.input
    commit = f.compare("eq", kind, f.const(1))
    first_at = f.select(commit, f.const(48), f.add(f.const(48), f.read(raw, 16)))
    first_len = f.select(commit, f.read(raw, 16), f.read(raw, 24))
    second = f.select(commit, f.const(1), f.const(3))
    second_at, second_len = field_at(f, record, second), field_len(f, record, second)
    for offset, word in ((0, f.const(int.from_bytes(b"WFTMPL01", "little"))), (8, kind),
                         (16, f.read(raw, 8)), (24, f.select(commit, f.read(raw, 8), f.const(0))),
                         (32, first_len), (40, second_len)):
        f.put(target, offset, word)
    f.copy(target, raw, f.const(48), first_at, first_len)
    f.copy(target, record, f.add(f.const(48), first_len), second_at, second_len)
    f.ret(f.const(0))
    f.finish()

    f = Function(p, "war_check_template", ["readbuf", "readbuf", "mutbuf", "u64"], alloc=True)
    raw, record, work, kind = f.input
    commit = f.compare("eq", kind, f.const(1))
    first_len = f.select(commit, f.read(raw, 16), f.read(raw, 24))
    second_len = field_len(f, record, f.select(commit, f.const(1), f.const(3)))
    owner, got = f.allocate(f.add(f.add(f.const(48), first_len), second_len))
    frame_types = ["readbuf", "readbuf", "mutbuf", "u64", "buffer"]
    f.branch(got, "output", [raw, record, work, kind, owner], "first_failed", [owner])
    raw, record, work, kind, owner = f.block("output", frame_types)
    command = f.select(f.compare("eq", kind, f.const(1)), f.const(4), f.const(5))
    out_owner, got = f.allocate(f.add(f.const(8), field_len(f, record, command)))
    f.branch(got, "run", [raw, record, work, kind, owner, out_owner], "second_failed", [owner, out_owner])
    raw, record, work, kind, owner, out_owner = f.block("run", frame_types + ["buffer"])
    target = f.borrow(owner, True)
    f.call("war_template_frame", raw, record, target, kind)
    f.end(target)
    source, output = f.borrow(owner), f.borrow(out_owner, True)
    status = f.call("war_template", source, output, work, kind="u32")
    f.end(source, output)
    f.branch(f.compare("eq", status, f.const(0, "u32")), "compare", [record, kind, owner, out_owner],
             "emission_failed", [owner, out_owner, status])
    record, kind, owner, out_owner = f.block("compare", ["readbuf", "u64", "buffer", "buffer"])
    output = f.borrow(out_owner)
    command = f.select(f.compare("eq", kind, f.const(1)), f.const(4), f.const(5))
    size = field_len(f, record, command)
    length_matches = f.compare("eq", f.read(output, 0), size)
    same = f.call("war_equal", output, f.const(8), record, field_at(f, record, command), size)
    good = f.both(length_matches, f.compare("eq", same, f.const(1)))
    f.end(output)
    f.jump("cleanup", owner, out_owner, f.select(good, f.const(0), f.const(10)))
    owner, out_owner, status = f.block("emission_failed", ["buffer", "buffer", "u32"])
    code = f.select(f.compare("eq", status, f.const(102, "u32")), f.const(10), f.const(105))
    f.jump("cleanup", owner, out_owner, code)
    owner, out_owner, status = f.block("cleanup", ["buffer", "buffer", "u64"])
    f.drop(out_owner, owner)
    f.ret(status)
    owner, = f.block("first_failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104))
    owner, out_owner = f.block("second_failed", ["buffer", "buffer"])
    f.drop(out_owner, owner)
    f.ret(f.const(104))
    f.finish()

    f = Function(p, "war_check_commitment", ["readbuf", "readbuf", "mutbuf"], alloc=True)
    raw, record, work = f.input
    owner, got = f.allocate(f.add(f.const(168), f.read(raw, 16)))
    f.branch(got, "output", [raw, record, work, owner], "first_failed", [owner])
    raw, record, work, owner = f.block("output", ["readbuf", "readbuf", "mutbuf", "buffer"])
    out_owner, got = f.allocate(f.const(64))
    f.branch(got, "run", [raw, record, work, owner, out_owner], "second_failed", [owner, out_owner])
    raw, record, work, owner, out_owner = f.block("run", ["readbuf", "readbuf", "mutbuf", "buffer", "buffer"])
    target = f.borrow(owner, True)
    for offset, value in ((0, f.const(int.from_bytes(b"WCMTH001", "little"))), (8, f.read(raw, 8)),
                          (16, f.const(64)), (24, f.const(64)), (32, f.read(raw, 16))):
        f.put(target, offset, value)
    f.copy(target, raw, f.const(40), f.add(f.const(48), f.read(raw, 16)), f.const(64))
    f.copy(target, record, f.const(104), field_at(f, record, f.const(3)), f.const(64))
    f.copy(target, raw, f.const(168), f.const(48), f.read(raw, 16))
    f.end(target)
    source, output = f.borrow(owner), f.borrow(out_owner, True)
    status = f.call("war_commitment", source, output, work, kind="u32")
    f.end(source, output)
    f.branch(f.compare("eq", status, f.const(0, "u32")), "length", [record, owner, out_owner],
             "cleanup", [owner, out_owner, f.const(105)])
    record, owner, out_owner = f.block("length", ["readbuf", "buffer", "buffer"])
    f.branch(f.compare("eq", field_len(f, record, f.const(1)), f.const(64)), "compare",
             [record, owner, out_owner], "cleanup", [owner, out_owner, f.const(10)])
    record, owner, out_owner = f.block("compare", ["readbuf", "buffer", "buffer"])
    output = f.borrow(out_owner)
    same = f.call("war_equal", output, f.const(0), record, field_at(f, record, f.const(1)), f.const(64))
    f.end(output)
    f.jump("cleanup", owner, out_owner, f.select(f.compare("eq", same, f.const(1)), f.const(0), f.const(10)))
    owner, out_owner, status = f.block("cleanup", ["buffer", "buffer", "u64"])
    f.drop(out_owner, owner)
    f.ret(status)
    owner, = f.block("first_failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104))
    owner, out_owner = f.block("second_failed", ["buffer", "buffer"])
    f.drop(out_owner, owner)
    f.ret(f.const(104))
    f.finish()

    f = Function(p, "war_retain", ["readbuf", "mutbuf"])
    record, state = f.input
    present = f.call("tr_get", state, f.const(8))
    f.branch(f.compare("eq", present, f.const(0)), "first", [record, state], "duplicate", [record, state])
    record, state = f.block("first", ["readbuf", "mutbuf"])
    f.copy(state, record, f.const(16), field_at(f, record, f.const(3)), f.const(64))
    f.copy(state, record, f.const(80), field_at(f, record, f.const(1)), f.const(64))
    f.put(state, 8, f.const(1))
    f.ret(f.const(0))
    record, state = f.block("duplicate", ["readbuf", "mutbuf"])
    prior = f.borrow(state)
    salt = f.call("war_equal", record, field_at(f, record, f.const(3)), prior, f.const(16), f.const(64))
    commitment = f.call("war_equal", record, field_at(f, record, f.const(1)), prior, f.const(80), f.const(64))
    same = f.both(f.compare("eq", salt, f.const(1)), f.compare("eq", commitment, f.const(1)))
    f.end(prior)
    f.ret(f.select(same, f.const(0), f.const(11)))
    f.finish()

    p.extend(generation_aliases(root))
    return "\n".join(p) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    generated = generate()
    if arguments.check:
        if SOURCE.read_text() != generated:
            raise SystemExit("Automatic submission replay HIA differs from its authoring generator")
    else:
        SOURCE.write_text(generated)


if __name__ == "__main__":
    main()
