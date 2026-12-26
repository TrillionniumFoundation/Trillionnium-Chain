"""Independent Python publisher of three dense F32 Cells and pinned runtime data."""
import json
from pathlib import Path
import struct
import sys

BASE = Path(__file__).resolve().parent.parent / "cell_dht_pinned_retrieval"
sys.path.insert(0,str(BASE))
from fixture import closure,context,frame,h,member,pieces,strong,u16,u32,u64

PATHS = ("base.safetensors","head-a.safetensors","head-b.safetensors","rules.json")
SHAPES = ((4,1024),(1,4),(1,4))


def compact(value):
    return json.dumps(value,separators=(",",":")).encode("ascii")


def dense(shape,values):
    data = struct.pack(f"<{len(values)}f", *values)
    header = compact({"weight":{"dtype":"F32","shape":shape,"data_offsets":[0,len(data)]}})
    return struct.pack("<Q",len(header)) + header + data


def release(generation,head=None,parent=None):
    if generation == 2:
        if head is not None or parent is not None:
            raise ValueError("origin takes no parent or update")
        head = [0.5,-0.5,0.0,0.0]
    elif generation not in (3,4) or len(head)!=4 or len(parent)!=32:
        raise ValueError("expected a complete child update")
    # The shared layer decodes two signed coordinates using orthogonal sign patterns.
    columns = [1.0 if not j & bit else -1.0 for bit in (1,2) for j in range(1024)]
    base = []
    for offset in (0,1024):
        for sign in (1,-1):
            base.extend(sign*x for x in columns[offset:offset+1024])
    raw = [dense(SHAPES[0],base),dense(SHAPES[1],[1.0,-1.0,0.0,0.0]),
           dense(SHAPES[2],head),compact(dict(profile="dense-relu-v1",encoder=0,old=1,new=2))]
    runtime = compact(dict(generation=generation,divisor=1024,dtype="F32"))
    env = member(context(bytes([5])*32),runtime)
    environment, env_key = closure(env,generation,6,b"runtime.bin",6)
    ctx = context(env_key)
    model = [member(ctx,data) for data in raw]
    all_files = model + [env]
    release = b"TCR1" + ctx + u32(4) + b"".join(sorted(f["key"] for f in model))
    body = b"TCD1" + u64(generation) + bytes([7])*32 + frame(release)
    body += u16(1) + u16(0) + u16(4)
    for i,(path,f) in enumerate(zip(PATHS,model)):
        deps = [1,2,3] if i==0 else []
        p = path.encode()
        body += u16(len(p))+p+bytes([1 if i<3 else 6])+f["key"]+h(f["data"])+u64(len(f["data"]))
        body += u16(len(deps))+b"".join(u16(j) for j in deps)
    model_key = h(b"trnm.cell-dependency-closure.v1\0"+body)
    root = b"TMR1" + frame(body) + h(b"trnm.cell-model-router-roster.v1\0"+u16(0))
    root += b"\x00" if parent is None else b"\x01"+parent
    root_id = h(b"trnm.cell-model-release-root.v1\0" + root)
    members = sorted(all_files,key=lambda f:f["key"])
    metadata = b"TCV1"+frame(root)+frame(environment)+u16(5)+b"".join(frame(f["wire"]) for f in members)
    content = b"TCV2"+frame(metadata)+u16(5)+b"".join(f["record"] for f in members)
    contract = b"TMT1\x01\x01"+root_id+u16(3)
    for i,shape in enumerate(SHAPES):
        contract += u16(i)+u16(1)+u16(6)+b"weight\x01\x02"+u64(shape[0])+u64(shape[1])
    tensors = b"TMA1"+frame(root)+frame(contract)
    snapshot = b"CTS1"+frame(metadata)+frame(tensors)+u16(3)+bytes([8])*32
    spec = dict(generation=generation,model=model_key.hex(),environment=env_key.hex(),
                tcv1=strong(b"CompleteVersion/v1",metadata).hex(),
                tcv2=strong(b"CompleteVersionContent/v2",content).hex(),
                cts1=strong(b"TensorReleaseSnapshot/v1",snapshot).hex(),
                content=content.hex(),snapshot=snapshot.hex(),
                magnets={f["key"].hex():f["magnet"] for f in members},root=root_id.hex())
    return all_files,spec


def inventory(files):
    chunks = [p for f in files for p in pieces(f["data"])]
    return [sum(map(len,set(chunks))),len(set(chunks)),len(chunks)]
