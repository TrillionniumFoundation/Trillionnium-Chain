"""Independent file receiver for public TCM1, TCV2 and CTS1 bytes."""
from hashlib import sha512
import json
import os
from pathlib import Path
import struct
import sys
from time import process_time_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from catalog import check,compact,h,member,strong,frame,u16,u32


def take(f):
    raw = f.read(4)
    check(len(raw)==4,"frame")
    n = int.from_bytes(raw,"big")
    body = f.read(n)
    check(len(body)==n,"body")
    return body


def send(f,b):
    f.write(frame(b))
    f.flush()


def unpack(b):
    n = int.from_bytes(b[:4],"big")
    return b[4:4+n],b[4+n:]


def put(where,b):
    with where.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())


def inventory():
    chunks = list(Path("chunk").iterdir())
    manifests = list(Path("manifest").iterdir())
    count = [sum(f.stat().st_size+32 for f in chunks+manifests),len(chunks),len(manifests)]
    check(count[1]<=134 and count[2]<=10 and count[0]<=4<<20,"cache")
    return count


def descriptors(cmd):
    spec = cmd["owner"]
    content = bytes.fromhex(spec["content"])
    snap = bytes.fromhex(spec["snapshot"])
    check(content[:4]==b"TCV2" and strong(b"CompleteVersionContent/v2",content).hex()==spec["tcv2"],
          "TCV2")
    check(snap[:4]==b"CTS1" and strong(b"TensorReleaseSnapshot/v1",snap).hex()==spec["cts1"],"CTS1")
    version,tags = unpack(content[4:])
    snapshot_version,more = unpack(snap[4:])
    check(version==snapshot_version and strong(b"CompleteVersion/v1",version).hex()==spec["tcv1"],"TCV1")
    root,rest = unpack(version[4:])
    env,rest = unpack(rest)
    model,trailer = unpack(root[4:])
    rid = h(b"trnm.cell-model-release-root.v1\0"+root)
    check(rid.hex()==spec["root"] and h(b"trnm.cell-dependency-closure.v1\0"+env).hex()==spec["environment"]
          and h(b"trnm.cell-dependency-closure.v1\0"+model).hex()==spec["model"],"contexts")
    if spec["generation"]==3:
        old = bytes.fromhex(cmd["parent"])
        prior,_ = unpack(old[4:])
        check(strong(b"CompleteVersion/v1",old).hex()==cmd["parent_pin"] and
              trailer[-33:]==b"\x01"+h(b"trnm.cell-model-release-root.v1\0"+prior),"parent")
    else:
        check(spec["generation"]==2 and trailer[32:]==b"\x00","parent generation")
    typed,remainder = unpack(more)
    snapshot_root,contract = unpack(typed[4:])
    table,tail = unpack(contract)
    check(typed[:4]==b"TMA1" and snapshot_root==root and not tail and
          table[:38]==b"TMT1\x01\x01"+rid and remainder==u16(3)+bytes([8])*32,"composition")
    check(rest[:2]==tags[:2]==u16(5),"five members")
    rest,tags = rest[2:],tags[2:]
    by_index = {}
    for _ in range(5):
        wire,rest = unpack(rest)
        key = h(b"trnm.cell-manifest.v1\0"+wire)
        slot = spec["keys"].index(key.hex())
        n = int.from_bytes(tags[96:100],"big")
        record,tags = tags[:100+64*n],tags[100+64*n:]
        check(key==record[:32] and wire[:4]==b"TCM1","manifest record")
        at = 4+1+wire[4]+5*32
        check(wire[at+40:at+48]==u32(16384)+u32(n) and len(wire)==at+48+n*36,"geometry")
        entries = [(int.from_bytes(wire[o:o+4],"big"),wire[o+4:o+36])
                   for o in range(at+48,len(wire),36)]
        by_index[slot] = key,wire,wire[4:at],entries,record
    check(not tags and not rest and len(by_index)==5,"coverage")
    return by_index


def verify_piece(rec,j,n,digest,data):
    check(len(data)==n and h(data)==digest and
          strong(b"ChunkContent/v2",frame(data))==rec[100+64*j:164+64*j],"double readback")


def fetch(index,entry):
    key,wire,_,parts,record = entry
    dest = Path("manifest")/key.hex()
    if not dest.exists():
        put(dest,wire)
    check(dest.read_bytes()==wire,"stored declaration")
    ask = []
    for i,(size,pin) in enumerate(parts):
        loc = Path("chunk")/pin.hex()
        if loc.exists():
            verify_piece(record,i,size,pin,loc.read_bytes())
        else:
            ask.append(i)
    total = 0
    if ask:
        send(sys.stdout.buffer,b"G"+key+u16(len(ask))+b"".join(u16(i) for i in ask))
        packet = take(sys.stdin.buffer)
        for i in ask:
            size,pin = parts[i]
            body = packet[total:total+size]
            verify_piece(record,i,size,pin,body)
            put(Path("chunk")/pin.hex(),body)
            total += size
        check(total==len(packet),"piece boundaries")
    return [index,len(parts)-len(ask),len(ask),total]


def consume(files,spec):
    vector = [0]*128
    hashes = []
    total = groups = 0
    for i in range(5):
        key,wire,ctx,parts,record = files[i]
        check((Path("manifest")/key.hex()).read_bytes()==wire,"manifest reopen")
        data = b"".join((Path("chunk")/pin.hex()).read_bytes() for _,pin in parts)
        built = member(ctx,data)
        check(built["wire"]==wire and built["record"]==record and built["magnet"]==spec["magnets"][i],
              "complete member and locator")
        total += len(data)
        groups += len(parts)
        if i<3:
            meta = json.loads(data[8:88])
            check(int.from_bytes(data[:8],"little")==80 and
                  meta=={"weight":{"dtype":"F32","shape":[128,1024],"data_offsets":[0,524288]}},
                  "tensor layout")
            hashes.append(sha512(data[88:]).hexdigest())
            for n,(value,) in enumerate(struct.iter_unpack("<f",data[88:])):
                row,col = divmod(n,1024)
                vector[row] += int(32*value)*(i+1)*(1+col%7)
        elif i==3:
            check(json.loads(data)==dict(profile="three-matrices",files=[0,1,2]),"rules")
        else:
            check(json.loads(data)==dict(generation=spec["generation"],dtype="F32"),"runtime")
    check([total,groups]==[1573202,101],"complete")
    typed = dict(values=393216,tensors=hashes,selected=spec["cts1"],revision=1,pool=[total,groups,groups,2])
    return [1,total,groups],typed,h(struct.pack("<128q",*vector)).hex()


def main():
    start = process_time_ns()
    cmd = json.loads(take(sys.stdin.buffer))
    spec = cmd["owner"]
    before = inventory()
    files = descriptors(cmd)
    rows = [fetch(i,files[i]) for i in cmd["members"]]
    scan = typed = output = None
    if cmd["complete"]:
        scan,typed,output = consume(files,spec)
    result = dict(before=before,after=inventory(),members=rows,pin=spec["tcv2"],scan=scan,
                  typed=typed,composition=output,cpu=process_time_ns()-start)
    send(sys.stdout.buffer,b"X"+compact(result))


if __name__=="__main__":
    main()
