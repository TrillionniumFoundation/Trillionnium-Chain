"""Second actual-parent successor for source-only dual publication.
The original dual publisher and v1 producer, receipts and output identities remain immutable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v1 import rebind as predecessor

ROOT = Path(__file__).absolute().parents[3]
SELF = "hia/platform/node_initialization_successor_v2/rebind.py"
PARENT = "7854f0dbd84a5686aee80c04cf535d1bccc64949"
TREE = "7a25ab4e7a8b6abed1d656e895089013eee3da32"
SCHEMA = "trnm.node-initialization.successor-rebind.v2"
REVIEW_SCHEMA = "trnm.node-initialization.successor-review.v2"
REGISTRY = "config/hia-migration-additions-v2.json"
PQ = "config/pon/pq-cross-branch-corpus-v1.json"
PLAN = "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
PQ_TRANSITION = "current_source_transition_20261224_v2"
PRIOR_REPORT = "hia/qualification/node-init-successor-rebind-20261224-dot/report.json"
PRIOR_REVIEW = "hia/qualification/node-init-successor-rebind-20261224-dot/review.json"
PRIOR_MAP_SHA = "488d3f8fbc811602580504295596fc6c09bad7bab733a27315807aa26664a0e4"
PRIOR_COUNT = 2485
NON_MACHINE_PREFIXES = ("config/", "hia/tools/", "hia/tests/", "scripts/ci/", ".github/workflows/")
FROZEN_TOOLING = {"config/hia-migration-v1.json", "hia/tools/toolchain.py"}
BASE = {'node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'node_init_io_selfhost.manifest.json': (3255437, '32794469b5bdf75a59f3d2b9f446ca43dbdb45447fbce8438a3f975939d371d7', '488a0528b82147d8f31bdc136420acd74e85c242'), 'node_init_io_binding.rs': (457557, '58e6b2c5588f6f481a8fa57ef2e51e7d761a9403fb71413653db9b4004119899', 'cade568d25263c54009e1ecafb4edcf78ac1d2f7'), 'node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'node_directory_sync_selfhost.manifest.json': (476005, 'f3b9d3dbfeff0f556906f56e974d7ee1ecd16b9d7300fc8843f25b2b04e739dd', '66ad45bd18c8c335f17a04a9ff21434d532a7f20'), 'node_directory_sync_binding.rs': (457476, 'a4f22e7328ac7b21310ca3d2b787ce40b452afafad8dcbdd381a84b30f3e60dd', 'e451f93a22879b52703e906e71e2658a94acdc13')}
V1_ARCHIVE = {'hia/platform/node_initialization_successor_v1/rebind.py': (20135, '9df093fb6489758f06c7f3175a6589ad82019a1beaa861fafbcec717f9b5c60e', '6ae3d0c23a9d6905450403d9236dbfe0cc3f47aa'), 'hia/platform/node_initialization_successor_v1/README.md': (4174, 'd56d8501dad274f3a53c12659f74ab4666d6aa79dc42bf99ddca283c09271efe', '38f141f60edd19bfb886e874bbf7e92a8d2c3a42'), 'hia/tests/test_node_initialization_successor_rebind.py': (3459, 'cd66b5080481dd2d1fdf5e6a6900cb28c3000565a4e4b601f20918d587d16a8d', 'db7a73d5b119b60582910abcf1f1b2e15e446be0'), 'hia/qualification/node-init-successor-rebind-20261224-dot/report.json': (16390, 'a3e60863afc01ac2ac3ecfd2b16696904b607a37fac1bb897488b1d812298829', '9cb21404793bc932f59bbb7284741500096c31ec'), 'hia/qualification/node-init-successor-rebind-20261224-dot/review.json': (5333, 'd27ce51fda53a876a298165f0eb83e11d4ad42ef0016ae9b6af921016ccfcec4', '4ab09dd2e6b90b54197f72d3808355fa4c5bbb36')}

def safe_name(name):
    return (type(name) is str and name and not any(c in name for c in "\r\n\0\\")
            and not Path(name).is_absolute() and Path(name).as_posix() == name
            and all(p not in (".", "..", "") for p in name.split("/")))

def reviewed_non_machine(name):
    return (safe_name(name) and name not in FROZEN_TOOLING and name not in V1_ARCHIVE
            and (name.startswith(NON_MACHINE_PREFIXES)
                 or name in (PLAN, "scripts/w1_lifetime_current_observation.py")))

def reviewed_added(name):
    return (safe_name(name) and name not in prior.GENERATED and name not in V1_ARCHIVE
            and not name.startswith(("hia/platform/node_initialization_current_v1/",
                                     "hia/platform/node_initialization_successor_v1/",
                                     "hia/qualification/node-init-successor-rebind-",
                                     "hia/platform/node_init_", "hia/platform/node_directory_sync_v1/"))
            and (name.startswith("hia/") or reviewed_non_machine(name)))
require, identity = prior.require, prior.identity


def git(root, *args):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    r = subprocess.run(["git", "--no-replace-objects", "-c", "gc.auto=0", *args], cwd=root, env=env,
                       capture_output=True, timeout=120)
    require(r.returncode == 0 and not r.stderr, "Git verification failed: " + str(args[:2]))
    return r.stdout


def parent(root):
    require(git(root, "rev-parse", "--verify", "HEAD") == (PARENT+"\n").encode(),
            "actual parent HEAD differs")
    require(git(root, "rev-parse", "HEAD^{tree}") == (TREE+"\n").encode(),
            "actual parent tree differs")
    return {"commit": PARENT, "tree": TREE}


def base_publications(root):
    captured = prior._capture(root, prior.GENERATED)
    for name, (size, sha, blob) in BASE.items():
        path = prior.NATIVE+name
        raw, frame = captured[path]
        require(identity(raw) == {"bytes": size, "sha256": sha}, "prior six-file identity differs: "+path)
        require(stat.S_IMODE(frame[2]) & 0o111 == 0, "prior publication executable")
        require(git(root, "ls-tree", PARENT, "--", path) ==
                ("100644 blob "+blob+"\t"+path+"\n").encode(), "prior Git blob differs")
        require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==blob,
                "prior publication Git content differs")
    return captured


def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def tree_index(root):
    result = {}
    for entry in git(root, "ls-tree", "-r", "-z", PARENT).split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        name = name.decode("utf-8")
        require(name not in result, "ambiguous prior Git tree")
        result[name] = (mode, kind, blob)
    return result


def git_source(tree, name, captured):
    raw, frame = captured
    mode, kind, blob = tree.get(name, (None, None, None))
    require(kind == "blob" and mode in ("100644", "100755")
            and git_blob(raw) == blob, "prior Git source identity differs: "+name)
    require((stat.S_IMODE(frame[2]) & 0o111 != 0) == (mode == "100755"),
            "prior Git source mode differs: "+name)


def archival_v1(root):
    cap = prior._capture(root, V1_ARCHIVE)
    tree = tree_index(root)
    for name,(size,sha,blob) in V1_ARCHIVE.items():
        require(identity(cap[name][0])=={"bytes":size,"sha256":sha}
                and git_blob(cap[name][0])==blob, "historical v1 record differs: "+name)
        git_source(tree,name,cap[name])
    return cap


def validate_history(root, base):
    """Verify actual v1 output bytes plus the retained source/receipt evidence."""
    archive = archival_v1(root)
    report = prior._json(archive[PRIOR_REPORT][0], "v1 report")
    reviewed = prior._json(archive[PRIOR_REVIEW][0], "v1 review")
    require(report["schema"] == "trnm.node-initialization.successor-rebind-observation.v1"
            and report["status"] == "INSTALLED_NOT_EXECUTED"
            and report["actual_parent"] == {"commit": predecessor.PARENT,"tree": predecessor.TREE}
            and reviewed["base_commit"] == predecessor.PARENT
            and reviewed["schema"] == predecessor.REVIEW_SCHEMA
            and report["reviewed_delta"] == reviewed
            and report["review_sha256"] == identity(archive[PRIOR_REVIEW][0])["sha256"]
            and report["actual_source_count"] == PRIOR_COUNT and report["prior_source_count"] == 2466
            and report["machine_archives_identical"] is True
            and report["both_actual_bindings_equal"] is True
            and report["actual_installed_readback_verified"] is True
            and report["review_archive"]["compiler_input"] is False,
            "v1 recorded scope differs")
    false_fields = ("cargo_executed","node_executed","native_entry_executed","whole_node_qualified",
                    "production_activation","retirement_accepted","whole_chain_native",
                    "historical_bytes_are_compilation_sources")
    require(all(report[k] is False for k in false_fields), "v1 report overclaims")
    require(report["publication"] == {name:identity(base[prior.NATIVE+name][0]) for name in BASE},
            "v1 report output identity differs")
    init_raw = base[prior.NATIVE+prior.INIT_NAMES[1]][0]
    directory_raw = base[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init = prior._json(init_raw,"v1 initialization manifest")
    directory_manifest = prior._json(directory_raw,"v1 directory manifest")
    source_map = prior._source_map(directory_manifest["sources"])
    map_sha = hashlib.sha256(json.dumps(source_map,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    require(len(source_map)==PRIOR_COUNT and init["caller_sources"]==source_map
            and map_sha==PRIOR_MAP_SHA==report["candidate_source_map_sha256"],
            "v1 source map differs")
    names = tuple(sorted(source_map))
    capture = prior._capture(root,names)
    tree = tree_index(root)
    require({name:identity(row[0]) for name,row in capture.items()}==source_map,
            "prior actual source bytes differ")
    for name,row in capture.items():
        git_source(tree,name,row)
    _, historical, elf, directory = prior._modules(root)
    historical.validate_static_manifest(init,source_map,names)
    init_hex = base[prior.NATIVE+prior.INIT_NAMES[0]][0]
    raw_archive,members=elf.validate_archive(init_hex,init)
    require(historical.validate_archive(raw_archive,init_hex)==members and len(members)==9,
            "v1 initialization machine archive differs")
    dhex=base[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0]
    da,dm=directory.validate_directory_archive(dhex,directory_manifest)
    require(len(dm)==2 and report["archive"]=={"directory":identity(da),"initialization":identity(raw_archive)},
            "v1 directory or initialization recorded machine identity differs")
    expected_init=historical.render_binding(init_raw,source_map).replace(
        b"// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.",
        ("// Generated by "+predecessor.SELF+".").encode(),1)
    expected_dir=prior.render_directory_binding(directory_raw,source_map,directory).replace(
        b"// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",
        ("// Generated by "+predecessor.SELF+".").encode(),1)
    require(expected_init==base[prior.NATIVE+prior.INIT_NAMES[2]][0]
            and expected_dir==base[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],
            "v1 generated source bindings differ")
    require(prior._capture(root,names)==capture and archival_v1(root)==archive,
            "v1 proof interval changed")
    return {"sources":source_map,"source_modes":{name:stat.S_IMODE(row[1][2]) for name,row in capture.items()},
            "source_capture":capture,"archive_capture":archive,"tree":tree,"map_sha256":map_sha}


def validate_registry(old_raw,new_raw):
    predecessor.validate_registry(old_raw,new_raw)


def full_identity(raw):
    return {**identity(raw),"git_blob":git_blob(raw)}


def validate_pq(old_raw,new_raw,review,raw_sources):
    old=prior._json(old_raw,"prior PQ corpus")
    new=prior._json(new_raw,"current PQ corpus")
    require(PQ_TRANSITION not in old and set(new)==set(old)|{PQ_TRANSITION}
            and all(new[k]==old[k] for k in old if k!="pinned_blobs"),
            "PQ historical authorities changed")
    before,after=old["pinned_blobs"],new["pinned_blobs"]
    require(set(before)==set(after) and len(before)==3756,
            "PQ pin roster changed")
    changed={p for p in before if before[p]!=after[p]}
    expected=set(before)&set(review["modified"])
    require(changed==expected and changed, "PQ current pin transition roster differs")
    rec=new[PQ_TRANSITION]
    require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v1"
            and rec["previous_source_commit"]==PARENT
            and rec["previous_corpus"]==full_identity(old_raw)
            and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)
            and rec["required_path_count"]==len(old["required_paths"])
            and set(rec["current_pinned_blob_changes"])==changed
            and all(rec[k] is False for k in ("prior_source_records_are_current_acceptance",
                "cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
            "PQ current transition record differs")
    for name in changed:
        row=rec["current_pinned_blob_changes"][name]
        require(set(row)=={"previous","current"} and row["previous"]=={
                **review["modified"][name]["before"],"git_blob":before[name]}
                and row["current"]==full_identity(raw_sources[name][0])
                and row["current"]["git_blob"]==after[name],
                "PQ reviewed current identity differs: "+name)

def review_contract(path, expected):
    path = Path(path).absolute()
    cap = prior._capture(path.parent,(path.name,))[path.name]
    require(identity(cap[0])["sha256"]==expected,"reviewed delta hash differs")
    review=prior._json(cap[0],"reviewed delta")
    require(set(review)=={"schema","base_commit","modified","added"}
            and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==PARENT,
            "reviewed delta scope differs")
    modified,added=review["modified"],review["added"]
    require(isinstance(modified,dict) and isinstance(added,dict)
            and all(reviewed_non_machine(n) for n in modified)
            and {REGISTRY,PQ,PLAN}<=set(modified)
            and SELF in added and not set(modified).intersection(added)
            and all(reviewed_added(n) for n in added),"reviewed modified/added roster differs")
    for name,row in modified.items():
        require(set(row)=={"before","after"} and row["before"]!=row["after"],
                "modified transition shape differs")
        prior._source_map({name:row["before"]});prior._source_map({name:row["after"]})
    prior._source_map(added)
    return review,cap


def candidate_delta(root, review):
    # Explicit Git changes outside the reviewed source roster are refused.
    tracked=set(filter(None,git(root,"diff","--name-only","--no-renames","-z","HEAD").decode().split("\0")))
    untracked=set(filter(None,git(root,"ls-files","--others","--exclude-standard","-z").decode().split("\0")))
    require(tracked|untracked==set(review["modified"])|set(review["added"]),
            "actual Git candidate includes unreviewed or missing delta")


def actual_sources(root, history, old_binding, review):
    old_map=old_binding["sources"]
    old_modes=old_binding["source_modes"]
    projection,_,_,_=prior._modules(root)
    contract,_=projection._contract(root)
    census=projection._module(root,projection.CENSUS,
                 projection._read(root,projection.CENSUS,projection.SOURCE_PINS[projection.CENSUS])[0])
    names=census.caller_sources(root,contract["required_callers"],
                  bound_inputs=set(old_map)|set(review["added"])|set(review["modified"]))
    expected_names=set(old_map)|set(review["added"])|set(review["modified"])
    require(set(names)==expected_names and not set(review["added"]).intersection(old_map),
            "actual full successor caller census differs")
    candidate_delta(root,review)
    capture=prior._capture(root,names)
    actual={name:identity(row[0]) for name,row in capture.items()}
    expected=dict(old_map)
    tree=old_binding["tree"]
    for name,row in review["modified"].items():
        mode,kind,blob=tree.get(name,(None,None,None))
        require(kind=="blob" and mode in ("100644","100755"),"reviewed prior Git path differs")
        # Every predecessor byte comes from exact Git parent or the already
        # verified historical source capture, never from the candidate.
        old=old_binding["source_capture"].get(name)
        old_raw=old[0] if old else git(history,"show",PARENT+":"+name)
        require(identity(old_raw)==row["before"] and git_blob(old_raw)==blob,
                "reviewed before identity differs: "+name)
        if name in old_map:
            require(old_map[name]==row["before"],"reviewed bound before identity differs")
        require((stat.S_IMODE(capture[name][1][2]) & 0o111 !=0)==(mode=="100755"),
                "reviewed modified executable mode differs")
        expected[name]=row["after"]
    expected.update(review["added"])
    require(actual==expected,"actual source map contains unreviewed drift")
    require(all(stat.S_IMODE(capture[n][1][2])==old_modes[n] for n in old_map)
            and all(stat.S_IMODE(capture[n][1][2]) in (0o600,0o644) for n in review["added"]),
            "actual source mode differs")
    require(all(n not in tree for n in review["added"]),"added reviewed path already exists at actual parent")
    validate_registry(prior.read_regular(history,REGISTRY),capture[REGISTRY][0])
    validate_pq(prior.read_regular(history,PQ),capture[PQ][0],review,capture)
    require(capture[PLAN][0].startswith(prior.read_regular(history,PLAN)),
            "development plan did not append to the exact parent")
    require(prior._capture(root,names)==capture,"actual source interval changed")
    return names,actual,capture


def validate_builds(root,init_dir,directory_dir,source_map,callers,baseline):
    # The historical validator is unchanged and evaluates fresh actual builder
    # members/receipts, compares exact machine-code bytes to v1 baseline.
    files,inputs=predecessor.validate_builds(root,init_dir,directory_dir,source_map,callers,baseline)
    for name in (prior.INIT_NAMES[2],prior.DIRECTORY_NAMES[2]):
        old=(" // Generated by "+predecessor.SELF+".").lstrip().encode()
        new=(" // Generated by "+SELF+".").lstrip().encode()
        require(files[name].count(old)==1,"v1 renderer provenance differs")
        files[name]=files[name].replace(old,new,1)
    return files,inputs


def prepare(root, history, output, compiler, review_path, review_sha, install=False):
    root, history = map(prior.root_path,(root,history))
    require(root!=history and root not in history.parents and history not in root.parents,
            "actual and frozen historical checkouts must be distinct")
    output=Path(output).absolute(); compiler=Path(compiler).absolute()
    review_path=Path(review_path).absolute()
    require(not output.exists() and not output.is_symlink()
            and all(output!=p and p not in output.parents and output not in p.parents for p in (root,history)),
            "fresh disjoint output required")
    prior.root_path(output.parent)
    require(all(p not in review_path.parents for p in (root,history)), "external reviewed contract required")
    parent(root); parent(history)
    history_base=base_publications(history); candidate_base=base_publications(root)
    review, review_cap=review_contract(review_path,review_sha)
    old_binding=validate_history(history,history_base)
    old_map=old_binding["sources"]
    require({n:identity(v[0]) for n,v in archival_v1(root).items()}==
            {n:identity(v[0]) for n,v in old_binding["archive_capture"].items()},
            "candidate v1 history differs")
    names, source_map, capture=actual_sources(root,history,old_binding,review)
    require(prior.read_regular(root,SELF)==Path(__file__).read_bytes(), "executed successor differs")
    compiler_before=prior._capture(compiler.parent,(compiler.name,))[compiler.name]
    require(identity(compiler_before[0])==prior.COMPILER, "pinned compiler differs")
    output.mkdir(mode=0o700)
    result={"schema":SCHEMA,"status":"FAIL","parent":parent(root),
            "review_sha256":review_sha,"review":review,"source_count":len(source_map),
            "prior_source_count":len(old_map),"prior_source_map_sha256":old_binding["map_sha256"],"node_executed":False,"cargo_executed":False,
            "native_entry_executed":False,"whole_node_qualified":False,
            "production_activation":False,"retirement_accepted":False,"whole_chain_native":False,
            "historical_bytes_are_compilation_sources":False}
    def recheck():
        require(parent(root)==result["parent"] and parent(history)==result["parent"],
                "actual parent changed")
        require(prior._capture(root,names)==capture, "candidate source interval changed")
        require(prior._capture(review_path.parent,(review_path.name,))[review_path.name]==review_cap,
                "review contract changed")
        require(prior._capture(compiler.parent,(compiler.name,))[compiler.name]==compiler_before,
                "compiler interval changed")
        require(base_publications(history)==history_base, "historical publication changed")
        require(prior._capture(history,old_map)==old_binding["source_capture"]
                and archival_v1(history)==old_binding["archive_capture"],
                "v1 historical source interval changed")
        archival_v1(root)
    try:
        _, historical, _, _ = prior._modules(root)
        commands={
            "initialization":historical.build_command(root,output/"initialization-static",compiler,names),
            "directory":[sys.executable,str(root/(prior.DIRECTORY+"static_build.py")),
                         "--source-root",str(root),"--output-dir",str(output/"directory-static"),
                         "--compiler",str(compiler),*[word for name in names for word in ("--caller-source",name)]]}
        records=[]
        for label, cmd in commands.items():
            recheck()
            env=dict(os.environ,PYTHONPATH=str(root),PYTHONDONTWRITEBYTECODE="1",LC_ALL="C")
            _, record=prior._run(root,output,label+"-static",cmd,900,env)
            records.append(record)
        recheck()
        files,inputs=validate_builds(root,output/"initialization-static",output/"directory-static",
                                     source_map,names,candidate_base)
        require(actual_sources(root,history,old_binding,review)==(names,source_map,capture),
                "candidate census changed")
        require(validate_history(history,history_base)==old_binding,"frozen v1 history proof changed")
        prepared=output/"prepared"/prior.NATIVE
        prepared.mkdir(parents=True,mode=0o700)
        for name, raw in files.items():
            prior.write_new(prepared/name,raw,mode=0o644)
        recheck()
        require(base_publications(root)==candidate_base,"prior candidate publication changed")
        installation=prior._install_group(root,files,candidate_base,output) if install else None
        recheck()
        require({name:prior.read_regular(prepared,name) for name in files}==files,
                "prepared output changed")
        if install:
            require({name:prior.read_regular(root,prior.NATIVE+name) for name in files}==files,
                    "actual installation readback differs")
        else:
            require(base_publications(root)==candidate_base,"source-only preparation changed publication")
        result.update(status="INSTALLED_NOT_EXECUTED" if install else "PREPARED_NOT_EXECUTED",
                      source_map=source_map,source_modes={name:stat.S_IMODE(row[1][2]) for name,row in capture.items()},commands=records,emitted_inputs=inputs,
                      machine_archives_identical=True,publication={n:identity(raw) for n,raw in files.items()},
                      installation=installation)
    except BaseException as error:
        result["error"]=type(error).__name__+": "+str(error)
        prior.write_new(output/"result.json",prior.canonical_json(result))
        raise
    prior.write_new(output/"result.json",prior.canonical_json(result))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("root","history-root","output-dir","compiler","reviewed-delta"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--reviewed-delta-sha256",required=True)
    p.add_argument("--install",action="store_true")
    args=p.parse_args()
    result=prepare(args.root,args.history_root,args.output_dir,args.compiler,args.reviewed_delta,
                   args.reviewed_delta_sha256, args.install)
    print(json.dumps({k:result[k] for k in ("status","source_count","machine_archives_identical","publication")},
                     sort_keys=True))


if __name__=="__main__":
    main()
