"""Bind fresh combined Worker inputs to actual Git and separate retained evidence.

The actual Git parent has thirty decision members. Joint17 supplies a retained
thirty-one-member qualification baseline, with its failed publication preserved.
No source-only intermediate stage is treated as a published parent.
"""
from __future__ import annotations
import json,re,stat,subprocess,os,sys
from pathlib import Path
from . import common
from hia.platform.worker_shell_program_v1 import source_preservation as historical
from hia.platform.node_initialization_current_v1 import combined4fa_projection as projection

ROOT=common.ROOT
PREFIX="hia/platform/worker_profiles_current_v1/"
NODE_PREFIX="hia/platform/node_initialization_current_v1/"
BASE="4fa93f305488edd3adb7192d3d4683c93f53e6af"
BASE_TREE="f7a3b2991627c06a563a83196b565ddb9feec0c3"
BASE_PREVIOUS="7854f0dbd84a5686aee80c04cf535d1bccc64949"
ANCESTOR="4e6de45cde63be5df266388683c2470d046eb5bd"
SNAPSHOT="80aa9d3fc145a498acbaf0983037c17544de3392"
CAPTURE_PIN={"bytes":2254229,"sha256":"c45af8a989fb3aec3f06a77a1f95b9c88af53198117d73ebca446a8367c14d95"}
NATIVE_PIN={"bytes":61164,"sha256":"cd8dd683592d5a97ba35669592fa7d1d0f8cb688a49c467c3a279a742cd6bc37"}
ROLES_PIN={"bytes":342982,"sha256":"50ff63932f5479181a24ea28fab08e85c80efc085d2da85a122b11a47ffdeeeb"}
AUDIT="hia/platform/final_product_selection_v1/verify.py"
AUDIT_PIN={"bytes":42613,"sha256":"40593fd27a1c9f88c5a394aee45331e9193861a0a9edb8a6ff543949f9f3c82f"}
OWNED=tuple(PREFIX+name for name in ("qualification_common_combined4fa.py","qualify_combined4fa.py",
 "parent_combined4fa.py","source_preservation_combined4fa.py"))
INSTALLER=PREFIX+"install_combined4fa.py"
PARENT_SUPPORT=tuple(PREFIX+stem+str(version)+".py"
 for version in range(1,9)
 for stem in ("qualification_common_inherited_v","qualify_inherited_v","parent_inherited_v",
              "source_preservation_inherited_v","install_inherited_parent_v"))
CRATES=tuple("trillionnium/crates/"+name for name in ("trnm-worker-agent","trnm-worker-task-state-boundary","trnm-types"))
require=historical.require
identity=historical.identity
read=historical.read
relative=historical.relative
blob=historical.blob
_STATE=None
RETAINED_PINS = {
    "hia/platform/worker_profiles_current_v1/install_current_parent_v2.py": {
        "bytes": 15177, "sha256": "a80b2ac028a6c8a488e33ed9609392513e9456140bfda9e6253edbba2a4206cf"},
    "hia/platform/worker_profiles_current_v1/parent_remote_v16.py": {
        "bytes": 13556, "sha256": "25191e8d40c581e9f054f9e57e6c49b50f1e638343f2b9a346042bb5e9341d50"},
    "hia/platform/worker_shell_program_v1/source_preservation.py": {
        "bytes": 17697, "sha256": "d951009d35509b15de7a12428f3da8778d1f25b35086d647c400a789fae00fd2"},
    "hia/platform/worker_shell_program_v1/parent_current.py": {
        "bytes": 15889, "sha256": "8d2d583528c64d3769d174046d9bc6e7b05815de9e63c4825c8ba9c5c4ede0a2"},
    "hia/platform/worker_profiles_current_v1/qualification_common.py": {
        "bytes": 24836, "sha256": "fbcd236f88952627852dd247e2fcfc60790ff5793b2a3814e4b026e9dbbe8a06"},
    "hia/platform/worker_profiles_current_v1/qualify_current_parent_v2.py": {
        "bytes": 12843, "sha256": "9e50592275d75ec6a4ab6094e91a8a68d3b64f4448226a261712913cf5cc10c0"},
}

def pin(reference):
    value=reference.get("identity",reference)
    require(isinstance(value,dict) and type(value.get("bytes")) is int and value["bytes"]>=0
            and isinstance(value.get("sha256"),str) and re.fullmatch("[0-9a-f]{64}",value["sha256"]),
            "Malformed complete source identity")
    return {key:value[key] for key in ("bytes","sha256")}

def external(reference):
    path=Path(reference["path"])
    require(path.is_absolute() and path.resolve(strict=True)==path,
            "External evidence must be canonical")
    raw,mode=read(path.parent,path.name)
    require(identity(raw)==pin(reference),"External complete evidence bytes differ: "+str(path))
    expected_mode=reference.get("physical_mode",reference.get("mode"))
    if expected_mode is not None:
        require(type(expected_mode) is int and mode==expected_mode,"External evidence physical mode differs")
    return raw

def reference(path,sha256):
    path=Path(path)
    require(path.is_absolute() and path.resolve(strict=True)==path and not path.is_relative_to(ROOT),
            "Admission and native report must remain canonical external evidence")
    raw=read(path.parent,path.name)[0]
    require(identity(raw)["sha256"]==sha256,"Runtime evidence SHA differs")
    return {"path":str(path),"identity":identity(raw)}

def configure(path,sha256,pipe_path=None,pipe_sha256=None):
    global _STATE
    admission_ref=reference(path,sha256)
    pipe_ref=None if pipe_path is None else reference(pipe_path,pipe_sha256)
    if _STATE is not None:
        require(_STATE["admission_ref"]==admission_ref and _STATE["pipe_ref"]==pipe_ref,
                "Worker admission was rebound within one process")
        _bound(ROOT)
        return
    admission_raw=external(admission_ref);admission=json.loads(admission_raw)
    require(admission["schema"]=="trnm.fixed4fa.combined-source-admission.v1"
            and admission["status"]=="SOURCE_ADMITTED_NOT_QUALIFIED"
            and admission["worktree"]==str(ROOT)
            and admission["actual_git_parent"]["commit"]==BASE
            and admission["actual_git_parent"]["tree"]==BASE_TREE,
            "Fresh fixed4fa source admission required")
    require(pin(admission["retained_product_baseline"])==CAPTURE_PIN
            and pin(admission["retained_native_baseline"])==NATIVE_PIN
            and pin(admission["parent_roles"])==ROLES_PIN,
            "Actual Git roles and retained Native/product baseline identities differ")
    refs={"source_admission":admission_ref}
    for name in ("initial_source_manifest","parent_roles","retained_native_baseline","retained_product_baseline"):
        refs[name]=admission[name]
    docs={key:json.loads(external(ref)) for key,ref in refs.items()}
    manifest=docs["initial_source_manifest"];roles=docs["parent_roles"]
    cap=docs["retained_product_baseline"];native=docs["retained_native_baseline"]
    require(isinstance(manifest["files"],dict) and manifest["files"]
            and set(manifest["files"])==set(manifest["physical_modes"]),
            "Initial complete source manifest and physical modes differ")
    for name,wanted in manifest["files"].items():
        relative(name);pin(wanted)
        require(type(manifest["physical_modes"][name]) is int
                and 0<=manifest["physical_modes"][name]<=0o7777,"Initial physical mode is invalid")
    generated=admission["expected_generated_metadata_paths"]
    require(isinstance(generated,list) and len(generated)==len(set(generated))
            ,"Explicit generated publication roster differs")
    for name in generated:relative(name)
    worker_generated={common.CURRENT_REL+"/"+profile+suffix
        for profile in common.PROFILES for suffix in ("_source.json","_binding.rs")}
    worker_generated.update(historical.NATIVE+stem+"_"+suffix
        for stem in ("worker_decisions","worker_clock")
        for suffix in ("source.json","binding.rs","selfhost.hex"))
    worker_generated.update("trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain"+suffix
        for suffix in ("_manifest.json","_archive.hex","_binding.rs"))
    require({name for name in generated if any(name.startswith(crate+"/") for crate in CRATES)}
            ==worker_generated,"Exact seventeen Worker generated paths required")
    require(roles["actual_git_parent"]["commit"]==BASE and roles["actual_git_parent"]["tree"]==BASE_TREE
            and roles["actual_git_parent"]["parents"]==[BASE_PREVIOUS]
            and roles["actual_git_parent"]["qualified_by_this_evidence"] is False
            and roles["qualified_ancestor"]["commit"]==ANCESTOR,
            "Actual Git parent was conflated with a qualified ancestor")
    snapshot=roles["retained_source_snapshot"]
    require(snapshot["commit"]==SNAPSHOT and snapshot["parent"]==ANCESTOR
            and snapshot["final_postflight_passed"] is False
            and snapshot["local_publication_completed"] is False
            and snapshot["usable_as_canonical_parent"] is False
            and pin(snapshot["qualified_capture"])==CAPTURE_PIN,
            "Retained failed snapshot cannot be an admitted published parent")
    require(cap["schema"]=="trnm.joint17.qualification-capture.v1" and cap["status"]=="PASS"
            and cap["base"]==ANCESTOR and native["schema"]=="trnm.joint17.serial-phase-execution.v1"
            and native["status"]=="PASS" and native["base"]==ANCESTOR
            and pin(cap["original_reports"]["native_execution"]["original"])==NATIVE_PIN,
            "Retained original Native and captured products disagree")
    for role in ("worker_qualification","worker_source_before","source_manifest"):
        refs["retained_"+role]=cap["original_reports"][role]["original"]
        docs["retained_"+role]=json.loads(external(refs["retained_"+role]))
    refs["retained_native_sequence"]=native["native_sequence"]
    docs["retained_native_sequence"]=json.loads(external(refs["retained_native_sequence"]))
    require(pin(cap["original_reports"]["native_sequence"]["original"])==pin(native["native_sequence"])
            and docs["retained_native_sequence"]["status"]=="PASS",
            "Retained completed Native sequence differs")
    require(isinstance(admission["source_layers"],list) and admission["source_layers"],
            "Complete ordered source inverse references required")
    for index,item in enumerate(admission["source_layers"]):
        require(isinstance(item,dict) and "path" in item,"Source layer inverse reference must be explicit")
        pin(item);external(item)
        refs["source_layer_"+str(index)]=item
    _STATE={"admission_ref":admission_ref,"pipe_ref":pipe_ref,"admission":admission,
            "manifest":manifest,"roles":roles,"cap":cap,"native":native,"refs":refs,"docs":docs,
            "generated":frozenset(generated),"raws":{name:external(ref) for name,ref in refs.items()}}
    _bound(ROOT)
    info,history,actual_roles=projection._context(ROOT)
    require(identity(json.dumps(actual_roles,sort_keys=True).encode())==
            identity(json.dumps(roles,sort_keys=True).encode()),"Production and external parent roles disagree")
    proof=projection.source_history_binding(ROOT)
    require(proof["schema"]=="trnm.fixed4fa.source-history-binding.v1"
            and proof["source_only"] is True and proof["fresh_qualification_claimed"] is False,
            "Production source history was represented as current qualification")
    _STATE.update(history=history,source_history=proof)
    if pipe_ref is not None:
        require(json.loads(external(pipe_ref))["status"]=="PASS","Fresh Pipe static report is incomplete")
        _STATE["pipe_raw"]=external(pipe_ref)
    required_sources()

def _bound(root):
    require(_STATE is not None,"Explicit runtime source admission required")
    root=Path(root)
    require(root==ROOT and root.is_absolute() and root.resolve(strict=True)==root
            and Path(projection.__file__).resolve()==root/NODE_PREFIX/"combined4fa_projection.py"
            and Path(historical.__file__).resolve()==root/"hia/platform/worker_shell_program_v1/source_preservation.py",
            "Combined Worker reader belongs to another checkout")
    for key,ref in _STATE["refs"].items():
        require(external(ref)==_STATE["raws"][key],"Admitted retained evidence changed: "+key)
    for name,wanted in RETAINED_PINS.items():
        require(identity(read(root,name)[0])==wanted,"Retained original Worker helper differs: "+name)
    for name in (*OWNED,INSTALLER,projection.CURRENT_PROJECTION,projection.CONTRACT,
                 projection.HISTORY_READER,AUDIT):
        require(name in _STATE["manifest"]["files"],"Executed support is absent from current admission: "+name)
        raw,mode=read(root,name)
        require(identity(raw)==_STATE["manifest"]["files"][name]
                and mode==_STATE["manifest"]["physical_modes"][name],
                "Executed source or physical mode differs from admission: "+name)
    require(identity(read(root,AUDIT)[0])==AUDIT_PIN,"Final product selection verifier differs")
    return _STATE["admission"],_STATE["raws"]["source_admission"]

def fresh_native_refs():
    _bound(ROOT)
    require(_STATE["pipe_ref"] is not None,"Fresh borrowed Pipe static result required")
    require(external(_STATE["pipe_ref"])==_STATE["pipe_raw"],"Fresh Pipe report changed")
    return {"schema":"trnm.final-product-selection.native-inputs.v1","component":"worker_pipe",
            "static_result":_STATE["pipe_ref"],"source_admission":_STATE["admission_ref"]}

def required_sources():
    _bound(ROOT)
    names=set(historical.required_sources())|set(OWNED)|{INSTALLER,AUDIT}|set(RETAINED_PINS)|set(PARENT_SUPPORT)
    names.update((projection.CURRENT_PROJECTION,projection.CONTRACT,projection.HISTORY_READER,projection.ROLES))
    names.update(_STATE["docs"]["retained_worker_source_before"])
    history=_STATE.get("history")
    if history is not None:
        names.add(_STATE["source_history"]["history"]["history"]["path"])
        names.update(_STATE["source_history"]["history"]["sources"])
    names.update(name for name in _STATE["manifest"]["files"]
                 if name.startswith("hia/platform/worker_pipe_borrowed_v1/")
                 or name=="hia/tests/rust_worker_pipe_borrowed_step.rs")
    require(names<=set(_STATE["manifest"]["files"]),"Complete original Worker source input disappeared")
    for name in names:
        relative(name)
        if name in _STATE["generated"]:continue
        raw,mode=read(ROOT,name)
        require(identity(raw)==_STATE["manifest"]["files"][name]
                and mode==_STATE["manifest"]["physical_modes"][name],
                "Admitted Worker qualification input changed: "+name)
    return tuple(sorted(names))

def retained_source(name):
    relative(name)
    row=_STATE["cap"]["sources"][name]
    raw,mode=read(Path(_STATE["cap"]["captured_source_root"]),name)
    require(identity(raw)=={key:row[key] for key in ("bytes","sha256")}
            and blob(raw)==row["blob"] and mode==row["posix_mode"]
            and ("100755" if mode&0o111 else "100644")==row["mode"],
            "Immutable retained source bytes or modes differ: "+name)
    return raw,mode

def recover_retained(history,name):
    raw,frame=history.actual(name)
    mode=stat.S_IMODE(frame[2])
    if name in _STATE["cap"]["sources"]:
        recovered,old_mode=history.at(name,"retained_joint17",raw=raw)
        expected,expected_mode=retained_source(name)
        require(recovered==expected and old_mode==expected_mode,
                "Complete inverse does not recover retained Joint17 source: "+name)
        return {"current":identity(raw),"current_mode":mode,"retained":identity(recovered),
                "retained_mode":old_mode,"added_after_retained_joint17":False}
    # New files have a genuine absence before their complete creation edit.
    # History.at deliberately refuses absence, so use its same exact splice primitive.
    splice=history.at.__func__.__globals__["splice"]
    value=raw;value_mode=mode;changed=False
    for layer in reversed(history.sequence):
        row=layer["changes"].get(name)
        if row is None:continue
        changed=True
        if row["after"] is not None:
            require(value is not None and identity(value)==row["after"]["identity"]
                    and value_mode==row["after"]["mode"],"New-source inverse endpoint differs")
        else:require(value is None,"Deleted-source inverse endpoint differs")
        before=splice(value,row,"inverse")
        require(splice(before,row,"forward")==value,"Complete new-source inverse did not round-trip")
        value=before;value_mode=None if row["before"] is None else row["before"]["mode"]
    require(changed and value is None and value_mode is None,
            "New source lacks an exact creation-to-absence inverse: "+name)
    return {"current":identity(raw),"current_mode":mode,"retained":None,
            "retained_mode":None,"added_after_retained_joint17":True}

def evidence(root,*,require_generated=False):
    policy,_=_bound(root);history=_STATE["history"];manifest=_STATE["manifest"]
    inventory=crate_inventory(root)
    expected={name for name in manifest["files"] if any(name.startswith(crate+"/") for crate in CRATES)}
    declared_new={name for name in _STATE["generated"] if any(name.startswith(crate+"/") for crate in CRATES)}-expected
    require(expected<=set(inventory) and set(inventory)<=expected|declared_new,
            "Worker three-crate current file roster differs from admission")
    if require_generated:
        require(expected|declared_new==set(inventory),"Fresh Worker generated publication is missing")
    recovered={};generated={}
    names=set(_STATE["docs"]["retained_worker_source_before"])|set(inventory)|set(PARENT_SUPPORT)
    require(set(_STATE["cap"]["sources"])>=set(_STATE["docs"]["retained_worker_source_before"]),
            "Retained Worker input is outside immutable capture")
    for name in sorted(names):
        if name in _STATE["generated"]:
            raw,mode=read(root,name)
            require(mode==manifest["physical_modes"].get(name,0o644),"Generated publication physical mode changed")
            generated[name]={"initial":manifest["files"].get(name),"mode":mode,
                             "current_generated_bytes_qualified_by_this_proof":False}
            continue
        recovered[name]=recover_retained(history,name)
        require(recovered[name]["current"]==manifest["files"][name]
                and recovered[name]["current_mode"]==manifest["physical_modes"][name],
                "Current inverse endpoint differs from initial admission")
    require(len(PARENT_SUPPORT)==40 and len(set(PARENT_SUPPORT))==40,
            "All eight retained source-only Worker helper groups required")
    journal=historical.retained_journal_binding(root)
    require(journal==_STATE["docs"]["retained_worker_qualification"]["original_source_binding"]["retained_journal_source_binding"],
            "Exact journal source and seven-case provenance differs")
    shell={}
    for name in (historical.MAIN,historical.LIB):
        retained_raw,retained_mode=retained_source(name)
        value=historical.original.recover_source(root,name,retained_raw)
        expected=_STATE["docs"]["retained_worker_qualification"]["original_source_binding"]["complete_main_and_library_inverses"][name]
        require(identity(retained_raw)==expected["actual"] and identity(value)==expected["parent"]
                and blob(value)==expected["parent_blob"],"Original complete shell inverse changed")
        shell[name]={"retained":identity(retained_raw),"original_parent":identity(value),"mode":retained_mode}
    require(identity(read(root,historical.BRIDGE)[0])==historical.BRIDGE_PIN,"Typed shell bridge changed")
    contract=historical.original.contract(root);tests=contract["original_tests"]
    require(identity(read(root,tests["path"])[0])=={key:tests[key] for key in ("bytes","sha256")},
            "Complete original shell parser tests changed")
    history.check()
    require(crate_inventory(root)==inventory,"Current Worker input interval changed")
    _bound(root)
    return {"schema":"trnm.fixed4fa.worker-source-history.v1","source_admission":_STATE["admission_ref"],
            "parent_roles":policy["parent_roles"],"actual_git_parent":policy["actual_git_parent"],
            "retained_native_baseline":policy["retained_native_baseline"],
            "retained_product_baseline":policy["retained_product_baseline"],
            "source_history":_STATE["source_history"],"complete_source_inverses":recovered,
            "source_bound_generated_publications":generated,"retained_shell_inverses":shell,
            "retained_journal_source_binding":journal,"retained_source_only_support":40,
            "source_only_layers_claimed_as_published_parents":False,"fresh_qualification_claimed":False}

def crate_inventory(root):
    root = Path(root)
    result = {}
    for crate in CRATES:
        directory = root / crate
        require(directory.is_dir() and directory.resolve() == directory, "Worker crate root is linked")
        for path in directory.rglob("*"):
            if "__pycache__" in path.parts:
                continue
            require(not path.is_symlink(), "Worker crate contains a linked path")
            if path.is_file():
                name = path.relative_to(root).as_posix()
                raw, mode = read(root, name)
                result[name] = {"identity": identity(raw), "mode": mode}
            else:
                require(path.is_dir(), "Worker crate contains a special file")
    return result

def parent_files(sources, prefix):
    return {name: row for name, row in sources.items() if name.startswith(prefix + "/")}


def git(root,args,input_bytes=None):
    env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_LAZY_FETCH="1",
             GIT_NO_REPLACE_OBJECTS="1",GIT_TERMINAL_PROMPT="0")
    observed=subprocess.run(["git","--no-optional-locks","-c","gc.auto=0",
        "-c","maintenance.auto=false","-C",str(root),*args],input=input_bytes,
        capture_output=True,env=env,timeout=180)
    require(observed.returncode==0,"Read-only actual Git check failed: "+observed.stderr.decode(errors="replace"))
    return observed.stdout

def actual_git(root):
    _bound(root)
    roles=_STATE["roles"]["actual_git_parent"]
    require(git(root,["rev-parse","HEAD"]).decode().strip()==BASE,"Actual fixed Git parent HEAD differs")
    raw=git(root,["cat-file","commit",BASE])
    require(raw==external(roles["raw_commit"]),"Actual complete Git commit differs from role evidence")
    headers=raw.split(b"\n\n",1)[0].splitlines()
    require([row[5:].decode() for row in headers if row.startswith(b"tree ")]==[BASE_TREE]
            and [row[7:].decode() for row in headers if row.startswith(b"parent ")]==[BASE_PREVIOUS],
            "Actual Git tree or sole parent differs")
    require(git(root,["cat-file","tree",BASE_TREE])==external(roles["root_tree"]),
            "Actual Git root tree differs")
    raw_tree=git(root,["ls-tree","-r","-z",BASE])
    require(raw_tree==external(roles["complete_tree"]),"Actual complete Git tree roster differs")
    entries=historical.tree_entries(raw_tree)
    require(len(entries)==roles["complete_tree_entries"]==55482,"Actual Git tree count differs")
    require(git(root,["rev-parse","HEAD"]).decode().strip()==BASE,"Actual parent Git interval changed")
    return entries

def git_source(root,name,entries):
    relative(name);row=entries[name]
    require(row["mode"] in ("100644","100755"),"Actual Git source mode is unsupported")
    raw=git(root,["cat-file","blob",row["blob"]])
    require(blob(raw)==row["blob"],"Actual Git blob bytes differ")
    return raw,row

def native_preservation(root,current,entries):
    report=_STATE["docs"]["retained_worker_qualification"]
    publications={}
    for kind,stem,count,field,archive_name in (
        ("decisions","worker_decisions",31,"decisions_inputs","libtrnm_worker_decisions_hia.a"),
        ("clock","worker_clock",2,"clock_inputs","libtrnm_worker_clock_hia.a")):
        names={suffix:historical.NATIVE+stem+"_"+suffix for suffix in ("source.json","binding.rs","selfhost.hex")}
        retained={suffix:retained_source(name)[0] for suffix,name in names.items()}
        old_manifest=json.loads(retained["source.json"])
        now={suffix:read(root,name)[0] for suffix,name in names.items()}
        new_manifest=json.loads(now["source.json"])
        old_archive=historical.decode_hex(retained["selfhost.hex"])
        new_archive=historical.decode_hex(now["selfhost.hex"])
        require(old_archive==new_archive and identity(old_archive)==old_manifest["archive"]
                ==new_manifest["archive"]==report[field][archive_name],
                "Retained complete native archive bytes differ")
        members=current.archive_members(old_archive)
        require(len(members)==count and list(members)==[row["object_name"] for row in old_manifest["objects"]]
                and new_manifest["objects"]==old_manifest["objects"],
                "Retained native member metadata differs")
        for row in old_manifest["objects"]:
            require(identity(members[row["object_name"]])==row["object"]==report[field][row["object_name"]],
                    "Complete retained native object differs")
        for name,wanted in old_manifest["sources"].items():
            require(name in _STATE["cap"]["sources"]
                    and wanted=={key:_STATE["cap"]["sources"][name][key] for key in ("bytes","sha256")},
                    "Retained native source is outside its qualified capture")
        for suffix,name in names.items():
            require(report[field][stem+"_"+suffix]==identity(retained[suffix]),
                    "Retained original native report publication identity differs")
            require(name in _STATE["generated"],"Native metadata is absent from explicit generated roster")
        producer=current.decisions.native if kind=="decisions" else current.decisions.clock_native
        require(new_manifest["sources"]==producer.source_map(),"Fresh native source-bound manifest differs")
        actual_hex,_=git_source(root,names["selfhost.hex"],entries)
        actual_manifest_raw,_=git_source(root,names["source.json"],entries)
        actual_manifest=json.loads(actual_manifest_raw)
        actual_archive=historical.decode_hex(actual_hex);actual_members=current.archive_members(actual_archive)
        require(identity(actual_archive)==actual_manifest["archive"],"Actual Git native archive identity differs")
        if kind=="decisions":
            inverse=historical.original.contract(root)
            expected=[list(row) for row in producer.ENTRIES]
            require([[row[key] for key in ("role","source","symbol")] for row in new_manifest["objects"]]
                    ==expected==inverse["candidate_entries"]
                    and [[row[key] for key in ("role","source","symbol")] for row in actual_manifest["objects"]]
                    ==inverse["original_entries"]==expected[:-1],
                    "Actual thirty and fresh thirty-one decision role rosters differ")
            require(len(actual_members)==30 and len(members)==31
                    and list(members)==[*actual_members,"shell_program.o"]
                    and all(members[name]==body for name,body in actual_members.items())
                    and new_manifest["objects"][:-1]==actual_manifest["objects"],
                    "Actual thirty complete decision members were not preserved")
            require(producer.TEST_ONLY_POLICY==historical.TEST_ONLY_POLICY
                    and len(producer.required_symbols("ordinary"))==30
                    and len(producer.required_symbols("unit-test"))==31
                    and identity(members["shell_program.o"])==historical.OBJECT_PIN
                    and new_manifest["objects"][-1]["code"]==historical.TEXT_PIN
                    and new_manifest["objects"][-1]["imports"]==[],
                    "Shell object, complete text, imports or test-only role differs")
        else:
            require(len(actual_members)==2 and actual_archive==new_archive
                    and actual_manifest["objects"]==new_manifest["objects"],
                    "Actual Git clock complete objects changed")
        publications[kind]={"actual_git_parent_archive":identity(actual_archive),
            "actual_git_parent_members":len(actual_members),"retained_qualified_archive":identity(old_archive),
            "fresh_archive":identity(new_archive),"fresh_members":count,"all_actual_parent_objects_preserved":True,
            "all_retained_qualified_objects_preserved":True,"fresh_source_map_exact":True}
    fixed={}
    for profile in common.PROFILES:
        common.verify_generated(profile,root/common.CURRENT_REL)
        for filename in common.PUBLICATION[profile]:
            if not filename.endswith(("_selfhost.hex","_sections.ld")):continue
            name=common.CURRENT_REL+"/"+filename
            actual,row=git_source(root,name,entries)
            retained,retained_mode=retained_source(name);now,mode=read(root,name)
            require(actual==retained==now and mode==retained_mode
                    and ("100755" if mode&0o111 else "100644")==row["mode"],
                    "Original four-profile archive or linker layout changed")
            fixed[name]={"identity":identity(actual),"git_blob":row["blob"],"mode":mode}
    return {"publications":publications,"four_current_archive_and_linker_files":fixed}

def source_preservation(commands,base,current):
    root=Path(current.ROOT);require(base==BASE,"Fresh Worker actual Git parent differs")
    before=crate_inventory(root);proof=evidence(root,require_generated=True);entries=actual_git(root)
    native=native_preservation(root,current,entries)
    for profile in common.PROFILES:
        old=read(root,historical.BOUNDARY+"/"+profile+"_build.rs")[0]
        new=read(root,historical.BOUNDARY+"/"+profile+"_current_build.rs")[0]
        require(current.restore_adapter(new,profile)==old,"Complete retained current adapter inverse differs")
        require(read(root,historical.BOUNDARY+"/build.rs")[0].count(
            ('#[path = "'+profile+'_current_build.rs"]\n').encode())==1,
            "Original current build redirection changed")
    for name,row in proof["complete_source_inverses"].items():
        if name in _STATE["cap"]["sources"] and ("/tests/" in name or name.endswith(("_tests.rs","/tests.rs"))):
            require(row["current"]==row["retained"],"Complete original test source changed")
    require(crate_inventory(root)==before,"Worker source interval changed during preservation")
    _STATE["history"].check();_bound(root)
    result={"schema":"trnm.fixed4fa.worker-source-preservation.v1","status":"PASS","parent":BASE,
        "actual_git_parent":_STATE["admission"]["actual_git_parent"],
        "qualified_ancestor":ANCESTOR,"retained_snapshot":SNAPSHOT,
        "actual_git_parent_decision_members":30,"decisions_member_count":31,
        "ordinary_required_symbols":30,"unit_required_symbols":31,"separate_clock_members":2,
        "prior_thirty_complete_members_unchanged":True,"retained_thirty_one_complete_members_unchanged":True,
        "all_three_worker_crate_files_bound":len(before),"all_original_test_bytes_unchanged":True,
        "four_complete_adapter_inverses":True,"source_history_binding":proof,"native_preservation":native,
        "retained_journal_source_binding":proof["retained_journal_source_binding"],
        "journal_repair_tests_inherited_from_parent":list(historical.journal.ADDED_TESTS),
        "inherited_cases_added_again":False,"journal_modified_in_this_cohort":False,
        "ordinary_consumer_code_modified":True,"ordinary_change_scope":"retained shell plus borrowed Pipe source delta",
        "functional_equivalence_claim":False,"source_only_layers_claimed_as_published_parents":False,
        "snapshot_final_postflight_passed":False,"retained_product_used_as_current_qualification":False,
        "retained_source_only_support":{name:identity(read(root,name)[0]) for name in PARENT_SUPPORT},
        "new_qualification_support":{name:identity(read(root,name)[0]) for name in OWNED},
        "new_installation_support":{INSTALLER:identity(read(root,INSTALLER)[0])},
        "native_entries_executed_by_this_check":False,"full_worker_qualified_by_this_check":False}
    current.save(commands.output/"original-source-binding.json",result)
    return result
