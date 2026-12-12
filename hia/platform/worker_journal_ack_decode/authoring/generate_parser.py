"""Author genuine HIA for the complete original AckRecord derived visitor.

Only HIA operations execute product parsing. Python generates source and
source-bound build inputs; it is absent from the product runtime.
"""
from pathlib import Path
import argparse
import json
from hia.platform.worker_journal_next_task.authoring.generate_state_parser import (
    Fn, FIELDS as COMMON_FIELDS,
)
ROOT = Path(__file__).resolve().parents[4]
TARGET = ROOT / "hia/src/worker_agent/journal_ack_record_decode.hepta"
U64 = (1 << 64)-1
HEADER = 256
PRIVATE = 1024
FIELDS = {**COMMON_FIELDS, **{name: 512+8*i for i, name in enumerate((
    "ack_seen", "ack_field", "ack_seq_index", "ack_u128_lo", "ack_u128_hi",
    "ack_u128_overflow", "ack_ts_lo", "ack_ts_hi", "ack_task", "ack_arena",
    "ack_strings", "ack_error_field", "ack_error_length", "ack_status_at",
    "ack_status_len", "ack_commit_at", "ack_commit_len", "ack_reveal_at",
    "ack_reveal_len", "ack_reason_at", "ack_reason_len", "ack_run_at",
    "ack_run_len",
))}}
NAMES = ("ts_unix_ms", "task_id", "status", "commit_tx_hash",
         "reveal_tx_hash", "reason_code", "run_id")
SOURCE = []


class A(Fn):
    def get(self, field):
        return self.call("sp_get", self.v("ctx"), self.c(FIELDS[field]))

    def put(self, field, value):
        return self.call("sp_put", self.v("ctx"), self.c(FIELDS[field]), self.arg(value))

    def finish(self):
        self.lines.append("end\n")
        SOURCE.append("\n".join(self.lines))


def entry_and_result():
    f = A("f0", "u32")
    length = f.length()
    capacity = f.both(f.cmp("le", length, U64-PRIVATE),
                      f.cmp("ge", f.length("ctx"), f.add(length, PRIVATE)))
    capacity = f.both(capacity, f.cmp("ge", f.length("scratch"), length))
    f.branch(capacity, "initialize", "short")
    f.block("short"); f.ret(100)
    f.block("initialize"); f.jump("zero", f.c(0))
    f.block("zero", "at")
    f.branch(f.eq(f.v("at"), PRIVATE), "parse", "zero_byte", no_args=(f.v("at"),))
    f.block("zero_byte", "at")
    f.store("ctx", f.v("at"), f.c(0)); f.jump("zero", f.add(f.v("at"), 1))
    f.block("parse")
    f.put("ack_error_field", U64)
    code = f.callp("ak_record")
    f.callp("ak_result")
    f.ret(code); f.finish()

    f = A("ak_result")
    for offset in range(0, HEADER, 8):
        f.output(offset, 0)
    f.output(0, int.from_bytes(b"WJACKR01", "little"))
    f.output(8, HEADER); f.output(80, U64)
    f.branch(f.eq(f.get("code"), 0), "success", "failure")
    f.block("success")
    length = f.get("ack_arena")
    f.output(8, f.add(length, HEADER))
    for offset, field in ((96, "ack_ts_lo"), (104, "ack_ts_hi"), (112, "ack_task"),
                           (120, "ack_strings"), (208, "ack_arena")):
        f.output(offset, f.get(field))
    for i, field in enumerate(("status", "commit", "reveal", "reason", "run")):
        f.output(128+16*i, f.get("ack_"+field+"_at"))
        f.output(136+16*i, f.get("ack_"+field+"_len"))
    # The compact public arena precedes its complete source. No context field
    # is read after this forward copy begins, including for long strings.
    f.jump("compact", f.c(0), length)
    f.block("compact", "at", "length")
    f.branch(f.eq(f.v("at"), f.v("length")), "done", "compact_byte",
             no_args=(f.v("at"), f.v("length")))
    f.block("compact_byte", "at", "length")
    f.store("ctx", f.add(f.v("at"), HEADER), f.load("ctx", f.add(f.v("at"), PRIVATE)))
    f.jump("compact", f.add(f.v("at"), 1), f.v("length"))
    f.block("failure"); f.jump("position", f.c(0), f.c(1), f.c(0))
    f.block("position", "at", "line", "column")
    f.branch(f.cmp("ge", f.v("at"), f.get("position")), "position_done", "position_byte",
             yes_args=(f.v("line"), f.v("column")),
             no_args=(f.v("at"), f.v("line"), f.v("column")))
    f.block("position_byte", "at", "line", "column")
    newline = f.eq(f.load("raw", f.v("at")), 10)
    f.jump("position", f.add(f.v("at"), 1),
           f.select(newline, f.add(f.v("line"), 1), f.v("line")),
           f.select(newline, 0, f.add(f.v("column"), 1)))
    f.block("position_done", "line", "column")
    f.output(16, f.v("line")); f.output(24, f.diagnostic_column(f.v("column")))
    code = f.get("code")
    category = f.select(f.cmp("le", code, 4), 3, 1)
    category = f.select(f.cmp("ge", code, 40), 2, category)
    f.output(32, category); f.output(40, code)
    f.output(80, f.get("ack_error_field")); f.output(88, f.get("ack_error_length"))
    f.branch(f.cmp("ge", code, 43), "unexpected", "done")
    f.block("unexpected")
    for offset, field in ((48, "kind"), (56, "bits"), (64, "begin"), (72, "end")):
        f.output(offset, f.get(field))
    f.jump("done")
    f.block("done"); f.ret(); f.finish()


def unsigned_128():
    f = A("ak_u128")
    f.put("ack_u128_lo", 0); f.put("ack_u128_hi", 0); f.put("ack_u128_overflow", 0)
    f.switch(f.callp("sp_ws"), [(U64, "eof"), (45, "negative")], "first")
    f.block("negative"); f.ret(f.error(12, True))
    f.block("eof"); f.ret(f.error(4, True))
    f.block("first")
    ch = f.callp("sp_peek"); f.eat()
    f.branch(f.eq(ch, 48), "zero", "nonzero", no_args=(ch,))
    f.block("zero")
    f.branch(f.cmp("le", f.sub(f.callp("sp_peek"), 48), 9), "bad_peek", "success")
    f.block("nonzero", "ch")
    digit = f.sub(f.v("ch"), 48)
    f.branch(f.cmp("le", digit, 9), "first_digit", "bad_current", yes_args=(digit,))
    f.block("first_digit", "digit")
    f.put("ack_u128_lo", f.v("digit")); f.jump("loop")
    f.block("loop")
    digit = f.sub(f.callp("sp_peek"), 48)
    f.branch(f.cmp("le", digit, 9), "digit", "end", yes_args=(digit,))
    f.block("digit", "digit")
    f.eat()
    lo, hi = f.get("ack_u128_lo"), f.get("ack_u128_hi")
    high_over = f.cmp("gt", hi, 1844674407370955161)
    equal_high = f.eq(hi, 1844674407370955161)
    low_over = f.cmp("gt", lo, 11068046444225730969)
    equal_low = f.eq(lo, 11068046444225730969)
    limit_over = f.either(low_over, f.both(equal_low, f.cmp("gt", f.v("digit"), 5)))
    over = f.either(high_over, f.both(equal_high, limit_over))
    over = f.either(over, f.cmp("ne", f.get("ack_u128_overflow"), 0))
    f.put("ack_u128_overflow", f.select(over, 1, 0))
    low_product = f.add(f.mul(f.op("bit.and", lo, 4294967295), 10), f.v("digit"))
    high_product = f.add(f.mul(f.op("int.shr.checked", lo, 32), 10),
                         f.op("int.shr.checked", low_product, 32))
    next_lo = f.op("bit.or", f.op("int.shl.checked", high_product, 32),
                   f.op("bit.and", low_product, 4294967295))
    next_hi = f.add(f.mul(hi, 10), f.op("int.shr.checked", high_product, 32))
    f.put("ack_u128_lo", next_lo); f.put("ack_u128_hi", next_hi); f.jump("loop")
    f.block("end")
    f.branch(f.eq(f.get("ack_u128_overflow"), 0), "success", "range")
    f.block("success")
    f.put("ack_ts_lo", f.get("ack_u128_lo")); f.put("ack_ts_hi", f.get("ack_u128_hi"))
    f.ret()
    f.block("range"); f.ret(f.error(12))
    f.block("bad_current"); f.ret(f.error(11))
    f.block("bad_peek"); f.ret(f.error(11, True)); f.finish()


def known_fields():
    f = A("ak_key")
    for i, name in enumerate(NAMES):
        f.branch(f.eq(f.get("string_len"), len(name)), "key_"+str(i), "next_"+str(i))
        f.block("key_"+str(i))
        matched = f.eq(f.load("scratch", f.c(0)), ord(name[0]))
        for at, ch in enumerate(name.encode()[1:], 1):
            matched = f.both(matched, f.eq(f.load("scratch", f.c(at)), ch))
        f.branch(matched, "match_"+str(i), "next_"+str(i))
        f.block("match_"+str(i)); f.ret(i)
        f.block("next_"+str(i))
    f.ret(U64); f.finish()

    f = A("ak_field")
    f.switch(f.get("ack_field"), [(0, "timestamp"), (1, "task")], "string_value")
    f.block("timestamp"); f.ret(f.callp("ak_u128"))
    f.block("task")
    f.branch(f.eq(f.callp("sp_typed_u64"), 0), "task_done", "error_return")
    f.block("task_done"); f.put("ack_task", f.get("value")); f.ret()
    f.block("string_value")
    ch = f.callp("sp_ws")
    f.switch(ch, [(U64, "eof"), (34, "string"), (110, "maybe_null")], "invalid")
    f.block("maybe_null")
    f.branch(f.cmp("gt", f.get("ack_field"), 2), "null", "invalid")
    f.block("null")
    f.eat(); f.put("literal", int.from_bytes(b"ull", "little")); f.put("count", 3)
    f.ret(f.callp("sp_ident"))
    f.block("string")
    f.eat(); f.put("string_mode", 1)
    f.branch(f.eq(f.callp("sp_string"), 0), "save", "error_return")
    f.block("save")
    slot = f.sub(f.get("ack_field"), 2)
    address = f.add(f.mul(slot, 16), FIELDS["ack_status_at"])
    f.call("sp_put", f.v("ctx"), address, f.get("ack_arena"))
    f.call("sp_put", f.v("ctx"), f.add(address, 8), f.get("string_len"))
    mask = f.op("int.shl.checked", 1, slot)
    f.put("ack_strings", f.op("bit.or", f.get("ack_strings"), mask))
    f.jump("copy", f.c(0), f.get("string_len"), f.get("ack_arena"))
    f.block("copy", "at", "length", "start")
    f.branch(f.eq(f.v("at"), f.v("length")), "copied", "copy_byte",
             yes_args=(f.v("length"), f.v("start")),
             no_args=(f.v("at"), f.v("length"), f.v("start")))
    f.block("copy_byte", "at", "length", "start")
    destination = f.add(f.add(f.v("at"), f.v("start")), PRIVATE)
    f.store("ctx", destination, f.load("scratch", f.v("at")))
    f.jump("copy", f.add(f.v("at"), 1), f.v("length"), f.v("start"))
    f.block("copied", "length", "start")
    f.put("ack_arena", f.add(f.v("start"), f.v("length"))); f.ret()
    f.block("invalid"); f.put("expected", 46); f.ret(f.callp("sp_invalid"))
    f.block("eof"); f.ret(f.error(4, True))
    f.block("error_return"); f.ret(f.get("code")); f.finish()


def record_visitor():
    f = A("ak_record")
    f.switch(f.callp("sp_ws"), [(U64, "value_eof"), (123, "object"), (91, "sequence")],
             "invalid")
    f.block("invalid"); f.put("expected", 43); f.ret(f.callp("sp_invalid"))
    f.block("object"); f.eat()
    f.switch(f.callp("sp_ws"), [(125, "object_end"), (U64, "object_eof"),
                               (34, "object_key")], "bad_key")
    f.block("object_key")
    f.eat(); f.put("string_mode", 1)
    f.branch(f.eq(f.callp("sp_string"), 0), "key_identify", "error_return")
    f.block("key_identify")
    field = f.callp("ak_key"); f.put("ack_field", field)
    f.branch(f.eq(field, U64), "unknown", "known")
    f.block("known")
    bit = f.op("int.shl.checked", 1, f.get("ack_field"))
    duplicate = f.cmp("ne", f.op("bit.and", f.get("ack_seen"), bit), 0)
    f.branch(duplicate, "duplicate", "known_colon")
    f.block("known_colon")
    f.branch(f.eq(f.callp("sp_colon"), 0), "known_value", "error_return")
    f.block("known_value")
    f.branch(f.eq(f.callp("ak_field"), 0), "known_done", "error_return")
    f.block("known_done")
    bit = f.op("int.shl.checked", 1, f.get("ack_field"))
    f.put("ack_seen", f.op("bit.or", f.get("ack_seen"), bit))
    f.jump("object_next")
    f.block("unknown")
    f.branch(f.eq(f.callp("sp_colon"), 0), "unknown_value", "error_return")
    f.block("unknown_value")
    f.branch(f.eq(f.callp("sp_ignore"), 0), "object_next", "error_return")
    f.block("object_next")
    f.switch(f.callp("sp_ws"), [(125, "object_end"), (U64, "object_eof"),
                               (44, "object_comma")], "bad_comma")
    f.block("object_comma"); f.eat()
    f.switch(f.callp("sp_ws"), [(34, "object_key"), (125, "trailing_comma"),
                               (U64, "value_eof")], "bad_key")
    f.block("duplicate")
    f.put("ack_error_field", f.get("ack_field"))
    f.branch(f.eq(f.callp("sp_ws"), 125), "duplicate_close", "duplicate_error")
    f.block("duplicate_close"); f.eat(); f.jump("duplicate_error")
    f.block("duplicate_error"); f.ret(f.error(41))
    f.block("object_end"); f.eat()
    for i in range(3):
        missing = f.eq(f.op("bit.and", f.get("ack_seen"), 1 << i), 0)
        f.branch(missing, "missing_"+str(i), "present_"+str(i))
        f.block("missing_"+str(i)); f.put("ack_error_field", i); f.ret(f.error(40))
        f.block("present_"+str(i))
    f.jump("end")

    f.block("sequence"); f.eat(); f.put("ack_seq_index", 0); f.jump("sequence_next")
    f.block("sequence_next")
    f.switch(f.callp("sp_ws"), [(U64, "sequence_eof"), (93, "sequence_close")],
             "sequence_nonempty")
    f.block("sequence_nonempty")
    f.branch(f.eq(f.get("ack_seq_index"), 0), "sequence_value", "sequence_separator")
    f.block("sequence_separator")
    f.branch(f.eq(f.callp("sp_peek"), 44), "sequence_separator_eat", "sequence_bad_comma")
    f.block("sequence_separator_eat"); f.eat()
    f.switch(f.callp("sp_ws"), [(93, "trailing_comma"), (U64, "value_eof")],
             "sequence_value")
    f.block("sequence_value")
    f.put("ack_field", f.get("ack_seq_index"))
    f.branch(f.eq(f.callp("ak_field"), 0), "sequence_value_done", "error_return")
    f.block("sequence_value_done")
    index = f.add(f.get("ack_seq_index"), 1); f.put("ack_seq_index", index)
    f.branch(f.eq(index, 7), "sequence_full", "sequence_next")
    f.block("sequence_close"); f.eat()
    f.branch(f.cmp("lt", f.get("ack_seq_index"), 5), "sequence_missing", "end")
    f.block("sequence_missing")
    f.put("ack_error_length", f.get("ack_seq_index")); f.ret(f.error(42))
    f.block("sequence_full")
    f.switch(f.callp("sp_ws"), [(93, "sequence_done"), (44, "sequence_extra"),
                               (U64, "sequence_eof")], "trailing")
    f.block("sequence_done"); f.eat(); f.jump("end")
    f.block("sequence_extra"); f.eat()
    code = f.select(f.eq(f.callp("sp_ws"), 93), 17, 18); f.ret(f.error(code, True))
    f.block("sequence_bad_comma"); f.ret(f.error(6, True))
    f.block("sequence_eof"); f.ret(f.error(1, True))

    f.block("end")
    f.branch(f.eq(f.callp("sp_ws"), U64), "good", "trailing")
    for label, code in (("value_eof", 4), ("object_eof", 2), ("bad_key", 15),
                         ("bad_comma", 7), ("trailing_comma", 17), ("trailing", 18)):
        f.block(label); f.ret(f.error(code, True))
    f.block("good"); f.ret()
    f.block("error_return"); f.ret(f.get("code")); f.finish()


def generate():
    SOURCE.clear()
    entry_and_result()
    unsigned_128()
    known_fields()
    record_visitor()
    return "hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ack_record_decode_v1\n" + "\n".join(SOURCE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = generate()
    if args.check:
        if not TARGET.is_file() or TARGET.read_text() != raw:
            raise SystemExit("AckRecord HIA authoring output differs")
        print("AckRecord HIA authoring output exact")
    else:
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        TARGET.write_text(raw)
        print("Wrote", TARGET.relative_to(ROOT), len(raw.encode()), "bytes")


if __name__ == "__main__":
    main()
