"""Join the two full source lanes and project exact unittest names from local logs."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import argparse

HEAD="66585be5b018df47fcc005ea9cb9ef544dd3e88d"
TREE="d21ed868cdca076817ba0cdb8f004fd1bcda58ed"
MAIN="660e56ddb933c9a30740599d86ea932d07dc6f5e"
PREVIOUS="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
MERGE="e13f56a2154c67a7cee91fc382d1ccd73de873f8"
MODULES={"test_ci_source_integrity":43,"test_project_boundary":55,"test_pq_current_source_successor_v11":16}
HERE=Path(__file__).resolve().parent


def check(ok,why):
    if not ok:
        raise ValueError(why)


def git(repo,*args):
    return subprocess.check_output(["git","-C",repo,"--no-replace-objects",*args])


def inventory(repo):
    rows=git(repo,"ls-tree","-r","-l","-z","--full-tree",HEAD)
    files={}
    for line in rows.rstrip(b"\0").split(b"\0"):
        head,path=line.split(b"\t",1)
        mode,kind,blob,size=head.decode().split()
        check(kind=="blob"and mode in ("100644","100755"),"file")
        files[path.decode()]=dict(mode=mode,oid=blob,bytes=int(size))
    check(git(repo,"show","-s","--format=%T %P",MERGE).decode().split()==[TREE,MAIN,HEAD],"merge")
    check(git(repo,"rev-parse",HEAD+"^{tree}").decode().strip()==TREE,"tree")
    git(repo,"merge-base","--is-ancestor",PREVIOUS,HEAD)
    git(repo,"merge-base","--is-ancestor",MAIN,HEAD)
    delta=git(repo,"diff","--name-status","--no-renames",PREVIOUS,HEAD).decode().splitlines()
    changes={}
    for line in delta:
        status,path=line.split("\t")
        changes[path]=dict(files[path],status=status,
                     prior_bytes=0 if status=="A" else int(git(repo,"cat-file","-s",PREVIOUS+":"+path)))
    return dict(count=len(files),size=sum(r["bytes"]for r in files.values()),
                blobs=len({r["oid"]for r in files.values()}),delta=changes,
                digest=hashlib.sha256(rows).hexdigest())


def project(repo,logs):
    result=dict(files=inventory(repo),lanes={},hosted=False,production=False)
    for lane in ["head","merge"]:
        load=lambda name:json.loads((logs/(lane+"-"+name+".json")).read_bytes())
        suite={}
        for module,count in MODULES.items():
            raw=(logs/(lane+"-"+module+".log")).read_bytes()
            text=raw.decode()
            matches=re.findall(r"^test_\w+ \(([\w.]+)\) \.\.\. ok$",text,re.M)
            check(len(matches)==len(set(matches))==count and all(x.startswith(module+".") for x in matches),
                  "individual passes "+module)
            seconds=re.findall(r"^Ran "+str(count)+r" tests in (\d+\.\d+)s\n\nOK$",text,re.M)
            check(len(seconds)==1,"full summary")
            suite[module]=dict(seconds=seconds[0],cases=matches,transcript_sha256=hashlib.sha256(raw).hexdigest())
        result["lanes"][lane]=dict(start=load("start"),end=load("end"),suites=suite)
    check((logs/"structure.log").read_bytes()==(logs/"structure-full.log").read_bytes(),"structure")
    result["structural"]=json.loads((logs/"structure-full.log").read_bytes())
    return result


def verify(doc):
    inv=doc["files"]
    check((inv["count"],inv["blobs"],inv["size"])==(42515,30058,4014639119),"full inventory")
    changes=inv["delta"]
    check(len(changes)==10 and sorted(x["status"]for x in changes.values())==["A"]*4+["M"]*6,"delta")
    check(sum(v["bytes"]-v["prior_bytes"]for v in changes.values())==inv["size"]-4012499334,
          "delta bytes")
    check(changes["README.md"]["prior_bytes"]==0 and changes["README.md"]["status"]=="M","README")
    for lane,data in doc["lanes"].items():
        ishead=lane=="head"
        check(data["start"]==data["end"]==dict(schema="trnm-ci-source-v1",candidate=HEAD,
              kind="head"if ishead else "prospective-merge",base=None if ishead else MAIN,
              prospective_merge=None if ishead else MERGE,tested_tree=TREE,tested_commit=HEAD if ishead else MERGE,
              tracked_entries=inv["count"],tracked_bytes=inv["size"],tracked_worktree_verified=True,
              tests_executed_by_identity_check=False),"before and after")
        check(set(data["suites"])==set(MODULES),"complete suites")
        for module,n in MODULES.items():
            result=data["suites"][module]
            names=result["cases"]
            check(len(names)==len(set(names))==n and names==doc["lanes"]["head"]["suites"][module]["cases"]
                  and all(x.startswith(module+".") for x in names),"same methods")
            check(float(result["seconds"])>0 and len(bytes.fromhex(result["transcript_sha256"]))==32,"test metadata")
    s=doc["structural"]
    check(set(doc["lanes"])=={"head","merge"}and s["tested_commit"]==HEAD and s["tested_tree"]==TREE
          and s["status"]=="PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO","source scope")
    check(s["current_delta_entries"]==8 and s["committed_native_inventory_paths"]==1688,"inventory scope")
    for k in ("production_activation","cryptographic_acceptance","full_original_private_validator_executed",
              "review_owner_authenticated_here","full_physical_worktree_verified","whole_chain_pq_qualified",
              "historical_semantics_qualified","public_projection_substitution_used"):
        check(s[k]is False,k)
    check(doc["hosted"]is doc["production"]is False,"qualification")
    return dict(files=inv["count"],bytes=inv["size"],lanes=2,distinct=sum(MODULES.values()),production=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path)
    p.add_argument("--project",type=Path,help="capture logs with --repo")
    args=p.parse_args()
    file=HERE/"identity.json"
    if args.project:
        check(args.repo,"Git required")
        d=project(args.repo,args.project)
        verify(d)
        print(json.dumps(d,sort_keys=True,indent=2))
    else:
        d=json.loads(file.read_bytes())
        if args.repo:
            check(inventory(args.repo)==d["files"],"full Git data")
        print(json.dumps(verify(d),sort_keys=True))
