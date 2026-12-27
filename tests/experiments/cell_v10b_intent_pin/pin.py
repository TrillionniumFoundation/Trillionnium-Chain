"""Serial owner-intent comparison from the stopped active-term public fixture."""
import argparse
import base64
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import zlib

HERE=Path(__file__).resolve().parent
ACTIVE=Path(os.environ.get("CELL_ACTIVE",HERE.parent/"cell_v10b_active_accounting"))
sys.path.insert(0,str(ACTIVE))
import finish_active as prior
import check_active as history
from run_active import copy_stopped,base,V,catalog,sha,short,measure,require,once,ROSTERS

STEPS=("preview","await","apply","match","confirm")
EXTRA=(0,1,8)

def inputs(v):
    files=prior.inputs(v)
    text=files["active.rs"].decode()
    text=once(text,"fn main() -> R<()> {","fn fixture_main() -> R<()> {")
    files["active.rs"]=text.encode()
    files["catalog.rs"]+=b'include!("owner.rs");\n'
    files["owner.rs"]=(HERE/"owner.rs").read_bytes()
    return files


def durable(path,data):
    temp=path.with_suffix(".new")
    require(not path.exists(),"fresh intent")
    with temp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp,path)
    fd=os.open(path.parent,os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    require(path.read_bytes()==data,"intent readback")


def run(a):
    a.work.mkdir(mode=0o700)
    a.out.mkdir(mode=0o700)
    v=a.candidate.resolve()
    ref=argparse.Namespace(candidate=v,work=None,deps=None,cargo=None,records=ACTIVE/"records")
    old,_,expected=history.unpack(ref)
    proof=dict(revision=V,candidate=catalog.provenance(v),source=sha((ref.records/"metadata.json").read_bytes()),
        driver=sha(Path(__file__).read_bytes()),rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
        trace={},copies={})
    files=inputs(v)
    orig=base.inputs
    base.inputs=lambda v,role:files
    try:
        base.build(a,"probe",proof)
    finally:
        base.inputs=orig
    app=a.work/"current"
    proof["source_files"]=copy_stopped(a.source,app)
    require(proof["source_files"][1]==old["copy"][1],"stopped producer and file companions")
    (app/"scratch").mkdir(mode=0o700)
    binpath=(a.work/"probe/test").resolve()
    rows={}

    def call(name,step,root=app,i=None):
        require(not any((root/p).exists() for p in ROSTERS),"no application Task, payment or seed inputs")
        cmd=[binpath,step]+([] if i is None else [str(i)])
        b=resource.getrusage(resource.RUSAGE_CHILDREN)
        t=time.monotonic_ns()
        process=subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,check=True)
        elapsed=(time.monotonic_ns()-t)//1000
        e=resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu=[round((getattr(e,k)-getattr(b,k))*1e6) for k in ("ru_utime","ru_stime")]
        r=json.loads(process.stdout)
        rows[name]=r
        proof["trace"][name]=[elapsed,cpu,process.returncode,sha(short(r).encode()),measure(root)]
        (a.work/(name+".out")).write_text(short(r)+"\n")
        (a.work/"progress.json").write_text(short(proof)+"\n")
        print(name,elapsed,r[0] if isinstance(r,list) else r.get("index"),flush=True)
        return r

    for stage in ("recover","advance-closed"):
        require(call(stage,stage)==expected[stage],"identical chain, payment and active service "+stage)
    proof["intents"]=[]
    for i in range(9):
        key=f"{i}."
        shadow=a.work/f"prior-{i}"
        stamp=time.monotonic_ns()
        files=copy_stopped(app,shadow)
        proof["copies"][str(i)]=[(time.monotonic_ns()-stamp)//1000,files[0],files[1]["catalog-8.pin"]]
        proposal=call(key+"preview","preview",shadow,i)
        require(proposal["before"][0]==(app/"catalog-8.pin").read_bytes().hex(),"old exact pin")
        body=short(proposal).encode()
        stamp=time.monotonic_ns()
        durable(app/f"intent-{i}.json",body)
        proof["intents"].append([len(body),sha(body),(time.monotonic_ns()-stamp)//1000])
        require(call(key+"await","reconcile",app,i)[0]=="await-owner","intent only")
        require(call(key+"apply","apply",app,i)[0]=="owner-completed","owner return")
        require(call(key+"match","reconcile",app,i)[0]=="matched","exact preauthorized successor")
        require(call(key+"confirm","confirm",app,i)[0]=="checkpointed","fresh exact reopen and receipt")
        if i in EXTRA:
            require(call(key+"again","confirm",app,i)==rows[key+"confirm"],"repeat checkpoint")
    require(call("verify","verify")==expected["verify"],"same complete two-generation readout")
    pack={k:r for k,r in rows.items() if "." in k}
    body=base64.b64encode(zlib.compress(short(pack).encode(),9))+b"\n"
    proof["pack"]=[len(body),sha(body)]
    (a.out/"steps.txt").write_bytes(body)
    (a.out/"metadata.json").write_text(short(proof)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","source","work","out","cargo"):
        parser.add_argument("--"+name,type=Path,required=name!="cargo")
    run(parser.parse_args())
