"""Observe expired shared members, direct completion and a checkpointed first-root stop."""
import argparse
import base64
import json
from pathlib import Path
import re
import resource
import subprocess
import sys
import time
import zlib

import run_active as run
from run_active import (V,HERE,base,sha,require,once,short,delta,merge,measure,PRE,
                        OBS,PRODUCE,ROSTERS,copy_stopped)

REASON="NATIVE_CELL_OWNER: cell: version retention object reachable from protected duty"
DUP={"direct-recover":"recover","direct-advance-closed":"advance-closed",
     "staged-inventory":"inventory","staged-verify":"verify"}
EXTRA=("direct-recover","direct-advance-closed","inventory","verify","pin-root","staged-inventory","staged-verify")
TOKENS=re.compile(r'"([A-Za-z0-9:]{24,})"')


def inputs(v):
    source=run.inputs(v)
    s=source["rescan.rs"].decode()
    # Use each original owner once for every phase, including any completed retirement.
    start=s.index("        if h>=expiry {let got = n.retire_native_cell_version")
    end=s.index("        let site = (0..6)",start)
    remove=s[start:end]
    s=s[:start]+s[end:]
    begin="    for root in p.file.plan().roots() {"
    s=once(s,begin,begin+"\n        let op=root.operation();\n"+remove+"    }\n"+begin)
    source["rescan.rs"]=s.encode()
    return source


def split_inputs(v):
    source=inputs(v)
    x=source["active.rs"].decode()
    source["active.rs"]=once(x,'"inspect"', '"pin-root"|"inspect"').encode()
    s=source["rescan.rs"].decode()
    point="assert_eq!(got.contract_commitment, root.contract_commitment());"
    s=once(s,point,point+"""
        if g==8 && std::env::args().nth(1).as_deref()==Some("pin-root") {
            assert_eq!(h,110);
            assert_eq!(j.report()?,*report);
            let saved=inventory(&p.catalog,g,h,dl)?;
            let mark=fs::read("catalog-8.pin")?;
            assert_eq!(hex::encode(mark),saved[1]);
            println!("{}",json!({"start":snapshot(n)?,"root":hex::encode(op),
                "before":before,"after":saved,"ledger":report["journal_root"],"sequence":report["sequence"]}));
            std::io::Write::flush(&mut std::io::stdout())?;
            std::process::exit(0)
        }
    """)
    source["rescan.rs"]=s.encode()
    return source


def encode(patches,original):
    # Replace repeated long strings by a deterministic table of earlier control strings
    # and first occurrences in this response. The original JSON digests are checked too.
    names={s:i for i,s in enumerate(sorted(set(TOKENS.findall(short(original)))))}
    extra=[]
    raw=short(patches)
    require('"@' not in raw,"unambiguous references")
    def put(hit):
        k=hit[1]
        if k not in names:
            names[k]=len(names)
            extra.append(k)
        return '"@'+str(names[k])+'"'
    tokenized=TOKENS.sub(put,raw)
    return (short(extra)+"\n"+tokenized).encode()


def resume(a,diagnostic,stale=None):
    original=base.prior(a.candidate.resolve())
    work=a.work
    proof=json.loads((work/"progress.json").read_bytes())
    require(set(proof["trace"])==set(PRODUCE+OBS[:-2]) and
            proof["script"]==sha((HERE/"run_active.py").read_bytes()),"stopped after last live phase")
    require(diagnostic["exit"]==1 and REASON in diagnostic["stderr"],"expected native ordering requirement")
    proof.update(ordering=diagnostic,finish=sha(Path(__file__).read_bytes()))
    rows={k:json.loads((work/(k+".out")).read_bytes()) for k in proof["trace"]}
    for k,v in rows.items():
        require(sha(short(v).encode())==proof["trace"][k][3],"complete stage receipt")
    values=inputs(a.candidate.resolve())
    if stale is None:
        initial=base.inputs
        base.inputs=lambda v,role:values
        try:
            base.build(a,"ordered",proof)
        finally:
            base.inputs=initial
        check=subprocess.run([(work/"ordered/test").resolve(),"inventory"],
                             cwd=work/"cold",capture_output=True,text=True)
        stale={"exit":check.returncode,"pins":[v.strip() for v in check.stderr.splitlines()
               if "CellVersionCatalogAnchorV3" in v]}
    else:
        pins={k:sha(v) for k,v in values.items()}
        require(all(sha((work/"ordered"/k).read_bytes())==v for k,v in pins.items()),
                "earlier ordered inputs")
        proof["ordered"]=dict(binary=sha((work/"ordered/test").read_bytes()),inputs=pins)
    require(stale["exit"]==101 and len(stale["pins"])==2,"original fixture exact-pin stop")
    proof["stale"]=stale
    alternate=split_inputs(a.candidate.resolve())
    initial=base.inputs
    base.inputs=lambda v,role:alternate
    try:
        base.build(a,"checkpoint",proof)
    finally:
        base.inputs=initial
    for name in EXTRA:
            if name=="direct-recover":
                root=work/"direct"
                require(copy_stopped(work/"history",root)==proof["copy"],"same h109 source")
                (root/"scratch").mkdir(mode=0o700)
            if name=="inventory":
                proof["branch"]=copy_stopped(work/"direct",work/"staged")
                (work/"staged/scratch").mkdir(mode=0o700)
            if name=="pin-root":
                root=work/"staged"
            stage=DUP.get(name,name)
            binary="checkpoint" if root==work/"staged" else "ordered"
            require(not any((root/n).exists() for n in ROSTERS),"no Task, payment or seed fixtures")
            before=resource.getrusage(resource.RUSAGE_CHILDREN)
            start=time.monotonic_ns()
            p=subprocess.run([(work/binary/"test").resolve(),stage],cwd=root,stdout=subprocess.PIPE,check=True)
            elapsed=(time.monotonic_ns()-start)//1000
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu=[round((getattr(after,k)-getattr(before,k))*1e6) for k in ("ru_utime","ru_stime")]
            r=json.loads(p.stdout)
            rows[name]=r
            (work/(name+".out")).write_text(short(r)+"\n")
            proof["trace"][name]=[elapsed,cpu,p.returncode,sha(short(r).encode()),measure(root)]
            (work/"ordered-progress.json").write_text(short(proof)+"\n")
            print(name,elapsed,r.get("money"),r.get("after",{}).get("sequence"),flush=True)
    patches={}
    last=None
    for name in PRODUCE+OBS:
        ref=original.get(name) if name in PRE else last if name in OBS and name!="advance-closed" else None
        patches[name]=delta(ref,rows[name])
        if name in OBS and name!="advance-closed":
            last=rows[name]
    for name,tag in DUP.items():
        patches[name]=delta(rows[tag],rows[name])
    patches["pin-root"]=delta(None,rows["pin-root"])
    data=encode(patches,original)
    proof["parts"]=[]
    while data:
        n=len(data)
        while len(zlib.compress(data[:n],9))>39000:
            n=n*3//4
        part=base64.b64encode(zlib.compress(data[:n],9))+b"\n"
        data=data[n:]
        with (a.out/("part%02d.txt"%len(proof["parts"]))).open("xb") as f:
            f.write(part)
        proof["parts"].append([len(part),sha(part)])
    with (a.out/"metadata.json").open("xb") as f:
        f.write((short(proof)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate","deps","work","out","cargo"):
        p.add_argument("--"+n,type=Path,required=n!="cargo")
    a=p.parse_args()
    result=subprocess.run([sys.executable,"-B",HERE/"run_active.py",*sys.argv[1:]],stderr=subprocess.PIPE,text=True)
    if result.returncode!=1 or REASON not in result.stderr:
        raise RuntimeError("expected the native protected-member stop")
    resume(a,{"exit":result.returncode,"stderr":result.stderr.splitlines()[0]})
