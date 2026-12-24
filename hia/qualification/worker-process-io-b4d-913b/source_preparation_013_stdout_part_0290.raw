"""Strict actual-parent Node V6 successor with fresh explicit combined independent native consumers."""
from __future__ import annotations
import argparse, hashlib, json, os, stat, sys
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v1 import rebind as v1
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a, baseline as b3, source_census as census
from . import admission as v6, baseline as b, machine_admission as m

SELF=v6.PREFIX+"rebind.py"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
PQ_TRANSITION="current_source_transition_20261224_v6"

def git(root,*args):
    return v2.git(root,*args)

def exact_changes(root,review,*,installed=False):
    tracked=set(filter(None,git(root,"-c","index.sparse=false","diff","--name-only","--no-renames","-z","HEAD").decode().split("\0")))
    untracked=set(filter(None,git(root,"ls-files","--others","--exclude-standard","-z").decode().split("\0")))
    if installed:tracked-=a.GENERATED
    a.require(tracked|untracked==set(review["modified"])|set(review["added"]),
              "actual Git delta differs from exact reviewed paths")

def history_extra(root,history,proof):
    actual=b.history_records(root,proof["tree"])
    a.require({k:{n:a.identity(v[0]) for n,v in rows.items()} for k,rows in actual.items()}==
              {k:{n:a.identity(v[0]) for n,v in rows.items()} for k,rows in proof["records"].items()},
              "candidate immutably preserved v1/v2/v3/v4 records differ")

def current_capture(root,history,proof,scope,review,dynamic):
    exact_changes(root,review)
    source_map=census.expected_map(proof["sources"],review)
    names,packages,builds=census.discover(root,proof["sources"],proof["tree"])
    a.require(list(packages)==scope["packages"] and builds==scope["build_scripts"],"actual V6 package/build graph differs")
    independent=v6.verify_machine_sources(root,scope,proof["scope"],proof["sources"],source_map,review,dynamic,proof["outputs"])
    actual_names=set(proof["sources"])|set(review["modified"])|set(review["added"])|set(review["admitted"])|names|independent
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
    a.require(all(stat.S_IMODE(capture[n][1][2])==mode for n,mode in proof["source_modes"].items())
        and all(stat.S_IMODE(capture[n][1][2]) in ((0o700,0o755) if n in scope["added_executable_paths"] else (0o600,0o644)) for n in review["added"]),"V6 source mode differs")
    a.require({PQ,REGISTRY,PLAN}<=set(review["modified"]),"central source transition absent")
    v6.validate_registry(root,prior.read_regular(history,REGISTRY),capture[REGISTRY][0],set(source_map),scope["registry_transition"])
    checked=v6.validate_pq(prior.read_regular(history,PQ),capture[PQ][0],review,capture,scope["pq_required_additions"])
    a.require(capture[PLAN][0].startswith(prior.read_regular(history,PLAN)),"plan prior bytes not preserved")
    a.require(prior._capture(root,source_map)==capture,"actual current source interval changed")
    history_extra(root,history,proof)
    return tuple(sorted(source_map)),source_map,capture,checked

def current_independent_persistent_source_extension(root,historical,source_map):
    """The original six publication outputs are never source inputs. Only
    the separately emitted, fully validated reserve-growth pair is admitted
    under the previously blanket-excluded M15 native directory. This is a
    source-validation extension, not a change to historical validators."""
    prior._source_map(source_map)
    allowed={m.M15_ARCHIVE,m.M15_MANIFEST}
    native={n for n in source_map if n.startswith(prior.NATIVE)}
    a.require(native==allowed,"exact independently verified M15 reserve artifact source pair required; generated/unknown cycle refused")
    encoded=a.read_regular(root,m.M15_ARCHIVE)[0];arc=bytes.fromhex(encoded.decode("ascii"))
    manifest=a.read_regular(root,m.M15_MANIFEST)[0]
    record={"path":m.M15_ARCHIVE,"encoded":a.identity(encoded),"archive":a.identity(arc),
            "members":a.archive_members(arc),"receipt":{"path":m.M15_MANIFEST,"identity":a.identity(manifest)}}
    a.require(source_map[m.M15_ARCHIVE]==record["encoded"] and source_map[m.M15_MANIFEST]==record["receipt"]["identity"],
              "independent persistent archive/manifest source identity differs")
    m.static_manifest(root,record,m.M15_SPEC,source_map)
    projected={n:v for n,v in source_map.items() if n not in allowed}
    historical.validate_source_map(projected)
    return allowed,projected

def validate_current_initialization_manifest(root,historical,manifest,source_map,callers):
    # First verify the complete actual machine-source groups and the exact
    # extension in BOTH the emitted nine-member and nested retained eight-
    # member manifests. No actual source/path/claim/receipt is removed from
    # published bytes. Only the two explicitly independent source-group rows
    # are removed from an in-memory validation view so the immutable
    # historical validator can still check every remaining condition.
    import copy
    allowed,projected=current_independent_persistent_source_extension(root,historical,source_map)
    a.require(allowed<=set(callers),"exact independent persistent caller source pair required")
    projection=copy.deepcopy(manifest)
    # The immutable nested manifest structure is exact, not a generic
    # recursive exception: complete 9 -> 8 -> 7 -> 6 -> 5 -> 3 members.
    full,view=manifest,projection
    chain=("prior_eight_manifest","prior_seven_manifest","prior_six_manifest","prior_five_manifest","prior_three_manifest",None)
    for child in chain:
        a.require(full["caller_sources"]=={n:source_map[n] for n in callers},
                  "full actual emitted caller source group differs")
        a.require(all(not allowed.intersection(full[key]) for key in ("source_files","support_files","tooling_files")),
                  "independent persistent artifacts entered native/tooling/source group")
        view["caller_sources"]={n:v for n,v in full["caller_sources"].items() if n not in allowed}
        actual_children={k for k,val in full.items() if k.endswith("_manifest") and isinstance(val,dict)}
        a.require(actual_children==({child} if child else set()),"exact immutable nested manifest chain differs")
        if child:full,view=full[child],view[child]
    historical.validate_static_manifest(projection,projected,tuple(n for n in callers if n not in allowed))
    return source_map

def render_current_initialization_binding(root,historical,manifest_raw,source_map):
    # Retain the historical exact renderer for the real manifest commitment
    # and verify its complete projected output. Add only two independently
    # verified source rows using the original canonical sorted row encoding.
    _,projected=current_independent_persistent_source_extension(root,historical,source_map)
    rendered=historical.render_binding(manifest_raw,projected)
    marker=b"pub const SOURCES: &[(&str, usize, &str)] = &[\n"
    a.require(rendered.count(marker)==1,"historical binding source marker differs")
    header,body=rendered.split(marker,1)
    def rows(values):
        lines=[]
        for n,v in sorted(values.items()):
            lines.extend(("    (","        "+json.dumps(n,ensure_ascii=False)+",","        "+str(v["bytes"])+",",'        "'+v["sha256"]+'",',"    ),"))
        lines.extend(("];",""))
        return "\n".join(lines).encode("utf-8")
    a.require(body==rows(projected),"historical binding canonical source row encoding differs")
    return header+marker+rows(source_map)

def validate_builds(root, init_dir, directory_dir, source_map, callers, baseline):
    # V6 validated full actual source map, with an exact two-artifact narrow
    # independent persistent-source extension of the retained validators.
    require=a.require;identity=a.identity
    _, historical, elf, directory = prior._modules(root)
    init_manifest_raw = prior.read_regular(init_dir, prior.INIT_NAMES[1])
    init = prior._json(init_manifest_raw, "actual initialization manifest")
    validate_current_initialization_manifest(root,historical,init,source_map,callers)
    init_hex = prior.read_regular(init_dir, prior.INIT_NAMES[0])
    init_archive = prior.read_regular(init_dir, "libtrnm_node_init_io_hia.a")
    members = historical.validate_archive(init_archive, init_hex)
    decoded, parsed = elf.validate_archive(init_hex, init)
    require(decoded == init_archive and members == parsed and len(members)==9,
            "complete initialization archive readback differs")
    actual_inputs = {}
    def take(folder, name):
        raw = prior.read_regular(folder, name)
        actual_inputs[folder.name+"/"+name] = identity(raw)
        return raw
    for stem, expected in historical.ORIGINALS.items():
        require(identity(take(init_dir,stem+".original.o"))==expected, "original emitted init object differs")
        require(prior._json(take(init_dir,stem+".receipt.json"),"init receipt")==
                init["build_records"][stem]["receipt"], "actual init build receipt differs")
    for name, raw in members.items():
        require(take(init_dir,name)==raw, "actual init emitted member differs")
    dmanifest_raw = take(directory_dir, prior.DIRECTORY_NAMES[1])
    dmanifest = prior._json(dmanifest_raw, "actual directory manifest")
    old_dmanifest = prior._json(baseline[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0],
                                "prior directory manifest")
    require(set(dmanifest)==set(old_dmanifest) and dmanifest["sources"]==source_map,
            "actual directory source map differs")
    dhex = take(directory_dir,prior.DIRECTORY_NAMES[0])
    darchive, dmembers = directory.validate_directory_archive(dhex,dmanifest)
    require(darchive==take(directory_dir,"libtrnm_node_directory_sync_hia.a")
            and len(dmembers)==2, "actual directory archive readback differs")
    for name, raw in dmembers.items():
        require(take(directory_dir,name)==raw, "actual directory emitted member differs")
    require(identity(take(directory_dir,"node_directory_sync_step.original.o"))==directory.DIRECTORY_ORIGINAL
            and prior._json(take(directory_dir,"node_directory_sync_step.receipt.json"),"directory receipt")
                ==dmanifest["step_receipt"], "actual directory receipt differs")
    old_init = prior._json(baseline[prior.NATIVE+prior.INIT_NAMES[1]][0],"prior init manifest")
    # Absolute output paths can differ across fresh builder directories. All
    # other native receipt fields, object identities and machine-code bytes
    # must remain exact. The retained validators already validate each receipt.
    def receipt_without_path(record):
        return {k:v for k,v in record.items() if k!="output"}
    for stem in init["build_records"]:
        before, after = old_init["build_records"][stem], init["build_records"][stem]
        require({k:v for k,v in before.items() if k!="receipt"}==
                {k:v for k,v in after.items() if k!="receipt"}
                and receipt_without_path(before["receipt"])==receipt_without_path(after["receipt"]),
                "initialization receipt or original object changed")
    require({k:v for k,v in old_dmanifest.items() if k not in ("sources","step_receipt")}==
            {k:v for k,v in dmanifest.items() if k not in ("sources","step_receipt")}
            and receipt_without_path(old_dmanifest["step_receipt"])==
            receipt_without_path(dmanifest["step_receipt"]), "directory receipt changed")
    require(init_hex==baseline[prior.NATIVE+prior.INIT_NAMES[0]][0]
            and dhex==baseline[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0],
            "prior exact machine archives changed")
    init_binding = render_current_initialization_binding(root,historical,init_manifest_raw,source_map)
    init_binding = init_binding.replace(
        b"// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.",
        ("// Generated by "+SELF+".").encode(),1)
    directory_binding = prior.render_directory_binding(dmanifest_raw,source_map,directory).replace(
        b"// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",
        ("// Generated by "+SELF+".").encode(),1)
    files = dict(zip(prior.INIT_NAMES,(init_hex,init_manifest_raw,init_binding)))
    files.update(zip(prior.DIRECTORY_NAMES,(dhex,dmanifest_raw,directory_binding)))
    return files, actual_inputs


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
    scope_cap=prior._capture(root,(v6.SCOPE,))[v6.SCOPE]
    review_cap=prior._capture(review_path.parent,(review_path.name,))[review_path.name]
    dyn_cap=prior._capture(dynamic_path.parent,(dynamic_path.name,))[dynamic_path.name]
    a.require(a.identity(dyn_cap[0])["sha256"]==dynamic_sha,"dynamic evidence locator identity differs")
    scope,review=v6.validate_review(scope_cap[0],scope_sha,review_cap[0],review_sha)
    a.require(scope["parent"]==b.PARENT and scope["tree"]==b.TREE,"scope actual predecessor differs")
    dynamic=a.json_exact(dyn_cap[0])
    names,source_map,capture,pq_count=current_capture(root,history,proof,scope,review,dynamic)
    a.require(prior.read_regular(root,SELF)==Path(__file__).read_bytes(),"executed v6 producer differs")
    compiler_before=prior._capture(compiler.parent,(compiler.name,))[compiler.name]
    a.require(a.identity(compiler_before[0])==prior.COMPILER,"compiler identity differs")
    output.mkdir(mode=0o700)
    result={"schema":"trnm.node-initialization.successor-rebind.v6","status":"FAIL","parent":b.parent(root),
        "review_sha256":review_sha,"scope_sha256":scope_sha,"dynamic_evidence_sha256":dynamic_sha,
        "prior_source_count":b.SOURCE_COUNT,"source_count":len(source_map),"pq_current_pin_changes":pq_count[0],"pq_new_required_pins":pq_count[1],
        "node_executed":False,"cargo_executed":False,"native_entry_executed":False,"whole_node_qualified":False,
        "production_activation":False,"retirement_accepted":False,"whole_chain_native":False,
        "historical_bytes_are_compilation_sources":False,
        "independent_non_node_artifacts_verified":sorted(["worker:"+n for n in scope["worker"]]+["transport:"+n for n in scope["transport"]]+["schedule:precheck","schedule:composed","auth:entry-ready","persistent:reserve-growth","da:manifest"]),
        "worker_da_cli_reexecuted_by_v6":False,"da_current_scope":scope["da"]["mode"]}
    def recheck(installed=False):
        b.parent(root);b.parent(history)
        a.require(prior._capture(root,names)==capture,"actual bound source interval changed")
        a.require(prior._capture(history,proof["sources"])==proof["capture"],"historical source interval changed")
        a.require(prior._capture(root,(v6.SCOPE,))[v6.SCOPE]==scope_cap
           and prior._capture(review_path.parent,(review_path.name,))[review_path.name]==review_cap
           and prior._capture(dynamic_path.parent,(dynamic_path.name,))[dynamic_path.name]==dyn_cap,
           "scope/review/dynamic evidence interval changed")
        a.require(prior._capture(compiler.parent,(compiler.name,))[compiler.name]==compiler_before,"compiler interval changed")
        a.require(b3.fixed(history,b.BASE,proof["tree"])==proof["outputs"],"historical publication changed")
        history_extra(root,history,proof);exact_changes(root,review,installed=installed)
        v6.verify_machine_sources(root,scope,proof["scope"],proof["sources"],source_map,review,dynamic,proof["outputs"])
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
        files,inputs=validate_builds(root,output/"initialization-static",output/"directory-static",
                                    source_map,names,candidate_base)
        a.require(current_capture(root,history,proof,scope,review,dynamic)==(names,source_map,capture,pq_count),
                  "candidate source census changed")
        a.require(b.proof(history)==proof,"historical v5 proof changed")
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
           publication={n:a.identity(raw) for n,raw in files.items()},installation=installation,
           exact_independent_m15_native_source_extension=sorted((m.M15_ARCHIVE,m.M15_MANIFEST)),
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
