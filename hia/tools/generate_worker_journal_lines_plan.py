"""Emit genuine HIA line planning; no runtime parser or whitespace callback."""
from pathlib import Path
import json
PROGRAM=["hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_lines_plan_v1"]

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

# Two complete scans: validate/measure without plan writes, then publish.
f=Function("f0",["readbuf","mutbuf","mutbuf"],"u32")
raw,plan,work=f.input
f.branch(f.cmp("ge",length(f,work),f.c(64)),"extent",[raw,plan,work],"workspace",[])
f.block("workspace",[]);f.ret(f.c(0xfffffffb,"u32"))
raw,plan,work=f.block("extent",["readbuf","mutbuf","mutbuf"])
n=length(f,raw)
f.branch(f.cmp("le",n,f.c(67108864)),"framing",[raw,plan,work,n],"capacity",[])
f.block("capacity",[]);f.ret(f.c(0xfffffffd,"u32"))
raw,plan,work,n=f.block("framing",["readbuf","mutbuf","mutbuf","u64"])
f.branch(f.cmp("eq",n,f.c(0)),"measure",[raw,plan,work],"last",[raw,plan,work,n])
raw,plan,work,n=f.block("last",["readbuf","mutbuf","mutbuf","u64"])
b=f.cast(f.load(raw,f.sub(n,f.c(1))),"u64")
f.branch(f.cmp("eq",b,f.c(10)),"measure",[raw,plan,work],"incomplete",[])
f.block("incomplete",[]);f.ret(f.c(0xfffffffc,"u32"))
raw,plan,work=f.block("measure",["readbuf","mutbuf","mutbuf"])
for at in range(0,64,8):f.put(work,at,f.c(0))
status=f.call("jlp_scan",raw,plan,work)
f.branch(f.cmp("eq",status,f.c(0)),"measured",[raw,plan,work],"failure",[status])
raw,plan,work=f.block("measured",["readbuf","mutbuf","mutbuf"])
count=f.get(work,0);need=f.add(f.c(64),f.op("u64","int.mul.wrap",count,f.c(24)))
f.put(work,32,need)
f.branch(f.cmp("ge",length(f,plan),need),"publish",[raw,plan,work,need],"short",[])
f.block("short",[]);f.ret(f.c(0xfffffffe,"u32"))
raw,plan,work,need=f.block("publish",["readbuf","mutbuf","mutbuf","u64"])
for at,value in [(0,f.c(int.from_bytes(b"WJLINES1","little"))),(8,f.get(work,0)),(16,f.get(work,8)),(24,length(f,raw)),(32,f.get(work,16)),(40,need),(48,f.c(0)),(56,f.c(0))]:f.put(plan,at,value)
f.put(work,24,f.c(1))
status=f.call("jlp_scan",raw,plan,work)
f.jump("failure",status)
status,=f.block("failure",["u64"]);f.ret(f.cast(status,"u32"));f.finish()

# The range form preserves the exact Rust Unicode White_Space set used by
# str::trim. UTF-8 validity is established by the raw reader, not this helper.
f=Function("jlp_blank",["readbuf","u64","u64"])
raw,start,end=f.input;f.jump("loop",raw,start,end)
raw,at,end=f.block("loop",["readbuf","u64","u64"])
f.branch(f.cmp("lt",at,end),"byte",[raw,at,end],"blank",[])
raw,at,end=f.block("byte",["readbuf","u64","u64"])
a=f.call("jn_peek",raw,at,end)
ascii_=either(f,f.cmp("eq",a,f.c(32)),both(f,f.cmp("ge",a,f.c(9)),f.cmp("le",a,f.c(13))))
f.branch(ascii_,"loop",[raw,f.add(at,f.c(1)),end],"unicode",[raw,at,end,a])
raw,at,end,a=f.block("unicode",["readbuf","u64","u64","u64"])
b=f.call("jn_peek",raw,f.add(at,f.c(1)),end);c=f.call("jn_peek",raw,f.add(at,f.c(2)),end)
two=both(f,f.cmp("eq",a,f.c(194)),either(f,f.cmp("eq",b,f.c(133)),f.cmp("eq",b,f.c(160))))
ogham=both(f,both(f,f.cmp("eq",a,f.c(225)),f.cmp("eq",b,f.c(154))),f.cmp("eq",c,f.c(128)))
third=both(f,f.cmp("ge",c,f.c(128)),f.cmp("le",c,f.c(138)))
for value in (168,169,175):third=either(f,third,f.cmp("eq",c,f.c(value)))
range_=both(f,both(f,f.cmp("eq",a,f.c(226)),f.cmp("eq",b,f.c(128))),third)
medium=both(f,both(f,f.cmp("eq",a,f.c(226)),f.cmp("eq",b,f.c(129))),f.cmp("eq",c,f.c(159)))
ideo=both(f,both(f,f.cmp("eq",a,f.c(227)),f.cmp("eq",b,f.c(128))),f.cmp("eq",c,f.c(128)))
white=either(f,either(f,two,ogham),either(f,range_,either(f,medium,ideo)))
step=f.op("u64","select",two,f.c(2),f.c(3))
f.branch(white,"loop",[raw,f.add(at,step),end],"nonblank",[])
f.block("blank",[]);f.ret(f.c(1));f.block("nonblank",[]);f.ret(f.c(0));f.finish()

f=Function("jlp_scan",["readbuf","mutbuf","mutbuf"])
raw,plan,work=f.input
f.jump("line",raw,plan,work,f.c(0),f.c(0),f.c(0),f.c(0),length(f,raw))
types=["readbuf","mutbuf","mutbuf","u64","u64","u64","u64","u64"]
raw,plan,work,start,count,maximum,physical,n=f.block("line",types)
f.branch(f.cmp("lt",start,n),"search",[raw,plan,work,start,count,maximum,physical,n,start],"done",[work,count,maximum,physical])
searchtypes=types+["u64"]
raw,plan,work,start,count,maximum,physical,n,at=f.block("search",searchtypes)
b=f.cast(f.load(raw,at),"u64")
f.branch(f.cmp("eq",b,f.c(10)),"line_end",[raw,plan,work,start,count,maximum,physical,n,at],"search",[raw,plan,work,start,count,maximum,physical,n,f.add(at,f.c(1))])
raw,plan,work,start,count,maximum,physical,n,at=f.block("line_end",searchtypes)
f.branch(f.cmp("gt",at,start),"cr",[raw,plan,work,start,count,maximum,physical,n,at],"trimmed",[raw,plan,work,start,count,maximum,physical,n,at,at])
raw,plan,work,start,count,maximum,physical,n,at=f.block("cr",searchtypes)
previous=f.sub(at,f.c(1));b=f.cast(f.load(raw,previous),"u64")
end=f.op("u64","select",f.cmp("eq",b,f.c(13)),previous,at)
f.jump("trimmed",raw,plan,work,start,count,maximum,physical,n,at,end)
trimtypes=searchtypes+["u64"]
raw,plan,work,start,count,maximum,physical,n,at,end=f.block("trimmed",trimtypes)
blank=f.call("jlp_blank",raw,start,end)
f.branch(f.cmp("eq",blank,f.c(1)),"line",[raw,plan,work,f.add(at,f.c(1)),count,maximum,f.add(physical,f.c(1)),n],"count",[raw,plan,work,start,count,maximum,physical,n,at,end])
raw,plan,work,start,count,maximum,physical,n,at,end=f.block("count",trimtypes)
f.branch(f.cmp("lt",count,f.c(100000)),"record",[raw,plan,work,start,count,maximum,physical,n,at,end],"overflow",[])
f.block("overflow",[]);f.ret(f.c(0xfffffff9))
raw,plan,work,start,count,maximum,physical,n,at,end=f.block("record",trimtypes)
length_=f.sub(end,start);maximum=f.op("u64","select",f.cmp("gt",length_,maximum),length_,maximum)
f.branch(f.cmp("eq",f.get(work,24),f.c(1)),"emit",[raw,plan,work,start,count,maximum,physical,n,at,length_],"line",[raw,plan,work,f.add(at,f.c(1)),f.add(count,f.c(1)),maximum,f.add(physical,f.c(1)),n])
raw,plan,work,start,count,maximum,physical,n,at,length_=f.block("emit",trimtypes)
offset=f.add(f.c(64),f.op("u64","int.mul.wrap",count,f.c(24)))
f.call("tr_put",plan,offset,start);f.call("tr_put",plan,f.add(offset,f.c(8)),length_);f.call("tr_put",plan,f.add(offset,f.c(16)),f.add(physical,f.c(1)))
f.jump("line",raw,plan,work,f.add(at,f.c(1)),f.add(count,f.c(1)),maximum,f.add(physical,f.c(1)),n)
work,count,maximum,physical=f.block("done",["mutbuf","u64","u64","u64"])
f.put(work,0,count);f.put(work,8,maximum);f.put(work,16,physical);f.ret(f.c(0));f.finish()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",required=True)
    args=parser.parse_args();Path(args.output).write_text("\n".join(PROGRAM)+"\n")
