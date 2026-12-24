#!/usr/bin/env python3
"""Exact workspace and separate fuzz Cargo graph V56, metadata only."""
from __future__ import annotations
import argparse,copy,gzip,hashlib,io,json,os,re,subprocess,tomllib
from pathlib import Path
import hia_exact_ci_graph_v55 as predecessor
import hia_exact_ci_graph_v51 as previous
import hia_exact_ci_graph_v50 as prior
import hia_exact_ci_graph_v49 as v49

SCHEMA="trnm.current-cargo-graph-observation.v56"
AUTHORITY="config/pon/hia-current-cargo-graph-v56.json"
AUTHORITY_SHA="f84c710588adc31ac3e454c3e7ed95ed4a257a7aa672fec6b5a10a82c43eaf1f"
GRAPHS="hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz"
OLD="1586a820728ddeacc5af3e741130c4a64e7a9593"
OLD_TREE="d638a87e4a6e3d317a65dc6e50788e8d9c3068ef"
OLD_WORKFLOW=".github/workflows/hia-current-cargo-graph-v55.yml"
HISTORICAL_WORKFLOW="hia/qualification/current-cargo-graph-v55/historical-workflow.yml"
RUNNERS=("scripts/ci/hia_exact_ci_graph_v56.py","scripts/ci/test_hia_exact_ci_graph_v56.py",
         ".github/workflows/hia-current-cargo-graph-v56.yml")
HISTORICAL_AUTHORITIES=predecessor.HISTORICAL_AUTHORITIES|{'scripts/ci/hia_exact_ci_graph_v55.py': '3a2408bdb0bb38a31ff84c9fdaf38e25b5191f390b1c793d0a4bea5fec3fe587', 'scripts/ci/test_hia_exact_ci_graph_v55.py': '2588e76036e78d3183f00ddc96bb7abef9f560ff5b7fe8bfaf4a118b4ee0ca5f', 'config/pon/hia-current-cargo-graph-v55.json': '59599fe9586697d1d432cc052af2fd061fb97a08ae317ac27ba3ae02b53ed4e0', 'hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60', 'hia/qualification/current-cargo-graph-v55/observation.json': 'c121b122c2a3cc004a3e92690f8883b940768fd5b297b4efcb2e18411ad06c9b', 'hia/qualification/current-cargo-graph-v55/historical-workflow.yml': '78887c6fc443f4acd3aedf0a73633ce25a4bc17a62d988cc59772e2f829d9cae'}
WORKSPACE,LOCK=previous.WORKSPACE,previous.LOCK
FUZZ_MANIFEST,FUZZ_LOCK=previous.FUZZ_MANIFEST,previous.FUZZ_LOCK
SOURCE=previous.SOURCE
FUZZ_ID=previous.FUZZ_ID
BENCH=predecessor.BENCH
BENCH_MANIFEST=predecessor.BENCH_MANIFEST
CHANGED=set()
TARGET_DELTA={'trillionnium/crates/trnm-pon-node/tests/native_growth_cli.rs': {'old': {'bytes': 28256, 'sha256': '3fc3ec01118208fd6b276ceb0a9115bd2077367fad6475bc833ed84c3f77dee4', 'git_blob': '1b8f35c3ac54604332d53055723c3ba7e4e5cd61'}, 'current': {'bytes': 31776, 'sha256': '3cbfc0db611f7dfd257c67731559b4133bf333801814c5fb9bd7687e91e36731', 'git_blob': '89e5aba7b1a4f155915871a658e5ecdd71619c37'}}}
ident,blob,canonical,read_regular,strict_json,git,bind=(
    prior.ident,prior.blob,prior.canonical,prior.read_regular,prior.strict_json,prior.git,prior.bind)

def need(ok,message):
    if not ok:raise ValueError("V56 graph: "+message)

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
    need(doc["schema"]=="trnm.current-cargo-graph-authority.v56" and doc["historical_commit"]==OLD and doc["historical_tree"]==OLD_TREE
         and doc["historical_v42_v48_v49_v50_v51_v52_v53_v54_v55_qualify_current"] is False,"historical/current authority differs")
    compressed=read_regular(root/GRAPHS,8<<20);need(ident(compressed)==doc["normalized_graph_archive"],"graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed),mode="rb") as f:payload=f.read((32<<20)+1)
    need(len(payload)<=32<<20 and ident(payload)==doc["normalized_graph_payload"],"graph payload differs")
    graphs=strict_json(payload)
    need(set(graphs)=={p+"_"+f+"_"+m for p in ("old","current") for f in ("workspace","fuzz") for m in ("default","all")},"graph roster differs")
    old_doc,old_graphs=predecessor.authority(root)
    for family in ("workspace","fuzz"):
        for mode in ("default","all"):
            key=family+"_"+mode
            need(graphs["old_"+key]==old_graphs["current_"+key],"V55 predecessor graph differs")
    need(doc["historical_documents"]==old_doc["current_documents"],"V55 predecessor lock/manifests differ")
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
    need(not (root/OLD_WORKFLOW).exists() and not git(root,"ls-tree",head,OLD_WORKFLOW),"obsolete V55 current-only workflow remains active")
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
    report={"schema":SCHEMA,"status":"CURRENT_V56_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
            "mode":mode,"hosted_interval":hosting,"metadata_host_architecture":arch,
            "historical_v42_v48_v49_v50_v51_v52_v53_v54_v55_qualify_current":False,"native_execution_qualified":False,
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
