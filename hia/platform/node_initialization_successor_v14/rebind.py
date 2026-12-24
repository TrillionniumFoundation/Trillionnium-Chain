"""Strict V14 Node static successor on exact serde157 source, independent current roles and explicit open qualification gates."""
from __future__ import annotations
import argparse, hashlib, json, os, stat, sys
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v1 import rebind as v1
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a, baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6,machine_admission as m6
from . import admission as v14, baseline as b
from hia.platform.node_initialization_successor_v10 import source_census as census
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr

SELF=v14.PREFIX+"rebind.py"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
PQ_TRANSITION="current_source_transition_20261224_v14"

def git(root,*args):
    return v2.git(root,*args)

def exact_changes(root,review,*,installed=False):
    tracked=set(filter(None,git(root,"-c","index.sparse=false","diff","--name-only","--no-renames","-z","HEAD").decode().split("\0")))
    untracked=set(filter(None,git(root,"ls-files","--others","--exclude-standard","-z").decode().split("\0")))
    if installed:tracked-=a.GENERATED
    a.require(tracked|untracked==set(review["modified"])|set(review["added"])|{v14.OLD},
              "actual Git delta differs from exact reviewed paths")

def history_extra(root,history,proof):
    actual=b.history_records(root,proof["tree"])
    a.require({k:{n:a.identity(v[0]) for n,v in rows.items()} for k,rows in actual.items()}==
              {k:{n:a.identity(v[0]) for n,v in rows.items()} for k,rows in proof["records"].items()},
              "candidate immutably preserved v1/v2/v3/v4 records differ")

def current_capture(root,history,proof,scope,review,dynamic):
    exact_changes(root,review)
    source_map=v14.expected_map(proof["sources"],review)
    names,packages,builds=census.discover(root,proof["sources"],proof["tree"])
    a.require(list(packages)==scope["packages"] and builds==scope["build_scripts"],"actual V14 package/build graph differs")
    independent=v14.verify_machine_sources(root,history,scope,proof,source_map,review,dynamic)
    registry_witnesses=v14.validate_registry(root,prior.read_regular(history,REGISTRY),prior.read_regular(root,REGISTRY),set(source_map),scope["registry_transition"])
    independent.update(registry_witnesses)
    actual_names=(set(proof["sources"])-{v14.OLD})|set(review["modified"])|set(review["added"])|set(review["admitted"])|names|independent
    a.require(set(review["admitted"])<=names|independent,"unchanged source admission not independently discovered")
    a.require(actual_names==set(source_map),"unreviewed/bound source union differs: "+str(sorted(actual_names-set(source_map))[:20]))
    capture={n:a.read_regular(root,n) for n in sorted(source_map)}
    a.require({n:a.identity(x[0]) for n,x in capture.items()}==source_map,"actual source identity differs")
    for n,row in review["modified"].items():
        mode,kind,blob=proof["tree"].get(n,(None,None,None))
        a.require(kind=="blob" and mode in ("100644","100755"),"modified prior path not regular Git blob")
        previous=proof["capture"].get(n)
        raw=previous[0] if previous else git(history,"show",b.PARENT+":"+n)
        a.require(a.identity(raw)==row["before"] and a.git_blob(raw)==blob,"modified prior bytes differ: "+n)
        a.require((stat.S_IMODE(capture[n][1][2])&0o111!=0)==(mode=="100755"),"modified source mode differs")
    for n in review["admitted"]:v2.git_source(proof["tree"],n,capture[n])
    a.require(all(n not in proof["tree"] for n in review["added"]),"new source was already tracked")
    old_relocation=review["relocated"][v14.OLD]
    a.require(not (root/v14.OLD).exists() and not (root/v14.OLD).is_symlink() and a.identity(proof["capture"][v14.OLD][0])==old_relocation["identity"] and a.git_blob(proof["capture"][v14.OLD][0])==old_relocation["git_blob"] and capture[v14.ARCHIVE][0]==proof["capture"][v14.OLD][0],"V14 exact old workflow byte relocation differs")
    a.require(all(stat.S_IMODE(capture[n][1][2])==mode for n,mode in proof["source_modes"].items() if n!=v14.OLD and n not in review["modified"])
        and all(stat.S_IMODE(capture[n][1][2]) in ((0o700,0o755) if n in scope["added_executable_paths"] else (0o600,0o644)) for n in review["added"]),"V14 source mode differs")
    a.require({PQ,REGISTRY,PLAN}<=set(review["modified"]),"central source transition absent")
    checked=v14.validate_pq(prior.read_regular(history,PQ),capture[PQ][0],review,capture,scope["pq_required_additions"])
    a.require(capture[PLAN][0].startswith(prior.read_regular(history,PLAN)),"plan prior bytes not preserved")
    a.require(prior._capture(root,source_map)==capture,"actual current source interval changed")
    history_extra(root,history,proof)
    return tuple(sorted(source_map)),source_map,capture,checked

def validate_builds(root,init_dir,directory_dir,source_map,callers,baseline):
    # Retain exact V6 full-source two-artifact independent M15 exception.
    # No new M15 native generated path is admitted. Both actual fresh Node
    # archives and all historic object/source/receipt controls still run.
    files,inputs=r6.validate_builds(root,init_dir,directory_dir,source_map,callers,baseline)
    # The immutable original validates actual raw emissions first. Only then
    # project exact private compiler output locators and rerender public
    # binding identities; no protected host paths enter the current commit.
    files,projection=pr.project_dual(root,init_dir,directory_dir,files,source_map,callers,SELF)
    inputs[init_dir.name+"/"+prior.INIT_NAMES[1]]=projection["initialization"]["raw_private_manifest"]
    return files,inputs,projection

def prepare(root,history,output,compiler,review_path,review_sha,scope_sha,dynamic_path,dynamic_sha,install=False):
    root,history=map(prior.root_path,(root,history))
    output=Path(output).absolute();compiler=Path(compiler).absolute()
    review_path=Path(review_path).absolute();dynamic_path=Path(dynamic_path).absolute()
    a.require(root!=history and root not in history.parents and history not in root.parents,
              "distinct actual and predecessor roots required")
    a.require(not output.exists() and not output.is_symlink()
       and all(output!=p and p not in output.parents and output not in p.parents for p in (root,history)),
              "fresh disjoint output required")
    prior.root_path(output.parent)
    for p in (review_path,dynamic_path):
        a.require(all(q not in p.parents for q in (root,history)),"external review/evidence required")
    b.parent(root);b.parent(history)
    proof=b.proof(history)
    candidate_base=b3.fixed(root,b.BASE,proof["tree"])
    history_extra(root,history,proof)
    scope_cap=prior._capture(root,(v14.SCOPE,))[v14.SCOPE]
    review_cap=prior._capture(review_path.parent,(review_path.name,))[review_path.name]
    dyn_cap=prior._capture(dynamic_path.parent,(dynamic_path.name,))[dynamic_path.name]
    a.require(a.identity(dyn_cap[0])["sha256"]==dynamic_sha,"dynamic evidence locator identity differs")
    scope,review=v14.validate_review(scope_cap[0],scope_sha,review_cap[0],review_sha)
    a.require(scope["parent"]==b.PARENT and scope["tree"]==b.TREE,"scope actual predecessor differs")
    dynamic=a.json_exact(dyn_cap[0])
    names,source_map,capture,pq_count=current_capture(root,history,proof,scope,review,dynamic)
    a.require(prior.read_regular(root,SELF)==Path(__file__).read_bytes(),"executed V14 producer differs")
    compiler_before=prior._capture(compiler.parent,(compiler.name,))[compiler.name]
    a.require(a.identity(compiler_before[0])==prior.COMPILER,"compiler identity differs")
    output.mkdir(mode=0o700)
    result={"schema":"trnm.node-initialization.successor-rebind.v8","status":"FAIL","parent":b.parent(root),
        "review_sha256":review_sha,"scope_sha256":scope_sha,"dynamic_evidence_sha256":dynamic_sha,
        "prior_source_count":b.SOURCE_COUNT,"source_count":len(source_map),"pq_current_pin_changes":pq_count[0],"pq_new_required_pins":pq_count[1],
        "node_executed":False,"cargo_executed":False,"native_entry_executed":False,"whole_node_qualified":False,
        "production_activation":False,"retirement_accepted":False,"whole_chain_native":False,
        "historical_bytes_are_compilation_sources":False,
        "independent_non_node_artifacts_verified":sorted([n for n in scope["retained_v13_actual_role_labels"] if n!="graph:v54-metadata"]+["graph:v55-metadata","model:contribution-owner-prior-bounded-native-source","compiler:experimental-generic-mixed-single-result-evidence-only","request-status:experimental-mixed-full-public-corpus-evidence-only","compiler:typed-le64-capability-hold","m06:historical-four-ordinary-named-report-only","m12:outer-node-development-report-only"]),
        "historical_worker_hold":scope["retained_worker_hold"],
        "historical_worker_source_map_current":False,
        "historical_worker_additional_reviewed_current_drift":scope["historical_worker_additional_reviewed_current_drift"],
        "prior_v13_retained_role_sources_actual_exact_rechecked":True,"prior_v13_roles_reexecuted_or_relabelled":False,
        "historical_v11_m17_exact_reviewed_current_drift":scope["historical_v11_m17_exact_reviewed_current_drift"],
        "historical_v10_m17_exact_reviewed_current_drift":scope["historical_v10_m17_exact_reviewed_current_drift"],
        "historical_request_status_context_drift":scope["historical_request_status_context_drift"],
        "current_selected_worker_owner_qualified":False,
        "current_selected_worker_cli_qualified":False,
        "current_ordinary_node_runtime_qualified":False,
        "current_pq_full_physical_gate":"HOLD_CURRENT_PHYSICAL_CORPUS_INCOMPLETE",
        "current_role_holds":scope["current_role_holds"],
        "historical_worker_machine_bytes_are_current_compilation_authority":False}
    def recheck(installed=False):
        b.parent(root);b.parent(history)
        a.require(prior._capture(root,names)==capture,"actual bound source interval changed")
        a.require(prior._capture(history,proof["sources"])==proof["capture"],"historical source interval changed")
        a.require(prior._capture(root,(v14.SCOPE,))[v14.SCOPE]==scope_cap
           and prior._capture(review_path.parent,(review_path.name,))[review_path.name]==review_cap
           and prior._capture(dynamic_path.parent,(dynamic_path.name,))[dynamic_path.name]==dyn_cap,
           "scope/review/dynamic evidence interval changed")
        a.require(prior._capture(compiler.parent,(compiler.name,))[compiler.name]==compiler_before,"compiler interval changed")
        a.require(b3.fixed(history,b.BASE,proof["tree"])==proof["outputs"],"historical publication changed")
        history_extra(root,history,proof);exact_changes(root,review,installed=installed)
        v14.verify_machine_sources(root,history,scope,proof,source_map,review,dynamic)
    try:
        _,historical,_,_=prior._modules(root)
        commands={"initialization":historical.build_command(root,output/"initialization-static",compiler,names),
            "directory":[sys.executable,str(root/(prior.DIRECTORY+"static_build.py")),
                      "--source-root",str(root),"--output-dir",str(output/"directory-static"),"--compiler",str(compiler),
                      *[x for n in names for x in ("--caller-source",n)]]}
        records=[]
        for label,cmd in commands.items():
            recheck()
            env=dict(os.environ,PYTHONPATH=str(root),PYTHONDONTWRITEBYTECODE="1",LC_ALL="C")
            _,record=prior._run(root,output,label+"-static",cmd,900,env);records.append(record)
        recheck()
        files,inputs,projection=validate_builds(root,output/"initialization-static",output/"directory-static",
                                    source_map,names,candidate_base)
        a.require(current_capture(root,history,proof,scope,review,dynamic)==(names,source_map,capture,pq_count),
                  "candidate source census changed")
        a.require(b.proof(history)==proof,"historical V11 proof changed")
        prepared=output/"prepared"/prior.NATIVE;prepared.mkdir(parents=True,mode=0o700)
        for name,raw in files.items():prior.write_new(prepared/name,raw,mode=0o644)
        recheck()
        a.require(b3.fixed(root,b.BASE,proof["tree"])==candidate_base,"candidate prior publication changed")
        installation=prior._install_group(root,files,candidate_base,output) if install else None
        recheck(installed=install)
        a.require({name:prior.read_regular(prepared,name) for name in files}==files,"prepared output changed")
        if install:a.require({name:prior.read_regular(root,prior.NATIVE+name) for name in files}==files,"installed output changed")
        else:a.require(b3.fixed(root,b.BASE,proof["tree"])==candidate_base,"unrequested publication change")
        result.update(status="INSTALLED_NOT_EXECUTED" if install else "PREPARED_NOT_EXECUTED",
           source_map=source_map,source_modes={n:stat.S_IMODE(row[1][2]) for n,row in capture.items()},
           review=review,commands=records,emitted_inputs=inputs,machine_archives_identical=True,
           publication={n:a.identity(raw) for n,raw in files.items()},installation=installation,public_receipt_projection=projection,
           exact_independent_m15_native_source_extension=sorted((m6.M15_ARCHIVE,m6.M15_MANIFEST)),
           historical_validation_view_preserves_actual_manifest_bytes=True,
           historical_source_validation_view_only=True)
    except BaseException as error:
        result["error"]=type(error).__name__+": "+str(error)
        prior.write_new(output/"result.json",prior.canonical_json(result));raise
    prior.write_new(output/"result.json",prior.canonical_json(result))
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("root","history-root","output-dir","compiler","reviewed-delta","dynamic-evidence"):
        p.add_argument("--"+arg,type=Path,required=True)
    for arg in ("reviewed-delta-sha256","scope-sha256","dynamic-evidence-sha256"):
        p.add_argument("--"+arg,required=True)
    p.add_argument("--install",action="store_true");x=p.parse_args()
    r=prepare(x.root,x.history_root,x.output_dir,x.compiler,x.reviewed_delta,x.reviewed_delta_sha256,
             x.scope_sha256,x.dynamic_evidence,x.dynamic_evidence_sha256,x.install)
    print(json.dumps({k:r[k] for k in ("status","source_count","publication","machine_archives_identical")},sort_keys=True))

if __name__=="__main__":main()
