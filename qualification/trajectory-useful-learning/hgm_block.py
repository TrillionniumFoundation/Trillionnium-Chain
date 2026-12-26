"""Development assembly specialization. Retain the HGM1 validator and wire layout."""
from pathlib import Path
import hashlib

ROOT=Path(__file__).resolve().parent
ORIGINAL="e9ffb86a538a36a79fa9d91c5c9ca855746534c9bc4bf6a5047c0d3f09156d51"
TYPES={"i":"readbuf","o":"mutbuf","v":"u64","k":"u64"}


def generate(width):
    raw=(ROOT/"hgm.hepta").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ORIGINAL or width not in (2,4,8):
        raise ValueError("unexpected scalar assembly or width")
    s=raw.decode()
    lines=[s[:s.index("block element(")].rstrip()]
    def block(name,prefix,fields,n=0):
        args=[prefix+j+":"+TYPES.get(j,"usize") for j in fields]
        args.extend(prefix+str(j)+":u64" for j in range(n))
        lines.append(f"block {name}("+",".join(args)+")")
    def ins(line):
        lines.append("  "+line)
    def num(name,value,t="usize"):
        ins(f'{name}:{t} = const() {{"value":{value}}}')
    def add(name,x,y,t="usize"):
        ins(f"{name}:{t} = int.add.wrap({x},{y})")
    def read(key,buf,idx):
        ins(f'{key}:u64 = call({buf},{idx}) {{"function":"get16"}}')
    def signed(key,x,q):
        ins(f"{key}:u64 = int.sub.wrap({x},{q})")
    def tail(prefix,n):
        return "".join(","+prefix+str(j) for j in range(n))
    def writes(buf,start,keys,target):
        num(target+"eight",8)
        pos=start
        for j,key in enumerate(keys):
            ins(f'{target}sent{j}:u32 = call({buf},{pos},{key}) {{"function":"hr_write"}}')
            nxt=target+"after"+str(j)
            add(nxt,pos,target+"eight")
            pos=nxt
        return pos
    block("element","fx","ionrcw")
    num("maxcol",98-2*width)
    num("first",8)
    num("empty",0,"u64")
    ins("ok_tile:bool = compare.le(fxc,maxcol)")
    ins("branch ok_tile tile(fxi,fxo,fxn,fxr,fxc,fxw,first"+",empty"*width+") scalar(fxi,fxo,fxn,fxr,fxc,fxw)")
    block("scalar","short","ionrcw")
    num("limitcol",98)
    num("initial",8)
    num("nil",0,"u64")
    ins("isgram:bool = compare.lt(shortc,limitcol)")
    ins("branch isgram dot(shorti,shorto,shortn,shortr,shortc,shortw,initial,nil) hist(shorti,shorto,shortn,shortr,shortw,initial"+",nil"*10+")")
    block("tile","t","ionrcwp",width)
    add("lpos","tp","tr")
    read("leftraw","ti","lpos")
    num("tq",4096,"u64")
    signed("lhs","leftraw","tq")
    add("right0","tp","tc")
    num("ttwo",2)
    for j in range(width):
        if j:
            add(f"right{j}",f"right{j-1}","ttwo")
        read(f"vr{j}","ti",f"right{j}")
        signed(f"rhs{j}",f"vr{j}","tq")
        ins(f"product{j}:u64 = int.mul.wrap(lhs,rhs{j})")
        add(f"tsum{j}",f"t{j}",f"product{j}","u64")
    num("tstep",100)
    add("tmore","tp","tstep")
    ins("tdone:bool = compare.eq(tmore,tn)")
    vv=tail("tsum",width)
    ins("branch tdone send(ti,to,tn,tr,tc,tw"+vv+") tile(ti,to,tn,tr,tc,tw,tmore"+vv+")")
    block("send","b","ionrcw",width)
    pos=writes("bo","bw",["b"+str(j) for j in range(width)],"emit")
    num("bsize",2*width)
    add("bnext","bc","bsize")
    ins("jump element(bi,bo,bn,br,bnext,"+pos+")")
    lines.append(s[s.index("block dot("):s.index("block cross(")].rstrip())
    block("hist","h","ionrwp",10)
    num("hoff",98)
    add("hlabel","hp","hoff")
    add("hcoord","hp","hr")
    read("hy","hi","hlabel")
    read("hvraw","hi","hcoord")
    num("hbias",4096,"u64")
    signed("hval","hvraw","hbias")
    num("hinc",100)
    add("hp2","hp","hinc")
    for j in range(10):
        num(f"bucket{j}",j,"u64")
        ins(f"equal{j}:bool = compare.eq(hy,bucket{j})")
        add(f"candidate{j}",f"h{j}","hval","u64")
        ins(f"total{j}:u64 = select(equal{j},candidate{j},h{j})")
    ins("hstop:bool = compare.eq(hp2,hn)")
    args="hi,ho,hn,hr,hw"
    ins("branch hstop dump("+args+tail("total",10)+") hist("+args+",hp2"+tail("total",10)+")")
    block("dump","data","ionrw",10)
    pos=writes("datao","dataw",["data"+str(j) for j in range(10)],"hand")
    ins("jump new_row(datai,datao,datan,datar,"+pos+")")
    lines.append(s[s.index("block save("):].rstrip())
    return ("\n".join(lines)+"\n").encode()
