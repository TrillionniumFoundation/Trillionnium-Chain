#!/usr/bin/env python3
"""Exact independent current Cargo graph V49; V42/V48 history stays frozen."""
from __future__ import annotations
import argparse,copy,gzip,hashlib,io,json,os,platform,re,stat,subprocess,tomllib
from pathlib import Path
from urllib.parse import urlparse,unquote
SCHEMA="trnm.current-cargo-graph-observation.v49"
AUTHORITY="config/pon/hia-current-cargo-graph-v49.json"
AUTHORITY_SHA="fa6228b5a54eb07d080c44f8ea7e6a731b297d007bfcdf216f652cb020bcb151"
GRAPHS="hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz"
OLD="c6cc005c9bb30a6051c1392f9c910ea6c5ea10e5"
OLD_TREE="4ec16b1909816c1d2a7708976f5b2e63707eaa03"
WORKSPACE="trillionnium/Cargo.toml"
LOCK="trillionnium/Cargo.lock"
BRIDGE="crates/trnm-pq-public-verify-bridge"
SOURCE="registry+https://github.com/rust-lang/crates.io-index"
HISTORICAL_AUTHORITIES={
 "scripts/ci/hia_exact_ci_graph_v42.py":"0580067ab340239309ea42b10cf0cb8433bdce6c7f79280c79223b532213396c",
 "scripts/ci/hia_exact_ci_inputs_v42.py":"ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415",
 "scripts/ci/hia_current_execution_scope_v48.py":"3622b0996c5bb256e2b5c8864ba3d1ec413ee8411d06701fd3d93aaf914e3396",
 "scripts/ci/hia_current_execution_scope_v48.json":"8b1d8c5ad16e496daecba1289eb369678a6648e04c69b6597ad977edcf437509",
 "scripts/ci/join_generation_current_consumers_v48.py":"247f278a4af9c282e7deaa2dc43330f7591575dd0d1568752f251503e6ec7e9c",
 "scripts/ci/test_hia_exact_ci_graph_v42.py":"c0aaed6aa8a3549c88089e55be3f4b8ef075ab0119e1f92a2abd887d9f5265b0",
}
CHANGED={
 LOCK,WORKSPACE,"trillionnium/crates/trnm-crypto-primitives/Cargo.toml",
 "trillionnium/crates/trnm-data-availability/Cargo.toml","trillionnium/crates/trnm-mempool/Cargo.toml",
 "trillionnium/crates/trnm-pon-node/Cargo.toml","trillionnium/crates/trnm-types/Cargo.toml",
 "trillionnium/crates/trnm-worker-agent/Cargo.toml","trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml",
}
RUNNERS=("scripts/ci/hia_exact_ci_graph_v49.py","scripts/ci/test_hia_exact_ci_graph_v49.py",".github/workflows/hia-current-cargo-graph-v49.yml")

def need(ok,message):
    if not ok:raise ValueError("V49 graph: "+message)

def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

def read_regular(path,limit=4<<20):
    p=Path(path);need(p.is_absolute() and p.resolve(strict=True)==p and not any(x.is_symlink() for x in (p,*p.parents)),"linked input: "+p.name)
    st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=limit,"nonregular/oversized input: "+p.name)
    key=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    with p.open("rb") as f:
        need(key(os.fstat(f.fileno()))==key(st),"input replaced")
        raw=f.read(limit+1);need(len(raw)==st.st_size and key(os.fstat(f.fileno()))==key(st),"input changed")
    need(key(p.lstat())==key(st),"input replaced after read")
    return raw

def strict_json(raw):
    def pairs(rows):
        out={}
        for k,v in rows:need(k not in out,"duplicate JSON field");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs)

def git(root,*args,raw=False):
    result=subprocess.check_output(["git","-C",str(root),"--no-replace-objects",*args],timeout=60,
        env={**os.environ,"GIT_NO_REPLACE_OBJECTS":"1","GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
    return result if raw else result.decode().strip()

def bind(root,commit,path,raw):
    row=git(root,"ls-tree",commit,path).split()
    need(len(row)>=4 and row[1:3]==["blob",blob(raw)],"tracked input differs: "+path)

def docs(root):
    w=read_regular(root/WORKSPACE);members=tomllib.loads(w.decode())["workspace"]["members"]
    need(len(members)==len(set(members)) and all(re.fullmatch(r"crates/[A-Za-z0-9_-]+",m) for m in members),"noncanonical member roster")
    rows={WORKSPACE:w,LOCK:read_regular(root/LOCK)}
    for member in members:
        p="trillionnium/"+member+"/Cargo.toml";rows[p]=read_regular(root/p)
    return rows,members

def graph_package_id(p,workspace):
    if p["source"] is None:
        location=Path(p["manifest_path"]).parent
        need(location.is_relative_to(workspace) and location.name==p["name"],"noncanonical local package path")
        need(p["id"]=="path+"+location.as_uri()+"#"+p["version"],"local package ID/path differs")
        return "local:"+location.relative_to(workspace).as_posix()+"@"+p["version"]
    need(p["source"]==SOURCE and p["id"]==SOURCE+"#"+p["name"]+"@"+p["version"],"registry package identity differs")
    return p["id"]

def normalize(metadata,workspace,cargo_home):
    """Remove only environment-specific absolute path prefixes, not graph content."""
    workspace=Path(workspace);cargo_home=Path(cargo_home)
    need(set(metadata)=={"packages","workspace_members","workspace_default_members","resolve","target_directory",
                         "build_directory","version","workspace_root","metadata"},"metadata top-level shape differs")
    need(metadata["workspace_root"]==str(workspace) and metadata["target_directory"]==str(workspace/"target")
         and metadata["build_directory"]==str(workspace/"target") and metadata["version"]==1,"metadata path/version differs")
    packages=metadata["packages"];need(isinstance(packages,list),"metadata packages absent")
    ids={p["id"]:graph_package_id(p,workspace) for p in packages}
    need(len(ids)==len(packages)==len(set(ids.values())),"duplicate package identity")
    local={str(Path(p["manifest_path"]).parent):ids[p["id"]] for p in packages if p["source"] is None}
    rows=[]
    for p in packages:
        q=copy.deepcopy(p);key=ids[p["id"]];base=Path(p["manifest_path"]).parent
        if p["source"] is None:
            prefix="@workspace/"+base.relative_to(workspace).as_posix()
        else:
            need(base.name==p["name"]+"-"+p["version"] and base.parent.parent==cargo_home/"registry/src",
                 "registry manifest path differs")
            prefix="@registry/"+p["name"]+"-"+p["version"]
        need(Path(p["manifest_path"]).name=="Cargo.toml","noncanonical manifest filename")
        def package_path(value):
            path=Path(value)
            need(path.is_absolute() and path.is_relative_to(base),"package path escapes owner")
            return prefix+"/"+path.relative_to(base).as_posix()
        q["id"]=key;q["manifest_path"]=prefix+"/Cargo.toml"
        for field in ("readme","license_file"):
            v=q[field]
            if v is not None and Path(v).is_absolute():q[field]=package_path(v)
        for t in q["targets"]:t["src_path"]=package_path(t["src_path"])
        q["targets"].sort(key=canonical)
        for dep in q["dependencies"]:
            if "path" in dep:need(dep["path"] in local,"local dependency path outside roster");dep["path"]=local[dep["path"]]
        q["dependencies"].sort(key=canonical)
        rows.append(q)
    rows.sort(key=lambda p:p["id"])
    resolution=copy.deepcopy(metadata["resolve"])
    need(set(resolution)=={"nodes","root"} and resolution["root"] is None,"non-workspace resolve root")
    nodes=resolution["nodes"]
    need(len(nodes)==len(ids) and {n["id"] for n in nodes}==set(ids),"resolve nodes differ from package roster")
    for n in nodes:
        n["id"]=ids[n["id"]];n["dependencies"]=sorted(ids[k] for k in n["dependencies"])
        for d in n["deps"]:
            d["pkg"]=ids[d["pkg"]];d["dep_kinds"].sort(key=canonical)
        n["deps"].sort(key=canonical);n["features"].sort()
    nodes.sort(key=lambda n:n["id"])
    for field in ("workspace_members","workspace_default_members"):
        need(len(metadata[field])==len(set(metadata[field])) and set(metadata[field])==set(p["id"] for p in packages if p["source"] is None),"workspace roster mismatch")
    return {"packages":rows,"resolve":resolution,
            "workspace_members":[ids[x] for x in metadata["workspace_members"]],
            "workspace_default_members":[ids[x] for x in metadata["workspace_default_members"]],
            "workspace_root":"@workspace","target_directory":"@workspace/target","build_directory":"@workspace/target",
            "version":metadata["version"],"metadata":metadata["metadata"]}

def graph_summary(graph):
    packages=graph["packages"];nodes=graph["resolve"]["nodes"]
    locals=[p for p in packages if p["source"] is None];local_ids={p["id"] for p in locals}
    features={p["name"]:next(n["features"] for n in nodes if n["id"]==p["id"]) for p in locals}
    return {"workspace_members":len(graph["workspace_members"]),"packages":len(packages),"nodes":len(nodes),
            "active_registry_packages":len(packages)-len(locals),"local_targets":sum(len(p["targets"]) for p in locals),
            "local_resolved_features":features,"sha256":ident(canonical(graph))["sha256"]}

def transition_graphs(graphs):
    changed_names={"trnm-crypto-primitives","trnm-data-availability","trnm-mempool","trnm-pon-node","trnm-types","trnm-worker-agent","trnm-worker-task-state-boundary"}
    local_ids={"local:crates/"+n+"@0.1.0" for n in changed_names}
    bridge_id="local:"+BRIDGE+"@0.1.0"
    result={}
    for mode in ("default","all"):
        old=graphs["old_"+mode];current=graphs["current_"+mode]
        need(graph_summary(old)["workspace_members"]==29 and graph_summary(current)["workspace_members"]==30 and
             graph_summary(old)["active_registry_packages"]==graph_summary(current)["active_registry_packages"]==(157 if mode=="default" else 162),
             "V42 historical/current workspace/registry denominator differs")
        row_map={}
        for label,extract in (("packages",lambda g:g["packages"]),("nodes",lambda g:g["resolve"]["nodes"])):
            a={x["id"]:x for x in extract(old)};b={x["id"]:x for x in extract(current)}
            need(set(b)-set(a)=={bridge_id} and not set(a)-set(b),"added/removed graph package differs")
            need(all(a[k]==b[k] for k in a if k.startswith("registry+")),"registry metadata/resolve graph changed")
            changed={k for k in a if a[k]!=b[k]}
            expected=local_ids if label=="packages" or mode=="all" else {"local:crates/trnm-mempool@0.1.0","local:crates/trnm-types@0.1.0"}
            need(changed==expected,"reviewed local package/node change roster differs")
            row_map[label]={"added":[bridge_id],"removed":[],"changed":sorted(changed)}
        feats=graph_summary(current)["local_resolved_features"]
        for name in ("trnm-crypto-primitives","trnm-data-availability","trnm-pq-public-verify-bridge","trnm-pon-node"):
            need(feats[name]==["default"] if mode=="default" else bool(feats[name]),"ordinary default feature route changed")
        if mode=="all":
            need(feats["trnm-pq-public-verify-bridge"]==["default","selfhost-linux-x64-v1"] and
                 feats["trnm-data-availability"]==["default","hia-manifest-hash32-native","hia-pq-public-key-id-native","hia-pq-public-verify-native"] and
                 feats["trnm-crypto-primitives"]==["default","hia-pq-public-verify-native","pq-native-openssl","w1-selfhost-transcript"] and
                 not ({"hia-pq-public-key-id-native","hia-pq-public-verify-native"} & set(feats["trnm-pon-node"])),
                 "actual all-feature forwarding scope differs")
        result[mode]=row_map
    return result

def registry(lock):
    rows=[p for p in tomllib.loads(lock.decode())["package"] if "source" in p]
    need(len(rows)==162 and all(p["source"]==SOURCE and re.fullmatch("[0-9a-f]{64}",p["checksum"]) for p in rows),"registry package roster differs")
    keys={(p["name"],p["version"]) for p in rows};need(len(keys)==162,"duplicate registry package")
    return rows

def archives(lock,cargo_home):
    all_rows={}
    for row in registry(lock):
        name=row["name"]+"-"+row["version"]+".crate"
        matches=list((cargo_home/"registry/cache").glob("*/"+name));need(len(matches)==1,"locked registry archive missing/ambiguous: "+name)
        raw=read_regular(matches[0],64<<20);need(ident(raw)["sha256"]==row["checksum"],"locked registry checksum differs: "+name)
        all_rows[name]=ident(raw)
    return all_rows

def authority(root):
    raw=read_regular(root/AUTHORITY);need(ident(raw)["sha256"]==AUTHORITY_SHA,"unreviewed current graph authority")
    doc=strict_json(raw)
    need(doc["schema"]=="trnm.current-cargo-graph-authority.v49" and doc["historical_commit"]==OLD and doc["historical_tree"]==OLD_TREE
         and doc["historical_v42_v48_qualify_current"] is False,"historical/current authority differs")
    zipped=read_regular(root/GRAPHS,8<<20);need(ident(zipped)==doc["normalized_graph_archive"],"normalized graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(zipped),mode="rb") as f:payload=f.read((16<<20)+1)
    need(len(payload)<=16<<20 and ident(payload)==doc["normalized_graph_payload"],"normalized graph payload differs")
    graphs=strict_json(payload);need(set(graphs)=={"old_default","old_all","current_default","current_all"},"normalized graph archive roster differs")
    for name,g in graphs.items():need(graph_summary(g)==doc["graph_summaries"][name],"graph summary differs: "+name)
    need(transition_graphs(graphs)==doc["graph_transition"],"exact normalized graph transition differs")
    return doc,graphs

def verify_documents(root,old_root,head,doc):
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong current head")
    need(git(root,"rev-parse",OLD+"^{tree}")==OLD_TREE,"historical predecessor tree differs")
    old,old_members=docs(old_root);current,members=docs(root)
    need(len(old_members)==29 and len(members)==30 and BRIDGE not in old_members and BRIDGE in members,"workspace transition differs")
    expected=list(old_members);expected.insert(expected.index("crates/trnm-w1-tile-bridge")+1,BRIDGE)
    need(members==expected and set(current)-set(old)=={"trillionnium/"+BRIDGE+"/Cargo.toml"} and not set(old)-set(current),"workspace roster transition differs")
    need({p for p in old if current[p]!=old[p]}==CHANGED,"manifest change roster differs")
    for p,b in old.items():
        old_id=ident(b)|{"git_blob":blob(b)}
        need(doc["historical_documents"][p]==old_id and git(root,"show",OLD+":"+p,raw=True)==b,"exact historical manifest differs: "+p)
        bind(root,OLD,p,b)
    for p,b in current.items():
        need(doc["current_documents"][p]==ident(b)|{"git_blob":blob(b)},"exact current manifest differs: "+p);bind(root,head,p,b)
    need(set(doc["historical_documents"])==set(old) and set(doc["current_documents"])==set(current),"complete manifest identity roster differs")
    need(registry(old[LOCK])==registry(current[LOCK]),"registry dependency graph changed")
    for p,sha in HISTORICAL_AUTHORITIES.items():
        b=read_regular(root/p);need(ident(b)["sha256"]==sha,"historic V42/V48 authority changed: "+p);bind(root,head,p,b)
    runners={}
    for p in (*RUNNERS,AUTHORITY,GRAPHS):
        b=read_regular(root/p,8<<20);bind(root,head,p,b);runners[p]=ident(b)|{"git_blob":blob(b)}
    return old,current,{"head":head,"tree":git(root,"rev-parse","HEAD^{tree}"),"historical":doc["historical_documents"],
                        "current":doc["current_documents"],"runner":runners}

def verify_target_bytes(root,source_root,commit,graph):
    """Bind actual local target file bytes, never synthetic path placeholders."""
    tree={}
    for row in git(root,"ls-tree","-rz",commit,"trillionnium",raw=True).split(b"\0"):
        if not row:continue
        meta,path=row.split(b"\t",1);mode,kind,oid=meta.decode().split();tree[path.decode()]=(kind,oid)
    count=0
    for p in graph["packages"]:
        if p["source"] is not None:continue
        for t in p["targets"]:
            prefix="@workspace/";path=t["src_path"];need(path.startswith(prefix),"local target prefix differs")
            rel="trillionnium/"+path[len(prefix):]
            b=read_regular(source_root/rel,16<<20)
            need(tree.get(rel)==("blob",blob(b)),"actual target bytes differ: "+rel);count+=1
    return count

def cargo_metadata(root,cargo_home,all_features):
    env={**os.environ,"CARGO_HOME":str(cargo_home),"CARGO_NET_OFFLINE":"true"}
    for key in ("CARGO_TARGET_DIR","CARGO_BUILD_BUILD_DIR","CARGO_BUILD_TARGET","CARGO_ENCODED_RUSTFLAGS","RUSTFLAGS"):env.pop(key,None)
    args=["cargo","metadata","--locked","--offline","--manifest-path",str(root/WORKSPACE),"--format-version","1"]
    if all_features:args.append("--all-features")
    raw=subprocess.check_output(args,cwd=root,env=env,timeout=120)
    return normalize(strict_json(raw),root/"trillionnium",cargo_home)

def hosted_scope(head,mode):
    arch=platform.machine()
    need(platform.system()=="Linux" and arch in ("x86_64","aarch64"),"unsupported metadata host")
    if mode=="hosted":
        e=os.environ;runner="X64" if arch=="x86_64" else "ARM64"
        need(e.get("GITHUB_ACTIONS")=="true" and e.get("RUNNER_ENVIRONMENT")=="github-hosted" and
             e.get("RUNNER_OS")=="Linux" and e.get("RUNNER_ARCH")==runner and e.get("EXPECTED_RUNNER_ARCH")==runner and
             e.get("GITHUB_REPOSITORY")=="TrillionniumFoundation/Trillionnium-Chain" and e.get("GITHUB_EVENT_NAME")=="pull_request",
             "unexpected current hosted graph runner")
        event=strict_json(read_regular(Path(e["GITHUB_EVENT_PATH"]),4<<20));pr=event["pull_request"]
        need(event["number"]==949 and pr["draft"] is True and pr["base"]["ref"]=="main" and
             pr["head"]["repo"]["full_name"]==e["GITHUB_REPOSITORY"] and pr["head"]["ref"]=="feature/chain-hia-native" and
             pr["head"]["sha"]==head,"unexpected draft PR graph identity")
    return arch

def verify(root,old_root,cargo_home,head,out,mode="local"):
    arch=hosted_scope(head,mode)
    if mode=="hosted":
        need(not git(root,"status","--porcelain=v1","--untracked-files=no") and git(old_root,"rev-parse","HEAD")==OLD
             and not git(old_root,"status","--porcelain=v1","--untracked-files=no"),"tracked current/historical source drift")
    need(root!=old_root and root not in old_root.parents and old_root not in root.parents,"historical/current roots must be independent")
    need(out.is_absolute() and out.resolve(strict=False)==out and out!=root and root not in out.parents
         and out!=old_root and old_root not in out.parents and not out.exists(),"fresh external result required")
    version=subprocess.check_output(["cargo","--version"],cwd=root,timeout=15).decode().split()
    rust=subprocess.check_output(["rustc","-Vv"],cwd=root,timeout=15).decode()
    need(version[:2]==["cargo","1.95.0"] and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860" in rust,"pinned Cargo/Rust version differs")
    doc,frozen=authority(root);old,current,binding=verify_documents(root,old_root,head,doc)
    checked_archives=archives(current[LOCK],cargo_home);need(checked_archives==doc["registry_archives"],"exact locked registry archives differ")
    actual={};targets={}
    for period,source_root,commit in (("old",old_root,OLD),("current",root,head)):
        for graph_mode,all_features in (("default",False),("all",True)):
            key=period+"_"+graph_mode;g=cargo_metadata(source_root,cargo_home,all_features)
            need(g==frozen[key],"actual locked normalized graph differs: "+key)
            targets[key]=verify_target_bytes(root,source_root,commit,g);actual[key]=graph_summary(g)
    need(verify_documents(root,old_root,head,doc)==(old,current,binding),"manifest/source interval changed")
    need(authority(root)==(doc,frozen) and archives(current[LOCK],cargo_home)==checked_archives,"authority/archive interval changed")
    if mode=="hosted":
        need(not git(root,"status","--porcelain=v1","--untracked-files=no") and git(old_root,"rev-parse","HEAD")==OLD
             and not git(old_root,"status","--porcelain=v1","--untracked-files=no"),"tracked current/historical interval drift")
    need(mode in ("local","hosted"),"graph execution mode changed during verification")
    report={"schema":SCHEMA,"status":"CURRENT_V49_LOCKED_METADATA_GRAPH_PASS_NOT_NATIVE_QUALIFICATION",
            "mode":mode,"metadata_host_architecture":arch,"historical_v42_v48_qualify_current":False,"native_execution_qualified":False,"production_activation":False,
            "ordinary_default_route_changed_by_graph_verifier":False,"physical_arm64_qualified":False,
            "source_binding":binding,"graphs":actual,"target_files_bound":targets,"registry_archives":checked_archives}
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("xb") as stream:stream.write(json.dumps(report,sort_keys=True,indent=2).encode()+b"\n")
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--historical-root",type=Path,required=True);p.add_argument("--cargo-home",type=Path,required=True)
    p.add_argument("--head",required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--mode",choices=("local","hosted"),default="local");a=p.parse_args()
    report=verify(a.root.resolve(strict=True),a.historical_root.resolve(strict=True),a.cargo_home.resolve(strict=True),a.head,a.output,a.mode)
    print(report["status"])
if __name__=="__main__":main()
