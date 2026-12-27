"""Single synthetic checkout, active Task escrow, ordinary growth and M12."""
import argparse
import base64
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
import zlib

HERE=Path(__file__).resolve().parent
BRANCH=Path(os.environ.get("CELL_BRANCH",HERE.parent/"cell_v10b_branch_receipts"))
sys.path.insert(0,str(BRANCH))
import follow
from follow import require,sha,short,artifacts,catalog,measure,V,base

COPY=follow.COPY+("ack.bin",)
STEPS={"straight":("inspect","advance","settle","check"),
       "fork":("inspect","fork","recover","repeat","advance","expired","return","settle","check")}
PRIOR_INPUTS=base.inputs


def once(src,before,after):
    require(src.count(before)==1,"fixture boundary "+before[:32])
    return src.replace(before,after)


def emission(v):
    files=PRIOR_INPUTS(v,"emit")
    text=files["catalog.rs"].decode()
    text=once(text,"let budget = id(i, 3);",
              'let budget = hash(b"open-development-budget", &[&decode(&self.tasks[i])?]);')
    text=once(text,"assert_eq!(rc.target.version,",
              'if first { capture(rc.target.operation,rc.target_receipt)?; }\n            assert_eq!(rc.target.version,')
    text=once(text,"let y = &x.target;",
              'let y = &x.target;\n                if fresh {capture(y.operation,x.target_receipt)?;}')
    text=once(text,"let t = &slot.native.target;",
              'let t = &slot.native.target;\n            if slot.native.replay==NativeBudgetReplayV1::New {'
              'capture(slot.operation,slot.native.target_receipt)?;}')
    files["catalog.rs"]=text.encode()
    fixture=files["fixture.rs"].decode()
    # Leave local closure to the final observer. Retire all physical duties on time.
    fixture=fixture[:fixture.index("        for i in 0..87 {")]+fixture[fixture.index('        out["checkpoint"]'):]
    fixture=once(fixture,"for h in 101..=132","for h in 101..=110")
    fixture=once(fixture,"if noted.len() < 6 {","if noted.len() < 6 || (h==107 && noted.len()==6) {")
    fixture=once(fixture,'out["noted"] = json!(noted);',
                 'out["journal_root"]=j.report()?["journal_root"].clone(); out["noted"] = json!(noted);')
    files["fixture.rs"]=fixture.encode()+(HERE/"generate.rs").read_bytes()
    return files


def prepare(a):
    a.out.mkdir(mode=0o700)
    a.work.mkdir(mode=0o700)
    old=base.prior(a.candidate.resolve())
    proof=dict(revision=V,candidate=catalog.provenance(a.candidate.resolve()),
               rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
               emitter=sha((HERE/"generate.rs").read_bytes()),trace={})
    base.inputs=lambda v,role: emission(v)
    try:
        base.build(a,"emit",proof)
    finally:
        base.inputs=PRIOR_INPUTS
    root=a.work/"history"
    root.mkdir(mode=0o700)
    catalog.fixture(root)
    for step in base.PREP:
        base.invoke(a,step,proof,"emit",step,root,old)
    ack=(root/"ack.bin").read_bytes()
    require(len(ack)==87*64,"original target receipts")
    proof["ack"]=[len(ack),sha(ack)]
    proof["fixture_inputs"]={n:sha(b) for n,b in emission(a.candidate.resolve()).items()}
    (a.work/"prepared.json").write_text(short(proof)+"\n")


def reading(v):
    sources=follow.inputs(v)
    scan=sources["scan.rs"].decode()
    scan=once(scan,"let j=open_budget(&n)?;","let mut j=open_budget(&n)?;")
    scan=once(scan,'mode=="extend-side" || mode=="extend-original"','matches!(mode.as_str(),"advance"|"fork"|"return")')
    scan=scan.replace("provider(i)","s.sites[i]")
    scan=once(scan,'terminal[i].ok_or("unresolved Task")?',
              'terminal[i].unwrap_or((if proof[i].is_some(){"receipt"}else{"reserved"},0,None))')
    scan=once(scan,"compare(&mut n,&j,&ledger,settled,&mut out)?;",
              "observe_active(&mut n,&mut j,&s,&mode,settled,&mut out)?;")
    old=sources["branch.rs"].decode()
    transition=old[old.index("fn snapshot("):old.index("fn compare(")]
    transition=transition[:transition.index("    let mut parent = if")]+"""
    let goal=std::env::args().nth(2).ok_or("end")?.parse::<u64>()?;
    let mut parent=n.active()?.0;
    if mode=="fork" {
        for _ in 0..5 {parent=n.growth_packet(parent)?.header.ledger.parent;}
    } else if mode=="return" {
        parent=decode(&json!(std::env::args().nth(3).ok_or("original tip")?))?;
    }
"""+transition[transition.index("    let base ="):]
    transition=once(transition,"base < top && top - base < 64","base <= top && goal>top && goal-base<64")
    transition=once(transition,"base + 1..=top + 1","base + 1..=goal")
    sources["branch.rs"]=(old[old.index("use std::cell"):old.index("struct Bindings")]+transition+
                          'include!("reconcile.rs");\n').encode()
    sources["scan.rs"]=scan.encode()
    sources["reconcile.rs"]=(HERE/"reconcile.rs").read_bytes()
    for name in ("scan.rs","branch.rs","reconcile.rs"):
        for fragment in (b"claim[1]",b"key[1]",b"Session::new",b"provider(i)",b" id(i,"):
            require(fragment not in sources[name],"no index-based binding")
    return sources


# Storage compression only. Every full native response has a separate digest.
REF={"straight-settle":"straight-inspect","straight-check":"straight-settle","fork-inspect":"straight-inspect","fork-recover":"fork-inspect",
     "fork-repeat":"fork-recover","fork-expired":"fork-repeat","fork-settle":"straight-settle",
     "fork-check":"fork-settle"}


def delta(a,b):
    if a==b:
        return []
    if type(a)==type(b)==dict and a.keys()==b.keys():
        return ["d",{k:delta(a[k],value) for k,value in b.items() if a[k]!=value}]
    if type(a)==type(b)==list and len(a)==len(b):
        return ["l",{str(k):delta(x,y) for k,(x,y) in enumerate(zip(a,b)) if x!=y}]
    return ["v",b]


def clone(src,root):
    root.mkdir(mode=0o700)
    # The writer process has exited. Include every companion of the closed
    # owner journal, including any uncheckpointed committed WAL frames.
    names={p.name for p in src.glob("events.sqlite*")}
    require("events.sqlite" in names,"native claim journal")
    for name in sorted(names.union(COPY)):
        f=src/name
        require(not f.is_symlink(),"owned instance")
        if f.is_dir():
            require(not any(x.is_symlink() for x in f.rglob("*")),"owned stores")
            shutil.copytree(f,root/name)
        else:
            require(f.is_file(),"regular checkpoint")
            shutil.copy2(f,root/name)
    def group(path):
        return {q.name:q.stat().st_size for q in path.glob("events.sqlite*")}
    require(group(root)==group(src),"complete owner file group")
    return [measure(root),group(root)]


def recover(a):
    proof=json.loads((a.work/"prepared.json").read_bytes())
    require(proof["fixture_inputs"]=={n:sha(b) for n,b in emission(a.candidate.resolve()).items()},
            "unchanged generation fixture")
    proof.update(driver=sha(Path(__file__).read_bytes()),copies={})
    values=reading(a.candidate.resolve())
    base.inputs=lambda v,role: values
    try:
        base.build(a,"read",proof)
    finally:
        base.inputs=PRIOR_INPUTS
    binary=(a.work/"read/test").resolve()
    seen={}
    executed=json.loads(zlib.decompress(base64.b64decode((a.out/"execute.txt").read_bytes())))
    for arm,steps in STEPS.items():
        root=a.work/arm
        proof["copies"][arm]=clone(a.work/"history",root)
        for stage in steps:
            require(not any((root/p).exists() for p in follow.ABSENT),"no application rosters")
            require(sha((root/"ack.bin").read_bytes())==proof["ack"][1],"unchanged archived ACKs")
            key=arm+"-"+stage
            cmd=[binary,stage]
            if stage=="advance":
                cmd.append("133" if arm=="straight" else "132")
            if stage=="fork":
                cmd.append("111")
            if stage=="return":
                cmd+=["133",seen["fork-inspect"]["start"][1]]
            before=resource.getrusage(resource.RUSAGE_CHILDREN)
            start=time.monotonic_ns()
            p=subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,check=True)
            elapsed=(time.monotonic_ns()-start)//1000
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu=[round((getattr(after,f)-getattr(before,f))*1e6) for f in ("ru_utime","ru_stime")]
            row=json.loads(p.stdout)
            if stage=="inspect":
                prior=executed["end"]
                require(row["start"][:2]==prior[:2] and row["start"][3]==prior[2]
                        and row["ledger"]==row["after"] and row["ledger"]["sequence"]==prior[5]
                        and row["ledger"]["journal_root"]==executed["journal_root"],
                        "pre-exit chain and M12 identity before any advance or append")
            seen[key]=row
            raw=short(row).encode()
            proof["trace"][key]=[elapsed,cpu,p.returncode,sha(raw),measure(root)]
            payload=delta(seen.get(REF.get(key)),row)
            packed=base64.b64encode(zlib.compress(short(payload).encode(),9))+b"\n"
            with (a.out/(key+".txt")).open("xb") as f:
                f.write(packed)
            (a.work/"progress.json").write_text(short(proof)+"\n")
            print(key,elapsed,row["end"][:3],row.get("money"),row.get("after",{}).get("sequence"),flush=True)
    with (a.out/"metadata.json").open("xb") as f:
        f.write((short(proof)+"\n").encode())

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("prepare","recover"))
    for name in ("candidate","deps","work","out","cargo"):
        p.add_argument("--"+name,type=Path,required=name!="cargo")
    args=p.parse_args()
    if args.action=="prepare":
        prepare(args)
    else:
        recover(args)
