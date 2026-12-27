"""Fresh reader. Receives a content identifier and a selected version via the controller."""
import base64
from hashlib import sha256,sha512
import json
import os
from pathlib import Path
import struct
import sys
from time import process_time_ns
import zlib

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/"cell_v10b_recovery_io")]
from pipes import compact,hx,number,send,take,require,store
from repair import GEN,decoder,combine


def sh(data):
    return sha256(data).digest()


def cell(tag,data):
    return sha512(b"TRNM/Cell/"+tag+b"\0"+data).digest()


def controls(key):
    lanes = {i:Path(f"m{i}").read_bytes() for i in range(3) if Path(f"m{i}").exists()}
    require(len(lanes)==2,"two labels")
    a,b = lanes.values()
    c, = set(range(3))-lanes.keys()
    lanes[c] = bytes(x^y for x,y in zip(a,b,strict=True))
    raw = bytearray(2*len(a))
    raw[::2],raw[1::2] = lanes[0],lanes[1]
    data = bytes(raw[4:4+number(raw[:4])])
    require(sh(b"public-test/CRP1-TCV2+owner/1\0"+data)==key,"pinned control ID")
    nested = json.loads(data)
    owner = json.loads(nested[0])
    files = {}
    for k,src in zip(("plan-7.crp1","parent","packed"),nested[1:],strict=True):
        val = zlib.decompress(base64.b64decode(src,validate=True))
        require([len(val),hx(val)]==owner["inventory"][k][:2],"public control")
        files[k] = val
    plan = files["plan-7.crp1"]
    require(hx(b"trnm.cell-retained-shard-plan.v1\0"+plan)==owner["plan"],"CRP1")
    # The original generation-7 plan has thirteen six-slot records, each
    # comprising a 36-byte binding prefix and six operation/CSP1 pairs.
    block = 36+6*(32+4+1832)
    pos = len(plan)-block*13
    require(plan[:4]==b"CRP1" and number(plan[pos-2:pos])==13,"job count")
    jobs = []
    for i in range(13):
        prefix = plan[pos:pos+36]
        pos += 36
        refs = set()
        for s in range(6):
            op = plan[pos:pos+32]
            n = number(plan[pos+32:pos+36])
            desc = plan[pos+36:pos+36+n]
            require(n==1832 and desc[:4]==b"CSP1" and desc[132]==s and
                    sh(b"trnm.cell-rs46-provider-slot.v1\0"+desc)==op,"CSP1")
            refs.add(desc[133:401])
            pos += 36+n
        crc, = refs
        require(crc[:4]==b"CRC1" and crc[4:40]==prefix,"pinned codeword")
        jobs.append(crc)
    require(pos==len(plan),"whole plan")
    return owner,files,jobs


def members(v,owner,files,jobs):
    raw = files["parent" if v=="P" else "packed"]
    pin = owner["parent" if v=="P" else "child"]
    p = 8+number(raw[4:8])
    require(cell(b"CompleteVersionContent/v2",raw).hex()==pin["tcv2"] and
            cell(b"CompleteVersion/v1",raw[8:p]).hex()==pin["version"] and
            number(raw[p:p+2])==4,"requested version")
    p += 2
    out = []
    for _ in range(4):
        mid,tag,count = raw[p:p+32],raw[p+32:p+96],number(raw[p+96:p+100])
        p += 100
        item = []
        for index in range(count):
            j, = [i for i,z in enumerate(jobs) if z[4:40]==mid+index.to_bytes(4,"big")]
            item.append((j,raw[p:p+64]))
            p += 64
        out.append((tag,item))
    require(p==len(raw),"complete declaration")
    return out


def verify(piece,crc,s):
    require(piece[:4]==b"CRS1" and piece[4:76]==crc[4:76] and piece[76]==s and
            len(piece)==81+number(piece[77:81]) and
            sh(b"trnm.cell-rs46-shard.v1\0"+piece)==crc[76+32*s:108+32*s],"original CRS1")


def piece(j,s):
    return Path(f"p{j}_{s}")


def held(j):
    return tuple(s for s in range(6) if piece(j,s).exists())


def rebuild(j,z):
    slots = held(j)[:4]
    require(len(slots)==4,"four labels")
    shards = []
    for s in slots:
        body = piece(j,s).read_bytes()
        verify(body,z,s)
        shards.append(body[81:])
    data = [combine(row,shards) for row in decoder(slots)]
    raw = b"".join(data)
    n = number(z[40:44])
    require(not any(raw[n:]) and sh(raw[:n])==z[44:76],"raw unit")
    for s,part in enumerate(data+[combine(row,data) for row in GEN[4:]]):
        verify(b"CRS1"+z[4:76]+bytes([s])+len(part).to_bytes(4,"big")+part,z,s)
    return raw[:n]


def raw_path(z):
    return Path("r"+z[44:76].hex())


def load(v,files,jobs):
    result = {}
    for tag,items in files:
        joined = b""
        for j,check in items:
            data = raw_path(jobs[j]).read_bytes()
            require(sh(data)==jobs[j][44:76] and
                    cell(b"ChunkContent/v2",len(data).to_bytes(4,"big")+data)==check,"group")
            joined += data
        require(cell(b"PayloadContent/v2",len(joined).to_bytes(8,"big")+joined)==tag,"entire member")
        result[len(joined)] = joined
    require(sorted(result)==[27,34,59,65536],"four files")
    base = result[65536][4104:]
    out = bytearray()
    for i,(value,) in enumerate(struct.iter_unpack("<f",base)):
        require(value==i+int(v=="C" and 100<=i<104),"correct generation")
        out.extend(struct.pack("<f",2*value+1))
    require(len(out)==61432,"15358 elements")
    return hx(b"".join(result[i] for i in sorted(result))),hx(out)


def run(key,t,v,policy):
    def rpc(k,site=3,items=()):
        send(sys.stdout.buffer,k.encode()+t.to_bytes(2,"big")+key+bytes([site])+bytes(items))
        return take(sys.stdin.buffer)
    state = json.loads(rpc("V"))
    require(state["at"]==t and state["key"]==key.hex(),"current fixture time")
    if state["current"]!=["current","current"]:
        return ["hold",0,0,0]
    active = None
    def locate():
        nonlocal active
        if active is None:
            active = list(rpc("L"))
        return active
    existing = [i for i in range(3) if Path(f"m{i}").exists()]
    if len(existing)<2:
        for site in locate():
            if site not in existing:
                store(f"m{site}",rpc("M",site))
                existing.append(site)
            if len(existing)==2:
                break
    owner,controls_by_name,jobs = controls(key)
    target = members(v,owner,controls_by_name,jobs)
    bindings = [j for _,items in target for j,_ in items]
    absent = [j for j in bindings if not raw_path(jobs[j]).exists()]
    missing = [j for j in absent if len(held(j))<4]
    if missing:
        sites = locate()
        if policy=="whole":
            missing = list(range(13))
        for site in sites:
            indices = [j for j in missing if len(held(j))<4 and 2*site not in held(j)]
            if policy=="wait":
                indices = [j for j in indices if
                           len(set(held(j))|{2*i+s for i in sites for s in range(2)})>=4]
            if not indices:
                continue
            for group in ([[j] for j in indices] if policy=="single" else [indices]):
                msg = rpc("D",site,group)
                for j in group:
                    w = 81+(number(jobs[j][40:44])+3)//4
                    for s in (2*site,2*site+1):
                        body,msg = msg[:w],msg[w:]
                        verify(body,jobs[j],s)
                        store(piece(j,s),body)
                require(not msg,"all returned data used")
    short = [j for j in absent if len(held(j))<4]
    if short:
        return ["defer",len(bindings)-len(absent),len(short),len(held(short[0]))]
    for j in absent:
        store(raw_path(jobs[j]),rebuild(j,jobs[j]))
    return ["loaded",len(bindings)-len(absent),len(absent),0,*load(v,target,jobs)]


if __name__=="__main__":
    tick = process_time_ns()
    key,at,v,policy = sys.argv[1:]
    report = run(bytes.fromhex(key),int(at),v,policy)
    if report[0]!="hold":
        fd = os.open(".",os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    send(sys.stdout.buffer,b"X"+compact([report,process_time_ns()-tick]))
