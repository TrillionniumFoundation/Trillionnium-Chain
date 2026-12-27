"""Release construction for the public three-matrix local fixture."""
from hashlib import sha256,sha512
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if not (ROOT/"cell_multisource_delivery").is_dir():
    ROOT = HERE.parents[1]/"Chain/tests/experiments"
PUB = ROOT/"cell_multisource_delivery"
sys.path.insert(0,str(PUB))
from materials import (check,compact,release,member,closure,frame,h,strong,pieces,u16,u32,u64,PATHS)

ALL = (0,1,2,3,4)
RUNS = {
    "identity":"I", "left":"L", "right":"R", "both":"D",
    "left-first":"D", "right-first":"D"
}


def make(files,parent):
    # Same public generation-3 declaration algorithm, with an explicit choice
    # of the member payloads. All bytes come from the two original releases.
    model,env = files[:4],files[4]
    context = model[0]["ctx"]
    e,env_key = closure(env,3,6,b"runtime.bin",6)
    roots = b"TCR1"+context+u32(4)+b"".join(sorted(f["key"] for f in model))
    body = b"TCD1"+u64(3)+bytes([7])*32+frame(roots)+u16(1)+u16(0)+u16(4)
    for i,(name,f) in enumerate(zip(PATHS,model,strict=True)):
        deps = (1,2,3) if i==0 else ()
        body += u16(len(name))+name.encode()+bytes([1 if i<3 else 6])+f["key"]+h(f["data"])
        body += u64(len(f["data"]))+u16(len(deps))+b"".join(u16(j) for j in deps)
    model_key = h(b"trnm.cell-dependency-closure.v1\0"+body)
    root = b"TMR1"+frame(body)+h(b"trnm.cell-model-router-roster.v1\0"+u16(0))+b"\x01"+parent
    rid = h(b"trnm.cell-model-release-root.v1\0"+root)
    ordered = sorted(files,key=lambda f:f["key"])
    meta = b"TCV1"+frame(root)+frame(e)+u16(5)+b"".join(frame(f["wire"]) for f in ordered)
    content = b"TCV2"+frame(meta)+u16(5)+b"".join(f["record"] for f in ordered)
    typed = b"TMT1\x01\x01"+rid+u16(3)
    for i in range(3):
        typed += u16(i)+u16(1)+u16(6)+b"weight\x01\x02"+u64(128)+u64(1024)
    snapshot = b"CTS1"+frame(meta)+frame(b"TMA1"+frame(root)+frame(typed))+u16(3)+bytes([8])*32
    return dict(generation=3,model=model_key.hex(),environment=env_key.hex(),
                tcv1=strong(b"CompleteVersion/v1",meta).hex(),
                tcv2=strong(b"CompleteVersionContent/v2",content).hex(),
                cts1=strong(b"TensorReleaseSnapshot/v1",snapshot).hex(),content=content.hex(),
                snapshot=snapshot.hex(),root=rid.hex(),keys=[f["key"].hex() for f in files],
                magnets=[f["magnet"] for f in files])


def catalog():
    p,owner = release(2)
    root = bytes.fromhex(owner["root"])
    both,spec = release(3,root)
    check(make(both,root)==spec,"original child exactly")
    result = {"P":(p,owner),"D":(both,spec)}
    for name,edited in (("I",()),("L",(1,)),("R",(2,))):
        selected = list(both)
        for i in (1,2):
            if i not in edited:
                selected[i] = member(both[i]["ctx"],p[i]["data"])
        result[name] = (selected,make(selected,root))
    return result


def sequence(run):
    label = RUNS[run]
    yield "P",ALL,True
    if run.endswith("-first"):
        i = 1 if run=="left-first" else 2
        yield label,(4,3,0,i),False
        yield "P",(),True
        yield label,(3-i,),True
    else:
        yield label,ALL,True
    yield label,(),True
    yield "P",(),True


def command(cases,v,indices,complete):
    owner = cases[v][1]
    obj = dict(owner=owner,members=indices,complete=complete)
    if v!="P":
        ancestor = cases["P"][1]
        raw = bytes.fromhex(ancestor["content"])
        obj.update(parent=raw[8:8+int.from_bytes(raw[4:8],"big")].hex(),parent_pin=ancestor["tcv1"])
    return compact(obj)


def expected(cases,v):
    files,owner = cases[v]
    return dict(values=393216,tensors=[sha512(f["data"][88:]).hexdigest() for f in files[:3]],
                pool=[1573202,101,101,2],selected=owner["cts1"],revision=1)
