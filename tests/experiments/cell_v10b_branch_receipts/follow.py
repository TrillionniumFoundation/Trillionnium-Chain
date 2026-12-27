"""Recover storage identities and compare two native active-branch transitions."""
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
SOURCE=Path(os.environ.get("CELL_HISTORY_SCAN",HERE.parent/"cell_v10b_history_scan"))
sys.path.insert(0,str(SOURCE))
import observe as base
from observe import V,require,sha,short,artifacts,catalog,measure

COPY=("anchor.json","node","events.sqlite","plan-7.pin","plan-7.crp1","catalog-7.pin","catalog-7",
      *(f"generation-7-{i}" for i in range(6)))
ABSENT=("tasks.json","subjects.json","receipts.json","roster.json","parent","packed","seeds","scratch")
PHASES=("first","extend-side","side","side-again","extend-original","restored","restored-again")
REUSE={"side-again":"side","restored-again":"restored"}


def inputs(v):
    values=base.inputs(v,"read")
    raw=values.pop("scan.rs")
    require(sha(raw)=="a7003f35fd3a231eef3fe6ed6f000626208ea997668f609d1bb3d7b953a1abb2","prior scanner")
    text=raw.decode()
    # Keep the previously verified historical state and balance pass. Remove
    # the saved roster reader and every append from the old post-scan loop.
    head=text[:text.index("fn main()")]
    walk=text[text.index("    let total = s.tasks.len();"):text.index("    let mut appended = 0;")]
    walk=walk.replace("s.f.terms[i].0","s.prices[i]")
    walk=walk.replace("s.point(&mut n, &j)?","snapshot(&n)?")
    walk=walk.replace("s.point(&mut n,&j)?","snapshot(&n)?")
    walk=walk.replace('if mode == "short" { 8 } else { 64 }',"64")
    walk=walk[:walk.index("    if h != floor")]+"""    assert_eq!((h,cur),(floor,start));
"""+walk[walk.index("    let mut by_id"):]
    begin="""fn main()->R<()> {
    let mode=std::env::args().nth(1).ok_or("mode")?;
    let mut n=chain("six")?;
    let j=open_budget(&n)?;
    let ledger=j.report()?;
    if mode=="extend-side" || mode=="extend-original" {
        println!("{}",extend(&mut n,&j,&mode,&ledger)?);
        return Ok(());
    }
    let s=restore(&mut n,&j,&ledger)?;
"""
    tail="""    out["sources"]=json!(s.tasks);
    out["effects"]=json!(s.subjects);
    out["operations"]=json!(s.operations);
    out["ledger"]=ledger.clone();
    compare(&mut n,&j,&ledger,settled,&mut out)?;
    println!("{out}");
    Ok(())
}
"""
    stitched=head+begin+walk+tail
    require("s.point" not in stitched and "Session::new" not in stitched and "record_native_payment" not in stitched,
            "no application lists or payment replay")
    values["scan.rs"]=stitched.encode()
    values["branch.rs"]=(HERE/"branch.rs").read_bytes()
    values["catalog.rs"]+=b'include!("branch.rs");\n'
    return values


def source_sizes(root):
    return {name:measure(root/name) if (root/name).is_dir()
            else [1,(root/name).stat().st_size,(root/name).stat().st_blocks*512] for name in COPY}


def run(a):
    v=a.candidate.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=v,check=True)
    src=a.history.resolve()
    work=a.work.resolve()
    work.mkdir(mode=0o700)
    a.out.mkdir(mode=0o700,exist_ok=True)
    require(not list(a.out.iterdir()),"empty records directory")
    values=inputs(v)
    for n,value in values.items():
        (work/n).write_bytes(value)
    deps=a.deps.resolve()
    libs=artifacts(deps,a.cargo)
    cmd=["rustc","--edition=2021","-Copt-level=1","-Ccodegen-units=1","-Cdebuginfo=0",
         "-Cstrip=debuginfo","-Coverflow-checks=yes","catalog.rs","-L",f"dependency={deps}","-o","test"]
    for name,path in sorted(libs.items()):
        cmd+=["--extern",f"{name}={path}"]
    subprocess.run(cmd,cwd=work,check=True)
    root=work/"instance"
    root.mkdir(mode=0o700)
    for name in COPY:
        origin=src/name
        require(not origin.is_symlink(),"local public output")
        if origin.is_dir():
            require(not any(p.is_symlink() for p in origin.rglob("*")),"local owner files")
            shutil.copytree(origin,root/name)
        else:
            require(origin.is_file(),"closed checkpoint")
            shutil.copy2(origin,root/name)
    proof=dict(baseline=V,candidate=catalog.provenance(v),code=sha(Path(__file__).read_bytes()),
               rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
               refs={n:sha(x) for n,x in values.items()},rlibs={k:sha(p.read_bytes()) for k,p in libs.items()},
               binary=sha((work/"test").read_bytes()),copy=source_sizes(root),trace={})
    sample={}
    for stage in PHASES:
        require(not any((root/n).exists() for n in ABSENT),"no external fixture tables")
        command=[work/"test",stage]
        if stage=="extend-original":
            command.append(sample["first"]["start"][1])
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        start=time.monotonic_ns()
        p=subprocess.run(command,cwd=root,stdout=subprocess.PIPE,check=True)
        elapsed=(time.monotonic_ns()-start)//1000
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu=[round((getattr(after,k)-getattr(before,k))*1e6) for k in ("ru_utime","ru_stime")]
        row=json.loads(p.stdout)
        sample[stage]=row
        if stage in REUSE:
            require(row==sample[REUSE[stage]],"exact repeated process read")
        else:
            packet=base64.b64encode(zlib.compress(short(row).encode(),9))+b"\n"
            with (a.out/(stage+".txt")).open("xb") as f:
                f.write(packet)
        proof["trace"][stage]=[elapsed,cpu,p.returncode,sha(short(row).encode()),measure(root)]
        (work/"progress.json").write_text(short(proof)+"\n")
        print(stage,elapsed,cpu,row["end"][:3],row.get("gross"),flush=True)
    with (a.out/"metadata.json").open("xb") as f:
        f.write((short(proof)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("candidate","history","deps","work","out","cargo"):
        p.add_argument("--"+k,type=Path,required=k!="cargo")
    run(p.parse_args())
