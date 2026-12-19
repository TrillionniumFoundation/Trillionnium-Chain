"""Author genuine HIA accepted-task set projection and exact membership.

Runtime filtering, unsigned heapsort, deduplication and binary search are HIA.
"""
from pathlib import Path
import json
PROGRAM=["hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ack_set_v1"]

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
ACK=int.from_bytes(b"WJACKR01","little")
SET=int.from_bytes(b"WJACKS01","little")
ACCEPTED=int.from_bytes(b"accepted","little")

def item_at(f,index):return f.add(f.c(64),f.op("u64","int.mul.wrap",index,f.c(8)))
def item(f,work,index):return f.call("tr_get",work,item_at(f,index))
def write_item(f,work,index,value):return f.call("tr_put",work,item_at(f,index),value)

f=Function("f0",["readbuf","mutbuf","mutbuf"],"u32")
blob,out,work=f.input
f.branch(f.cmp("ge",length(f,work),f.c(64)),"validate",[blob,out,work],"workspace",[])
f.block("workspace",[]);f.ret(f.c(0xfffffffb,"u32"))
blob,out,work=f.block("validate",["readbuf","mutbuf","mutbuf"])
count=f.call("jas_validate",blob)
f.branch(f.cmp("ne",count,f.c(BAD)),"capacity",[blob,out,work,count],"malformed",[])
f.block("malformed",[]);f.ret(f.c(0xffffffff,"u32"))
blob,out,work,count=f.block("capacity",["readbuf","mutbuf","mutbuf","u64"])
needed_work=f.add(f.c(64),f.op("u64","int.mul.wrap",count,f.c(8)))
f.branch(f.cmp("ge",length(f,work),needed_work),"gather",[blob,out,work,count,needed_work],"workspace",[])
blob,out,work,count,needed_work=f.block("gather",["readbuf","mutbuf","mutbuf","u64","u64"])
accepted=f.call("jas_gather",blob,work,count)
f.call("jas_sort",work,accepted)
unique=f.call("jas_unique",work,accepted)
needed=f.add(f.c(16),f.op("u64","int.mul.wrap",unique,f.c(8)))
for at,value in ((0,needed),(8,count),(16,accepted),(24,unique),(32,needed_work),(40,f.c(1)),(48,f.c(0)),(56,f.c(0))):
    f.put(work,at,value)
f.branch(f.cmp("ge",length(f,out),needed),"publish",[out,work,unique,needed],"short",[])
f.block("short",[]);f.ret(f.c(0xfffffffe,"u32"))
out,work,unique,needed=f.block("publish",["mutbuf","mutbuf","u64","u64"])
f.put(out,0,f.c(SET));f.put(out,8,unique)
f.jump("copy",out,work,unique,needed,f.c(0))
types=["mutbuf","mutbuf","u64","u64","u64"]
out,work,unique,needed,index=f.block("copy",types)
f.branch(f.cmp("lt",index,unique),"item",[out,work,unique,needed,index],"done",[needed])
out,work,unique,needed,index=f.block("item",types)
at=f.add(f.c(16),f.op("u64","int.mul.wrap",index,f.c(8)))
f.call("tr_put",out,at,item(f,work,index));f.jump("copy",out,work,unique,needed,f.add(index,f.c(1)))
needed,=f.block("done",["u64"]);f.ret(f.cast(needed,"u32"));f.finish()

f=Function("jas_validate",["readbuf"])
blob,=f.input;n=length(f,blob)
f.branch(f.cmp("ge",n,f.c(160)),"header",[blob,n],"bad",[])
blob,n=f.block("header",["readbuf","u64"])
count=read(f,blob,24);raw=read(f,blob,32);physical=read(f,blob,40)
conditions=[f.cmp("eq",read(f,blob,0),f.c(VIEW)),f.cmp("eq",read(f,blob,8),n),
    f.cmp("eq",read(f,blob,16),f.c(1)),f.cmp("le",count,f.c(100000)),
    f.cmp("le",raw,f.c(67108864)),f.cmp("ge",physical,count),f.cmp("le",physical,raw),
    f.cmp("eq",read(f,blob,48),f.c(160)),f.cmp("eq",read(f,blob,56),f.c(40)),
    f.cmp("eq",read(f,blob,72),f.c(256)),f.cmp("eq",read(f,blob,80),f.c(67108864)),
    f.cmp("eq",read(f,blob,88),f.c(100000)),f.cmp("eq",read(f,blob,96),f.c(1)),
    f.cmp("ge",read(f,blob,104),n),f.cmp("le",read(f,blob,128),f.c(1))]
for at in (136,144,152):conditions.append(f.cmp("eq",read(f,blob,at),f.c(0)))
f.branch(all_of(f,conditions),"payload",[blob,n,count],"bad",[])
blob,n,count=f.block("payload",["readbuf","u64","u64"])
payload=f.add(f.c(160),f.op("u64","int.mul.wrap",count,f.c(40)))
f.branch(all_of(f,[f.cmp("eq",read(f,blob,64),payload),f.cmp("le",payload,n)]),
         "loop",[blob,n,count,f.c(0),payload,f.c(0),f.c(0)],"bad",[])
types=["readbuf"]+["u64"]*6
blob,n,count,index,previous,raw_end,line=f.block("loop",types)
f.branch(f.cmp("lt",index,count),"record",[blob,n,count,index,previous,raw_end,line],"done",[n,count,previous])
blob,n,count,index,previous,raw_end,line=f.block("record",types)
at=f.add(f.c(160),f.op("u64","int.mul.wrap",index,f.c(40)))
valid=f.call("jas_record",blob,at,previous,raw_end,line)
f.branch(f.cmp("eq",valid,f.c(1)),"next",[blob,n,count,index,at],"bad",[])
blob,n,count,index,at=f.block("next",["readbuf"]+["u64"]*4)
next_end=f.add(read(f,blob,f.add(at,f.c(24))),read(f,blob,f.add(at,f.c(32))))
next_raw=f.add(read(f,blob,f.add(at,f.c(8))),read(f,blob,f.add(at,f.c(16))))
f.jump("loop",blob,n,count,f.add(index,f.c(1)),next_end,next_raw,read(f,blob,at))
n,count,previous=f.block("done",["u64"]*3)
f.branch(f.cmp("eq",previous,n),"success",[count],"bad",[])
count,=f.block("success",["u64"]);f.ret(count)
f.block("bad",[]);f.ret(f.c(BAD));f.finish()

f=Function("jas_record",["readbuf"]+["u64"]*4)
blob,at,previous,raw_end,line=f.input
n=length(f,blob);raw=read(f,blob,32);physical=read(f,blob,at)
offset=read(f,blob,f.add(at,f.c(8)));size=read(f,blob,f.add(at,f.c(16)))
encoded=read(f,blob,f.add(at,f.c(24)));length_=read(f,blob,f.add(at,f.c(32)))
conditions=[f.cmp("gt",physical,line),f.cmp("le",physical,read(f,blob,40)),f.cmp("ge",offset,raw_end),
    f.cmp("le",offset,raw),f.cmp("ge",size,f.c(1)),f.cmp("eq",encoded,aligned(f,previous)),
    f.cmp("le",encoded,n),f.cmp("ge",length_,f.c(256))]
f.branch(all_of(f,conditions),"bounds",[blob,previous,offset,size,encoded,length_],"bad",[])
blob,previous,offset,size,encoded,length_=f.block("bounds",["readbuf"]+["u64"]*5)
conditions=[f.cmp("le",size,f.sub(read(f,blob,32),offset)),
    f.cmp("le",length_,f.sub(length(f,blob),encoded)),f.cmp("le",length_,f.add(size,f.c(1024)))]
f.branch(all_of(f,conditions),"record_header",[blob,previous,encoded,length_],"bad",[])
blob,previous,encoded,length_=f.block("record_header",["readbuf"]+["u64"]*3)
def field(offset):return read(f,blob,f.add(encoded,f.c(offset)))
arena=field(208);presence=field(120);status_offset=field(128);status_size=field(136)
conditions=[f.cmp("eq",field(0),f.c(ACK)),f.cmp("eq",field(8),length_),
    f.cmp("eq",field(32),f.c(0)),f.cmp("eq",field(40),f.c(0)),
    f.cmp("eq",arena,f.sub(length_,f.c(256))),f.cmp("le",presence,f.c(31)),
    f.cmp("eq",f.op("u64","bit.and",presence,f.c(1)),f.c(1)),f.cmp("le",status_offset,arena),
    f.cmp("eq",f.call("jas_zero",blob,previous,encoded),f.c(1))]
f.branch(all_of(f,conditions),"status_span",[arena,status_offset,status_size],"bad",[])
arena,status_offset,status_size=f.block("status_span",["u64"]*3)
f.branch(f.cmp("le",status_size,f.sub(arena,status_offset)),"yes",[],"bad",[])
f.block("yes",[]);f.ret(f.c(1));f.block("bad",[]);f.ret(f.c(0));f.finish()

f=Function("jas_zero",["readbuf","u64","u64"])
blob,at,end=f.input;f.jump("loop",blob,at,end)
blob,at,end=f.block("loop",["readbuf","u64","u64"])
f.branch(f.cmp("lt",at,end),"byte",[blob,at,end],"yes",[])
blob,at,end=f.block("byte",["readbuf","u64","u64"])
f.branch(f.cmp("eq",f.load(blob,at),f.c(0,"u8")),"loop",[blob,f.add(at,f.c(1)),end],"no",[])
f.block("yes",[]);f.ret(f.c(1));f.block("no",[]);f.ret(f.c(0));f.finish()

f=Function("jas_gather",["readbuf","mutbuf","u64"])
blob,work,count=f.input;f.jump("loop",blob,work,count,f.c(0),f.c(0))
types=["readbuf","mutbuf"]+["u64"]*3
blob,work,count,index,accepted=f.block("loop",types)
f.branch(f.cmp("lt",index,count),"record",[blob,work,count,index,accepted],"done",[accepted])
blob,work,count,index,accepted=f.block("record",types)
entry=f.add(f.c(160),f.op("u64","int.mul.wrap",index,f.c(40)))
record=read(f,blob,f.add(entry,f.c(24)))
size=read(f,blob,f.add(record,f.c(136)))
f.branch(f.cmp("eq",size,f.c(8)),"status",[blob,work,count,index,accepted,record],"loop",[blob,work,count,f.add(index,f.c(1)),accepted])
blob,work,count,index,accepted,record=f.block("status",types+["u64"])
at=f.add(f.add(record,f.c(256)),read(f,blob,f.add(record,f.c(128))))
f.branch(f.cmp("eq",read(f,blob,at),f.c(ACCEPTED)),"take",[blob,work,count,index,accepted,record],"loop",[blob,work,count,f.add(index,f.c(1)),accepted])
blob,work,count,index,accepted,record=f.block("take",types+["u64"])
write_item(f,work,accepted,read(f,blob,f.add(record,f.c(112))))
f.jump("loop",blob,work,count,f.add(index,f.c(1)),f.add(accepted,f.c(1)))
accepted,=f.block("done",["u64"]);f.ret(accepted);f.finish()

# Unsigned in-place heapsort gives a bounded O(n log n) projection, independent
# of task-id hash collisions. No allocation or host sorting occurs at runtime.
f=Function("jas_sift",["mutbuf","u64","u64"])
work,root,end=f.input;f.jump("loop",work,root,end)
work,root,end=f.block("loop",["mutbuf","u64","u64"])
child=f.add(f.op("u64","int.mul.wrap",root,f.c(2)),f.c(1))
f.branch(f.cmp("lt",child,end),"right",[work,root,end,child],"done",[])
work,root,end,child=f.block("right",["mutbuf","u64","u64","u64"])
right=f.add(child,f.c(1))
f.branch(f.cmp("lt",right,end),"choose",[work,root,end,child,right],"compare",[work,root,end,child])
work,root,end,child,right=f.block("choose",["mutbuf"]+["u64"]*4)
child=f.op("u64","select",f.cmp("gt",item(f,work,right),item(f,work,child)),right,child)
f.jump("compare",work,root,end,child)
work,root,end,child=f.block("compare",["mutbuf"]+["u64"]*3)
a=item(f,work,root);b=item(f,work,child)
f.branch(f.cmp("lt",a,b),"swap",[work,root,end,child,a,b],"done",[])
work,root,end,child,a,b=f.block("swap",["mutbuf"]+["u64"]*5)
write_item(f,work,root,b);write_item(f,work,child,a);f.jump("loop",work,child,end)
f.block("done",[]);f.ret(f.c(0));f.finish()

f=Function("jas_sort",["mutbuf","u64"])
work,count=f.input;half=f.op("u64","int.shr.checked",count,f.c(1))
f.jump("build",work,count,half)
work,count,at=f.block("build",["mutbuf","u64","u64"])
f.branch(f.cmp("gt",at,f.c(0)),"sift",[work,count,at],"extract",[work,count])
work,count,at=f.block("sift",["mutbuf","u64","u64"])
previous=f.sub(at,f.c(1));f.call("jas_sift",work,previous,count);f.jump("build",work,count,previous)
work,end=f.block("extract",["mutbuf","u64"])
f.branch(f.cmp("gt",end,f.c(1)),"swap",[work,end],"done",[])
work,end=f.block("swap",["mutbuf","u64"])
last=f.sub(end,f.c(1));a=item(f,work,f.c(0));b=item(f,work,last)
write_item(f,work,f.c(0),b);write_item(f,work,last,a)
f.call("jas_sift",work,f.c(0),last);f.jump("extract",work,last)
f.block("done",[]);f.ret(f.c(0));f.finish()

f=Function("jas_unique",["mutbuf","u64"])
work,count=f.input;f.jump("loop",work,count,f.c(0),f.c(0),f.c(0))
types=["mutbuf"]+["u64"]*4
work,count,index,unique,previous=f.block("loop",types)
f.branch(f.cmp("lt",index,count),"item",[work,count,index,unique,previous],"done",[unique])
work,count,index,unique,previous=f.block("item",types)
value=item(f,work,index)
take=either(f,f.cmp("eq",index,f.c(0)),f.cmp("ne",value,previous))
f.branch(take,"take",[work,count,index,unique,value],"loop",[work,count,f.add(index,f.c(1)),unique,previous])
work,count,index,unique,value=f.block("take",types)
write_item(f,work,unique,value);f.jump("loop",work,count,f.add(index,f.c(1)),f.add(unique,f.c(1)),value)
unique,=f.block("done",["u64"]);f.ret(unique);f.finish()

SET_PROGRAM=PROGRAM
PROGRAM=["hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ack_contains_v1"]

f=Function("f0",["readbuf","mutbuf","mutbuf"],"u32")
values,query,out=f.input
f.branch(f.cmp("ge",length(f,out),f.c(8)),"lengths",[values,query,out],"short",[])
f.block("short",[]);f.ret(f.c(0xfffffffe,"u32"))
values,query,out=f.block("lengths",["readbuf","mutbuf","mutbuf"])
valid=all_of(f,[f.cmp("ge",length(f,values),f.c(16)),f.cmp("eq",length(f,query),f.c(8))])
f.branch(valid,"header",[values,query,out],"bad",[])
values,query,out=f.block("header",["readbuf","mutbuf","mutbuf"])
count=read(f,values,8)
f.branch(all_of(f,[f.cmp("eq",read(f,values,0),f.c(SET)),f.cmp("le",count,f.c(100000))]),
         "extent",[values,query,out,count],"bad",[])
values,query,out,count=f.block("extent",["readbuf","mutbuf","mutbuf","u64"])
needed=f.add(f.c(16),f.op("u64","int.mul.wrap",count,f.c(8)))
f.branch(f.cmp("eq",needed,length(f,values)),"order",[values,query,out,count,f.c(0),f.c(0)],"bad",[])
types=["readbuf","mutbuf","mutbuf"]+["u64"]*3
values,query,out,count,index,previous=f.block("order",types)
f.branch(f.cmp("lt",index,count),"item",[values,query,out,count,index,previous],"search",[values,out,f.get(query,0),f.c(0),count])
values,query,out,count,index,previous=f.block("item",types)
at=f.add(f.c(16),f.op("u64","int.mul.wrap",index,f.c(8)));value=read(f,values,at)
f.branch(either(f,f.cmp("eq",index,f.c(0)),f.cmp("gt",value,previous)),"order",[values,query,out,count,f.add(index,f.c(1)),value],"bad",[])
types=["readbuf","mutbuf"]+["u64"]*3
values,out,target,low,high=f.block("search",types)
f.branch(f.cmp("lt",low,high),"middle",[values,out,target,low,high],"result",[out,f.c(0)])
values,out,target,low,high=f.block("middle",types)
mid=f.add(low,f.op("u64","int.shr.checked",f.sub(high,low),f.c(1)))
at=f.add(f.c(16),f.op("u64","int.mul.wrap",mid,f.c(8)));value=read(f,values,at)
f.branch(f.cmp("eq",value,target),"result",[out,f.c(1)],"side",[values,out,target,low,high,mid,value])
values,out,target,low,high,mid,value=f.block("side",["readbuf","mutbuf"]+["u64"]*5)
f.branch(f.cmp("lt",value,target),"search",[values,out,target,f.add(mid,f.c(1)),high],"search",[values,out,target,low,mid])
out,result=f.block("result",["mutbuf","u64"]);f.put(out,0,result);f.ret(f.c(0,"u32"))
f.block("bad",[]);f.ret(f.c(0xffffffff,"u32"));f.finish()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set-output",required=True);parser.add_argument("--contains-output",required=True)
    args=parser.parse_args()
    Path(args.set_output).write_text("\n".join(SET_PROGRAM)+"\n")
    Path(args.contains_output).write_text("\n".join(PROGRAM)+"\n")

