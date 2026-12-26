"""Account shared and new manifests under a second funded version."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from native import HERE, PARENT, driver, require, sha
from build import library, link, probe, stage
from run import BACKENDS, provenance
from journal import copy_db


def inspect(owner):
    with tempfile.TemporaryDirectory() as isolated:
        work=Path(isolated)
        with copy_db(owner/"journal.sqlite",work) as db:
            seq,digest=db.execute("select sequence,root from native_budget_meta_v1").fetchone()
            prev=bytes(32)
            events=""
            for i,payload,root in db.execute(
                    "select sequence,payload,root from native_budget_events_v1 order by sequence"):
                require(i==len(events)+1,"sequence")
                prev=bytes.fromhex(sha(b"pon-native-owner-six-lane-budget-v1"+prev+
                    i.to_bytes(8,"little")+len(payload).to_bytes(8,"little")+payload))
                require(root==prev,"event digest")
                events+=str(payload[0])
            require(len(events)==seq and digest==prev,"budget digest")
        with copy_db(owner/"owner/versions.sqlite",work) as db:
            catalog=[r[0] for r in db.execute("select status from version_events order by generation")]
            duties=sorted(r[0] for r in db.execute("select status from version_duties"))
        with copy_db(owner/"owner/objects/retention.sqlite",work) as db:
            physical=[list(r) for r in db.execute(
                "select status,initial_bytes,repair_bytes,reserved from obligations order by position")]
        return dict(catalog=catalog,duties=duties,journal=digest.hex(),events=events,physical=physical)


def execute(work,backend,mask):
    with tempfile.TemporaryDirectory(prefix="shared-publisher-") as d:
        root=Path(d)

        def call(binary,action):
            result=subprocess.run([work/binary,action,backend,str(mask)],cwd=root,
                        timeout=120,capture_output=True,text=True)
            require(result.returncode==0,(backend,mask,action,result.returncode,result.stderr[-1600:]))
            return json.loads(result.stdout)

        setup=call("control","prepare")
        before=call("control","attempt")
        shutil.rmtree(root/"source")
        row=dict(backend=backend,mask=mask,setup=setup,direct=before)
        for action in ["update","old_expiry","objects_due","final","closed"]:
            v=call("renew",action)
            if action=="update":
                for file in root.glob("delta.sqlite*"):
                    file.unlink()
            v["snapshot"]=inspect(root)
            row[action]=v
        return row


def identities(work):
    return dict(schema=1,parent=provenance(),production=False,driver=sha(driver()),
                scripts={n:sha((HERE/n).read_bytes()) for n in ["native.py","renew.rs","replay.py"]},
                binaries={n:sha((work/n).read_bytes()) for n in ["control","renew"]})


def measure(work,information,folder):
    folder.mkdir()
    header=identities(work)
    files={}
    for b in BACKENDS:
        for mask in range(8):
            print(b,mask,flush=True)
            record=execute(work,b,mask)
            path=folder/f"{b}-{mask//3}.jsonl"
            with path.open("a") as f:
                f.write(json.dumps(record,separators=(",",":"),sort_keys=True)+"\n")
            files[path.name]=sha(path.read_bytes())
    require(identities(work)==header,"changed source or executable")
    header.update(libraries=information,files=files)
    (folder/"metadata.json").write_text(json.dumps(header,sort_keys=True,indent=2)+"\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--offline",action="store_true")
    args=p.parse_args()
    require(not args.out.exists(),"use a fresh directory")
    with tempfile.TemporaryDirectory(prefix="two-funded-versions-") as t:
        work=Path(t)/"checkout"
        stage(work)
        libs=library(work,False,args.offline)
        link(work,libs,probe(),"control")
        link(work,libs,driver(),"renew")
        info={n:{k:v for k,v in lib.items() if k!="path"} for n,lib in libs.items()}
        measure(work,info,args.out)


if __name__=="__main__":
    main()
