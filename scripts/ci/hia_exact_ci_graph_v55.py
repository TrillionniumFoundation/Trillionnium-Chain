#!/usr/bin/env python3
"""Exact workspace and separate fuzz Cargo graph V55, metadata only."""
from __future__ import annotations
import argparse,copy,gzip,hashlib,io,json,os,re,subprocess,tomllib
from pathlib import Path
import hia_exact_ci_graph_v54 as predecessor
import hia_exact_ci_graph_v51 as previous
import hia_exact_ci_graph_v50 as prior
import hia_exact_ci_graph_v49 as v49

SCHEMA="trnm.current-cargo-graph-observation.v55"
AUTHORITY="config/pon/hia-current-cargo-graph-v55.json"
AUTHORITY_SHA="59599fe9586697d1d432cc052af2fd061fb97a08ae317ac27ba3ae02b53ed4e0"
GRAPHS="hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz"
OLD="31dc61364dcbf3e3be37467e4e0b9f43f72e21f9"
OLD_TREE="c2a658fde94263ba4b4362885e87d8a7949f6b75"
OLD_WORKFLOW=".github/workflows/hia-current-cargo-graph-v54.yml"
HISTORICAL_WORKFLOW="hia/qualification/current-cargo-graph-v54/historical-workflow.yml"
RUNNERS=("scripts/ci/hia_exact_ci_graph_v55.py","scripts/ci/test_hia_exact_ci_graph_v55.py",
         ".github/workflows/hia-current-cargo-graph-v55.yml")
HISTORICAL_AUTHORITIES=predecessor.HISTORICAL_AUTHORITIES|{'scripts/ci/hia_exact_ci_graph_v54.py': '54672d32fdbe8c02a3a18006046dc30c91c0a136943d18d8bb34f0646b9d813a', 'scripts/ci/test_hia_exact_ci_graph_v54.py': '12b61e0dfb483c0682a8d6ba1406fda172374faa138dfa69717ddebf4f1194bc', 'config/pon/hia-current-cargo-graph-v54.json': '7c03bf7ed303c774e6ff0991de90e205ed0729f97f9b23e0fb9ab1250885e2ac', 'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60', 'hia/qualification/current-cargo-graph-v54/observation.json': 'ae2c3d35c6a9cbefc0d7cdf2224c32a20be8b86a9b4f8cbc12383cc16e105d1c', 'hia/qualification/current-cargo-graph-v54/historical-workflow.yml': '01e8bf5951dc4068ae73f5f5770741c7dfe76e8bf8c3eb7e89f571107b2f4289'}
WORKSPACE,LOCK=previous.WORKSPACE,previous.LOCK
FUZZ_MANIFEST,FUZZ_LOCK=previous.FUZZ_MANIFEST,previous.FUZZ_LOCK
SOURCE=previous.SOURCE
FUZZ_ID=previous.FUZZ_ID
BENCH=predecessor.BENCH
BENCH_MANIFEST=predecessor.BENCH_MANIFEST
CHANGED=set()
TARGET_DELTA={'trillionnium/crates/trnm-pon-node/tests/native_demand_evidence.rs': {'old': {'bytes': 16673, 'sha256': '35943ab69cd524bee84afb09527b9b5a020aa0bbdc172b87cbb845ba07913259', 'git_blob': '61ad67e3b20080b4d2fdaa7386ebbac4c5f57f0c'}, 'current': {'bytes': 19296, 'sha256': 'e2d9441a635d5fc393d0051f53455d5c92a99c2573c1757bdfe94c46b4125ac3', 'git_blob': 'b9d04206c31f3a0d921b17d727b8b2cbe2c0919d'}}}
ident,blob,canonical,read_regular,strict_json,git,bind=(
    prior.ident,prior.blob,prior.canonical,prior.read_regular,prior.strict_json,prior.git,prior.bind)

def need(ok,message):
    if not ok:raise ValueError("V55 graph: "+message)

docs=previous.docs
normalize_fuzz=previous.normalize_fuzz

def lock_transition(old,current,count):
    need(old==current,"unexpected registry or local lock transition")
    previous.registry(old,count)
    return {"unchanged":True,"lock":ident(current),"registry_packages":count}

def summary(g):
    return predecessor.summary(g)

def graph_transition(graphs):
    result={}
    for family in ("workspace","fuzz"):
        for mode in ("default","all"):
            key=family+"_"+mode;a=graphs["old_"+key];b=graphs["current_"+key]
            need(a==b,"unexpected graph change in source-byte-only successor")
            row=summary(a);expected=(30,187 if mode=="default" else 192,157 if mode=="default" else 162,479) if family=="workspace" else (1,155,142,416)
            need((row["workspace_members"],row["packages"],row["active_registry_packages"],row["local_targets"])==expected and row["nodes"]==row["packages"],"graph denominator differs")
            result[key]={"packages":{"added":[],"removed":[],"changed":[]},"nodes":{"added":[],"removed":[],"changed":[]}}
    return result

archive_union=predecessor.archive_union

def verify_target_transition(root,old_root,head,graphs):
    paths=sorted({t["src_path"].replace("@workspace/","trillionnium/",1).removeprefix("@repository/") for k,g in graphs.items() if k.startswith("current_") for p in g["packages"] if p["source"] is None for t in p["targets"]})
    need(len(paths)==482,"exact unique target roster differs")
    changed={}
    for path in paths:
        a=read_regular(old_root/path,16<<20);b=read_regular(root/path,16<<20)
        bind(root,OLD,path,a);bind(root,head,path,b)
        if a!=b:changed[path]={"old":ident(a)|{"git_blob":blob(a)},"current":ident(b)|{"git_blob":blob(b)}}
    need(changed==TARGET_DELTA,"unreviewed target source byte transition")
    return changed

def authority(root):
    raw=read_regular(root/AUTHORITY);need(ident(raw)["sha256"]==AUTHORITY_SHA,"unreviewed current graph authority")
    doc=strict_json(raw)
    need(doc["schema"]=="trnm.current-cargo-graph-authority.v55" and doc["historical_commit"]==OLD and doc["historical_tree"]==OLD_TREE
         and doc["historical_v42_v48_v49_v50_v51_v52_v53_v54_qualify_current"] is False,"historical/current authority differs")
    compressed=read_regular(root/GRAPHS,8<<20);need(ident(compressed)==doc["normalized_graph_archive"],"graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed),mode="rb") as f:payload=f.read((32<<20)+1)
    need(len(payload)<=32<<20 and ident(payload)==doc["normalized_graph_payload"],"graph payload differs")
    graphs=strict_json(payload)
    need(set(graphs)=={p+"_"+f+"_"+m for p in ("old","current") for f in ("workspace","fuzz") for m in ("default","all")},"graph roster differs")
    old_doc,old_graphs=predecessor.authority(root)
    for family in ("workspace","fuzz"):
        for mode in ("default","all"):
            key=family+"_"+mode
            need(graphs["old_"+key]==old_graphs["current_"+key],"V54 predecessor graph differs")
    need(doc["historical_documents"]==old_doc["current_documents"],"V54 predecessor lock/manifests differ")
    for name,g in graphs.items():need(summary(g)==doc["graph_summaries"][name],"graph summary differs: "+name)
    need(graph_transition(graphs)==doc["graph_transition"],"exact graph transition differs")
    need(doc["target_transition"]==TARGET_DELTA,"reviewed source-byte transition authority differs")
    return doc,graphs

def verify_documents(root,old_root,head,doc):
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong current head")
    need(git(root,"rev-parse",OLD+"^{tree}")==OLD_TREE,"historical predecessor tree differs")
    old,om=docs(old_root);current,cm=docs(root)
    need(len(om)==len(cm)==30 and om==cm and set(old)==set(current),"workspace/fuzz manifest roster differs")
    need({p for p in old if current[p]!=old[p]}==CHANGED,"exact document transition differs")
    for p,b in old.items():
        need(doc["historical_documents"][p]==ident(b)|{"git_blob":blob(b)} and git(root,"show",OLD+":"+p,raw=True)==b,
             "exact historical document differs: "+p)
        bind(root,OLD,p,b)
    for p,b in current.items():
        need(doc["current_documents"][p]==ident(b)|{"git_blob":blob(b)},"exact current document differs: "+p)
        bind(root,head,p,b)
    need(set(doc["historical_documents"])==set(old) and set(doc["current_documents"])==set(current),"document roster differs")
    need(old[FUZZ_MANIFEST]==current[FUZZ_MANIFEST],"separate fuzz manifest changed")
    locks={"workspace":lock_transition(old[LOCK],current[LOCK],162),"fuzz":lock_transition(old[FUZZ_LOCK],current[FUZZ_LOCK],142)}
    need(locks==doc["registry_transition"],"registry lock identity differs")
    need(old[BENCH_MANIFEST]==current[BENCH_MANIFEST],"Bench manifest changed in source-only transition")
    for p,sha in HISTORICAL_AUTHORITIES.items():
        raw=read_regular(root/p,8<<20);need(ident(raw)["sha256"]==sha,"historical evidence changed: "+p)
        bind(root,head,p,raw)
        historical=OLD_WORKFLOW if p==HISTORICAL_WORKFLOW else p
        need(git(root,"show",OLD+":"+historical,raw=True)==raw,"historical workflow/source not original: "+p)
    need(not (root/OLD_WORKFLOW).exists() and not git(root,"ls-tree",head,OLD_WORKFLOW),"obsolete V54 current-only workflow remains active")
    runners={}
    for p in (*RUNNERS,AUTHORITY,GRAPHS):
        b=read_regular(root/p,8<<20);bind(root,head,p,b);runners[p]=ident(b)|{"git_blob":blob(b)}
    return old,current,{"head":head,"tree":git(root,"rev-parse","HEAD^{tree}"),"historical":doc["historical_documents"],
                        "current":doc["current_documents"],"runners":runners}

def cargo_fuzz(root,home,all_features):
    env={**os.environ,"CARGO_HOME":str(home),"CARGO_NET_OFFLINE":"true"}
    for key in ("CARGO_TARGET_DIR","CARGO_BUILD_BUILD_DIR","CARGO_BUILD_TARGET","CARGO_ENCODED_RUSTFLAGS","RUSTFLAGS"):env.pop(key,None)
    args=["cargo","metadata","--locked","--offline","--manifest-path",str(root/FUZZ_MANIFEST),"--format-version","1"]
    if all_features:args.append("--all-features")
    raw=subprocess.check_output(args,cwd=root,env=env,timeout=120)
    return normalize_fuzz(strict_json(raw),root,home)

def verify_fuzz_targets(root,source_root,commit,graph):
    tree={}
    for row in git(root,"ls-tree","-rz",commit,"trillionnium","tests/fuzz",raw=True).split(b"\0"):
        if not row:continue
        meta,path=row.split(b"\t",1);mode,kind,oid=meta.decode().split();tree[path.decode()]=(kind,oid)
    count=0
    for p in graph["packages"]:
        if p["source"] is not None:continue
        for t in p["targets"]:
            path=t["src_path"];need(path.startswith("@repository/"),"fuzz target prefix differs")
            rel=path.removeprefix("@repository/")
            need(rel.startswith(("trillionnium/crates/","tests/fuzz/")),"fuzz target path escapes owner")
            b=read_regular(source_root/rel,16<<20)
            need(tree.get(rel)==("blob",blob(b)),"actual fuzz target bytes differ: "+rel);count+=1
    return count

def verify(root,old_root,home,head,out,mode="local"):
    arch,hosting=prior.hosted_binding(root,head,mode)
    if mode=="hosted":
        need(not git(root,"status","--porcelain=v1","--untracked-files=no") and git(old_root,"rev-parse","HEAD")==OLD
             and not git(old_root,"status","--porcelain=v1","--untracked-files=no"),"tracked current/historical drift")
    need(root!=old_root and root not in old_root.parents and old_root not in root.parents,"independent roots required")
    need(out.is_absolute() and out.resolve(strict=False)==out and out!=root and root not in out.parents
         and out!=old_root and old_root not in out.parents and not out.exists(),"fresh external result required")
    version=subprocess.check_output(["cargo","--version"],cwd=root,timeout=15).decode().split()
    rust=subprocess.check_output(["rustc","-Vv"],cwd=root,timeout=15).decode()
    need(version[:2]==["cargo","1.95.0"] and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860" in rust,"pinned Cargo/Rust version differs")
    doc,frozen=authority(root);old,current,binding=verify_documents(root,old_root,head,doc)
    target_transition=verify_target_transition(root,old_root,head,frozen)
    registry_archives=archive_union(old,current,home);need(registry_archives==doc["registry_archives"],"exact archive union differs")
    graphs={};targets={}
    for period,source_root,commit in (("old",old_root,OLD),("current",root,head)):
        for family in ("workspace","fuzz"):
            for graph_mode,all_features in (("default",False),("all",True)):
                key=period+"_"+family+"_"+graph_mode
                g=v49.cargo_metadata(source_root,home,all_features) if family=="workspace" else cargo_fuzz(source_root,home,all_features)
                need(g==frozen[key],"actual locked normalized graph differs: "+key)
                targets[key]=v49.verify_target_bytes(root,source_root,commit,g) if family=="workspace" else verify_fuzz_targets(root,source_root,commit,g)
                graphs[key]=summary(g)
    need(verify_documents(root,old_root,head,doc)==(old,current,binding),"source interval changed")
    need(verify_target_transition(root,old_root,head,frozen)==target_transition,"target-byte interval changed")
    need(authority(root)==(doc,frozen) and archive_union(old,current,home)==registry_archives,"authority/archive interval changed")
    if mode=="hosted":
        need(not git(root,"status","--porcelain=v1","--untracked-files=no") and git(old_root,"rev-parse","HEAD")==OLD
             and not git(old_root,"status","--porcelain=v1","--untracked-files=no"),"tracked interval drift")
    need(mode in ("local","hosted") and prior.hosted_binding(root,head,mode)==(arch,hosting),"hosted tuple/mode changed")
    report={"schema":SCHEMA,"status":"CURRENT_V55_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
            "mode":mode,"hosted_interval":hosting,"metadata_host_architecture":arch,
            "historical_v42_v48_v49_v50_v51_v52_v53_v54_qualify_current":False,"native_execution_qualified":False,
            "production_activation":False,"whole_chain_native":False,"physical_arm64_qualified":False,
            "security_native_parity_qualified_by_this_metadata_report":False,"fuzz_execution_qualified":False,
            "source_binding":binding,"graphs":graphs,"target_files_bound":targets,
            "registry_archives":registry_archives,"registry_transition":doc["registry_transition"],"target_transition":target_transition}
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("xb") as stream:stream.write(json.dumps(report,sort_keys=True,indent=2).encode()+b"\n")
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--historical-root",type=Path,required=True);p.add_argument("--cargo-home",type=Path,required=True)
    p.add_argument("--head",required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--mode",choices=("local","hosted"),default="local");a=p.parse_args()
    print(verify(a.root.resolve(strict=True),a.historical_root.resolve(strict=True),a.cargo_home.resolve(strict=True),a.head,a.output,a.mode)["status"])
if __name__=="__main__":main()
