"""Self-contained receiver for the six public relay lines. No fixture import."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import zlib


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).digest()


def strong(tag,data):
    return hashlib.sha512(b"TRNM/Cell/"+tag+b"\0"+data).digest()


def dump(obj):
    return json.dumps(obj,separators=(",",":")).encode("ascii")


def frame(b):
    return len(b).to_bytes(4,"big")+b


def pop(b):
    n = int.from_bytes(b[:4],"big")
    need(len(b)>=4+n,"length")
    return b[4:4+n],b[4+n:]


def read(inbox,root):
    packets = {}
    log = {}
    for v in "PC":
        for i in range(3):
            name = f"{i}{v}.json"
            b = (inbox/name).read_bytes()
            need(b.endswith(b"\n") and b.count(b"\n")==1 and len(b)<15000,"line")
            row = json.loads(b)
            need((row["root"],row["i"],row["v"])==(root,i,v),"declared selection")
            packets[v,i] = row
            log[name] = [len(b),sha(b).hex()]
    return packets,log


def unpack(packets,root):
    bodies,groups = {},{}
    for v in "PC":
        compressed = b""
        groups[v] = {}
        for i in range(3):
            row = packets[v,i]
            compressed += base64.b64decode(row["m"],validate=True)
            stream = zlib.decompress(base64.b64decode(row["p"],validate=True))
            at = 0
            while at<len(stream):
                f,j = stream[at:at+2]
                n = int.from_bytes(stream[at+2:at+4],"big")
                need(0<n<=16384 and (f+j)%3==i and (f,j) not in groups[v],"allocation")
                at+=4
                groups[v][f,j]=stream[at:at+n]
                at+=n
            need(at==len(stream),"whole pieces")
        bodies[v]=zlib.decompress(compressed)
    need(sha(b"MXR1"+sha(bodies["P"])+sha(bodies["C"])).hex()==root,"root")
    need([len(bodies[v]) for v in "PC"]==[41334,53648],"owner sizes")
    return {v:json.loads(bodies[v]) for v in "PC"},groups


def inspect(v,control,parts):
    s = control["owner"]
    content = bytes.fromhex(s["content"])
    snap = bytes.fromhex(s["snapshot"])
    need(content[:4]==b"TCV2" and strong(b"CompleteVersionContent/v2",content).hex()==s["tcv2"],
         "TCV2")
    need(snap[:4]==b"CTS1" and strong(b"TensorReleaseSnapshot/v1",snap).hex()==s["cts1"],"CTS1")
    ver,records = pop(content[4:])
    need(pop(snap[4:])[0]==ver and strong(b"CompleteVersion/v1",ver).hex()==s["tcv1"],"TCV1")
    root,rest = pop(ver[4:])
    need(sha(b"trnm.cell-model-release-root.v1\0"+root).hex()==s["root"],"root model")
    _,rest = pop(rest)
    need(records[:2]==rest[:2]==b"\0\x05","five members")
    rest,records = rest[2:],records[2:]
    by_file = {}
    coords = {}
    for _ in range(5):
        wire,rest = pop(rest)
        key = sha(b"trnm.cell-manifest.v1\0"+wire)
        i = s["keys"].index(key.hex())
        at = 5+wire[4]+160
        n = int.from_bytes(wire[at+44:at+48],"big")
        need(wire[:4]==b"TCM1" and n==(33 if i<3 else 1),"TCM1")
        need(records[:32]==key and int.from_bytes(records[96:100],"big")==n,"binding")
        cells = []
        for j in range(n):
            data = parts[i,j]
            a,b = at+48+36*j,100+64*j
            need(wire[a:a+36]==len(data).to_bytes(4,"big")+sha(data),"legacy piece")
            need(records[b:b+64]==strong(b"ChunkContent/v2",frame(data)),"piece content")
            cells.append(sha(data).hex())
            coords[i,j]=cells[-1]
        raw = b"".join(parts[i,j] for j in range(n))
        size = len(raw).to_bytes(8,"big")
        need(wire[at:at+40]==size+sha(raw),"manifest bytes")
        need(records[32:96]==strong(b"PayloadContent/v2",size+raw),"complete file")
        records = records[100+n*64:]
        by_file[i]=cells
    need(not rest and not records and len(by_file)==5 and set(parts)==set(coords),"all files")
    need(len(set(coords.values()))==101 and sum(map(len,parts.values()))==1573202,"all bytes")
    return by_file,coords,ver,root


def load_python(home,index,v):
    output = [0]*128
    tensors = []
    for i in range(5):
        raw = b"".join((home/k).read_bytes() for k in index[i])
        if i==3:
            need(json.loads(raw)==dict(profile="three-matrices",files=[0,1,2]),"composition")
        elif i==4:
            need(json.loads(raw)==dict(generation=2 if v=="P" else 3,dtype="F32"),"runtime")
        else:
            need(int.from_bytes(raw[:8],"little")==80 and json.loads(raw[8:88])==
                 dict(weight=dict(dtype="F32",shape=[128,1024],data_offsets=[0,524288])),"layout")
            tensors.append(hashlib.sha512(raw[88:]).hexdigest())
            for pos,(q,) in enumerate(struct.iter_unpack("<f",raw[88:])):
                row,col = divmod(pos,1024)
                output[row] += int(32*q)*(i+1)*(1+col%7)
    return tensors,sha(struct.pack("<128q",*output)).hex()


def run_case(root,sequence,reader,controls,maps,values):
    root.mkdir()
    (root/"receiver").mkdir()
    (root/"python").mkdir()
    rows = []
    held = set()
    for step,(v,fetch) in enumerate(sequence):
        t = time.monotonic_ns()
        index = maps[v][0]
        missing = set(maps[v][1].values())-held
        need(fetch or not missing,"reopen requires cache")
        cmd = dict(owner=controls[v]["owner"],members=list(range(5)) if fetch else [],complete=True)
        if v=="C":
            cmd.update(parent=controls[v]["parent"],parent_pin=controls[v]["parent_pin"])
        msg = dump(cmd)
        folder = root/"payload"
        folder.mkdir()
        for k in sorted(missing):
            (root/"python"/k).write_bytes(values[k])
            if reader:
                (folder/k).write_bytes(values[k])
        held |= missing
        a = time.monotonic_ns()
        tensors,output = load_python(root/"python",index,v)
        b = time.monotonic_ns()
        obs = dict(v=v,fetch=fetch,input=[len(missing),sum(len(values[k]) for k in missing)],
                   command=[len(msg),sha(msg).hex()],tensors=tensors,projection=output,
                   stage_ns=a-t,python_ns=b-a)
        if reader:
            r = time.monotonic_ns()
            buf = subprocess.check_output([reader],input=msg,cwd=root,timeout=45)
            elapsed = time.monotonic_ns()-r
            result = json.loads(buf)
            spec = cmd["owner"]
            need(result["scan"]==[1,1573202,101] and result["pin"]==spec["tcv2"],"scan")
            need(result["typed"]==dict(pool=[1573202,101,101,2],selected=spec["cts1"],
                 revision=1,values=393216,tensors=tensors),"native values")
            need([sum(row[i] for row in result["members"]) for i in (2,3)]==obs["input"],
                 "native transfer")
            obs.update(native=result,native_ns=elapsed,stdout=len(buf))
        folder.rename(root/f"stage-{step}")
        rows.append(obs)
    return rows


def restore(args):
    utc,t = time.time_ns(),time.monotonic_ns()
    packets,files = read(args.inbox,args.root)
    a = time.monotonic_ns()
    controls,groups = unpack(packets,args.root)
    b = time.monotonic_ns()
    parent,delta = groups["P"],groups["C"]
    child = {**parent,**delta}
    need(set(delta)=={k for k in parent if parent[k]!=child[k]} and len(delta)==33,"exact update")
    maps = {"P":inspect("P",controls["P"],parent),"C":inspect("C",controls["C"],child)}
    need(controls["C"]["parent"]==maps["P"][2].hex() and
         controls["C"]["parent_pin"]==controls["P"]["owner"]["tcv1"] and
         maps["C"][3][-33:]==b"\x01"+bytes.fromhex(controls["P"]["owner"]["root"]),"parent link")
    values = {sha(x).hex():x for group in groups.values() for x in group.values()}
    need(len(values)==134 and sum(map(len,values.values()))==2097520,"union")
    c = time.monotonic_ns()
    reader = args.reader.resolve() if args.reader else None
    binary = sha(reader.read_bytes()).hex() if reader else None
    d = time.monotonic_ns()
    with TemporaryDirectory(dir=args.temp) as tmp:
        home = Path(tmp)
        warm = run_case(home/"continual",(("P",True),("C",True),("C",False),("P",False)),
                        reader,controls,maps,values)
        cold = run_case(home/"empty",(("C",True),("C",False)),reader,controls,maps,values)
    stop = time.monotonic_ns()
    return dict(root=args.root,files=files,binary=binary,warm=warm,cold=cold,
                phases_ns=dict(lines=a-t,unpack=b-a,inspect=c-b,binary=d-c,cases=stop-d),
                elapsed_ns=stop-t,utc_ns=[utc,time.time_ns()])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("inbox",type=Path)
    p.add_argument("root")
    p.add_argument("out",type=Path)
    p.add_argument("--reader",type=Path)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    args = p.parse_args()
    b = dump(restore(args))+b"\n"
    with args.out.open("xb") as f:
        f.write(b)
    sys.stdout.buffer.write(b)


if __name__=="__main__":
    main()
