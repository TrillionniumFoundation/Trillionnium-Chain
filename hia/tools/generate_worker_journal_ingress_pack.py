"""Author genuine HIA for the exact typed-read ingress view to encoder wire bridge.

The generated program validates and measures the private producer container,
then copies complete typed records without host serialization or early JSON limits.
"""
from pathlib import Path
import json
PROGRAM=["hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ingress_pack_v1"]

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
        return self.call("tr_get", buf, self.c(at))

    def put(self, buf, at, value):
        return self.call("tr_put", buf, self.c(at), value)

    def jump(self, block, *args):
        self.lines.append(f"  jump {block}({','.join(args)})")

    def branch(self, condition, yes, ya, no, na):
        self.lines.append(f"  branch {condition} {yes}({','.join(ya)}) {no}({','.join(na)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def finish(self):
        PROGRAM.extend(self.lines + ["end"])


def length(f,buf):
    return f.cast(f.op("usize","buffer.len",buf),"u64")

def both(f,a,b):
    return f.op("bool","bool.and",a,b)

def either(f,a,b):
    return f.op("bool","bool.or",a,b)

def all_of(f, conditions):
    result=conditions[0]
    for condition in conditions[1:]:result=both(f,result,condition)
    return result

def read(f, blob, at):
    return f.call("tr_read",blob,f.c(at) if isinstance(at,int) else at)

def aligned(f, value):
    return f.op("u64","bit.and",f.add(value,f.c(7)),f.c(0xfffffffffffffff8))

BAD=0xffffffffffffffff
VIEW=int.from_bytes(b"WJTRD01\0","little")
RECORD=int.from_bytes(b"WJINGD01","little")
WIRE=int.from_bytes(b"WJINGE01","little")

f=Function("f0",["readbuf","mutbuf","mutbuf"],"u32")
blob,out,work=f.input
f.branch(f.cmp("ge",length(f,work),f.c(64)),"measure",[blob,out,work],"workspace",[])
f.block("workspace",[]);f.ret(f.c(0xfffffffb,"u32"))
blob,out,work=f.block("measure",["readbuf","mutbuf","mutbuf"])
needed=f.call("jip_measure",blob)
f.branch(f.cmp("ne",needed,f.c(BAD)),"measured",[blob,out,work,needed],"malformed",[])
f.block("malformed",[]);f.ret(f.c(0xffffffff,"u32"))
blob,out,work,needed=f.block("measured",["readbuf","mutbuf","mutbuf","u64"])
for at,value in ((0,needed),(8,read(f,blob,24)),(16,read(f,blob,32)),(24,length(f,blob)),(32,f.c(1))):
    f.put(work,at,value)
for at in (40,48,56):f.put(work,at,f.c(0))
f.branch(f.cmp("ge",length(f,out),needed),"publish",[blob,out,needed],"short",[])
f.block("short",[]);f.ret(f.c(0xfffffffe,"u32"))
blob,out,needed=f.block("publish",["readbuf","mutbuf","u64"])
observed=f.call("jip_emit",blob,out)
f.ret(f.cast(observed,"u32"));f.finish()

# Validation performs no writes. All additions are bounded by admitted spans,
# the fixed 100000 records, or the decoder's raw_length+2048 output contract.
f=Function("jip_measure",["readbuf"])
blob,=f.input;n=length(f,blob)
f.branch(f.cmp("ge",n,f.c(160)),"header",[blob,n],"bad",[])
blob,n=f.block("header",["readbuf","u64"])
count=read(f,blob,24);raw=read(f,blob,32);physical=read(f,blob,40)
conditions=[f.cmp("eq",read(f,blob,0),f.c(VIEW)),f.cmp("eq",read(f,blob,8),n),
    f.cmp("eq",read(f,blob,16),f.c(2)),f.cmp("le",count,f.c(100000)),
    f.cmp("le",raw,f.c(67108864)),f.cmp("ge",physical,count),f.cmp("le",physical,raw),
    f.cmp("eq",read(f,blob,48),f.c(160)),f.cmp("eq",read(f,blob,56),f.c(40)),
    f.cmp("eq",read(f,blob,72),f.c(256)),f.cmp("eq",read(f,blob,80),f.c(67108864)),
    f.cmp("eq",read(f,blob,88),f.c(100000)),f.cmp("eq",read(f,blob,96),f.c(1)),
    f.cmp("ge",read(f,blob,104),n),f.cmp("le",read(f,blob,128),f.c(1))]
for at in (136,144,152):conditions.append(f.cmp("eq",read(f,blob,at),f.c(0)))
f.branch(all_of(f,conditions),"payload",[blob,n,count],"bad",[])
blob,n,count=f.block("payload",["readbuf","u64","u64"])
payload=f.add(f.c(160),f.op("u64","int.mul.wrap",count,f.c(40)))
conditions=[f.cmp("eq",read(f,blob,64),payload),f.cmp("le",payload,n)]
f.branch(all_of(f,conditions),"loop",[blob,n,count,f.c(0),payload,f.c(0),f.c(0),f.c(16)],"bad",[])
types=["readbuf"]+["u64"]*7
blob,n,count,index,previous,raw_end,line,needed=f.block("loop",types)
f.branch(f.cmp("lt",index,count),"record",[blob,n,count,index,previous,raw_end,line,needed],"done",[n,previous,needed])
blob,n,count,index,previous,raw_end,line,needed=f.block("record",types)
at=f.add(f.c(160),f.op("u64","int.mul.wrap",index,f.c(40)))
body=f.call("jip_record",blob,at,previous,raw_end,line)
f.branch(f.cmp("ne",body,f.c(BAD)),"next",[blob,n,count,index,at,needed,body],"bad",[])
blob,n,count,index,at,needed,body=f.block("next",["readbuf"]+["u64"]*6)
next_end=f.add(read(f,blob,f.add(at,f.c(24))),read(f,blob,f.add(at,f.c(32))))
next_raw=f.add(read(f,blob,f.add(at,f.c(8))),read(f,blob,f.add(at,f.c(16))))
f.jump("loop",blob,n,count,f.add(index,f.c(1)),next_end,next_raw,read(f,blob,at),f.add(needed,body))
n,previous,needed=f.block("done",["u64"]*3)
f.branch(f.cmp("eq",previous,n),"success",[needed],"bad",[])
needed,=f.block("success",["u64"]);f.ret(needed)
f.block("bad",[]);f.ret(f.c(BAD));f.finish()

f=Function("jip_record",["readbuf"]+["u64"]*4)
blob,at,previous,raw_end,line=f.input
n=length(f,blob);raw=read(f,blob,32);physical=read(f,blob,at)
offset=read(f,blob,f.add(at,f.c(8)));size=read(f,blob,f.add(at,f.c(16)))
encoded=read(f,blob,f.add(at,f.c(24)));length_=read(f,blob,f.add(at,f.c(32)))
conditions=[f.cmp("gt",physical,line),f.cmp("le",physical,read(f,blob,40)),
    f.cmp("ge",offset,raw_end),f.cmp("le",offset,raw),f.cmp("ge",size,f.c(1)),
    f.cmp("eq",encoded,aligned(f,previous)),f.cmp("le",encoded,n),f.cmp("ge",length_,f.c(272))]
f.branch(all_of(f,conditions),"bounds",[blob,previous,offset,size,encoded,length_],"bad",[])
blob,previous,offset,size,encoded,length_=f.block("bounds",["readbuf"]+["u64"]*5)
conditions=[f.cmp("le",size,f.sub(read(f,blob,32),offset)),
    f.cmp("le",length_,f.sub(length(f,blob),encoded)),f.cmp("le",length_,f.add(size,f.c(2048)))]
f.branch(all_of(f,conditions),"record_header",[blob,previous,encoded,length_],"bad",[])
blob,previous,encoded,length_=f.block("record_header",["readbuf"]+["u64"]*3)
def field(offset):return read(f,blob,f.add(encoded,f.c(offset)))
conditions=[f.cmp("eq",field(0),f.c(RECORD)),f.cmp("eq",field(8),length_),
    f.cmp("eq",field(32),f.c(0)),f.cmp("eq",field(40),f.c(0)),
    f.cmp("eq",field(96),f.c(256)),f.cmp("eq",field(104),f.sub(length_,f.c(256))),
    f.cmp("eq",field(256),f.c(WIRE)),f.cmp("eq",field(264),f.c(1)),
    f.cmp("eq",f.call("jip_zero",blob,previous,encoded),f.c(1))]
f.branch(all_of(f,conditions),"success",[length_],"bad",[])
length_,=f.block("success",["u64"]);f.ret(f.sub(length_,f.c(272)))
f.block("bad",[]);f.ret(f.c(BAD));f.finish()

f=Function("jip_zero",["readbuf","u64","u64"])
blob,at,end=f.input;f.jump("loop",blob,at,end)
blob,at,end=f.block("loop",["readbuf","u64","u64"])
f.branch(f.cmp("lt",at,end),"byte",[blob,at,end],"yes",[])
blob,at,end=f.block("byte",["readbuf","u64","u64"])
f.branch(f.cmp("eq",f.load(blob,at),f.c(0,"u8")),"loop",[blob,f.add(at,f.c(1)),end],"no",[])
f.block("yes",[]);f.ret(f.c(1));f.block("no",[]);f.ret(f.c(0));f.finish()

# All typed fields were produced by the genuine decoder; copying preserves
# their exact representation and declaration order. The encoder independently
# validates this wire before doing any filesystem work.
f=Function("jip_emit",["readbuf","mutbuf"])
blob,out=f.input;count=read(f,blob,24)
f.put(out,0,f.c(WIRE));f.put(out,8,count)
f.jump("record",blob,out,count,f.c(0),f.c(16))
blob,out,count,index,position=f.block("record",["readbuf","mutbuf","u64","u64","u64"])
f.branch(f.cmp("lt",index,count),"begin",[blob,out,count,index,position],"done",[position])
blob,out,count,index,position=f.block("begin",["readbuf","mutbuf","u64","u64","u64"])
at=f.add(f.c(160),f.op("u64","int.mul.wrap",index,f.c(40)))
start=f.add(read(f,blob,f.add(at,f.c(24))),f.c(272))
end=f.add(read(f,blob,f.add(at,f.c(24))),read(f,blob,f.add(at,f.c(32))))
f.jump("copy",blob,out,count,index,position,start,end)
types=["readbuf","mutbuf"]+["u64"]*5
blob,out,count,index,position,start,end=f.block("copy",types)
f.branch(f.cmp("lt",start,end),"byte",[blob,out,count,index,position,start,end],"record",[blob,out,count,f.add(index,f.c(1)),position])
blob,out,count,index,position,start,end=f.block("byte",types)
f.store(out,position,f.load(blob,start))
f.jump("copy",blob,out,count,index,f.add(position,f.c(1)),f.add(start,f.c(1)),end)
position,=f.block("done",["u64"]);f.ret(position);f.finish()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",required=True)
    args=parser.parse_args();Path(args.output).write_text("\n".join(PROGRAM)+"\n")

