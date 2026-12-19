"""Author the automatic new-record value branch as genuine HIA.

Time acquisition and filesystem custody belong to the shared owner. This
component takes the already acquired full u128 timestamp and binds the
commitment prepared before that clock call. No business logic runs in Python.
"""
from hashlib import sha256
from pathlib import Path
import argparse
import re

from hia.tools.generate_worker_automatic_submission_replay import Function

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/worker_agent/automatic_submission_record.hepta"
TAG, LIMIT, MAX = b"WANSUB01", 64 << 20, (1 << 64) - 1
ALIASES = (
    ("src/worker_agent/workflow_templates.hepta", "wan_template_entry",
     "b7e5812609637b76323100fb08d9ef509979ef60fbb1cb377f0de68b2090920d"),
    ("src/worker_agent/commitment_hash.hepta", "wan_commitment_entry",
     "6bb93a6a68d7d63dcff0c49f49a8d2faaa135cb999e6cc6502946c3bf333feda"),
    ("src/worker_agent/journal_log_record_encode.hepta", "wan_encode_entry",
     "1009c472273fd8390e4105f9ea3177c857d5969e73eb0f3ad1deca3dba253aa7"),
)


def aliases(root=ROOT):
    result = []
    for path, name, expected in ALIASES:
        raw = (root / path).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError("Exact HIA dependency changed: " + path)
        entries = re.findall(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", raw)
        if len(entries) != 1 or raw.count(b"\nfn f0(") != 1:
            raise ValueError("Ambiguous original HIA entry: " + path)
        result.append(entries[0].replace(b"fn f0(", b"fn " + name.encode() + b"(", 1).decode().rstrip())
    return result


def generate(root=ROOT):
    p = ["hia-asm.v1 hepta.hia.program.v8 trnm_worker_automatic_submission_record_v1"]
    f = Function(p, "f0", ["readbuf", "mutbuf", "mutbuf"], "u32", alloc=True)
    raw, out, unused = f.input
    status = f.call("wan_admit", raw)
    f.branch(f.compare("eq", status, f.const(0)), "workspace", [raw, out], "refused", [status])
    raw, out = f.block("workspace", ["readbuf", "mutbuf"])
    owner, got = f.allocate(f.const(1229))
    f.branch(got, "binding", [raw, out, owner], "allocation_failed", [owner])
    raw, out, owner = f.block("binding", ["readbuf", "mutbuf", "buffer"])
    work = f.borrow(owner, True)
    status = f.call("wan_bind", raw, work)
    f.end(work)
    f.branch(f.compare("eq", status, f.const(0)), "construct", [raw, out, owner], "cleanup", [owner, status])
    raw, out, owner = f.block("construct", ["readbuf", "mutbuf", "buffer"])
    work = f.borrow(owner, True)
    status = f.call("wan_with_commit", raw, out, work)
    f.end(work)
    f.jump("cleanup", owner, status)
    owner, status = f.block("cleanup", ["buffer", "u64"])
    f.drop(owner)
    f.ret(f.cast(status, "u32"))
    owner, = f.block("allocation_failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104, "u32"))
    status, = f.block("refused", ["u64"])
    f.ret(f.cast(status, "u32"))
    f.finish()

    # Transport proves the Rust &str assumptions before the exact ordered
    # argument guards. The prepared commitment is checked after those guards.
    f = Function(p, "wan_admit", ["readbuf"])
    raw, = f.input
    f.branch(f.compare("ge", f.length(raw), f.const(128)), "tag", [raw])
    raw, = f.block("tag", ["readbuf"])
    f.branch(f.compare("eq", f.read(raw, 0), f.const(int.from_bytes(TAG, "little"))), "worker_extent", [raw])
    for label, offset, following, earlier in (
            ("worker_extent", 40, "result_extent", ()),
            ("result_extent", 48, "salt_extent", (40,)),
            ("salt_extent", 56, "utf8", (40, 48))):
        raw, = f.block(label, ["readbuf"])
        remaining = f.sub(f.length(raw), f.const(128))
        for previous in earlier:
            remaining = f.sub(remaining, f.read(raw, previous))
        f.branch(f.compare("eq" if offset == 56 else "le", f.read(raw, offset), remaining), following, [raw])
    raw, = f.block("utf8", ["readbuf"])
    at, good = f.const(128), f.const(True, "bool")
    for offset in (40, 48, 56):
        size = f.read(raw, offset)
        valid = f.call("value_utf8", raw, at, size)
        good = f.both(good, f.compare("eq", valid, f.const(1)))
        at = f.add(at, size)
    f.branch(good, "worker", [raw])
    raw, = f.block("worker", ["readbuf"])
    size = f.read(raw, 40)
    valid = f.both(f.compare("gt", size, f.const(0)), f.compare("le", size, f.const(4096)))
    f.branch(valid, "result", [raw], "worker_invalid")
    for label, offset, following, code in (("result", 48, "salt", 2), ("salt", 56, "accepted", 3)):
        raw, = f.block(label, ["readbuf"])
        f.branch(f.compare("eq", f.read(raw, offset), f.const(64)), label + "_hex", [raw], label + "_invalid")
        raw, = f.block(label + "_hex", ["readbuf"])
        at = f.add(f.const(128), f.read(raw, 40))
        if label == "salt":
            at = f.add(at, f.const(64))
        valid = f.call("war_hex", raw, at, f.const(64))
        f.branch(f.compare("eq", valid, f.const(1)), following, [raw] if following != "accepted" else [], label + "_invalid")
    f.returns([("accepted", 0), ("worker_invalid", 1), ("result_invalid", 2), ("salt_invalid", 3), ("bad", 100)])
    f.finish()

    f = Function(p, "wan_bind", ["readbuf", "mutbuf"], alloc=True)
    raw, work = f.input
    owned, got = f.allocate(f.add(f.const(168), f.read(raw, 40)))
    f.branch(got, "output", [raw, work, owned], "first_failed", [owned])
    raw, work, owned = f.block("output", ["readbuf", "mutbuf", "buffer"])
    output_owner, got = f.allocate(f.const(64))
    f.branch(got, "frame", [raw, work, owned, output_owner], "second_failed", [owned, output_owner])
    raw, work, owned, output_owner = f.block("frame", ["readbuf", "mutbuf", "buffer", "buffer"])
    target = f.borrow(owned, True)
    for offset, value in ((0, f.const(int.from_bytes(b"WCMTH001", "little"))), (8, f.read(raw, 8)),
                          (16, f.const(64)), (24, f.const(64)), (32, f.read(raw, 40))):
        f.put(target, offset, value)
    f.copy(target, raw, f.const(40), f.add(f.const(128), f.read(raw, 40)), f.const(128))
    f.copy(target, raw, f.const(168), f.const(128), f.read(raw, 40))
    f.end(target)
    source, output = f.borrow(owned), f.borrow(output_owner, True)
    status = f.call("wan_commitment_entry", source, output, work, kind="u32")
    f.end(source, output)
    f.branch(f.compare("eq", status, f.const(0, "u32")), "compare", [raw, owned, output_owner],
             "cleanup", [owned, output_owner, f.const(105)])
    raw, owned, output_owner = f.block("compare", ["readbuf", "buffer", "buffer"])
    output = f.borrow(output_owner)
    same = f.call("war_equal", raw, f.const(64), output, f.const(0), f.const(64))
    f.end(output)
    f.jump("cleanup", owned, output_owner, f.select(f.compare("eq", same, f.const(1)), f.const(0), f.const(5)))
    owned, output_owner, status = f.block("cleanup", ["buffer", "buffer", "u64"])
    f.drop(output_owner, owned)
    f.ret(status)
    owned, = f.block("first_failed", ["buffer"])
    f.drop(owned)
    f.ret(f.const(104))
    owned, output_owner = f.block("second_failed", ["buffer", "buffer"])
    f.drop(output_owner, owned)
    f.ret(f.const(104))
    f.finish()

    # These sizes use the unchanged template's measure helpers and the two
    # already admitted 64-byte ASCII hex fields. Their source bounds prove all
    # sums finite; checked addition remains explicit.
    f = Function(p, "wan_template_size", ["readbuf", "u64"])
    raw, kind = f.input
    digits = f.call("wft_decimal_size", f.read(raw, 8))
    f.branch(f.compare("eq", kind, f.const(1)), "commit", [raw, digits], "reveal", [digits])
    raw, digits = f.block("commit", ["readbuf", "u64"])
    token = f.call("wft_token_size", raw, f.const(128), f.read(raw, 40))
    total = f.call("wft_checked_add", f.const(102), digits)
    total = f.call("wft_checked_add", total, digits)
    f.ret(f.call("wft_checked_add", total, token))
    digits, = f.block("reveal", ["u64"])
    f.ret(f.call("wft_checked_add", f.const(165), digits))
    f.finish()

    f = Function(p, "wan_template", ["readbuf", "mutbuf", "mutbuf", "u64"], alloc=True)
    raw, out, work, kind = f.input
    commit = f.compare("eq", kind, f.const(1))
    first_len = f.select(commit, f.read(raw, 40), f.const(64))
    owner, got = f.allocate(f.add(f.const(112), first_len))
    types = ["readbuf", "mutbuf", "mutbuf", "u64", "buffer"]
    f.branch(got, "frame", [raw, out, work, kind, owner], "failed", [owner])
    raw, out, work, kind, owner = f.block("frame", types)
    commit = f.compare("eq", kind, f.const(1))
    first_len = f.select(commit, f.read(raw, 40), f.const(64))
    first_at = f.select(commit, f.const(128), f.add(f.const(128), f.read(raw, 40)))
    second_at = f.select(commit, f.const(64), f.add(f.const(192), f.read(raw, 40)))
    target = f.borrow(owner, True)
    for offset, value in ((0, f.const(int.from_bytes(b"WFTMPL01", "little"))), (8, kind),
                          (16, f.read(raw, 8)), (24, f.select(commit, f.read(raw, 8), f.const(0))),
                          (32, first_len), (40, f.const(64))):
        f.put(target, offset, value)
    f.copy(target, raw, f.const(48), first_at, first_len)
    f.copy(target, raw, f.add(f.const(48), first_len), second_at, f.const(64))
    f.end(target)
    source = f.borrow(owner)
    status = f.call("wan_template_entry", source, out, work, kind="u32")
    f.end(source)
    f.drop(owner)
    f.ret(f.select(f.compare("eq", status, f.const(0, "u32")), f.const(0), f.const(105)))
    owner, = f.block("failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104))
    f.finish()

    for name, kind in (("wan_with_commit", 1), ("wan_with_reveal", 2)):
        params = ["readbuf"] + (["readbuf"] if kind == 2 else []) + ["mutbuf", "mutbuf"]
        f = Function(p, name, params, alloc=True)
        args = list(f.input)
        raw, out, work = args[0], args[-2], args[-1]
        size = f.call("wan_template_size", raw, f.const(kind))
        f.branch(f.compare("ne", size, f.const(MAX)), "allocate", args + [size], "internal")
        *args, size = f.block("allocate", params + ["u64"])
        owner, got = f.allocate(size)
        f.branch(got, "template", args + [owner], "failed", [owner])
        *args, owner = f.block("template", params + ["buffer"])
        raw, out, work = args[0], args[-2], args[-1]
        target = f.borrow(owner, True)
        status = f.call("wan_template", raw, target, work, f.const(kind))
        f.end(target)
        f.branch(f.compare("eq", status, f.const(0)), "next", args + [owner], "cleanup", [owner, status])
        *args, owner = f.block("next", params + ["buffer"])
        raw, out, work = args[0], args[-2], args[-1]
        command = f.borrow(owner)
        if kind == 1:
            status = f.call("wan_with_reveal", raw, command, out, work)
        else:
            status = f.call("wan_record", raw, args[1], command, out, work)
        f.end(command)
        f.jump("cleanup", owner, status)
        owner, status = f.block("cleanup", ["buffer", "u64"])
        f.drop(owner)
        f.ret(status)
        owner, = f.block("failed", ["buffer"])
        f.drop(owner)
        f.ret(f.const(104))
        f.returns([("internal", 105)])
        f.finish()

    types = ["readbuf", "readbuf", "readbuf", "mutbuf", "mutbuf"]
    f = Function(p, "wan_record", types, alloc=True)
    raw, commit, reveal, out, work = f.input
    total = f.call("wft_checked_add", f.const(448), f.read(raw, 40))
    total = f.call("wft_checked_add", total, f.read(commit, 0))
    total = f.call("wft_checked_add", total, f.read(reveal, 0))
    f.branch(f.compare("ne", total, f.const(MAX)), "allocate", [raw, commit, reveal, out, work, total], "internal")
    raw, commit, reveal, out, work, total = f.block("allocate", types + ["u64"])
    owner, got = f.allocate(total)
    f.branch(got, "construct", [raw, commit, reveal, out, work, owner], "failed", [owner])
    raw, commit, reveal, out, work, owner = f.block("construct", types + ["buffer"])
    target = f.borrow(owner, True)
    total = f.length(target)
    for offset, value in ((0, f.const(int.from_bytes(b"WJLOGR01", "little"))), (8, total), (16, f.const(3)),
                          (40, f.const(1)), (48, f.read(raw, 8)), (96, f.read(raw, 16)),
                          (104, f.read(raw, 24)), (112, f.read(raw, 8)), (120, f.const(63)),
                          (224, f.sub(total, f.const(256)))):
        f.put(target, offset, value)
    # buffer.try_new produces zeroed storage; all unused DTO words stay zero.
    cursor = f.const(0)
    for slot, source, at, size in ((0, raw, f.const(128), f.read(raw, 40)),
                                   (1, raw, f.const(64), f.const(64)),
                                   (2, raw, f.add(f.const(128), f.read(raw, 40)), f.const(64)),
                                   (3, raw, f.add(f.const(192), f.read(raw, 40)), f.const(64)),
                                   (4, commit, f.const(8), f.read(commit, 0)),
                                   (5, reveal, f.const(8), f.read(reveal, 0))):
        f.put(target, 128 + 16 * slot, cursor)
        f.put(target, 136 + 16 * slot, size)
        f.copy(target, source, f.add(f.const(256), cursor), at, size)
        cursor = f.add(cursor, size)
    f.end(target)
    record = f.borrow(owner)
    status = f.call("wan_encoded", raw, record, out, work)
    f.end(record)
    f.drop(owner)
    f.ret(status)
    owner, = f.block("failed", ["buffer"])
    f.drop(owner)
    f.ret(f.const(104))
    f.returns([("internal", 105)])
    f.finish()

    # Serialize completely before the original late checked capacity guard.
    # The caller output is only touched after every ordinary refusal is ruled out.
    types = ["readbuf", "readbuf", "mutbuf", "mutbuf"]
    f = Function(p, "wan_encoded", types, alloc=True)
    raw, record, out, work = f.input
    probe_owner, got = f.allocate(f.const(1))
    f.branch(got, "measure", [raw, record, out, work, probe_owner], "first_failed", [probe_owner])
    raw, record, out, work, probe_owner = f.block("measure", types + ["buffer"])
    probe = f.borrow(probe_owner, True)
    status = f.call("wan_encode_entry", record, probe, work, kind="u32")
    size = f.call("ja_mget", work, f.const(0))
    f.end(probe)
    f.drop(probe_owner)
    f.branch(f.compare("eq", status, f.const(101, "u32")), "allocate", [raw, record, out, work, size], "internal")
    raw, record, out, work, size = f.block("allocate", types + ["u64"])
    owner, got = f.allocate(size)
    f.branch(got, "emit", [raw, record, out, work, owner], "second_failed", [owner])
    raw, record, out, work, owner = f.block("emit", types + ["buffer"])
    target = f.borrow(owner, True)
    status = f.call("wan_encode_entry", record, target, work, kind="u32")
    f.end(target)
    f.branch(f.compare("eq", status, f.const(0, "u32")), "journal_capacity", [raw, out, owner],
             "cleanup", [owner, f.const(105)])
    raw, out, owner = f.block("journal_capacity", ["readbuf", "mutbuf", "buffer"])
    encoded = f.borrow(owner)
    status = f.call("wan_capacity", f.read(raw, 32), f.read(encoded, 8))
    f.end(encoded)
    f.branch(f.compare("eq", status, f.const(0)), "output_capacity", [out, owner], "cleanup", [owner, status])
    out, owner = f.block("output_capacity", ["mutbuf", "buffer"])
    encoded = f.borrow(owner)
    size = f.length(encoded)
    f.end(encoded)
    f.branch(f.compare("ge", f.length(out), size), "publish", [out, owner], "cleanup", [owner, f.const(102)])
    out, owner = f.block("publish", ["mutbuf", "buffer"])
    encoded = f.borrow(owner)
    f.copy(out, encoded, f.const(0), f.const(0), f.length(encoded))
    f.end(encoded)
    f.jump("cleanup", owner, f.const(0))
    owner, status = f.block("cleanup", ["buffer", "u64"])
    f.drop(owner)
    f.ret(status)
    for label in ("first_failed", "second_failed"):
        owner, = f.block(label, ["buffer"])
        f.drop(owner)
        f.ret(f.const(104))
    f.returns([("internal", 105)])
    f.finish()

    f = Function(p, "wan_capacity", ["u64", "u64"])
    initial, encoded = f.input
    f.branch(f.compare("lt", encoded, f.const(MAX)), "increment", [initial, encoded], "full")
    initial, encoded = f.block("increment", ["u64", "u64"])
    additional = f.add(encoded, f.const(1))
    f.branch(f.compare("le", initial, f.sub(f.const(MAX), additional)), "total", [initial, additional], "full")
    initial, additional = f.block("total", ["u64", "u64"])
    f.ret(f.select(f.compare("le", f.add(initial, additional), f.const(LIMIT)), f.const(0), f.const(4)))
    f.returns([("full", 4)])
    f.finish()
    p.extend(aliases(root))
    return "\n".join(p) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = generate()
    if args.check:
        if SOURCE.read_text() != result:
            raise SystemExit("Automatic new-record HIA differs from its generator")
    else:
        SOURCE.write_text(result)


if __name__ == "__main__":
    main()
