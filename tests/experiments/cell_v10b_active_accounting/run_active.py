"""New local V10b observer on a stopped native owner with live and retired terms."""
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
OP=Path(os.environ.get("CELL_OPEN",HERE.parent/"cell_v10b_open_settlement"))
sys.path.insert(0,str(OP))
import trial_open as prev
from trial_open import base,V,require,short,sha,catalog,measure,once,delta
from check_open import merge

PRE=("fund","store","old","handoff","resume","both")
PRODUCE=PRE+("gap",)
OBS=("inspect","recover","check","advance-closed","inventory","verify")
FILES=("parent","packed","roster.json","ack.bin","anchor.json","node","events.sqlite")
NAMES=FILES+tuple(f"{stem}{g}{tail}" for g in (7,8) for stem,tail in
                   [("catalog-",""),("catalog-",".pin"),("plan-",".crp1"),("plan-",".pin")]+
                   [("generation-",f"-{s}") for s in range(6)])
ROSTERS=("tasks.json","receipts.json","subjects.json","seeds")

def inputs(v):
    source=prev.emission(v)
    old=prev.reading(v)
    main=source["catalog.rs"].decode()
    main=once(main,"let t = &a.native.target;",
              "let t = &a.native.target;capture(t.operation,a.native.target_receipt)?;")
    main=once(main,'fn main() -> R<()> {','fn producer() -> R<()> {')
    main=once(main,'match a.as_str() {','''match a.as_str() {
        "gap" => return gap(&mut s,&mut node,&mut j,&mut out),''')
    source["catalog.rs"]=(main+'\ninclude!("active.rs");\ninclude!("rescan.rs");\n').encode()
    scan=old["scan.rs"].decode()
    head=scan[:scan.index('    if matches!')]
    head=once(head,'fn main()->R<()> {','fn read()->R<()> {')
    body=scan[scan.index('    let s=restore('):]
    body=once(body,'    let s=restore(&mut n,&j,&ledger)?;',"""
    if mode=="advance-closed" {
        let before=snapshot(&n)?;
        assert_eq!(before[0],109);
        let step=grow_one(&mut n,110,vec![])?;
        assert_eq!(j.report()?,ledger);
        println!("{}",json!({"start":before,"end":snapshot(&n)?,"block":step,"sequence":ledger["sequence"],"journal_root":ledger["journal_root"]}));
        return Ok(());
    }
    let mut inv=vec![];
    let s=restore(&mut n,&j,&ledger,&mut inv)?;
    assert_eq!(s.tasks.len(),174);""")
    body=once(body,'    println!("{out}");','''    out["inventory"]=json!(inv);
    out["terms"]=json!(s.terms);
    out["reads"]=json!(live(&mut n,&s)?);
    assert_eq!(j.report()?,out["after"]);
    assert_eq!(snapshot(&n)?,out["start"]);
    println!("{out}");''')
    src=old["reconcile.rs"].decode()
    src=once(src,'    closed: Vec<bool>,','    closed: Vec<bool>, terms: Vec<(u64,u64)>,')
    src=once(src,'report: &Value) -> R<Bindings>','report: &Value, inv:&mut Vec<Value>) -> R<Bindings>')
    src=once(src,'    let mut p = Platform::open(7, dl)?;','')
    src=once(src,'    for chunk in p.file.plan().chunks() {','''
    let h=snapshot(n)?[0].as_u64().ok_or("height")?;
    for g in [7,8] {
    let mut p=Platform::open(g,dl)?;
    let expiry=window(g).1;
    let before=inventory(&p.catalog,g,h,dl)?;
    for chunk in p.file.plan().chunks() {''')
    src=once(src,'            let r = n.retire_native_cell_shard','            if h>=expiry {let r = n.retire_native_cell_shard')
    src=once(src,'            let entry = (\n                r.funding_operation,','            }\n            let entry = (\n                cc.funding_operation,')
    src=once(src,'        let got = n.retire_native_cell_version','        if h>=expiry {let got = n.retire_native_cell_version')
    src=once(src,'        let site = (0..6)','        }\n        let site = (0..6)')
    src=once(src,'            got.contract_commitment,','            root.contract_commitment(),')
    src=once(src,'            } else {\n                let r = n.retire_native_cell_version_member','            } else if h>=expiry {\n                let r = n.retire_native_cell_version_member')
    src=once(src,'    let tip = n.active()?.0;','''
    inv.push(json!([g,before,inventory(&p.catalog,g,h,dl)?,hex::encode(p.file.commitment())]));
    }
    let tip = n.active()?.0;''')
    src=once(src,'(op, claim, effect, site)).is_none()','(op, claim, effect, site,lo,hi)).is_none()')
    src=once(src,'for (key, (op, claim, effect, site)) in by_source','for (key, (op, claim, effect, site,lo,hi)) in by_source')
    src=once(src,'        data.sites.push(site);','        data.sites.push(site);data.terms.push((lo,hi));')
    # No expiry closure in this observer. The service remains open at the live height.
    begin=src.index('    if mode == "settle" {')
    src=src[:begin]+src[src.index('    out["waiting"]',begin):]
    src=src.replace(' || mode == "settle"','').replace('let mut closes = 0;','let closes = 0;')
    for word in ("id(i,", "provider(i)", "key[1]", "claim[1]", "close_expired(", "record_resources("):
        require(word not in src+body,"recovery uses observed bindings")
    branch=old["branch.rs"].decode()
    snap=branch[branch.index("fn snapshot("):branch.index("fn extend(")]
    source["rescan.rs"]=(snap+src+head+body).encode()
    source["active.rs"]=(HERE/"active.rs").read_bytes()
    return source


def copy_stopped(source,target):
    target.mkdir(mode=0o700)
    files=set(NAMES)|{p.name for p in source.glob("events.sqlite*")}
    for name in sorted(files):
        p=source/name
        require(not p.is_symlink(),"regular stopped owner paths")
        if p.is_dir():
            require(not any(q.is_symlink() for q in p.rglob("*")),"regular files")
            shutil.copytree(p,target/name)
        else:
            shutil.copy2(p,target/name)
    def inventory(root):
        return {p.name:[p.stat().st_size,sha(p.read_bytes())] for p in root.iterdir()
                if p.is_file() and p.name in files}
    require(inventory(source)==inventory(target),"file companions and metadata")
    return [measure(target),inventory(target)]


def run(a):
    a.work.mkdir(mode=0o700)
    a.out.mkdir(mode=0o700)
    v=a.candidate.resolve()
    authority=base.prior(v)
    generated=inputs(v)
    m=dict(revision=V,candidate=catalog.provenance(v),script=sha(Path(__file__).read_bytes()),
           rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),trace={})
    base.inputs=lambda v,role: generated
    try:
        base.build(a,"test",m)
    finally:
        base.inputs=prev.PRIOR_INPUTS
    history=a.work/"history"
    history.mkdir(mode=0o700)
    catalog.fixture(history)
    cold=a.work/"cold"
    rows={}
    for stage in PRODUCE+OBS:
        if stage=="inspect":
            m["copy"]=copy_stopped(history,cold)
            require(m["copy"][1]["ack.bin"][0]==174*64,"two full sets")
        root=history if stage in PRODUCE else cold
        if root==cold:
            require(not any((root/n).exists() for n in ROSTERS),"no Task, subject, receipt or seed input")
        if stage=="old":
            (history/"seeds").rename(a.work/"unused-seeds")
        scratch=root/"scratch"
        if scratch.exists():
            require(not scratch.is_symlink(),"dedicated scratch")
            shutil.rmtree(scratch)
        scratch.mkdir(mode=0o700)
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        start=time.monotonic_ns()
        call=subprocess.run([(a.work/"test/test").resolve(),stage],cwd=root,stdout=subprocess.PIPE,check=True)
        wall=(time.monotonic_ns()-start)//1000
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu=[round((getattr(after,k)-getattr(before,k))*1e6) for k in ("ru_utime","ru_stime")]
        r=json.loads(call.stdout)
        if stage in PRE:
            ref=authority[stage]
            require({k:v for k,v in r.items() if k!="ledger"}==
                    {k:v for k,v in ref.items() if k!="ledger"},"unchanged physical preparation")
        if stage=="inspect":
            x=rows["gap"]
            require(x["end"][:2]==r["start"][:2] and x["end"][2]==r["start"][3]
                    and x["end"][5]==r["ledger"]["sequence"]
                    and x["journal_root"]==r["ledger"]["journal_root"]
                    and r["ledger"]==r["after"] and x["reads"][-1:]==r["reads"],
                    "exact producer checkpoint before appending")
        m["trace"][stage]=[wall,cpu,call.returncode,sha(short(r).encode()),measure(root)]
        rows[stage]=r
        (a.work/"progress.json").write_text(short(m)+"\n")
        (a.work/(stage+".out")).write_text(short(r)+"\n")
        print(stage,wall,r["end"][0],r.get("money"),r.get("after",{}).get("sequence"),flush=True)
    save(a.out,m,rows,authority)


def save(out,m,rows,authority):
    prior=None
    packed={}
    for name in PRODUCE+OBS:
        row=rows[name]
        ref=authority.get(name) if name in PRE else prior if name in OBS and name!="advance-closed" else None
        patch=delta(ref,row)
        require(merge(ref,patch)==row,"full response round trip")
        packed[name]=patch
        if name in OBS and name!="advance-closed":
            prior=row
    # Each part independently unpacks. Rejoin the JSON bytes before decoding.
    raw=short(packed).encode()
    m["parts"]=[]
    while raw:
        end=len(raw)
        while True:
            b=base64.b64encode(zlib.compress(raw[:end],9))+b"\n"
            if len(b)<55000:
                break
            end=end*3//4
        raw=raw[end:]
        (out/("part%02d.txt"%len(m["parts"]))).write_bytes(b)
        m["parts"].append([len(b),sha(b)])
    (out/"metadata.json").write_text(short(m)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate","deps","work","out","cargo"):
        p.add_argument("--"+n,type=Path,required=n!="cargo")
    run(p.parse_args())
