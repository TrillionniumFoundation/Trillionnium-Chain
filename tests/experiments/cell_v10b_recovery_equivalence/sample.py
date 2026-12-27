"""Observe normal development chain growth at different activation and M12 cadences."""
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
OP=Path(os.environ.get("CELL_OPEN",HERE.parent/"cell_v10b_open_settlement"))
sys.path.insert(0,str(OP))
import trial_open as prev
from trial_open import base,V,require,short,sha,catalog,clone,reading,measure,once,delta
from check_open import merge

CADENCE={"units":"units","four":"four","three":"three","bulk":"all","early":"units",
         "reverse":"units","replica":"four"}
def steps(arm):
    return ["start"]+(["recover"] if arm=="early" else [])+["advance","inspect","settle","check"]

def inputs(v):
    files=reading(v)
    b=files["branch.rs"].decode()
    b=once(b,'let selected = n.growth_activate_with_progress',"""
        let pattern=std::env::args().nth(3).ok_or("activation schedule")?;
        let apply=match pattern.as_str() {
            "units" => true, "four" => (h-base)%4==0,
            "three" => (h-base)%4==3,"all" => false,
            _=>return Err("activation schedule".into())
        };
        let selected = if apply || h==goal {n.growth_activate_with_progress""")
    b=once(b,"})?;\n        let (tip, generation)","})?} else {n.active()?.0};\n        let (tip, generation)")
    files["branch.rs"]=(b+'include!("detail.rs");\n').encode()
    files["detail.rs"]=(HERE/"detail.rs").read_bytes()
    scan=files["scan.rs"].decode()
    tag="observe_active(&mut n,&mut j,&s,&mode,settled,&mut out)?;"
    files["scan.rs"]=once(scan,tag,tag+"\n    detail(&mut n,&j,&s,&mut out)?;").encode()
    r=files["reconcile.rs"].decode()
    r=once(r,"for i in 0..s.tasks.len() {","""
    let mut order:Vec<_>=(0..s.tasks.len()).collect();
    if mode=="settle" && std::env::args().nth(2).as_deref()==Some("reverse") {order.reverse();}
    let mut appends=vec![];
    for i in order {""")
    r=once(r,"totals[1] += w;","""totals[1] += w;
                let updated=j.report()?;
                appends.push(json!([i,hex::encode(claim),updated["sequence"],updated["journal_root"]]));""")
    r=once(r,"assert!(active.is_empty());","""assert!(active.is_empty());
    // Return the same Task ordering for comparison. Preserve actual append order separately.
    rows.sort_by_key(|v|v[0].as_u64().unwrap());
    if mode=="settle" && std::env::args().nth(2).as_deref()==Some("reverse") {bindings.reverse();}
    out["appends"]=json!(appends);""")
    files["reconcile.rs"]=r.encode()
    return files

def baseline():
    def raw(k):
        return json.loads(zlib.decompress(base64.b64decode((OP/"records"/(k+".txt")).read_bytes())))
    rows={}
    for k in ("straight-inspect","straight-advance","straight-settle","straight-check"):
        rows[k]=merge(rows.get(prev.REF.get(k)),raw(k))
    rows["execute"]=raw("execute")
    return rows

def ref(stage):
    if stage in ("start","recover"):
        return "straight-inspect"
    if stage=="inspect":
        return "straight-settle"
    return "straight-"+stage

def run(a):
    a.work.mkdir(mode=0o700)
    a.out.mkdir(mode=0o700)
    v=a.candidate.resolve()
    old=baseline()
    start=old["execute"]
    expected=json.loads((OP/"records/metadata.json").read_bytes())
    proof=dict(revision=V,candidate=catalog.provenance(v),
               rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
               driver=sha(Path(__file__).read_bytes()),trace={},copies={},
               source=sha((OP/"records/metadata.json").read_bytes()))
    values=inputs(v)
    base.inputs=lambda v,role: values
    try:
        base.build(a,"read",proof)
    finally:
        base.inputs=prev.PRIOR_INPUTS
    binary=(a.work/"read/test").resolve()
    responses={}
    for arm,cadence in CADENCE.items():
        root=a.work/arm
        proof["copies"][arm]=clone(a.history,root)
        for stage in steps(arm):
            key=arm+"."+stage
            require(not any((root/n).exists() for n in prev.follow.ABSENT),"no application rosters")
            ack=(root/"ack.bin").read_bytes()
            require([len(ack),sha(ack)]==expected["ack"],"unchanged original target ACKs")
            cmd=[binary,("inspect" if stage=="start" else stage)]
            if stage=="advance":
                cmd+=["133",cadence]
            elif stage=="settle" and arm=="reverse":
                cmd.append("reverse")
            before=resource.getrusage(resource.RUSAGE_CHILDREN)
            t=time.monotonic_ns()
            proc=subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,check=True)
            elapsed=(time.monotonic_ns()-t)//1000
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu=[round((getattr(after,f)-getattr(before,f))*1e6) for f in ("ru_utime","ru_stime")]
            row=json.loads(proc.stdout)
            if stage=="start":
                require(row["start"]==old["straight-inspect"]["start"]
                        and row["ledger"]==old["straight-inspect"]["ledger"]==row["after"]
                        and row["ledger"]["sequence"]==start["end"][5]
                        and row["ledger"]["journal_root"]==start["journal_root"],
                        "owner snapshot and M12 before writes")
            proof["trace"][key]=[elapsed,cpu,proc.returncode,sha(short(row).encode()),measure(root)]
            responses[key]=delta(old[ref(stage)],row)
            (a.work/"progress.json").write_text(short(proof)+"\n")
            print(key,elapsed,row["end"][:3],row.get("after",{}).get("sequence"),flush=True)
    payload=base64.b64encode(zlib.compress(short(responses).encode(),9))+b"\n"
    proof["pack"]=[len(payload),sha(payload)]
    (a.out/"responses.txt").write_bytes(payload)
    (a.out/"metadata.json").write_text(short(proof)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate","deps","work","out","history","cargo"):
        p.add_argument("--"+name,type=Path,required=name!="cargo")
    run(p.parse_args())
