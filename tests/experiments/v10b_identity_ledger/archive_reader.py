"""Read all original public checks in independent Python interpreters."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ARCHIVE="1bb0fc2f1819eaddf6698716db53519799e59c72"
SOURCE="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
FIXTURE="f069fa706fce5350fa98e98894a0912f68b2f916f70e64e89f322c96d3b00d3b"
# name, analysis, full count, pilot count, source digest and expected report
STUDIES={
    "timed":("v10b_timed_readers","delay",9,3,
             "c9a128298dceb9b5ddd7ce4739f245a2590e124f4a001f05d2d7de5f51e58162",
             "4066db472468cbe9ea9f3ad55d34a66a985c48ebc5a30a5931ae063eda1487d5"),
    "change":("v10b_change_demand","outcome",8,2,
              "1287651a79b7943247fe93e8ee0699c1481b3d544d3f0427acfaaee4fc41e68a",
              "ab4e3208e96801b2408d3a96debb30cb93eeec8b0335e5e73808a8af0e3de868"),
    "pinned":("v10b_pinned_delivery","retained",8,2,
              "efdc31f9970310ae3c9a9ec25743883801fd4b0b520b0db50255c6ad1005f42a",
              "6381bfd9e05601cd229792fa5822e10885155842d7e449de7a2d0799b7e0e963"),
    "clock":("v10b_observer_clocks","time_fit",6,0,
             "913d48c2c0d78cb7e529cff241c89bf9f56e6d7131dd3ccdd5fc6ffe838f0dc2",
             "983ca3f3f06c7d1009f5ce822ead8be2fd88d9a252f9700948f6d3bd0f7ec078"),
}


def check(test,reason):
    if not test:
        raise ValueError(reason)


def compact(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"


def digest(data):
    return sha256(data).hexdigest()


def extract(key,root,source):
    name,analysis,full,pilots,code,expected=STUDIES[key]
    folder=root/"tests/experiments"/name
    sys.path.insert(0,str(folder))
    mod=importlib.import_module(analysis)
    c=mod.c
    check(mod.HERE==folder,"isolated study")
    receipt=folder/"observations"/"receipt.json"
    meta=json.loads(receipt.read_bytes())
    check(meta["header"]["build"]["revision"]==SOURCE,"library revision")
    generated=c.v.generate()
    check(digest(generated)==code,"native harness identity")
    fixture=c.v.scaling.BASE/"transfers.rs"
    check(digest(fixture.read_bytes())==FIXTURE and
          '(c.scaling.BASE/"transfers.rs").read_bytes()' in (folder/"repeat.py").read_text(),"fixture")
    for clause in ("let account = index % 4;","nonce: 1 + index / 4,","(start..start + count)"):
        check(clause in fixture.read_text(),"fixture position")
    lines=generated.decode().splitlines()
    anchors={}
    for label,pattern in (("prefix","transfers(&cfg, loaded(h-1) * size, count)"),
                          ("identity","assert_eq!(o.transaction, hex::encode(tx))"),
                          ("policy","let confirmed = depth >= 6 && delta >= required;"),
                          ("initial","observed.len() as u64,size*loaded(n)"),
                          ("transfer","loaded(h-1)*size,count"),
                          ("extend","let mut ids=old_ids"),
                          ("unique","assert!(ids.insert(*tx))"),
                          ("first","for (tx,_) in &request.queries"),
                          ("packet","digest(&item.raw)"),
                          ("positive","done.len() as u64,size*(loaded(last)-loaded(base))")):
        matches=[i for i,r in enumerate(lines,1) if pattern in r]
        check(matches,label)
        anchors[label]=matches
    rows=c.collect(folder/"observations")
    raw=(folder/"summary.json").read_bytes()
    check(digest(raw)==expected,"published summary")
    observed=mod.report(rows) if key=="clock" else mod.report(rows,source)
    check(compact(observed)==compact(json.loads(raw)),"full original report, including participation")
    h=c.H.history(128,256)
    short=c.H.history(16,256)
    check(h["blocks"][:16]==short["blocks"] and all(h[k]==short[k] for k in
          ("network","genesis","parameters","timestamp","batch")),"prefix relation")
    check(len(rows)==pilots+full,"all trials")
    out=[]
    for i,(trial,kept,ms,bill,x,_) in enumerate(rows):
        if i<pilots:
            check(trial=="pilot"+str(i) and ms==0,"pilot only")
            continue
        j=i-pilots
        check(trial=="turn-"+str(j) and len(x["rows"]) in (16,128),"complete trial")
        t=x["tail"]
        check(t["progress"]==t["switches"][0],"alias")
        job=meta["jobs"][i]["run"]
        out.append(dict(trial=j,kept=kept,ms=ms,n=len(x["rows"]),startup=x["rows"][-1][-1],
                        combined=observed["trials"][j].get("combined"),
                        prefix_answers=x["responses"],tail=t,process_ns=job["wall_ns"],
                        stdout=job["stdout"]))
    return dict(history=h,streams=out,source=dict(study=name,harness=code,lines=anchors,
                report=expected,receipt=digest(receipt.read_bytes()),pilots=pilots,
                binary=meta["header"]["build"]["binary"]))


def load(key,root,source):
    raw=subprocess.check_output([sys.executable,"-B",str(HERE/"archive_reader.py"),
                                 key,str(root.resolve()),str(source.resolve())])
    return json.loads(raw)


if __name__=="__main__":
    sys.stdout.buffer.write(compact(extract(sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())))
