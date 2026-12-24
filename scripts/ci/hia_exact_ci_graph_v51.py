#!/usr/bin/env python3
"""Exact workspace and separate fuzz Cargo graph V51, metadata only."""
from __future__ import annotations
import argparse,copy,gzip,hashlib,io,json,os,re,subprocess,tomllib
from pathlib import Path
import hia_exact_ci_graph_v50 as prior
import hia_exact_ci_graph_v49 as v49

SCHEMA="trnm.current-cargo-graph-observation.v51"
AUTHORITY="config/pon/hia-current-cargo-graph-v51.json"
AUTHORITY_SHA="e476c2bdebdcbb60b415bc67122ce4da504da4dc2422f4f9168076785f4403a2"
GRAPHS="hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz"
OLD="838730c7859569cd116378aeee9060f521efb1ac"
OLD_TREE="23d62ca166649b2f8dcf620f60e2a98d3eeafc0f"
OLD_WORKFLOW=".github/workflows/hia-current-cargo-graph-v50.yml"
HISTORICAL_WORKFLOW="hia/qualification/current-cargo-graph-v50/historical-workflow.yml"
RUNNERS=("scripts/ci/hia_exact_ci_graph_v51.py","scripts/ci/test_hia_exact_ci_graph_v51.py",
         ".github/workflows/hia-current-cargo-graph-v51.yml")
HISTORICAL_AUTHORITIES=prior.HISTORICAL_AUTHORITIES|{
    "scripts/ci/hia_exact_ci_graph_v50.py":"f0b7b28ba11206d4cd7a6d4e2f21a6f62f023ea854417d9686d81193994999a1",
    "scripts/ci/test_hia_exact_ci_graph_v50.py":"2f266fd365a950de9036c5859d5caddd43c58f239f34dd6a7e64ed3db6fb5f0e",
    prior.AUTHORITY:prior.AUTHORITY_SHA,
    prior.GRAPHS:"f15cba98281306af74b2eecde180ed4a98cf74396889e245705cdb61eb539eb8",
    "hia/qualification/current-cargo-graph-v50/observation.json":"201d86d9eaa8d78912bf0588d1943ca4aee8af21d0d0c8c925db24a48add0de5",
    HISTORICAL_WORKFLOW:"998eee7531d0d070b535dfc251597748795f8cbf6480e3c727abcdba7a03c0f6",
}
WORKSPACE,LOCK=prior.WORKSPACE,prior.LOCK
FUZZ_MANIFEST="tests/fuzz/Cargo.toml"
FUZZ_LOCK="tests/fuzz/Cargo.lock"
SOURCE=prior.SOURCE
OLD_SERDE=SOURCE+"#serde_json@1.0.149"
NEW_SERDE=SOURCE+"#serde_json@1.0.157"
OLD_CHECKSUM="83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86"
NEW_CHECKSUM="debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc"
NEW_SERDE_METADATA={"bytes":6465,"sha256":"c36335bdd30a28ca5ce29a79593f3c053727fc0a591b89f34ca48ea42115501b"}
FUZZ_ID="local:tests/fuzz@0.0.0"
CHANGED={LOCK,FUZZ_LOCK,FUZZ_MANIFEST}
ident,blob,canonical,read_regular,strict_json,git,bind=(
    prior.ident,prior.blob,prior.canonical,prior.read_regular,prior.strict_json,prior.git,prior.bind)

def need(ok,message):
    if not ok:raise ValueError("V51 graph: "+message)

def docs(root):
    workspace,members=prior.docs(root)
    workspace[FUZZ_MANIFEST]=read_regular(root/FUZZ_MANIFEST)
    workspace[FUZZ_LOCK]=read_regular(root/FUZZ_LOCK)
    f=tomllib.loads(workspace[FUZZ_MANIFEST].decode())
    need(f["workspace"]=={"members":["."],"resolver":"2"} and f["package"]["name"]=="trnm-development-fuzz","fuzz workspace roster differs")
    return workspace,members

def registry(lock,count):
    rows=[p for p in tomllib.loads(lock.decode())["package"] if "source" in p]
    need(len(rows)==count and len({(p["name"],p["version"]) for p in rows})==count and
         all(p["source"]==SOURCE and re.fullmatch("[0-9a-f]{64}",p["checksum"]) for p in rows),
         "registry package roster/source/checksum differs")
    return rows

def lock_transition(old,current,count):
    a=tomllib.loads(old.decode());b=tomllib.loads(current.decode())
    expected=copy.deepcopy(a);rows=[r for r in expected["package"] if r["name"]=="serde_json"]
    need(len(rows)==1 and rows[0]["source"]==SOURCE and rows[0]["version"]=="1.0.149" and rows[0]["checksum"]==OLD_CHECKSUM,
         "old exact serde lock row differs")
    rows[0]["version"]="1.0.157";rows[0]["checksum"]=NEW_CHECKSUM
    need(expected==b,"unreviewed dependency lock change")
    registry(old,count);registry(current,count)
    return {"package":"serde_json","old_version":"1.0.149","new_version":"1.0.157","old_checksum":OLD_CHECKSUM,"new_checksum":NEW_CHECKSUM}

def normalize_fuzz(metadata,repo,cargo_home):
    repo=Path(repo);cargo_home=Path(cargo_home);workspace=repo/"tests/fuzz"
    need(set(metadata)=={"packages","workspace_members","workspace_default_members","resolve","target_directory",
                         "build_directory","version","workspace_root","metadata"},"fuzz metadata shape differs")
    need(metadata["workspace_root"]==str(workspace) and metadata["target_directory"]==str(workspace/"target")
         and metadata["build_directory"]==str(workspace/"target") and metadata["version"]==1,"fuzz root/path/version differs")
    packages=metadata["packages"];ids={}
    for p in packages:
        if p["source"] is not None:
            key=v49.graph_package_id(p,workspace)
        else:
            location=Path(p["manifest_path"]).parent
            if location==workspace:
                need(p["name"]=="trnm-development-fuzz" and p["version"]=="0.0.0" and
                     p["id"]=="path+"+location.as_uri()+"#trnm-development-fuzz@0.0.0","fuzz root package ID differs")
            else:
                need(location.parent==repo/"trillionnium/crates" and location.name==p["name"] and
                     p["id"]=="path+"+location.as_uri()+"#"+p["version"],"noncanonical fuzz local dependency ID")
            key="local:"+location.relative_to(repo).as_posix()+"@"+p["version"]
        ids[p["id"]]=key
    need(len(ids)==len(packages)==len(set(ids.values())),"duplicate fuzz package identity")
    rows=[]
    for p in packages:
        q=copy.deepcopy(p);base=Path(p["manifest_path"]).parent
        if p["source"] is None:prefix="@repository/"+base.relative_to(repo).as_posix()
        else:
            need(base.name==p["name"]+"-"+p["version"] and base.parent.parent==cargo_home/"registry/src",
                 "fuzz registry manifest path differs")
            prefix="@registry/"+p["name"]+"-"+p["version"]
        need(Path(p["manifest_path"]).name=="Cargo.toml","noncanonical fuzz manifest filename")
        def package_path(value):
            path=Path(value)
            need(path.is_absolute() and path.is_relative_to(base),"fuzz package target path escapes owner")
            return prefix+"/"+path.relative_to(base).as_posix()
        q["id"]=ids[p["id"]];q["manifest_path"]=prefix+"/Cargo.toml"
        for field in ("readme","license_file"):
            if q[field] is not None and Path(q[field]).is_absolute():q[field]=package_path(q[field])
        for t in q["targets"]:t["src_path"]=package_path(t["src_path"])
        q["targets"].sort(key=canonical)
        for dep in q["dependencies"]:
            if "path" in dep:
                path=Path(dep["path"])
                # Optional inactive path packages are not necessarily resolved
                # fuzz packages. Bind their exact canonical declaration path too.
                need(path.parent==repo/"trillionnium/crates" and path.name==dep["name"],"fuzz local dependency declaration escapes workspace")
                dep["path"]="@repository/"+path.relative_to(repo).as_posix()
        q["dependencies"].sort(key=canonical);rows.append(q)
    rows.sort(key=lambda p:p["id"])
    res=copy.deepcopy(metadata["resolve"])
    need(set(res)=={"nodes","root"} and ids.get(res["root"])==FUZZ_ID,"fuzz resolve root differs")
    res["root"]=FUZZ_ID
    nodes=res["nodes"];need(len(nodes)==len(ids) and {n["id"] for n in nodes}==set(ids),"fuzz resolve roster differs")
    for n in nodes:
        n["id"]=ids[n["id"]];n["dependencies"]=sorted(ids[k] for k in n["dependencies"])
        for dep in n["deps"]:dep["pkg"]=ids[dep["pkg"]];dep["dep_kinds"].sort(key=canonical)
        n["deps"].sort(key=canonical);n["features"].sort()
    nodes.sort(key=lambda n:n["id"])
    for field in ("workspace_members","workspace_default_members"):
        need([ids[x] for x in metadata[field]]==[FUZZ_ID],"fuzz workspace member root differs")
    return {"packages":rows,"resolve":res,"workspace_members":[FUZZ_ID],"workspace_default_members":[FUZZ_ID],
            "workspace_root":"@repository/tests/fuzz","target_directory":"@repository/tests/fuzz/target",
            "build_directory":"@repository/tests/fuzz/target","version":metadata["version"],"metadata":metadata["metadata"]}

def summary(g):
    return v49.graph_summary(g)

def graph_transition(graphs):
    result={}
    for family in ("workspace","fuzz"):
        for mode in ("default","all"):
            key=family+"_"+mode;old=graphs["old_"+key];current=graphs["current_"+key]
            for graph in (old,current):
                s=summary(graph)
                want=(30,187 if mode=="default" else 192,157 if mode=="default" else 162,476) if family=="workspace" else (1,155,142,416)
                need((s["workspace_members"],s["packages"],s["active_registry_packages"],s["local_targets"])==want
                     and s["nodes"]==s["packages"],"workspace or fuzz denominator differs")
            expected=copy.deepcopy(old)
            old_row=next(p for p in expected["packages"] if p["id"]==OLD_SERDE)
            new_rows=[p for p in current["packages"] if p["id"]==NEW_SERDE]
            need(len(new_rows)==1 and ident(canonical(new_rows[0]))==NEW_SERDE_METADATA,"new exact serde registry metadata differs")
            expected["packages"][expected["packages"].index(old_row)]=copy.deepcopy(new_rows[0])
            if family=="fuzz":
                fuzz=[p for p in expected["packages"] if p["id"]==FUZZ_ID]
                need(len(fuzz)==1,"missing exact fuzz root package metadata")
                rows=[d for d in fuzz[0]["dependencies"] if d["name"]=="serde_json"]
                need(len(rows)==1 and rows[0]["req"]=="=1.0.149","old direct fuzz serde requirement differs")
                rows[0]["req"]="=1.0.157";fuzz[0]["dependencies"].sort(key=canonical)
            for n in expected["resolve"]["nodes"]:
                if n["id"]==OLD_SERDE:n["id"]=NEW_SERDE
                n["dependencies"]=sorted(NEW_SERDE if k==OLD_SERDE else k for k in n["dependencies"])
                for dep in n["deps"]:
                    if dep["pkg"]==OLD_SERDE:dep["pkg"]=NEW_SERDE
                n["deps"].sort(key=canonical)
            expected["packages"].sort(key=lambda p:p["id"]);expected["resolve"]["nodes"].sort(key=lambda n:n["id"])
            need(expected==current,"unreviewed "+family+" package/feature/resolve transition")
            rows={}
            for label,get in (("packages",lambda g:g["packages"]),("nodes",lambda g:g["resolve"]["nodes"])):
                a={r["id"]:r for r in get(old)};b={r["id"]:r for r in get(current)}
                rows[label]={"added":sorted(b.keys()-a.keys()),"removed":sorted(a.keys()-b.keys()),
                             "changed":sorted(k for k in a.keys()&b.keys() if a[k]!=b[k])}
                need(rows[label]["added"]==[NEW_SERDE] and rows[label]["removed"]==[OLD_SERDE],"additional registry identity changed")
            result[key]=rows
    return result

def archives(lock,home,count):
    out={}
    for row in registry(lock,count):
        name=row["name"]+"-"+row["version"]+".crate"
        matches=list((home/"registry/cache").glob("*/"+name))
        need(len(matches)==1,"missing/duplicate locked registry archive: "+name)
        raw=read_regular(matches[0],64<<20);need(ident(raw)["sha256"]==row["checksum"],"locked registry archive checksum differs: "+name)
        out[name]=ident(raw)
    return out

def archive_union(old,current,home):
    rows={}
    for family,path,count in (("workspace",LOCK,162),("fuzz",FUZZ_LOCK,142)):
        a=archives(old[path],home,count);b=archives(current[path],home,count)
        need(len(a)==len(b)==count and set(a)-set(b)=={"serde_json-1.0.149.crate"}
             and set(b)-set(a)=={"serde_json-1.0.157.crate"} and all(a[k]==b[k] for k in a.keys()&b.keys()),
             "old/current "+family+" locked archive transition differs")
        rows["old_"+family]=a;rows["current_"+family]=b
    union={}
    for group in rows.values():
        for name,row in group.items():
            need(name not in union or union[name]==row,"workspace/fuzz registry archive identity disagreement")
            union[name]=row
    need(len(union)==166,"exact workspace/fuzz registry archive union denominator differs")
    return rows|{"union":union}

def authority(root):
    raw=read_regular(root/AUTHORITY);need(ident(raw)["sha256"]==AUTHORITY_SHA,"unreviewed current graph authority")
    doc=strict_json(raw)
    need(doc["schema"]=="trnm.current-cargo-graph-authority.v51" and doc["historical_commit"]==OLD and doc["historical_tree"]==OLD_TREE
         and doc["historical_v42_v48_v49_v50_qualify_current"] is False,"historical/current authority differs")
    compressed=read_regular(root/GRAPHS,8<<20);need(ident(compressed)==doc["normalized_graph_archive"],"graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed),mode="rb") as f:payload=f.read((32<<20)+1)
    need(len(payload)<=32<<20 and ident(payload)==doc["normalized_graph_payload"],"graph payload differs")
    graphs=strict_json(payload)
    need(set(graphs)=={p+"_"+f+"_"+m for p in ("old","current") for f in ("workspace","fuzz") for m in ("default","all")},"graph roster differs")
    old_doc,old_graphs=prior.authority(root)
    for mode in ("default","all"):
        need(graphs["old_workspace_"+mode]==old_graphs["current_"+mode],"V50 predecessor graph differs")
    need({k:v for k,v in doc["historical_documents"].items() if k not in (FUZZ_LOCK,FUZZ_MANIFEST)}==old_doc["current_documents"],
         "V50 predecessor lock/manifests differ")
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
    need(old[FUZZ_MANIFEST].count(b'serde_json = "=1.0.149"')==1 and current[FUZZ_MANIFEST]==old[FUZZ_MANIFEST].replace(b'serde_json = "=1.0.149"',b'serde_json = "=1.0.157"')
         and tomllib.loads(old[FUZZ_MANIFEST].decode())["dependencies"]["serde_json"]=="=1.0.149"
         and tomllib.loads(current[FUZZ_MANIFEST].decode())["dependencies"]["serde_json"]=="=1.0.157","exact direct fuzz manifest transition differs")
    locks={"workspace":lock_transition(old[LOCK],current[LOCK],162),"fuzz":lock_transition(old[FUZZ_LOCK],current[FUZZ_LOCK],142)}
    need(locks==doc["registry_transition"],"registry transition differs")
    for p,sha in HISTORICAL_AUTHORITIES.items():
        raw=read_regular(root/p,8<<20);need(ident(raw)["sha256"]==sha,"historical evidence changed: "+p)
        bind(root,head,p,raw)
        historical=OLD_WORKFLOW if p==HISTORICAL_WORKFLOW else p
        need(git(root,"show",OLD+":"+historical,raw=True)==raw,"historical workflow/source not original: "+p)
    need(not (root/OLD_WORKFLOW).exists() and not git(root,"ls-tree",head,OLD_WORKFLOW),"obsolete V50 current-only workflow remains active")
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
    report={"schema":SCHEMA,"status":"CURRENT_V51_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
            "mode":mode,"hosted_interval":hosting,"metadata_host_architecture":arch,
            "historical_v42_v48_v49_v50_qualify_current":False,"native_execution_qualified":False,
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
