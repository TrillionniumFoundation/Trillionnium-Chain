"""Versioned actual-parent successor for non-machine-code dual publication.
The historical 808 projection and predecessor publisher remain unchanged.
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

ROOT = Path(__file__).absolute().parents[3]
SELF = "hia/platform/node_initialization_successor_v1/rebind.py"
PARENT = "4e6de45cde63be5df266388683c2470d046eb5bd"
TREE = "7189199e05f0c77f0eff1fbcb9e39b7b7c4b80a8"
SCHEMA = "trnm.node-initialization.successor-rebind.v1"
REVIEW_SCHEMA = "trnm.node-initialization.successor-review.v1"
REGISTRY = "config/hia-migration-additions-v2.json"
NON_MACHINE_PREFIXES = ("config/", "hia/tools/", "hia/tests/", "scripts/ci/", ".github/workflows/")
FROZEN_TOOLING = {"config/hia-migration-v1.json", "hia/tools/toolchain.py"}

def reviewed_non_machine(name):
    return (name.startswith(NON_MACHINE_PREFIXES) or name == 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md') and name not in FROZEN_TOOLING

BASE = {
    "node_init_io_selfhost.hex": (193809, "bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b", "f24d8a509f8d760c43d220f2dee072b8c7b5c47e"),
    "node_init_io_selfhost.manifest.json": (3234188, "173bf3a85674b77da41118dbd03b9818bdc1b31998c994f6a714838f1bfc6969", "e3155e90108ca98b32194cabf2a8e762310e3cdc"),
    "node_init_io_binding.rs": (454309, "eacc264afcb3679f8903c14087ee4a4764aea3e7a2b01892296d4f57972cbac5", "e44cf6dcd3395350a9defe85d5d20fb94a40bace"),
    "node_directory_sync_selfhost.hex": (55697, "1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa", "4c2e0f401070b84751364cc191b9ee62a96f16f0"),
    "node_directory_sync_selfhost.manifest.json": (472679, "c40d5b15865fe2b9f61a41a46541ecc03975fb5146f6237785ca877ddf9012a0", "49a253bf37b942c70956a3554451d4e69c40a100"),
    "node_directory_sync_binding.rs": (454228, "e718dcd7c547e10b88fc005d9dc3cc9a21326bd85e4f0222b9c0417c0ec41aca", "55de5c66619336f32802144c1ab298a98503a607"),
}
require, identity = prior.require, prior.identity


def git(root, *args):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    r = subprocess.run(["git", "-c", "gc.auto=0", *args], cwd=root, env=env,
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


def validate_registry(old_raw, new_raw):
    a = prior._json(old_raw, "prior registry")
    b = prior._json(new_raw, "successor registry")
    require(set(a) == set(b), "registry schema fields changed")
    for key in a:
        if key == "native_foundations":
            require(isinstance(a[key], list) and isinstance(b[key], list)
                    and b[key][:len(a[key])] == a[key] and len(b[key]) > len(a[key]),
                    "registry must append strictly independent foundations")
            ids = [row["id"] for row in b[key]]
            require(len(ids)==len(set(ids)), "duplicate foundation identity")
            for row in b[key][len(a[key]):]:
                require(row.get("node_integration_complete") is False
                        and row.get("retirement_accepted") is False,
                        "successor foundation claims unsupported production/retirement scope")
        else:
            require(a[key] == b[key], "registry field changed: "+key)


def review_contract(path, expected):
    path = Path(path).absolute()
    cap = prior._capture(path.parent, (path.name,))[path.name]
    require(identity(cap[0])["sha256"] == expected, "reviewed delta hash differs")
    review = prior._json(cap[0], "reviewed delta")
    require(set(review) == {"schema", "base_commit", "modified", "added"}
            and review["schema"] == REVIEW_SCHEMA and review["base_commit"] == PARENT,
            "reviewed delta scope differs")
    modified, added = review["modified"], review["added"]
    require(isinstance(modified, dict) and isinstance(added, dict)
            and all(reviewed_non_machine(name) for name in modified) and REGISTRY in modified
            and SELF in added and not set(modified).intersection(added),
            "reviewed modified/added roster differs")
    for path_name, row in modified.items():
        require(set(row) == {"before", "after"} and row["before"] != row["after"],
                "modified transition shape differs")
        prior._source_map({path_name: row["before"]})
        prior._source_map({path_name: row["after"]})
    prior._source_map(added)
    require(all((name.startswith("hia/") or reviewed_non_machine(name))
                    and not name.startswith(prior.PREFIX) and name not in FROZEN_TOOLING for name in added), "added caller outside reviewed HIA successor scope")
    return review, cap


def actual_sources(root, history, old_binding, review):
    # Old historical source proof is only evaluated on the separate exact parent.
    # The actual source census evaluates the true candidate checkout, not an
    # overlay or substituted historical registry.
    old_map = old_binding["sources"]
    old_modes = old_binding["source_modes"]
    projection, _, _, _ = prior._modules(root)
    contract, _ = projection._contract(root)
    census = projection._module(root, projection.CENSUS,
                                projection._read(root, projection.CENSUS,
                                                 projection.SOURCE_PINS[projection.CENSUS])[0])
    names = census.caller_sources(root, contract["required_callers"],
                                  bound_inputs=set(review["added"]) | set(review["modified"]))
    expected_names = set(old_map) | set(review["added"]) | set(review["modified"])
    require(set(names) == expected_names and not set(review["added"]).intersection(old_map),
            "actual full successor caller census differs")
    capture = prior._capture(root, names)
    actual = {name: identity(row[0]) for name, row in capture.items()}
    expected = dict(old_map)
    for name, row in review["modified"].items():
        if name in old_map:
            require(old_map[name] == row["before"], "reviewed bound before identity differs")
        else:
            # Explicitly bind a previously unbound existing non-machine path.
            # Its before bytes are read from the actual Git parent, not inferred
            # from the candidate file or given old-map status.
            entry = git(root, "ls-tree", PARENT, "--", name).decode()
            parts = entry.rstrip("\n").split("\t", 1)
            require(len(parts) == 2 and parts[1] == name, "newly bound prior Git path differs")
            fields = parts[0].split()
            require(len(fields) == 3 and fields[0] in ("100644", "100755")
                    and fields[1] == "blob", "newly bound prior Git mode differs")
            require(identity(git(root, "show", PARENT+":"+name)) == row["before"],
                    "reviewed newly bound Git before identity differs")
            allowed_modes = (0o600, 0o644) if fields[0] == "100644" else (0o700, 0o755)
            require(stat.S_IMODE(capture[name][1][2]) in allowed_modes,
                    "newly bound candidate executable mode differs")
        expected[name] = row["after"]
    expected.update(review["added"])
    require(actual == expected, "actual source map contains unreviewed drift")
    require(all(stat.S_IMODE(capture[name][1][2]) == old_modes[name] for name in old_map)
            and all(stat.S_IMODE(capture[name][1][2]) in (0o600, 0o644) for name in review["added"]),
            "actual source mode differs")
    require(all(git(root,"ls-tree",PARENT,"--",name)==b"" for name in review["added"]),
            "added reviewed path already exists at actual parent")
    validate_registry(prior.read_regular(history, REGISTRY), capture[REGISTRY][0])
    require(prior._capture(root,names)==capture, "actual source interval changed")
    return names, actual, capture


def validate_builds(root, init_dir, directory_dir, source_map, callers, baseline):
    # Use the exact retained validators on freshly emitted objects. No prior
    # native publisher function is patched or invoked with historical bytes.
    _, historical, elf, directory = prior._modules(root)
    init_manifest_raw = prior.read_regular(init_dir, prior.INIT_NAMES[1])
    init = prior._json(init_manifest_raw, "actual initialization manifest")
    historical.validate_static_manifest(init, source_map, callers)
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
    init_binding = historical.render_binding(init_manifest_raw,source_map)
    init_binding = init_binding.replace(
        b"// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.",
        ("// Generated by "+SELF+".").encode(),1)
    directory_binding = prior.render_directory_binding(dmanifest_raw,source_map,directory).replace(
        b"// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",
        ("// Generated by "+SELF+".").encode(),1)
    files = dict(zip(prior.INIT_NAMES,(init_hex,init_manifest_raw,init_binding)))
    files.update(zip(prior.DIRECTORY_NAMES,(dhex,dmanifest_raw,directory_binding)))
    return files, actual_inputs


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
    old_binding=prior.current_binding(history)
    old_map=prior._json(history_base[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0],"prior manifest")["sources"]
    require(old_binding["sources"]==old_map and len(old_map)==2466
            and old_binding["historical_projection"]["historical_bytes_are_compilation_sources"] is False,
            "frozen historical source proof differs from prior publication")
    names, source_map, capture=actual_sources(root,history,old_binding,review)
    require(prior.read_regular(root,SELF)==Path(__file__).read_bytes(), "executed successor differs")
    compiler_before=prior._capture(compiler.parent,(compiler.name,))[compiler.name]
    require(identity(compiler_before[0])==prior.COMPILER, "pinned compiler differs")
    output.mkdir(mode=0o700)
    result={"schema":SCHEMA,"status":"FAIL","parent":parent(root),
            "review_sha256":review_sha,"review":review,"source_count":len(source_map),
            "prior_source_count":len(old_map),"node_executed":False,"cargo_executed":False,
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
        require(prior.current_binding(history)==old_binding,"frozen historical projection changed")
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
