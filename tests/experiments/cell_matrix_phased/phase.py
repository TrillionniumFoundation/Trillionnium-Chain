"""One input phase per process. Uses only stdlib and the file-only restore helpers."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE if (HERE/"restore.py").is_file() else HERE.parent/"cell_matrix_relay"))
from restore import dump,frame,load_python,need,pop,sha,strong


def inventory(state,reader):
    if not state.exists():
        return [0,0,0,0,0]
    cache = state/("receiver" if reader else "files")
    permitted = {cache,state/"pins",state/"P.ctl",state/"C.ctl"}
    need(set(state.iterdir())<=permitted,"no retained transfer directory")
    items = [p.stat() for p in cache.rglob("*") if p.is_file()]
    files = [p.stat() for p in state.iterdir() if p.is_file()]
    return [len(items),sum(s.st_size for s in items),sum(s.st_blocks for s in items)*512,
            len(files),sum(s.st_size for s in files)]


def receive(v,root):
    packets,log = {},{}
    for _ in range(3):
        raw = sys.stdin.buffer.readline(15000)
        p = json.loads(raw)
        i = p["i"]
        need(i in (0,1,2) and i not in packets and raw.endswith(b"\n"),"three distinct lines")
        need((p["v"],p["root"])==(v,root),"requested phase")
        packets[i] = p
        log[f"{i}{v}.json"] = [len(raw),sha(raw).hex()]
    compressed = b""
    parts = {}
    for i in range(3):
        compressed+=base64.b64decode(packets[i]["m"],validate=True)
        data = zlib.decompress(base64.b64decode(packets[i]["p"],validate=True))
        at = 0
        while at<len(data):
            f,j = data[at:at+2]
            n = int.from_bytes(data[at+2:at+4],"big")
            need((f+j)%3==i and (f,j) not in parts and 0<n<=16384,"piece position")
            at+=4
            parts[f,j] = data[at:at+n]
            at+=n
        need(at==len(data),"piece length")
    return compressed,parts,log


def metadata(v,packed,root,cid):
    b = zlib.decompress(packed)
    if v=="P":
        need(sha(b"MXR1"+sha(b)+bytes.fromhex(cid)).hex()==root,"P and pinned sibling")
    else:
        need(sha(b).hex()==cid,"pinned C")
    ctl = json.loads(b)
    s = ctl["owner"]
    raw = bytes.fromhex(s["content"])
    snap = bytes.fromhex(s["snapshot"])
    need(strong(b"CompleteVersionContent/v2",raw).hex()==s["tcv2"] and
         strong(b"TensorReleaseSnapshot/v1",snap).hex()==s["cts1"],"TCV2 and CTS1")
    ver,tags = pop(raw[4:])
    need(pop(snap[4:])[0]==ver and strong(b"CompleteVersion/v1",ver).hex()==s["tcv1"],"TCV1")
    model,rest = pop(ver[4:])
    need(sha(b"trnm.cell-model-release-root.v1\0"+model).hex()==s["root"],"root")
    if v=="C":
        old = bytes.fromhex(ctl["parent"])
        prior,_ = pop(old[4:])
        need(strong(b"CompleteVersion/v1",old).hex()==ctl["parent_pin"] and
             model[-33:]==b"\x01"+sha(b"trnm.cell-model-release-root.v1\0"+prior),"parent")
    _,rest = pop(rest)
    need(rest[:2]==tags[:2]==b"\0\x05","count")
    rest,tags = rest[2:],tags[2:]
    cells = {}
    index = {}
    for _ in range(5):
        wire,rest = pop(rest)
        key = sha(b"trnm.cell-manifest.v1\0"+wire)
        i = s["keys"].index(key.hex())
        offset = 5+wire[4]+160+48
        n = int.from_bytes(wire[offset-4:offset],"big")
        need(n==(33 if i<3 else 1) and tags[:32]==key and
             tags[96:100]==n.to_bytes(4,"big"),"binding")
        index[i] = []
        for j in range(n):
            a = offset+36*j
            z = 100+64*j
            names = wire[a+4:a+36].hex()
            index[i].append(names)
            cells[i,j] = (int.from_bytes(wire[a:a+4],"big"),names,tags[z:z+64])
        tags = tags[100+64*n:]
    need(len(cells)==101 and not rest and not tags and len(index)==5,"coverage")
    return ctl,ver,cells,index


def store(p,b):
    with p.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())


def action(args):
    utc,t = time.time_ns(),time.monotonic_ns()
    state = args.state.resolve()
    reader = args.reader.resolve() if args.reader else None
    home = state/("receiver" if reader else "files")
    before = inventory(state,reader)
    initial = args.op=="parent"
    fetch = args.op in ("parent","child")
    v = "P" if args.op in ("parent","read-p") else "C"
    if initial:
        need(len(args.pins)==2 and all(len(bytes.fromhex(x))==32 for x in args.pins),"root and CID")
        root,cid = args.pins
        state.mkdir()
        home.mkdir()
        read = 0
    else:
        need(not args.pins and home.is_dir(),"previous state")
        keys = (state/"pins").read_bytes()
        root,cid = keys[:32].hex(),keys[32:].hex()
        read = len(keys)
    a = time.monotonic_ns()
    if fetch:
        packed,parts,log = receive(v,root)
    else:
        packed = (state/(v+".ctl")).read_bytes()
        read+=len(packed)
        parts,log = {},{}
    b = time.monotonic_ns()
    ctl,ver,cells,index = metadata(v,packed,root,cid)
    required = set(cells) if initial else set()
    if args.op=="child":
        need(not (state/"C.ctl").exists(),"first child ingest")
        prior = (state/"P.ctl").read_bytes()
        read+=len(prior)
        old,old_v,seen,_ = metadata("P",prior,root,cid)
        need(old_v.hex()==ctl["parent"] and ctl["parent_pin"]==old["owner"]["tcv1"],"same P")
        required = {pc for pc in cells if cells[pc]!=seen[pc]}
    need(required==set(parts),"exact incremental inputs")
    for pos,body in parts.items():
        n,key,tag = cells[pos]
        need(len(body)==n and sha(body).hex()==key and
             strong(b"ChunkContent/v2",frame(body))==tag,"supplied piece")
    cmd = dict(owner=ctl["owner"],members=list(range(5)) if fetch else [],complete=True)
    if v=="C":
        cmd.update(parent=ctl["parent"],parent_pin=ctl["parent_pin"])
    msg = dump(cmd)
    cost = [len(parts),sum(map(len,parts.values()))]
    c = time.monotonic_ns()
    binary = sha(reader.read_bytes()).hex() if reader else None
    folder = state/"payload" if reader else home
    if reader and fetch:
        folder.mkdir()
    for pos,data in parts.items():
        store(folder/cells[pos][1],data)
    d = time.monotonic_ns()
    s = ctl["owner"]
    if reader:
        buf = subprocess.check_output([reader],input=msg,cwd=state,timeout=45)
        r = json.loads(buf)
        need(r["scan"]==[1,1573202,101] and r["pin"]==s["tcv2"] and
             r["typed"]["selected"]==s["cts1"] and r["typed"]["values"]==393216,"native")
        need([sum(a[i] for a in r["members"]) for i in (2,3)]==cost,"native import totals")
        result = dict(native=r,stdout=len(buf))
    else:
        tensors,projection = load_python(home,index,v)
        result = dict(tensors=tensors,projection=projection)
    e = time.monotonic_ns()
    if reader and fetch:
        for pos in parts:
            (folder/cells[pos][1]).unlink()
        folder.rmdir()
    written = 0
    if initial:
        store(state/"pins",bytes.fromhex(root+cid))
        written+=64
    if fetch:
        store(state/(v+".ctl"),packed)
        written+=len(packed)
    after = inventory(state,reader)
    end = time.monotonic_ns()
    return dict(op=args.op,root=root,cid=cid,before=before,after=after,input=cost,
                files=log,control_io=[read,written],command=[len(msg),sha(msg).hex()],
                binary=binary,elapsed_ns=end-t,utc_ns=[utc,time.time_ns()],
                phases_ns=[a-t,b-a,c-b,d-c,e-d,end-e],**result)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("op",choices=("parent","child","read-p","read-c"))
    p.add_argument("state",type=Path)
    p.add_argument("pins",nargs="*")
    p.add_argument("--reader",type=Path)
    sys.stdout.buffer.write(dump(action(p.parse_args()))+b"\n")
