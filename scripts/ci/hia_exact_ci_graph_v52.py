#!/usr/bin/env python3
"""Exact workspace and separate fuzz Cargo graph V52, metadata only."""
from __future__ import annotations
import argparse,copy,gzip,hashlib,io,json,os,re,subprocess,tomllib
from pathlib import Path
import hia_exact_ci_graph_v51 as previous
import hia_exact_ci_graph_v50 as prior
import hia_exact_ci_graph_v49 as v49

SCHEMA="trnm.current-cargo-graph-observation.v52"
AUTHORITY="config/pon/hia-current-cargo-graph-v52.json"
AUTHORITY_SHA="e1f300fe65fda5ce3a2084791790fd1f9b07e478d290d9164b8463770bda50f1"
GRAPHS="hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz"
OLD="605edca08ec044b02a11209eec2d1ab120616be0"
OLD_TREE="7dc14c85a0134b9341931ede13c7e34bca5d5920"
OLD_WORKFLOW=".github/workflows/hia-current-cargo-graph-v51.yml"
HISTORICAL_WORKFLOW="hia/qualification/current-cargo-graph-v51/historical-workflow.yml"
RUNNERS=("scripts/ci/hia_exact_ci_graph_v52.py","scripts/ci/test_hia_exact_ci_graph_v52.py",
         ".github/workflows/hia-current-cargo-graph-v52.yml")
HISTORICAL_AUTHORITIES=previous.HISTORICAL_AUTHORITIES|{
    "scripts/ci/hia_exact_ci_graph_v51.py":"234979f80bf67d611aa73ecb47b31ed5ca920810a7860d006fbb6e13dcd78a9e",
    "scripts/ci/test_hia_exact_ci_graph_v51.py":"b41a6c9cda32ed05e47bea67f08eb451e087154c45f8f4d9a1d36ed518297b8d",
    previous.AUTHORITY:previous.AUTHORITY_SHA,
    previous.GRAPHS:"f0e206c96c1c695d1bfddef722773b57bb086f7d1f9bbe288e3f317d5c64fbc1",
    "hia/qualification/current-cargo-graph-v51/observation.json":"38c39ae4ff0d3f2badbcafbea1f6c3899f94aa288d6bdadb0b6cd39ddb7cb35c",
    HISTORICAL_WORKFLOW:"1f9a3056c2009e302befd178b3c3ef79d980d2c0a52a9b1c036a13f9215f34da",
}
WORKSPACE,LOCK=previous.WORKSPACE,previous.LOCK
FUZZ_MANIFEST,FUZZ_LOCK=previous.FUZZ_MANIFEST,previous.FUZZ_LOCK
SOURCE=previous.SOURCE
FUZZ_ID=previous.FUZZ_ID
BENCH="local:crates/trnm-bench@0.1.0"
BENCH_MANIFEST="trillionnium/crates/trnm-bench/Cargo.toml"
FEATURES={"default":[],"hia-profile-epoch-text-native":[],"hia-profile-report-native":["hia-profile-epoch-text-native"]}
CHANGED={BENCH_MANIFEST}
ident,blob,canonical,read_regular,strict_json,git,bind=(
    prior.ident,prior.blob,prior.canonical,prior.read_regular,prior.strict_json,prior.git,prior.bind)

def need(ok,message):
    if not ok:raise ValueError("V52 graph: "+message)

docs=previous.docs
normalize_fuzz=previous.normalize_fuzz

def lock_transition(old,current,count):
    need(old==current,"unexpected registry or local lock transition")
    previous.registry(old,count)
    return {"unchanged":True,"lock":ident(current),"registry_packages":count}

def bench_manifest_transition(old,current):
    a=tomllib.loads(old.decode());b=tomllib.loads(current.decode())
    need(set(a)=={"package","dependencies"},"historical Bench manifest fields differ")
    expected=copy.deepcopy(a)
    expected["features"]=FEATURES
    expected["build-dependencies"]={"sha2":"0.10"}
    need(expected==b,"unexpected Bench manifest graph/activation change")
    need(a["dependencies"]["sha2"]=="0.10","existing Bench normal sha2 differs")
    return {"manifest":BENCH_MANIFEST,"previous":ident(old),"current":ident(current),
            "features":FEATURES,"existing_sha2_build_edge":True}

def summary(g):
    return v49.graph_summary(g)

def graph_transition(graphs):
    result={}
    for family in ("workspace","fuzz"):
        for mode in ("default","all"):
            key=family+"_"+mode;old=graphs["old_"+key];current=graphs["current_"+key]
            for period,g in (("old",old),("current",current)):
                row=summary(g)
                expected=(30,187 if mode=="default" else 192,157 if mode=="default" else 162,476 if period=="old" else 479) if family=="workspace" else (1,155,142,416)
                need((row["workspace_members"],row["packages"],row["active_registry_packages"],row["local_targets"])==expected and row["nodes"]==row["packages"],"workspace/fuzz denominator differs")
            if family=="fuzz":
                need(old==current,"separate fuzz graph changed")
                result[key]={"packages":{"added":[],"removed":[],"changed":[]},"nodes":{"added":[],"removed":[],"changed":[]}}
                continue
            expected=copy.deepcopy(old)
            [pkg]=[p for p in expected["packages"] if p["id"]==BENCH]
            need(pkg["features"]=={} and len(pkg["targets"])==1,"historical Bench graph differs")
            [sha]=[d for d in pkg["dependencies"] if d["name"]=="sha2"]
            need(sha["kind"] is None and sha["req"]=="^0.10" and not sha["optional"],"existing normal sha2 differs")
            pkg["dependencies"].append(copy.deepcopy(sha)|{"kind":"build"})
            pkg["dependencies"].sort(key=canonical)
            pkg["features"]=copy.deepcopy(FEATURES)
            prefix="@workspace/crates/trnm-bench/"
            for kind,name,path,test in (
                ("custom-build","build-script-build","build.rs",False),
                ("test","profile_epoch_text_cli","tests/profile_epoch_text_cli.rs",True),
                ("test","profile_report_cli","tests/profile_report_cli.rs",True)):
                pkg["targets"].append({"kind":[kind],"crate_types":["bin"],"name":name,"src_path":prefix+path,
                                       "edition":"2021","doc":False,"doctest":False,"test":test})
            pkg["targets"].sort(key=canonical)
            [node]=[n for n in expected["resolve"]["nodes"] if n["id"]==BENCH]
            need(node["features"]==[],"historic Bench resolved features differ")
            [edge]=[d for d in node["deps"] if d["name"]=="sha2"]
            need(edge["pkg"]==SOURCE+"#sha2@0.10.9" and edge["dep_kinds"]==[{"kind":None,"target":None}],"existing exact resolved sha2 edge differs")
            edge["dep_kinds"].append({"kind":"build","target":None});edge["dep_kinds"].sort(key=canonical)
            node["deps"].sort(key=canonical)
            node["features"]=["default"] if mode=="default" else sorted(FEATURES)
            need(expected==current,"unreviewed package/feature/resolve/target transition")
            result[key]={label:{"added":[],"removed":[],"changed":[BENCH]} for label in ("packages","nodes")}
    return result

def archive_union(old,current,home):
    rows={}
    for family,path,count in (("workspace",LOCK,162),("fuzz",FUZZ_LOCK,142)):
        need(old[path]==current[path],"lock differs before registry archive checks")
        a=previous.archives(old[path],home,count);b=previous.archives(current[path],home,count)
        need(a==b and "serde_json-1.0.157.crate" in a and "serde_json-1.0.149.crate" not in a,"current patched registry roster differs")
        rows["old_"+family]=a;rows["current_"+family]=b
    union={}
    for group in rows.values():
        for name,row in group.items():
            need(name not in union or union[name]==row,"registry archive identity disagreement")
            union[name]=row
    need(len(union)==165,"exact workspace/fuzz archive union denominator differs")
    return rows|{"union":union}

def authority(root):
    raw=read_regular(root/AUTHORITY);need(ident(raw)["sha256"]==AUTHORITY_SHA,"unreviewed current graph authority")
    doc=strict_json(raw)
    need(doc["schema"]=="trnm.current-cargo-graph-authority.v52" and doc["historical_commit"]==OLD and doc["historical_tree"]==OLD_TREE
         and doc["historical_v42_v48_v49_v50_v51_qualify_current"] is False,"historical/current authority differs")
    compressed=read_regular(root/GRAPHS,8<<20);need(ident(compressed)==doc["normalized_graph_archive"],"graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed),mode="rb") as f:payload=f.read((32<<20)+1)
    need(len(payload)<=32<<20 and ident(payload)==doc["normalized_graph_payload"],"graph payload differs")
    graphs=strict_json(payload)
    need(set(graphs)=={p+"_"+f+"_"+m for p in ("old","current") for f in ("workspace","fuzz") for m in ("default","all")},"graph roster differs")
    old_doc,old_graphs=previous.authority(root)
    for family in ("workspace","fuzz"):
        for mode in ("default","all"):
            key=family+"_"+mode
            need(graphs["old_"+key]==old_graphs["current_"+key],"V51 predecessor graph differs")
    need(doc["historical_documents"]==old_doc["current_documents"],"V51 predecessor lock/manifests differ")
    for name,g in graphs.items():need(summary(g)==doc["graph_summaries"][name],"graph summary differs: "+name)
    need(graph_transition(graphs)==doc["graph_transition"],"exact graph transition differs")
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
    need(bench_manifest_transition(old[BENCH_MANIFEST],current[BENCH_MANIFEST])==doc["bench_manifest_transition"],"Bench manifest transition differs")
    for p,sha in HISTORICAL_AUTHORITIES.items():
        raw=read_regular(root/p,8<<20);need(ident(raw)["sha256"]==sha,"historical evidence changed: "+p)
        bind(root,head,p,raw)
        historical=OLD_WORKFLOW if p==HISTORICAL_WORKFLOW else p
        need(git(root,"show",OLD+":"+historical,raw=True)==raw,"historical workflow/source not original: "+p)
    need(not (root/OLD_WORKFLOW).exists() and not git(root,"ls-tree",head,OLD_WORKFLOW),"obsolete V51 current-only workflow remains active")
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
    need(authority(root)==(doc,frozen) and archive_union(old,current,home)==registry_archives,"authority/archive interval changed")
    if mode=="hosted":
        need(not git(root,"status","--porcelain=v1","--untracked-files=no") and git(old_root,"rev-parse","HEAD")==OLD
             and not git(old_root,"status","--porcelain=v1","--untracked-files=no"),"tracked interval drift")
    need(mode in ("local","hosted") and prior.hosted_binding(root,head,mode)==(arch,hosting),"hosted tuple/mode changed")
    report={"schema":SCHEMA,"status":"CURRENT_V52_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
            "mode":mode,"hosted_interval":hosting,"metadata_host_architecture":arch,
            "historical_v42_v48_v49_v50_v51_qualify_current":False,"native_execution_qualified":False,
            "production_activation":False,"whole_chain_native":False,"physical_arm64_qualified":False,
            "security_native_parity_qualified_by_this_metadata_report":False,"fuzz_execution_qualified":False,
            "source_binding":binding,"graphs":graphs,"target_files_bound":targets,
            "registry_archives":registry_archives,"registry_transition":doc["registry_transition"]}
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("xb") as stream:stream.write(json.dumps(report,sort_keys=True,indent=2).encode()+b"\n")
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--historical-root",type=Path,required=True);p.add_argument("--cargo-home",type=Path,required=True)
    p.add_argument("--head",required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--mode",choices=("local","hosted"),default="local");a=p.parse_args()
    print(verify(a.root.resolve(strict=True),a.historical_root.resolve(strict=True),a.cargo_home.resolve(strict=True),a.head,a.output,a.mode)["status"])
if __name__=="__main__":main()
