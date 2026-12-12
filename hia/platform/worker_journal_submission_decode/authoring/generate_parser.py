"""Author the complete original SubmissionRecord visitor in genuine HIA."""
from pathlib import Path
import argparse
from hia.platform.worker_journal_next_task.authoring.generate_state_parser import Fn,FIELDS as COMMON_FIELDS
from hia.platform.worker_journal_ack_decode.authoring.generate_parser import FIELDS as ACK_FIELDS
ROOT=Path(__file__).resolve().parents[4]
TARGET=ROOT/"hia/src/worker_agent/journal_submission_record_decode.hepta"
U64=(1<<64)-1
HEADER=256
PRIVATE=1024
NAMES=("ts_unix_ms","task_id","worker","nonce","commit_hash","result_hash","salt_hex","commit_cmd","reveal_cmd")
STRINGS=("worker","commit","result","salt","commit_cmd","reveal_cmd")
FIELDS={**COMMON_FIELDS,**{name:768+8*i for i,name in enumerate((
    "sub_seen","sub_field","sub_seq_index","sub_nonce_present","sub_nonce_value",
    "sub_task","sub_arena","sub_error_field","sub_error_length",
    "sub_worker_at","sub_worker_len","sub_commit_at","sub_commit_len",
    "sub_result_at","sub_result_len","sub_salt_at","sub_salt_len",
    "sub_commit_cmd_at","sub_commit_cmd_len","sub_reveal_cmd_at","sub_reveal_cmd_len",
))},"sub_ts_lo":ACK_FIELDS["ack_ts_lo"],"sub_ts_hi":ACK_FIELDS["ack_ts_hi"]}
SOURCE=[]
class S(Fn):
    def get(self,field):
        return self.call("sp_get",self.v("ctx"),self.c(FIELDS[field]))
    def put(self,field,value):
        return self.call("sp_put",self.v("ctx"),self.c(FIELDS[field]),self.arg(value))
    def finish(self):
        self.lines.append("end\n");SOURCE.append("\n".join(self.lines))
def entry_and_result():
    f=S("f0","u32");length=f.length()
    capacity=f.both(f.cmp("le",length,U64-PRIVATE),
                    f.cmp("ge",f.length("ctx"),f.add(length,PRIVATE)))
    capacity=f.both(capacity,f.cmp("ge",f.length("scratch"),length))
    f.branch(capacity,"utf8","short")
    f.block("short");f.ret(100)
    f.block("utf8")
    valid=f.call("value_utf8",f.v("raw"),f.c(0),f.length())
    f.branch(f.eq(valid,1),"initialize","not_str")
    f.block("not_str");f.ret(101)
    f.block("initialize");f.jump("zero",f.c(0))
    f.block("zero","at")
    f.branch(f.eq(f.v("at"),PRIVATE),"parse","zero_byte",no_args=(f.v("at"),))
    f.block("zero_byte","at")
    f.store("ctx",f.v("at"),f.c(0));f.jump("zero",f.add(f.v("at"),1))
    f.block("parse");f.put("sub_error_field",U64)
    code=f.callp("sd_record");f.callp("sd_result");f.ret(code);f.finish()

    f=S("sd_result")
    for offset in range(0,HEADER,8):f.output(offset,0)
    f.branch(f.eq(f.get("code"),0),"success","failure")
    f.block("success")
    length=f.get("sub_arena")
    f.output(0,int.from_bytes(b"WJLOGR01","little"));f.output(8,f.add(length,HEADER))
    f.output(16,3);f.output(40,f.get("sub_nonce_present"));f.output(48,f.get("sub_nonce_value"))
    f.output(96,f.get("sub_ts_lo"));f.output(104,f.get("sub_ts_hi"))
    f.output(112,f.get("sub_task"));f.output(120,63);f.output(224,length)
    for i,name in enumerate(STRINGS):
        f.output(128+16*i,f.get("sub_"+name+"_at"));f.output(136+16*i,f.get("sub_"+name+"_len"))
    f.jump("compact",f.c(0),length)
    f.block("compact","at","length")
    f.branch(f.eq(f.v("at"),f.v("length")),"done","compact_byte",no_args=(f.v("at"),f.v("length")))
    f.block("compact_byte","at","length")
    f.store("ctx",f.add(f.v("at"),HEADER),f.load("ctx",f.add(f.v("at"),PRIVATE)))
    f.jump("compact",f.add(f.v("at"),1),f.v("length"))

    f.block("failure")
    f.output(0,int.from_bytes(b"WJSUBD01","little"));f.output(8,HEADER);f.output(80,U64)
    f.jump("position",f.c(0),f.c(1),f.c(0))
    f.block("position","at","line","column")
    f.branch(f.cmp("ge",f.v("at"),f.get("position")),"position_done","position_byte",
             yes_args=(f.v("line"),f.v("column")),no_args=(f.v("at"),f.v("line"),f.v("column")))
    f.block("position_byte","at","line","column")
    newline=f.eq(f.load("raw",f.v("at")),10)
    f.jump("position",f.add(f.v("at"),1),
           f.select(newline,f.add(f.v("line"),1),f.v("line")),
           f.select(newline,0,f.add(f.v("column"),1)))
    f.block("position_done","line","column")
    f.output(16,f.v("line"));f.output(24, f.diagnostic_column(f.v("column")))
    code=f.get("code");category=f.select(f.cmp("le",code,4),3,1)
    category=f.select(f.cmp("ge",code,40),2,category)
    f.output(32,category);f.output(40,code)
    f.output(80,f.get("sub_error_field"));f.output(88,f.get("sub_error_length"))
    f.branch(f.cmp("ge",code,43),"unexpected","done")
    f.block("unexpected")
    for offset,name in ((48,"kind"),(56,"bits"),(64,"begin"),(72,"end")):
        f.output(offset,f.get(name))
    f.jump("done");f.block("done");f.ret();f.finish()
def known_fields():
    groups=[list(enumerate(NAMES))[at:at+7] for at in range(0,len(NAMES),7)]
    f=S("sd_key")
    for group_index,_ in enumerate(groups):
        result=f.callp("sd_key_"+str(group_index))
        f.branch(f.cmp("ne",result,U64),"matched_"+str(group_index),"next_"+str(group_index),
                 yes_args=(result,))
        f.block("matched_"+str(group_index),"index");f.ret(f.v("index"))
        f.block("next_"+str(group_index))
    f.ret(U64);f.finish()
    for group_index,group in enumerate(groups):
        f=S("sd_key_"+str(group_index))
        for i,name in group:
            f.branch(f.eq(f.get("string_len"),len(name)),"key_"+str(i),"next_"+str(i))
            f.block("key_"+str(i))
            matched=f.eq(f.load("scratch",f.c(0)),ord(name[0]))
            for at,ch in enumerate(name.encode()[1:],1):
                matched=f.both(matched,f.eq(f.load("scratch",f.c(at)),ch))
            f.branch(matched,"match_"+str(i),"next_"+str(i))
            f.block("match_"+str(i));f.ret(i);f.block("next_"+str(i))
        f.ret(U64);f.finish()

    f=S("sd_field")
    f.switch(f.get("sub_field"),[(0,"timestamp"),(1,"task"),(3,"nonce")],"string_value")
    f.block("timestamp");f.ret(f.callp("ak_u128"))
    f.block("task")
    f.branch(f.eq(f.callp("sp_typed_u64"),0),"task_done","error_return")
    f.block("task_done");f.put("sub_task",f.get("value"));f.ret()
    f.block("nonce")
    f.branch(f.eq(f.callp("sp_ws"),110),"null","nonce_value")
    f.block("null")
    f.eat();f.put("literal",int.from_bytes(b"ull","little"));f.put("count",3)
    f.ret(f.callp("sp_ident"))
    f.block("nonce_value")
    f.branch(f.eq(f.callp("sp_typed_u64"),0),"nonce_done","error_return")
    f.block("nonce_done");f.put("sub_nonce_present",1);f.put("sub_nonce_value",f.get("value"));f.ret()

    f.block("string_value")
    f.switch(f.callp("sp_ws"),[(U64,"eof"),(34,"string")],"invalid")
    f.block("string");f.eat();f.put("string_mode",1)
    f.branch(f.eq(f.callp("sp_string"),0),"save","error_return")
    f.block("save")
    field=f.get("sub_field");slot=f.select(f.eq(field,2),0,f.sub(field,3))
    address=f.add(f.mul(slot,16),FIELDS["sub_worker_at"])
    f.call("sp_put",f.v("ctx"),address,f.get("sub_arena"))
    f.call("sp_put",f.v("ctx"),f.add(address,8),f.get("string_len"))
    f.jump("copy",f.c(0),f.get("string_len"),f.get("sub_arena"))
    f.block("copy","at","length","start")
    f.branch(f.eq(f.v("at"),f.v("length")),"copied","copy_byte",
             yes_args=(f.v("length"),f.v("start")),no_args=(f.v("at"),f.v("length"),f.v("start")))
    f.block("copy_byte","at","length","start")
    f.store("ctx",f.add(f.add(f.v("at"),f.v("start")),PRIVATE),f.load("scratch",f.v("at")))
    f.jump("copy",f.add(f.v("at"),1),f.v("length"),f.v("start"))
    f.block("copied","length","start")
    f.put("sub_arena",f.add(f.v("start"),f.v("length")));f.ret()
    f.block("invalid");f.put("expected",46);f.ret(f.callp("sp_invalid"))
    f.block("eof");f.ret(f.error(4,True))
    f.block("error_return");f.ret(f.get("code"));f.finish()
def record_visitor():
    f = S("sd_record")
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
    field = f.callp("sd_key"); f.put("sub_field", field)
    f.branch(f.eq(field, U64), "unknown", "known")
    f.block("known")
    bit = f.op("int.shl.checked", 1, f.get("sub_field"))
    duplicate = f.cmp("ne", f.op("bit.and", f.get("sub_seen"), bit), 0)
    f.branch(duplicate, "duplicate", "known_colon")
    f.block("known_colon")
    f.branch(f.eq(f.callp("sp_colon"), 0), "known_value", "error_return")
    f.block("known_value")
    f.branch(f.eq(f.callp("sd_field"), 0), "known_done", "error_return")
    f.block("known_done")
    bit = f.op("int.shl.checked", 1, f.get("sub_field"))
    f.put("sub_seen", f.op("bit.or", f.get("sub_seen"), bit))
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
    f.put("sub_error_field", f.get("sub_field"))
    f.branch(f.eq(f.callp("sp_ws"), 125), "duplicate_close", "duplicate_error")
    f.block("duplicate_close"); f.eat(); f.jump("duplicate_error")
    f.block("duplicate_error"); f.ret(f.error(41))
    f.block("object_end"); f.eat()
    for i in (0,1,2,4,5,6,7,8):
        missing = f.eq(f.op("bit.and", f.get("sub_seen"), 1 << i), 0)
        f.branch(missing, "missing_"+str(i), "present_"+str(i))
        f.block("missing_"+str(i)); f.put("sub_error_field", i); f.ret(f.error(40))
        f.block("present_"+str(i))
    f.jump("end")

    f.block("sequence"); f.eat(); f.put("sub_seq_index", 0); f.jump("sequence_next")
    f.block("sequence_next")
    f.switch(f.callp("sp_ws"), [(U64, "sequence_eof"), (93, "sequence_close")],
             "sequence_nonempty")
    f.block("sequence_nonempty")
    f.branch(f.eq(f.get("sub_seq_index"), 0), "sequence_value", "sequence_separator")
    f.block("sequence_separator")
    f.branch(f.eq(f.callp("sp_peek"), 44), "sequence_separator_eat", "sequence_bad_comma")
    f.block("sequence_separator_eat"); f.eat()
    f.switch(f.callp("sp_ws"), [(93, "trailing_comma"), (U64, "value_eof")],
             "sequence_value")
    f.block("sequence_value")
    f.put("sub_field", f.get("sub_seq_index"))
    f.branch(f.eq(f.callp("sd_field"), 0), "sequence_value_done", "error_return")
    f.block("sequence_value_done")
    index = f.add(f.get("sub_seq_index"), 1); f.put("sub_seq_index", index)
    f.branch(f.eq(index, 9), "sequence_full", "sequence_next")
    f.block("sequence_close"); f.eat()
    f.branch(f.cmp("lt", f.get("sub_seq_index"), 9), "sequence_missing", "end")
    f.block("sequence_missing")
    f.put("sub_error_length", f.get("sub_seq_index")); f.ret(f.error(42))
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
    SOURCE.clear();entry_and_result();known_fields();record_visitor()
    return "hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_submission_record_decode_v1\n"+"\n".join(SOURCE)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--check",action="store_true");args=parser.parse_args()
    source=generate()
    if args.check:
        if not TARGET.is_file() or TARGET.read_text()!=source:raise SystemExit("SubmissionRecord authored HIA differs")
        print("SubmissionRecord HIA authoring exact")
    else:
        TARGET.parent.mkdir(parents=True,exist_ok=True);TARGET.write_text(source)
        print("Wrote",TARGET.relative_to(ROOT),len(source.encode()),"bytes")
if __name__=="__main__":main()
