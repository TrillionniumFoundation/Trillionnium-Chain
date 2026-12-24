"""Author the complete original AckRecord JSON serializer in genuine HIA."""
from pathlib import Path
import argparse
from hia.platform.worker_journal_next_task.authoring.generate_state_parser import Fn
ROOT=Path(__file__).resolve().parents[4]
TARGET=ROOT/"hia/src/worker_agent/journal_ack_record_encode.hepta"
U64=(1<<64)-1
SOURCE=[]
FIELDS={"cursor":0,"phase":8,"error":16}
NAMES=("status","commit_tx_hash","reveal_tx_hash","reason_code","run_id")
class E(Fn):
    def get(self,name):
        return self.call("ja_mget",self.v("scratch"),self.c(FIELDS[name]))
    def put(self,name,value):
        return self.call("ja_mput",self.v("scratch"),self.c(FIELDS[name]),self.arg(value))
    def rget(self,offset):
        return self.call("ja_read",self.v("raw"),self.arg(offset))
    def finish(self):
        self.lines.append("end\n");SOURCE.append("\n".join(self.lines))
    def word(self,value,length):
        return self.call("ja_word",*self.base(),self.arg(value),self.arg(length))
    def literal(self,raw):
        for at in range(0,len(raw),8):
            part=raw[at:at+8];self.word(int.from_bytes(part,"little"),len(part))
def helpers():
    SOURCE.append("""fn ja_read(buf:readbuf,at:u64) -> (u64) effects(read,trap) entry(entry)
block entry(buf:readbuf,at:u64)
  zero:u64 = const() {"value":0}
  jump loop(buf,at,zero,zero)
block loop(loop_buf:readbuf,loop_at:u64,loop_i:u64,loop_value:u64)
  eight:u64 = const() {"value":8}
  done:bool = compare.eq(loop_i,eight)
  branch done finish(loop_value) read(loop_buf,loop_at,loop_i,loop_value)
block read(read_buf:readbuf,read_at:u64,read_i:u64,read_value:u64)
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

fn ja_mget(buf:mutbuf,at:u64) -> (u64) effects(read,trap) entry(entry)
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

fn ja_mput(buf:mutbuf,at:u64,value:u64) -> (u64) effects(write,trap) entry(entry)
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

def entry():
    f=E("f0","u32")
    f.branch(f.cmp("ge",f.length("scratch"),128),"admit","short_scratch")
    f.block("short_scratch");f.ret(100)
    f.block("admit")
    f.branch(f.eq(f.callp("ja_admit"),1),"measure","bad_frame")
    f.block("bad_frame");f.ret(102)
    f.block("measure")
    f.put("cursor",16);f.put("phase",0);f.put("error",0)
    f.callp("ja_record")
    f.branch(f.eq(f.get("error"),0),"capacity","overflow")
    f.block("overflow");f.ret(103)
    f.block("capacity")
    length=f.get("cursor")
    f.branch(f.cmp("ge",f.length("ctx"),length),"emit","short_output",yes_args=(length,))
    f.block("short_output");f.ret(101)
    f.block("emit","length")
    f.call("ja_mput",f.v("ctx"),f.c(0),f.c(int.from_bytes(b"WJACKJ01","little")))
    f.call("ja_mput",f.v("ctx"),f.c(8),f.sub(f.v("length"),16))
    f.put("cursor",16);f.put("phase",1);f.put("error",0)
    f.callp("ja_record");f.ret();f.finish()
def admission():
    f=E("ja_admit")
    f.branch(f.cmp("ge",f.length(),256),"header","bad")
    f.block("header")
    valid=f.eq(f.rget(0),int.from_bytes(b"WJACKR01","little"))
    valid=f.both(valid,f.eq(f.rget(8),f.length()))
    for offset in (*range(16,80,8),88,*range(216,256,8)):
        valid=f.both(valid,f.eq(f.rget(offset),0))
    valid=f.both(valid,f.eq(f.rget(80),U64))
    mask=f.rget(120);valid=f.both(valid,f.cmp("lt",mask,32))
    valid=f.both(valid,f.eq(f.op("bit.and",mask,1),1))
    valid=f.both(valid,f.eq(f.rget(208),f.sub(f.length(),256)))
    f.branch(valid,"slots","bad")
    f.block("slots");f.jump("slot",f.c(0),f.c(0))
    f.block("slot","i","sum")
    f.branch(f.eq(f.v("i"),5),"complete","slot_value",yes_args=(f.v("sum"),),
             no_args=(f.v("i"),f.v("sum")))
    f.block("slot_value","i","sum")
    bit=f.op("int.shl.checked",1,f.v("i"))
    present=f.cmp("ne",f.op("bit.and",f.rget(120),bit),0)
    at=f.add(f.mul(f.v("i"),16),128)
    offset=f.rget(at);length=f.rget(f.add(at,8))
    f.branch(present,"present","absent",yes_args=(f.v("i"),f.v("sum"),offset,length),
             no_args=(f.v("i"),f.v("sum"),offset,length))
    f.block("absent","i","sum","offset","length")
    zero=f.both(f.eq(f.v("offset"),0),f.eq(f.v("length"),0))
    f.branch(zero,"next","bad",yes_args=(f.v("i"),f.v("sum")))
    f.block("present","i","sum","offset","length")
    arena=f.rget(208)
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
    f.block("complete","sum")
    f.branch(f.eq(f.v("sum"),f.rget(208)),"overlap","bad")
    f.block("overlap")
    for i in range(5):
        for j in range(i+1,5):
            a=f.rget(128+16*i);alen=f.rget(136+16*i)
            b=f.rget(128+16*j);blen=f.rget(136+16*j)
            nonempty=f.both(f.cmp("ne",alen,0),f.cmp("ne",blen,0))
            overlaps=f.both(f.cmp("lt",a,f.add(b,blen)),f.cmp("lt",b,f.add(a,alen)))
            invalid=f.both(nonempty,overlaps)
            label="pair_"+str(i)+"_"+str(j)
            f.branch(invalid,"bad",label);f.block(label)
    f.ret(1)
    f.block("bad");f.ret(0);f.finish()
def reserve_and_word():
    f=E("ja_reserve")
    # This helper's amount travels in scratch word 24 so its ordinary f0-like
    # call shape stays shared with all authoring functions.
    amount=f.call("ja_mget",f.v("scratch"),f.c(24))
    f.branch(f.eq(f.get("error"),0),"check","bad")
    f.block("check")
    amount=f.call("ja_mget",f.v("scratch"),f.c(24));start=f.get("cursor")
    f.branch(f.cmp("le",amount,f.sub(U64,start)),"good","overflow",yes_args=(start,amount))
    f.block("good","start","amount")
    f.put("cursor",f.add(f.v("start"),f.v("amount")));f.ret(f.v("start"))
    f.block("overflow");f.put("error",103);f.jump("bad")
    f.block("bad");f.ret(U64);f.finish()

    # General function with two extra scalar parameters at entry.
    f=E("ja_word")
    f.lines=[];f.n=0;f._block("entry",("word","length"),first=True)
    f.call("ja_mput",f.v("scratch"),f.c(24),f.v("length"))
    at=f.callp("ja_reserve")
    emit=f.both(f.cmp("ne",at,U64),f.eq(f.get("phase"),1))
    f.branch(emit,"write","done",yes_args=(at,f.v("word"),f.v("length")))
    f.block("write","at","word","length")
    f.call("value_word",f.v("ctx"),f.v("at"),f.v("length"),f.v("word"));f.jump("done")
    f.block("done");f.ret();f.finish()
def digits():
    f=E("ja_digits")
    f.lines=[];f.n=0;f._block("entry",("length",),first=True)
    f.call("ja_mput",f.v("scratch"),f.c(24),f.v("length"))
    at=f.callp("ja_reserve")
    emit=f.both(f.cmp("ne",at,U64),f.eq(f.get("phase"),1))
    f.branch(emit,"copy","done",yes_args=(at,f.v("length"),f.c(0)))
    f.block("copy","start","length","i")
    f.branch(f.eq(f.v("i"),f.v("length")),"done","byte",
             no_args=(f.v("start"),f.v("length"),f.v("i")))
    f.block("byte","start","length","i")
    f.store("ctx",f.add(f.v("start"),f.v("i")),f.load("scratch",f.add(f.v("i"),64)))
    f.jump("copy",f.v("start"),f.v("length"),f.add(f.v("i"),1))
    f.block("done");f.ret();f.finish()
def strings():
    f=E("ja_string")
    f.lines=[];f.n=0;f._block("entry",("index",),first=True)
    pair=f.add(f.mul(f.v("index"),16),128)
    start=f.add(f.rget(pair),256);length=f.rget(f.add(pair,8))
    f.word(34,1);f.jump("loop",start,length,f.c(0))
    f.block("loop","start","length","i")
    f.branch(f.eq(f.v("i"),f.v("length")),"close","byte",
             no_args=(f.v("start"),f.v("length"),f.v("i")))
    f.block("byte","start","length","i")
    byte=f.load("raw",f.add(f.v("start"),f.v("i")))
    special=f.either(f.eq(byte,34),f.eq(byte,92))
    f.branch(special,"escaped","control",yes_args=(f.v("start"),f.v("length"),f.v("i"),byte),
             no_args=(f.v("start"),f.v("length"),f.v("i"),byte))
    f.block("escaped","start","length","i","byte")
    f.word(f.op("bit.or",92,f.op("int.shl.checked",f.v("byte"),8)),2)
    f.jump("next",f.v("start"),f.v("length"),f.v("i"))
    f.block("control","start","length","i","byte")
    f.branch(f.cmp("lt",f.v("byte"),32),"control_byte","literal_byte",
             yes_args=(f.v("start"),f.v("length"),f.v("i"),f.v("byte")),
             no_args=(f.v("start"),f.v("length"),f.v("i"),f.v("byte")))
    f.block("literal_byte","start","length","i","byte")
    # Admission already checked the complete UTF-8 field. Ordinary bytes,
    # including each byte of a valid non-ASCII scalar, pass through unchanged.
    # Scan in block parameters: a literal run incurs one scratch reservation
    # and one actual HIA copy_range instead of one reservation per byte.
    f.jump("run_scan",f.v("start"),f.v("length"),f.v("i"),f.add(f.v("i"),1))
    f.block("run_scan","start","length","begin","end")
    f.branch(f.eq(f.v("end"),f.v("length")),"run_ready","run_byte",
             yes_args=tuple(f.v(k) for k in ("start","length","begin","end")),
             no_args=tuple(f.v(k) for k in ("start","length","begin","end")))
    f.block("run_byte","start","length","begin","end")
    ch=f.load("raw",f.add(f.v("start"),f.v("end")))
    ordinary=f.both(f.cmp("ge",ch,32),f.both(f.cmp("ne",ch,34),f.cmp("ne",ch,92)))
    f.branch(ordinary,"run_scan","run_ready",
             yes_args=(f.v("start"),f.v("length"),f.v("begin"),f.add(f.v("end"),1)),
             no_args=tuple(f.v(k) for k in ("start","length","begin","end")))
    f.block("run_ready","start","length","begin","end")
    # Preserve the old sticky error and final cursor even for private helper
    # measurement probes starting near u64::MAX. The old one-byte loop consumes
    # every representable position before its first overflowing reservation.
    f.branch(f.eq(f.get("error"),0),"run_reserve","run_resume",
             yes_args=tuple(f.v(k) for k in ("start","length","begin","end")),
             no_args=(f.v("start"),f.v("length"),f.v("end")))
    f.block("run_reserve","start","length","begin","end")
    amount=f.sub(f.v("end"),f.v("begin"))
    f.call("ja_mput",f.v("scratch"),f.c(24),amount)
    at=f.callp("ja_reserve")
    f.branch(f.eq(at,U64),"run_overflow","run_reserved",
             yes_args=(f.v("start"),f.v("length"),f.v("end")),
             no_args=(f.v("start"),f.v("length"),f.v("begin"),f.v("end"),at,amount))
    f.block("run_overflow","start","length","end")
    f.put("cursor",U64)
    f.jump("run_resume",f.v("start"),f.v("length"),f.v("end"))
    f.block("run_reserved","start","length","begin","end","at","amount")
    f.branch(f.eq(f.get("phase"),1),"run_copy","run_resume",
             yes_args=tuple(f.v(k) for k in ("start","length","begin","end","at","amount")),
             no_args=(f.v("start"),f.v("length"),f.v("end")))
    f.block("run_copy","start","length","begin","end","at","amount")
    target=f.cast(f.v("at"),"usize")
    source=f.cast(f.add(f.v("start"),f.v("begin")),"usize")
    count=f.cast(f.v("amount"),"usize")
    f.lines.append("  _ = buffer.copy_range("+",".join((f.v("ctx"),f.v("raw"),target,source,count))+")")
    f.jump("run_resume",f.v("start"),f.v("length"),f.v("end"))
    f.block("run_resume","start","length","end")
    f.jump("loop",f.v("start"),f.v("length"),f.v("end"))
    f.block("control_byte","start","length","i","byte")
    ch=f.v("byte")
    short=f.select(f.eq(ch,8),98,0)
    for value,escaped in ((9,116),(10,110),(12,102),(13,114)):
        short=f.select(f.eq(ch,value),escaped,short)
    f.branch(f.cmp("ne",short,0),"short_control","hex_control",
             yes_args=(f.v("start"),f.v("length"),f.v("i"),short),
             no_args=(f.v("start"),f.v("length"),f.v("i"),ch))
    f.block("short_control","start","length","i","escaped")
    f.word(f.op("bit.or",92,f.op("int.shl.checked",f.v("escaped"),8)),2)
    f.jump("next",f.v("start"),f.v("length"),f.v("i"))
    f.block("hex_control","start","length","i","byte")
    hi=f.op("int.shr.checked",f.v("byte"),4);lo=f.op("bit.and",f.v("byte"),15)
    hi=f.select(f.cmp("lt",hi,10),f.add(hi,48),f.add(hi,87))
    lo=f.select(f.cmp("lt",lo,10),f.add(lo,48),f.add(lo,87))
    word=f.op("bit.or",int.from_bytes(b"\\u00","little"),f.op("int.shl.checked",hi,32))
    word=f.op("bit.or",word,f.op("int.shl.checked",lo,40));f.word(word,6)
    f.jump("next",f.v("start"),f.v("length"),f.v("i"))
    f.block("next","start","length","i")
    f.jump("loop",f.v("start"),f.v("length"),f.add(f.v("i"),1))
    f.block("close");f.word(34,1);f.ret();f.finish()
def record():
    f=E("ja_record")
    f.literal(b'{"ts_unix_ms":')
    length=f.call("bt_u128",f.v("scratch"),f.c(64),f.rget(96),f.rget(104),f.c(0))
    f.call("ja_digits",*f.base(),length)
    f.literal(b',"task_id":')
    length=f.call("bt_u64",f.v("scratch"),f.c(64),f.rget(112),f.c(0))
    f.call("ja_digits",*f.base(),length)
    for i,name in enumerate(NAMES):
        f.literal(b',"'+name.encode()+b'":')
        if i==0:
            f.call("ja_string",*f.base(),f.c(i))
        else:
            present=f.cmp("ne",f.op("bit.and",f.rget(120),1<<i),0)
            f.branch(present,"string_"+str(i),"null_"+str(i))
            f.block("string_"+str(i));f.call("ja_string",*f.base(),f.c(i));f.jump("next_"+str(i))
            f.block("null_"+str(i));f.literal(b"null");f.jump("next_"+str(i))
            f.block("next_"+str(i))
    f.literal(b"}");f.ret();f.finish()
def generate():
    SOURCE.clear();entry();helpers();admission();reserve_and_word();digits();strings();record()
    return "hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ack_record_encode_v1\n"+"\n".join(SOURCE)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--check",action="store_true");args=parser.parse_args()
    raw=generate()
    if args.check:
        if not TARGET.is_file() or TARGET.read_text()!=raw:raise SystemExit("Ack serializer authored HIA differs")
        print("Ack serializer HIA authoring exact")
    else:
        TARGET.parent.mkdir(parents=True,exist_ok=True);TARGET.write_text(raw)
        print("Wrote",TARGET.relative_to(ROOT),len(raw.encode()),"bytes")
if __name__=="__main__":main()
