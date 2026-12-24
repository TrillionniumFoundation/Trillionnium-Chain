#!/usr/bin/env python3
"""Versioned exact V7/V8 Cargo metadata graph, not native qualification."""
from __future__ import annotations
import argparse,copy,gzip,hashlib,io,json,os,re,subprocess,tomllib
from pathlib import Path
import hia_exact_ci_graph_v49 as prior

SCHEMA="trnm.current-cargo-graph-observation.v50"
AUTHORITY="config/pon/hia-current-cargo-graph-v50.json"
AUTHORITY_SHA="01841e5a943925fe92a70309176a53388378dd07e04e4a24d5b0490b94d95b89"
GRAPHS="hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz"
OLD="d0d9d686315dc8e34ecb1440b63794c990d36ac1"
OLD_TREE="cb25718250372ac8ac24031a65a3e73b10064d32"
HISTORICAL_WORKFLOW="hia/qualification/current-cargo-graph-v49/historical-workflow.yml"
OLD_WORKFLOW=".github/workflows/hia-current-cargo-graph-v49.yml"
RUNNERS=("scripts/ci/hia_exact_ci_graph_v50.py","scripts/ci/test_hia_exact_ci_graph_v50.py",
         ".github/workflows/hia-current-cargo-graph-v50.yml")
HISTORICAL_AUTHORITIES=prior.HISTORICAL_AUTHORITIES|{
    "scripts/ci/hia_exact_ci_graph_v49.py":"bb8730be6bf5e0be07abf1970cba246d09704e268c85a3f7d0e4fa52b24ba839",
    "scripts/ci/test_hia_exact_ci_graph_v49.py":"cf4f879f12481ae054231bee1df4c9fc603321c18885d382b0371770eb73ed08",
    prior.AUTHORITY:prior.AUTHORITY_SHA,
    prior.GRAPHS:"6f7755bf9879d285ea389349938cf648c17857d6071401f425db25e5402bfbbb",
    HISTORICAL_WORKFLOW:"05452ae418b1a9facd15ac484cd99c905e242bbff8e0d5f71c93df0357189e8c",
}
WORKSPACE,LOCK=prior.WORKSPACE,prior.LOCK
SOURCE=prior.SOURCE
SERDE=SOURCE+"#serde_json@1.0.149"
SERDE_CHECKSUM="83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86"
FEATURE_ADDITIONS={
    "trnm-types":("hia-request-status-native",["dep:sha2"]),
    "trnm-worker-agent":("worker-journal-read-framing-candidate",["dep:trnm-worker-task-state-boundary","trnm-worker-task-state-boundary/journal-read-framing-candidate"]),
    "trnm-worker-task-state-boundary":("journal-read-framing-candidate",[]),
}
CHANGED={"trillionnium/crates/"+n+"/Cargo.toml" for n in FEATURE_ADDITIONS}
ident,blob,canonical,read_regular,strict_json,git,bind,docs=(
    prior.ident,prior.blob,prior.canonical,prior.read_regular,prior.strict_json,prior.git,prior.bind,prior.docs)
graph_summary=prior.graph_summary

def need(ok,message):
    if not ok:raise ValueError("V50 graph: "+message)

def registry_transition(old,current):
    need(old==current,"feature-only V50 requires exact unchanged predecessor Cargo.lock")
    rows=prior.registry(old);found=[r for r in rows if r["name"]=="serde_json"]
    need(len(found)==1 and found[0]["source"]==SOURCE and found[0]["version"]=="1.0.149"
         and found[0]["checksum"]==SERDE_CHECKSUM,"exact predecessor serde_json row differs")
    return {"lock_unchanged":True,"registry_packages":162,"serde_json_version":"1.0.149",
            "serde_json_checksum":SERDE_CHECKSUM,"security_upgrade_qualified":False}

def transition_graphs(graphs):
    result={}
    for mode in ("default","all"):
        old,current=(graphs[x+"_"+mode] for x in ("old","current"))
        for graph in (old,current):
            s=graph_summary(graph)
            need((s["workspace_members"],s["packages"],s["nodes"],s["active_registry_packages"],s["local_targets"])==
                 (30,187 if mode=="default" else 192,187 if mode=="default" else 192,
                  157 if mode=="default" else 162,476),"exact workspace/registry/target denominator differs")
        # Only three explicitly reviewed feature declarations/resolutions
        # may change. Registry packages/nodes and all other fields stay exact.
        expected=copy.deepcopy(old)
        for p in expected["packages"]:
            if p["source"] is None and p["name"] in FEATURE_ADDITIONS:
                feature,forwarding=FEATURE_ADDITIONS[p["name"]]
                need(feature not in p["features"],"predecessor already declares new feature")
                p["features"][feature]=forwarding
        # Add only exact selected features to the all-features resolution.
        local_names={ "local:crates/"+name+"@0.1.0": name for name in FEATURE_ADDITIONS}
        for n in expected["resolve"]["nodes"]:
            name=local_names.get(n["id"])
            if name is not None and mode=="all":
                feature,_=FEATURE_ADDITIONS[name]
                need(feature not in n["features"],"predecessor already resolves new feature")
                n["features"].append(feature);n["features"].sort()
        expected["packages"].sort(key=lambda p:p["id"])
        expected["resolve"]["nodes"].sort(key=lambda n:n["id"])
        need(expected==current,"unreviewed graph/feature/dependency change")
        rows={}
        for label,get in (("packages",lambda g:g["packages"]),("nodes",lambda g:g["resolve"]["nodes"])):
            a={r["id"]:r for r in get(old)};b={r["id"]:r for r in get(current)}
            rows[label]={"added":sorted(b.keys()-a.keys()),"removed":sorted(a.keys()-b.keys()),
                         "changed":sorted(k for k in a.keys()&b.keys() if a[k]!=b[k])}
            need(not rows[label]["added"] and not rows[label]["removed"],"registry/local identity changed")
        result[mode]=rows
    return result

def authority(root):
    b=read_regular(root/AUTHORITY);need(ident(b)["sha256"]==AUTHORITY_SHA,"unreviewed current graph authority")
    doc=strict_json(b);need(doc["schema"]=="trnm.current-cargo-graph-authority.v50" and
        doc["historical_commit"]==OLD and doc["historical_tree"]==OLD_TREE and
        doc["historical_v42_v48_v49_qualify_current"] is False,"historical authority/commit differs")
    zipped=read_regular(root/GRAPHS,8<<20);need(ident(zipped)==doc["normalized_graph_archive"],"graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(zipped),mode="rb") as f:raw=f.read((16<<20)+1)
    need(len(raw)<=16<<20 and ident(raw)==doc["normalized_graph_payload"],"graph payload differs")
    graphs=strict_json(raw);need(set(graphs)=={"old_default","old_all","current_default","current_all"},"graph roster differs")
    pdoc,pg=prior.authority(root)
    for mode in ("default","all"):
        need(graphs["old_"+mode]==pg["current_"+mode],"V49 actual predecessor graph not retained")
    for name,g in graphs.items():need(graph_summary(g)==doc["graph_summaries"][name],"graph summary differs: "+name)
    need(transition_graphs(graphs)==doc["graph_transition"],"exact graph transition differs")
    need(doc["historical_documents"]==pdoc["current_documents"],"V49 historical manifests not retained")
    return doc,graphs

def verify_documents(root,old_root,head,doc):
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong current head")
    need(git(root,"rev-parse",OLD+"^{tree}")==OLD_TREE,"historical predecessor tree differs")
    old,old_members=docs(old_root);current,members=docs(root)
    need(len(old_members)==len(members)==30 and members==old_members and set(old)==set(current),"workspace roster changed")
    need({p for p in old if old[p]!=current[p]}==CHANGED,"exact manifest transition differs")
    for p,b in old.items():
        need(doc["historical_documents"][p]==ident(b)|{"git_blob":blob(b)} and git(root,"show",OLD+":"+p,raw=True)==b,
             "exact historical document differs: "+p)
        bind(root,OLD,p,b)
    for p,b in current.items():
        need(doc["current_documents"][p]==ident(b)|{"git_blob":blob(b)},"exact current document differs: "+p)
        bind(root,head,p,b)
    need(set(doc["historical_documents"])==set(old) and set(doc["current_documents"])==set(current),"manifest roster differs")
    need(registry_transition(old[LOCK],current[LOCK])==doc["registry_transition"],"registry transition differs")
    for p,sha in HISTORICAL_AUTHORITIES.items():
        raw=read_regular(root/p,8<<20)
        need(ident(raw)["sha256"]==sha,"historical graph evidence changed: "+p)
        bind(root,head,p,raw)
        historical=OLD_WORKFLOW if p==HISTORICAL_WORKFLOW else p
        need(git(root,"show",OLD+":"+historical,raw=True)==raw,"historical evidence not exact original: "+p)
    need(not (root/OLD_WORKFLOW).exists() and not git(root,"ls-tree",head,OLD_WORKFLOW),
         "obsolete V49 current-only workflow remains active")
    runners={}
    for p in (*RUNNERS,AUTHORITY,GRAPHS):
        raw=read_regular(root/p,8<<20);bind(root,head,p,raw);runners[p]=ident(raw)|{"git_blob":blob(raw)}
    return old,current,{"head":head,"tree":git(root,"rev-parse","HEAD^{tree}"),"historical":doc["historical_documents"],
                        "current":doc["current_documents"],"runners":runners}

def archive_union(old,current,cargo_home):
    a=prior.archives(old,cargo_home);b=prior.archives(current,cargo_home)
    need(len(a)==len(b)==162 and a==b,"feature-only exact locked registry archive roster differs")
    return {"old":a,"current":b}

def hosted_binding(root,head,mode):
    arch=prior.hosted_scope(head,mode)
    if mode!="hosted":return arch,None
    e=os.environ;pr=strict_json(read_regular(Path(e["GITHUB_EVENT_PATH"]),4<<20))["pull_request"]
    base=pr["base"]["sha"];merge=pr["merge_commit_sha"]
    need(all(re.fullmatch("[0-9a-f]{40}",x) for x in (base,head,merge))
         and e.get("GITHUB_SHA")==merge and e.get("GITHUB_REF")=="refs/pull/949/merge"
         and e.get("HIA_DIAGNOSTIC_HEAD")==head,"hosted immutable head/base/merge mismatch")
    # Do not rely on shallow revision traversal; inspect actual Git commit
    # parent headers fetched from the exact synthetic merge object.
    raw=git(root,"cat-file","commit",merge,raw=True)
    parents=[line.removeprefix(b"parent ").decode() for line in raw.split(b"\n\n",1)[0].splitlines() if line.startswith(b"parent ")]
    need(parents==[base,head],"hosted merge parents differ")
    return arch,{"head":head,"base":base,"merge":merge}

def verify(root,old_root,cargo_home,head,out,mode="local"):
    arch,hosting=hosted_binding(root,head,mode)
    if mode=="hosted":
        need(not git(root,"status","--porcelain=v1","--untracked-files=no") and git(old_root,"rev-parse","HEAD")==OLD
             and not git(old_root,"status","--porcelain=v1","--untracked-files=no"),"tracked current/historical source drift")
    need(root!=old_root and root not in old_root.parents and old_root not in root.parents,"independent current/historical roots required")
    need(out.is_absolute() and out.resolve(strict=False)==out and out!=root and root not in out.parents
         and out!=old_root and old_root not in out.parents and not out.exists(),"fresh external result required")
    version=subprocess.check_output(["cargo","--version"],cwd=root,timeout=15).decode().split()
    rust=subprocess.check_output(["rustc","-Vv"],cwd=root,timeout=15).decode()
    need(version[:2]==["cargo","1.95.0"] and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860" in rust,"pinned Cargo/Rust version differs")
    doc,frozen=authority(root);old,current,binding=verify_documents(root,old_root,head,doc)
    archives=archive_union(old[LOCK],current[LOCK],cargo_home);need(archives==doc["registry_archives"],"locked archived package identities differ")
    actual={};targets={}
    for period,source_root,commit in (("old",old_root,OLD),("current",root,head)):
        for graph_mode,all_features in (("default",False),("all",True)):
            key=period+"_"+graph_mode;g=prior.cargo_metadata(source_root,cargo_home,all_features)
            need(g==frozen[key],"actual locked normalized graph differs: "+key)
            targets[key]=prior.verify_target_bytes(root,source_root,commit,g);actual[key]=graph_summary(g)
    need(verify_documents(root,old_root,head,doc)==(old,current,binding),"manifest/source interval changed")
    need(authority(root)==(doc,frozen) and archive_union(old[LOCK],current[LOCK],cargo_home)==archives,"authority/archive interval changed")
    if mode=="hosted":
        need(not git(root,"status","--porcelain=v1","--untracked-files=no") and git(old_root,"rev-parse","HEAD")==OLD
             and not git(old_root,"status","--porcelain=v1","--untracked-files=no"),"tracked current/historical interval drift")
    need(mode in ("local","hosted") and hosted_binding(root,head,mode)==(arch,hosting),"graph mode/hosted tuple changed")
    report={"schema":SCHEMA,"status":"CURRENT_V50_FEATURE_ONLY_LOCKED_METADATA_GRAPH_PASS_NOT_NATIVE_QUALIFICATION",
            "mode":mode,"hosted_interval":hosting,"metadata_host_architecture":arch,"historical_v42_v48_v49_qualify_current":False,
            "native_execution_qualified":False,"production_activation":False,"physical_arm64_qualified":False,"security_upgrade_qualified":False,
            "ordinary_default_route_changed_by_graph_verifier":False,"source_binding":binding,"graphs":actual,
            "target_files_bound":targets,"registry_archives":archives,"registry_transition":doc["registry_transition"]}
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
