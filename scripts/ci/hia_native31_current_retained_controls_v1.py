#!/usr/bin/env python3
"""Execute unchanged historical source controls at their genuine checkout.

Current native execution never takes place in this checkout. Every original
command, negative method, script body and 180 second limit stays intact. The
independent join verifies their raw command records, the real historical Git
coordinates and the complete observed source and non-object Git intervals.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import traceback

import hia_native31_current_graph_v1 as graph_reader
import hia_native31_current_inputs_v1 as inputs

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_native31_current_retained_controls_v1.py"
SCHEMA = "trnm.native31-retained-original-source-controls.v1"
CURRENT_SCHEMA = "trnm.native31-complete-current-source-controls.v1"
PUBLIC_HEAD = "577cb34d07a5c4a74e44796ec018f27ef3d93d3d"
PUBLIC_TREE = "03a9a49a89426fc1c19d723d7f2961c003a3d8cf"
COMMANDS = (
    ("current-execution-scope-controls", "test_hia_current_execution_scope_v48_v63.py"),
    ("current-input-scope-controls", "test_hia_current_execution_scope_current_v48_v64.py"),
    ("current-consumer-controls", "test_hia_generation_current_consumers_v48_v63.py"),
    ("current-join-controls", "test_hia_generation_current_join_v48_v63.py"),
    ("current-observation-controls", "test_hia_generation_current_observation_v48.py"),
    ("node-observation-controls", "test_hia_generation_current_observation_v41.py"),
    ("observer-input-controls", "test_hia_dispatch_qualification_inputs_v40.py"),
    ("registry-source-controls", "test_hia_registry_source_snapshot.py"),
    ("current-registry-source-controls", "test_hia_registry_source_snapshot_current_v48_v63.py"),
    ("current-v64-input-scope-controls", "test_hia_current_execution_scope_current_v48_v64.py"),
    ("current-v64-consumer-controls", "test_hia_generation_current_consumers_v48_v64.py"),
    ("current-v64-join-controls", "test_hia_generation_current_join_v48_v64.py"),
)
CURRENT_COMMANDS = (
    ("complete-current-scope-controls", "hia_native31_current_scope_controls_v1.py"),
    ("complete-current-consumer-controls", "hia_native31_current_consumer_controls_v1.py"),
    ("complete-current-join-controls", "hia_native31_current_join_controls_v1.py"),
    ("complete-current-binding-controls", "hia_native31_current_binding_controls_v1.py"),
)
ORIGINAL_SCRIPTS = {
    "scripts/ci/test_hia_current_execution_scope_current_v48_v64.py": {
        "bytes": 9002,
        "sha256": "24987e6e7bb7d7e17dc93c0adc4e52e6b3ada84d375ba6aa05f2d72bdd07248b"
    },
    "scripts/ci/test_hia_current_execution_scope_v48_v63.py": {
        "bytes": 29170,
        "sha256": "77287242180a5497bbc3ef92d0dc0989effc1a51973997572068a6a15e30d955"
    },
    "scripts/ci/test_hia_dispatch_qualification_inputs_v40.py": {
        "bytes": 3325,
        "sha256": "2546a46a4aa1d398a91f2a18ec6f181539bd989836d508980493d69edd76eefc"
    },
    "scripts/ci/test_hia_generation_current_consumers_v48_v63.py": {
        "bytes": 36783,
        "sha256": "c8437af194b4d533624a361e3b8daa6120c109dcb3cab506b0563fb82f9aa458"
    },
    "scripts/ci/test_hia_generation_current_consumers_v48_v64.py": {
        "bytes": 36800,
        "sha256": "ff19e6527cd47b5d68288a1155873697c6b88f5ad487ed76388412896a5dfcf0"
    },
    "scripts/ci/test_hia_generation_current_join_v48_v63.py": {
        "bytes": 41645,
        "sha256": "9595d5d4bc775190c75cbd94302368c56bb5fa912d8f5dff4c721d6199c46ad2"
    },
    "scripts/ci/test_hia_generation_current_join_v48_v64.py": {
        "bytes": 41649,
        "sha256": "5a4adb7e9776f0337cc139cb1de3978e3cbc7c4b6354c9769ec2376bb5209e90"
    },
    "scripts/ci/test_hia_generation_current_observation_v41.py": {
        "bytes": 3913,
        "sha256": "9df0e43917b5e7870b6e89434be85c5ad6cd6c6be64d0b887a3bb29e2fcaff0f"
    },
    "scripts/ci/test_hia_generation_current_observation_v48.py": {
        "bytes": 2146,
        "sha256": "8d14cf655c59a3f13834d74d4eacbdcd541cb5e0118bc55cd411fab2b2dea08f"
    },
    "scripts/ci/test_hia_registry_source_snapshot.py": {
        "bytes": 7674,
        "sha256": "e1bf269b89c51cdc32dadef674d4c0f7352e98a2551640efa5f22801e4452cf3"
    },
    "scripts/ci/test_hia_registry_source_snapshot_current_v48_v63.py": {
        "bytes": 28676,
        "sha256": "28cae3cdd5c01c848edcfe45fbd2a8ac3309117db95fd1496096deca1502f1ca"
    }
}
FALSE_FIELDS = ("historical_native_qualifies_current", "native_execution_qualified",
                "production_activation")
require, exact = graph_reader.require, graph_reader.exact
identity, canonical = graph_reader.identity, graph_reader.canonical
complete = graph_reader.complete


def physical(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns, value.st_uid, value.st_gid]


def streamed_source(path):
    """Hash actual regular bytes with their unchanged descriptor and pathname."""
    path = Path(path)
    before = path.lstat()
    require(path.is_absolute() and path.resolve(strict=True) == path
            and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "historical source is not an independent ordinary file")
    sha = hashlib.sha256()
    oid = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0", usedforsecurity=False)
    count = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        require(physical(os.fstat(stream.fileno())) == physical(before), "source descriptor changed")
        for block in iter(lambda: stream.read(1 << 20), b""):
            sha.update(block)
            oid.update(block)
            count += len(block)
        require(physical(os.fstat(stream.fileno())) == physical(before), "source changed during read")
    require(count == before.st_size and physical(path.lstat()) == physical(before)
            and path.resolve(strict=True) == path, "source pathname or size changed")
    pin = {"bytes": count, "sha256": sha.hexdigest()}
    return {"identity": {**pin, "git_blob": oid.hexdigest()}, **pin, "physical": physical(before)}


def ordinary_names(root, *, git_metadata=False):
    root = Path(root)
    start = root / ".git" if git_metadata else root
    require(start.resolve(strict=True) == start and start.is_dir() and not start.is_symlink(),
            "a separate regular checkout and Git directory are required")
    names = set()
    for parent, directories, files in os.walk(start, followlinks=False):
        parent = Path(parent)
        require(parent.resolve(strict=True) == parent and not parent.is_symlink(), "aliased source directory")
        if not git_metadata and parent == root:
            directories[:] = [name for name in directories if name != ".git"]
        if git_metadata and parent == root / ".git":
            directories[:] = [name for name in directories if name != "objects"]
        for name in directories:
            child = parent / name
            require(child.resolve(strict=True) == child and child.is_dir() and not child.is_symlink(),
                    "aliased source or Git metadata directory")
        for name in files:
            child = parent / name
            require(child.is_file() and not child.is_symlink(), "nonregular source or Git metadata file")
            relative = child.relative_to(root).as_posix()
            graph_reader.relative(relative)
            require(relative not in names, "duplicate source path")
            names.add(relative)
    if git_metadata:
        # The objects themselves are not claimed as a complete historical
        # closure. An alternate selector is non-object Git configuration.
        alternate = root / ".git/objects/info/alternates"
        if os.path.lexists(alternate):
            names.add(".git/objects/info/alternates")
        require({".git/HEAD", ".git/config", ".git/index"} <= names, "incomplete real Git metadata")
    require(names, "empty historical checkout interval")
    return names


def script_identities(sources):
    require(len(ORIGINAL_SCRIPTS) == 11 and len(COMMANDS) == 12,
            "complete original source-control denominator differs")
    for name, expected in ORIGINAL_SCRIPTS.items():
        row = sources.get(name)
        require(row is not None, "an original source control is not materialized: " + name)
        exact({key: row[key] for key in ("bytes", "sha256")}, expected, "an original control body changed: " + name)
        require(stat.S_IMODE(row["physical"][2]) == 0o644, "an original control full mode changed")
    require({"scripts/ci/" + name for _, name in COMMANDS} == set(ORIGINAL_SCRIPTS),
            "original command roster differs from the eleven pinned scripts")


def snapshot(root):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and not root.is_relative_to(ROOT) and not ROOT.is_relative_to(root),
            "historical controls require their independent real checkout")
    before = complete.git_snapshot(root, PUBLIC_HEAD)
    require(before["tree"] == PUBLIC_TREE, "historical source tree differs")
    names = ordinary_names(root)
    sources = {name: streamed_source(root / name) for name in sorted(names)}
    entries = complete.bind_sources(root, PUBLIC_HEAD, sources)
    script_identities(sources)
    require(ordinary_names(root) == names, "historical materialized source domain changed")
    metadata_names = ordinary_names(root, git_metadata=True)
    metadata = {name: streamed_source(root / name) for name in sorted(metadata_names)}
    require(ordinary_names(root, git_metadata=True) == metadata_names, "Git metadata domain changed")
    exact(complete.git_snapshot(root, PUBLIC_HEAD), before, "historical raw index or Git streams changed")
    return {"root": str(root), "head": PUBLIC_HEAD, "tree": PUBLIC_TREE,
            "sources": sources, "entries": entries, "git": before,
            "non_object_git_metadata": metadata, "whole_history_connectivity_claimed": False}


def snapshot_domain(value):
    require(type(value) is dict and set(value) == {"root", "head", "tree", "sources", "entries", "git",
            "non_object_git_metadata", "whole_history_connectivity_claimed"}, "historical interval fields differ")
    root = value["root"]
    require(type(root) is str and Path(root).is_absolute() and str(Path(root)) == root
            and ".." not in Path(root).parts and value["head"] == PUBLIC_HEAD
            and value["tree"] == PUBLIC_TREE and value["whole_history_connectivity_claimed"] is False,
            "historical checkpoint, root or scope differs")
    sources = graph_reader.source_domain(value["sources"], value["entries"])
    script_identities(value["sources"])
    graph_reader.local_git(value["git"], PUBLIC_HEAD, PUBLIC_TREE)
    require(value["git"]["index"]["path"] == root + "/.git/index", "historical Git index was redirected")
    metadata = value["non_object_git_metadata"]
    require(type(metadata) is dict and {".git/HEAD", ".git/config", ".git/index"} <= set(metadata),
            "historical complete non-object Git interval is absent")
    for name, row in metadata.items():
        graph_reader.relative(name)
        require(name.startswith(".git/") and (not name.startswith(".git/objects/")
                or name == ".git/objects/info/alternates"), "an object was relabelled as Git metadata")
        require(set(row) == {"identity", "bytes", "sha256", "physical"}, "Git metadata row fields differ")
        graph_reader.physical_row({key: row[key] for key in ("bytes", "sha256", "physical")})
        graph_reader.pin(row["identity"], source=True)
        exact({key: row["identity"][key] for key in ("bytes", "sha256")},
              {key: row[key] for key in ("bytes", "sha256")}, "Git metadata byte identities disagree")
    exact({key: metadata[".git/index"][key] for key in ("bytes", "sha256", "physical")},
          {key: value["git"]["index"][key] for key in ("bytes", "sha256", "physical")},
          "historical raw index observations disagree")
    return {"head": PUBLIC_HEAD, "tree": PUBLIC_TREE, "sources": sources,
            "entries": {name: list(row) for name, row in value["entries"].items()}}


def save(path, value):
    raw = canonical(value) + b"\n"
    with Path(path).open("xb") as stream:
        stream.write(raw)
    return identity(raw)


def command_files(folder, label):
    return {name: inputs.identity(folder / "commands" / label / name)
            for name in ("command.json", "stdout.raw", "stderr.raw")}


def execute(output, env, graph):
    graph_reader.graph_binding(graph)
    public = complete.public_root(ROOT)
    require((complete.relation.PUBLIC_HEAD, complete.relation.PUBLIC_TREE) == (PUBLIC_HEAD, PUBLIC_TREE),
            "complete source reader selected another historical epoch")
    folder = Path(output) / "retained-source-controls"
    folder.mkdir()
    proof = {"schema": SCHEMA, "status": "FAIL", "root": str(public),
             "head": PUBLIC_HEAD, "tree": PUBLIC_TREE, "commands": {},
             "declared_commands": [list(row) for row in COMMANDS], "original_control_scripts": ORIGINAL_SCRIPTS,
             "source_and_git_interval_unchanged": False, "historical_source_controls_only": True,
             **{name: False for name in FALSE_FIELDS}}
    before = None
    try:
        before = snapshot(public)
        proof["before"] = save(folder / "before.json", before)
        exact(before["git"], graph["complete_current_admission"]["original_public_v65_admission"]["complete_public_git"],
              "historical checkout changed since genuine complete input admission")
        old_env = dict(env, PYTHONPATH=str(public), PYTHONDONTWRITEBYTECODE="1",
                       GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
        proof["python"] = {"path": str(Path(sys.executable).resolve(strict=True)),
                           **inputs.identity(Path(sys.executable).resolve(strict=True))}
        for label, script in COMMANDS:
            inputs.run(folder, label, [sys.executable, "-B", public / "scripts/ci" / script, "-v"],
                       cwd=public, env=old_env, timeout=180)
            proof["commands"][label] = command_files(folder, label)
        proof["status"] = "PASS_ALL_TWELVE_ORIGINAL_HISTORICAL_SOURCE_CONTROL_COMMANDS"
    except BaseException:
        proof["error"] = traceback.format_exc()
        raise
    finally:
        try:
            if before is not None:
                after = snapshot(public)
                proof["after"] = save(folder / "after.json", after)
                exact(after, before, "historical source, full non-object metadata or raw index interval changed")
                proof["source_and_git_interval_unchanged"] = True
        except BaseException:
            proof["status"] = "FAIL"
            proof["interval_error"] = traceback.format_exc()
            raise
        finally:
            save(folder / "result.json", proof)
    return proof


def execute_current(output, env, graph):
    graph_reader.graph_binding(graph)
    folder = Path(output) / "current-source-controls"
    folder.mkdir()
    proof = {"schema": CURRENT_SCHEMA, "status": "FAIL", "root": str(ROOT),
             "producer_head": graph["producer_head"], "commands": {},
             "declared_commands": [list(row) for row in CURRENT_COMMANDS],
             "complete_source_binding": identity(canonical(graph_reader.graph_binding(graph))),
             "source_controls_are_native_qualification": False}
    try:
        for label, script in CURRENT_COMMANDS:
            require("scripts/ci/" + script in graph["namespace_sources"], "current control escaped source binding")
            inputs.run(folder, label, [sys.executable, "-B", ROOT / "scripts/ci" / script, "-v"],
                       cwd=ROOT, env=env, timeout=180)
            proof["commands"][label] = command_files(folder, label)
        proof["status"] = "PASS_ALL_COMPLETE_CURRENT_SOURCE_CONTROL_COMMANDS"
    except BaseException:
        proof["error"] = traceback.format_exc()
        raise
    finally:
        save(folder / "result.json", proof)
    return proof


def check_commands(evidence, directory, proof, commands, root, python, command):
    exact(proof["declared_commands"], [list(row) for row in commands], "source-control command roster differs")
    exact(sorted(proof["commands"]), sorted(label for label, _ in commands), "an original source command is absent or duplicated")
    tool = {key: python[key] for key in ("bytes", "sha256")}
    for label, script in commands:
        prefix = directory + "/commands/" + label + "/"
        exact(proof["commands"][label],
              {name: evidence.files[prefix + name] for name in ("command.json", "stdout.raw", "stderr.raw")},
              "source-control full command or raw stream identity differs")
        row = evidence.json(prefix + "command.json")
        require(type(row["timeout_seconds"]) is int and row["timeout_seconds"] == 180,
                "original source-control deadline differs")
        command(evidence, directory, label,
                [python["path"], "-B", root + "/scripts/ci/" + script, "-v"], root, tool)


def admit_evidence(evidence, report, prepared, graph, command):
    """Validate both control domains without transferring historical native qualification."""
    graph_reader.require_same_content(prepared["producer_graph"], graph)
    proof = evidence.json("current/retained-source-controls/result.json")
    exact(report["retained_source_controls"], proof, "retained source-control summary differs from its raw file")
    require(set(proof) == {"schema", "status", "root", "head", "tree", "commands", "declared_commands",
            "original_control_scripts", "source_and_git_interval_unchanged", "historical_source_controls_only",
            "historical_native_qualifies_current", "native_execution_qualified", "production_activation",
            "before", "after", "python"}
            and proof["schema"] == SCHEMA
            and proof["status"] == "PASS_ALL_TWELVE_ORIGINAL_HISTORICAL_SOURCE_CONTROL_COMMANDS"
            and proof["head"] == PUBLIC_HEAD and proof["tree"] == PUBLIC_TREE
            and proof["source_and_git_interval_unchanged"] is True
            and proof["historical_source_controls_only"] is True
            and all(proof[name] is False for name in FALSE_FIELDS), "historical control evidence is incomplete or overclaimed")
    exact(proof["original_control_scripts"], ORIGINAL_SCRIPTS, "frozen historical source-control bytes differ")
    before, after = (evidence.json("current/retained-source-controls/" + phase + ".json")
                     for phase in ("before", "after"))
    for phase in ("before", "after"):
        exact(proof[phase], evidence.files["current/retained-source-controls/" + phase + ".json"],
              "complete historical interval file differs")
    exact(before, after, "original historical complete local interval changed")
    require(before["root"] == proof["root"], "historical interval root differs")
    exact(before["git"], prepared["producer_graph"]["complete_current_admission"]
          ["original_public_v65_admission"]["complete_public_git"], "historical input and execution Git intervals differ")
    public = complete.public_root(ROOT)
    local_before = snapshot(public)
    exact(snapshot_domain(before), snapshot_domain(local_before), "historical control bytes differ from genuine local checkout")
    exact(proof["python"], {key: report["native_build_python"][key] for key in ("path", "bytes", "sha256")},
          "historical controls used another actual Python executable")
    check_commands(evidence, "current/retained-source-controls", proof, COMMANDS,
                   proof["root"], proof["python"], command)
    exact(snapshot(public), local_before, "local historical interval changed during independent control verification")
    current = evidence.json("current/current-source-controls/result.json")
    exact(report["current_source_controls"], current, "current source-control summary differs")
    require(set(current) == {"schema", "status", "root", "producer_head", "commands", "declared_commands",
            "complete_source_binding", "source_controls_are_native_qualification"}
            and current["schema"] == CURRENT_SCHEMA
            and current["status"] == "PASS_ALL_COMPLETE_CURRENT_SOURCE_CONTROL_COMMANDS"
            and current["root"] == report["root"] and current["producer_head"] == graph["producer_head"]
            and current["source_controls_are_native_qualification"] is False,
            "current source controls are missing, foreign or overclaimed")
    exact(current["complete_source_binding"], identity(canonical(graph_reader.graph_binding(graph))),
          "current source controls used another complete source domain")
    check_commands(evidence, "current/current-source-controls", current, CURRENT_COMMANDS,
                   report["root"], report["native_build_python"], command)
    return {"original_historical_commands": 12, "complete_current_commands": 4,
            "historical_native_qualifies_current": False}
