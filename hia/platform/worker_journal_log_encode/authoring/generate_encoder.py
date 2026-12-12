"""Author three complete worker DTO JSON serializers in genuine HIA."""
from pathlib import Path
import argparse
from hia.platform.worker_journal_ack_encode.authoring.generate_encoder import E
ROOT=Path(__file__).resolve().parents[4]
TARGET=ROOT/"hia/src/worker_agent/journal_log_record_encode.hepta"
SOURCE=[]
U64=(1<<64)-1
class L(E):
    def finish(self):
        self.lines.append("end\n");SOURCE.append("\n".join(self.lines))
    def number(self,offset,*,wide=False):
        args=(self.v("scratch"),self.c(64),self.rget(offset))
        if wide:args+= (self.rget(offset+8),)
        length=self.call("bt_u128" if wide else "bt_u64",*args,self.c(0))
        return self.call("ja_digits",*self.base(),length)
    def string(self,index):
        return self.call("ja_string",*self.base(),self.c(index))
    def field(self,name,*,first=False):
        self.literal((b'{"' if first else b',"')+name.encode()+b'":')
def entry():
    f=L("f0","u32")
    f.branch(f.cmp("ge",f.length("scratch"),128),"admit","short_scratch")
    f.block("short_scratch");f.ret(100)
    f.block("admit");f.branch(f.eq(f.callp("jl_admit"),1),"measure","bad_frame")
    f.block("bad_frame");f.ret(102)
    f.block("measure");f.put("cursor",16);f.put("phase",0);f.put("error",0)
    f.callp("jl_record");f.branch(f.eq(f.get("error"),0),"capacity","overflow")
    f.block("overflow");f.ret(103)
    f.block("capacity");length=f.get("cursor")
    f.branch(f.cmp("ge",f.length("ctx"),length),"emit","short_output",yes_args=(length,))
    f.block("short_output");f.ret(101)
    f.block("emit","length")
    f.call("ja_mput",f.v("ctx"),f.c(0),f.c(int.from_bytes(b"WJLOGJ01","little")))
    f.call("ja_mput",f.v("ctx"),f.c(8),f.sub(f.v("length"),16))
    f.put("cursor",16);f.put("phase",1);f.put("error",0)
    f.callp("jl_record");f.ret();f.finish()
def admission():
    f=L("jl_admit")
    f.branch(f.cmp("ge",f.length(),256),"header","bad")
    f.block("header")
    valid=f.eq(f.rget(0),int.from_bytes(b"WJLOGR01","little"))
    valid=f.both(valid,f.eq(f.rget(8),f.length()))
    for offset in (*range(56,96,8),*range(232,256,8)):
        valid=f.both(valid,f.eq(f.rget(offset),0))
    kind=f.rget(16)
    valid=f.both(valid,f.both(f.cmp("ge",kind,1),f.cmp("le",kind,3)))
    mask=f.select(f.eq(kind,1),15,f.select(f.eq(kind,2),7,63))
    valid=f.both(valid,f.eq(f.rget(120),mask))
    valid=f.both(valid,f.eq(f.rget(224),f.sub(f.length(),256)))
    f.branch(valid,"scalars","bad")
    f.block("scalars")
    f.branch(f.eq(f.callp("jl_scalars"),1),"slots","bad")
    f.block("slots");f.jump("slot",f.c(0),f.c(0))
    f.block("slot","i","sum")
    f.branch(f.eq(f.v("i"),6),"complete","slot_value",yes_args=(f.v("sum"),),
             no_args=(f.v("i"),f.v("sum")))
    f.block("slot_value","i","sum")
    bit=f.op("int.shl.checked",1,f.v("i"))
    present=f.cmp("ne",f.op("bit.and",f.rget(120),bit),0)
    at=f.add(f.mul(f.v("i"),16),128)
    offset=f.rget(at);length=f.rget(f.add(at,8))
    f.branch(present,"present","absent",yes_args=(f.v("i"),f.v("sum"),offset,length),
             no_args=(f.v("i"),f.v("sum"),offset,length))
    f.block("absent","i","sum","offset","length")
    valid=f.both(f.eq(f.v("offset"),0),f.eq(f.v("length"),0))
    f.branch(valid,"next","bad",yes_args=(f.v("i"),f.v("sum")))
    f.block("present","i","sum","offset","length")
    arena=f.rget(224)
    f.branch(f.cmp("le",f.v("offset"),arena),"bounded_start","bad",
             yes_args=(f.v("i"),f.v("sum"),f.v("offset"),f.v("length"),arena))
    f.block("bounded_start","i","sum","offset","length","arena")
    valid=f.both(f.cmp("le",f.v("length"),f.sub(f.v("arena"),f.v("offset"))),
                 f.cmp("le",f.v("length"),f.sub(f.v("arena"),f.v("sum"))))
    f.branch(valid,"utf8","bad",yes_args=(f.v("i"),f.v("sum"),f.v("offset"),f.v("length")))
    f.block("utf8","i","sum","offset","length")
    valid=f.call("value_utf8",f.v("raw"),f.add(f.v("offset"),256),f.v("length"))
    f.branch(f.eq(valid,1),"next","bad",yes_args=(f.v("i"),f.add(f.v("sum"),f.v("length"))))
    f.block("next","i","sum");f.jump("slot",f.add(f.v("i"),1),f.v("sum"))
    f.block("complete","sum");f.branch(f.eq(f.v("sum"),f.rget(224)),"overlap","bad")
    f.block("overlap")
    for i in range(6):
        for j in range(i+1,6):
            a=f.rget(128+16*i);alen=f.rget(136+16*i)
            b=f.rget(128+16*j);blen=f.rget(136+16*j)
            nonempty=f.both(f.cmp("ne",alen,0),f.cmp("ne",blen,0))
            overlaps=f.both(f.cmp("lt",a,f.add(b,blen)),f.cmp("lt",b,f.add(a,alen)))
            label="pair_"+str(i)+"_"+str(j)
            f.branch(f.both(nonempty,overlaps),"bad",label);f.block(label)
    f.ret(1);f.block("bad");f.ret(0);f.finish()
def scalars():
    f=L("jl_scalars")
    f.branch(f.eq(f.rget(16),1),"event","other")
    f.block("event")
    valid=f.both(f.cmp("le",f.rget(24),(1<<32)-1),f.cmp("le",f.rget(32),(1<<32)-1))
    valid=f.both(valid,f.both(f.eq(f.rget(40),0),f.eq(f.rget(48),0)))
    f.branch(valid,"good","bad")
    f.block("other")
    f.branch(f.eq(f.rget(16),2),"progress","submission")
    f.block("progress")
    valid=f.eq(f.rget(24),0)
    for offset in (32,40,48):valid=f.both(valid,f.eq(f.rget(offset),0))
    f.branch(valid,"good","bad")
    f.block("submission")
    present=f.rget(40)
    valid=f.both(f.eq(f.rget(24),0),f.eq(f.rget(32),0))
    valid=f.both(valid,f.cmp("le",present,1))
    valid=f.both(valid,f.either(f.eq(present,1),f.eq(f.rget(48),0)))
    f.branch(valid,"good","bad")
    f.block("good");f.ret(1);f.block("bad");f.ret(0);f.finish()
def signed():
    f=L("jl_i32")
    f.lines=[];f.n=0;f._block("entry",("bits",),first=True)
    f.branch(f.cmp("ge",f.v("bits"),1<<31),"negative","digits",
             yes_args=(f.v("bits"),),no_args=(f.v("bits"),))
    f.block("negative","bits")
    f.word(45,1);f.jump("digits",f.sub(1<<32,f.v("bits")))
    f.block("digits","absolute")
    length=f.call("bt_u64",f.v("scratch"),f.c(64),f.v("absolute"),f.c(0))
    f.call("ja_digits",*f.base(),length);f.ret();f.finish()
def records():
    f=L("jl_record")
    f.branch(f.eq(f.rget(16),1),"event","other")
    f.block("event");f.callp("jl_event");f.ret()
    f.block("other");f.branch(f.eq(f.rget(16),2),"progress","submission")
    f.block("progress");f.callp("jl_progress");f.ret()
    f.block("submission");f.callp("jl_submission");f.ret();f.finish()

    f=L("jl_event")
    f.field("ts_unix_ms",first=True);f.number(96,wide=True)
    f.field("run_id");f.string(0)
    f.field("event_type");f.string(1)
    f.field("task_id");f.number(112)
    f.field("status");f.string(2)
    f.field("reason_code");f.string(3)
    f.field("commit_rc");f.call("jl_i32",*f.base(),f.rget(24))
    f.field("reveal_rc");f.call("jl_i32",*f.base(),f.rget(32))
    f.literal(b"}");f.ret();f.finish()

    f=L("jl_progress")
    f.field("ts_unix_ms",first=True);f.number(96,wide=True)
    f.field("run_id");f.string(0)
    f.field("task_id");f.number(112)
    f.field("state");f.string(1)
    f.field("note");f.string(2)
    f.literal(b"}");f.ret();f.finish()

    f=L("jl_submission")
    f.field("ts_unix_ms",first=True);f.number(96,wide=True)
    f.field("task_id");f.number(112)
    f.field("worker");f.string(0)
    f.field("nonce");f.branch(f.eq(f.rget(40),1),"nonce","null")
    f.block("nonce");f.number(48);f.jump("fields")
    f.block("null");f.literal(b"null");f.jump("fields")
    f.block("fields")
    for i,name in enumerate(("commit_hash","result_hash","salt_hex","commit_cmd","reveal_cmd"),1):
        f.field(name);f.string(i)
    f.literal(b"}");f.ret();f.finish()
def generate():
    SOURCE.clear();entry();admission();scalars();signed();records()
    return "hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_log_record_encode_v1\n"+"\n".join(SOURCE)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--check",action="store_true");args=parser.parse_args()
    raw=generate()
    if args.check:
        if not TARGET.is_file() or TARGET.read_text()!=raw:raise SystemExit("Worker log serializer authored HIA differs")
        print("Worker log serializers HIA authoring exact")
    else:
        TARGET.parent.mkdir(parents=True,exist_ok=True);TARGET.write_text(raw)
        print("Wrote",TARGET.relative_to(ROOT),len(raw.encode()),"bytes")
if __name__=="__main__":main()
