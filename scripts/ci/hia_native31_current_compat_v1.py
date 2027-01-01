#!/usr/bin/env python3
"""Exact current V48/V64 pair; frozen V42 receipt domains remain historical.

This does not admit Cargo by counts or transfer an old receipt to another graph.
The selected original graph authority still validates all actual documents and
metadata; this module only binds that authority to its corresponding namespace.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import stat
import subprocess
import types

import hia_native31_current_graph_v1 as complete_current_graph

CURRENT_INPUTS = "scripts/ci/hia_native31_current_inputs_v1.py"
# Exact V64 reader; the complete V63 archive capture fields are retained.
CURRENT_READER_IDENTITY = {'bytes': 25660, 'sha256': '271d71c5ec598d46db55dfb7ffff66a9ec8925a2a0a3b110561687bd37c26308'}
PROFILES = {
    "trnm.native31-complete-current-producer-graph.v1": {
        "input_schema": "trnm.native31-complete-current-exact-inputs.v1",
        "metadata_schema": "trnm.native31-complete-current-default-metadata.v1",
        "authority": "scripts/ci/hia_native31_current_graph_v1.py",
        "document_controls": "scripts/ci/hia_native31_current_controls_v1.py",
        "document_arguments": ("-v",),
    },
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def profile(graph):
    require(type(graph) is dict and graph.get("schema") in PROFILES,
            "Only the separately admitted current V48/V64 graph is supported")
    require(type(graph.get("workspace_members")) is int
            and graph["workspace_members"] == 30
            and type(graph.get("registry_packages")) is int
            and graph["registry_packages"] == 162,
            "The complete current graph roster differs")
    complete_current_graph.graph_binding(graph)
    return dict(PROFILES[graph["schema"]])


def input_profile(prepared, graph=None):
    require(type(prepared) is dict and type(prepared.get("producer_graph")) is dict,
            "A complete current producer graph is required")
    actual_graph = prepared["producer_graph"]
    selected = profile(actual_graph)
    require(graph is None or actual_graph == graph,
            "Prepared inputs belong to another complete producer graph")
    require(prepared.get("schema") == selected["input_schema"]
            and type(prepared.get("workspace_members")) is int
            and prepared["workspace_members"] == actual_graph["workspace_members"],
            "Input schema and actual producer graph are not an admitted pair")
    return selected


def metadata_profile(graph, observation):
    selected = profile(graph)
    fields = {"schema", "workspace_root", "cargo_home", "producer_head", "complete_source_binding",
              "packages", "workspace_members", "active_registry_packages", "local_targets",
              "normalized_graph", "local_resolved_features", "native_feature_default_enabled",
              "complete_thirty_six_qualified", "historical_execution_qualifies_current",
              "native_execution_qualified"}
    expected_binding = complete_current_graph.identity(
        complete_current_graph.canonical(complete_current_graph.graph_binding(graph)))
    expected_normalized = graph["complete_current_admission"]["current_graph_identities"]["workspace_default"]
    require(type(observation) is dict and set(observation) == fields,
            "Complete current metadata receipt fields differ")
    complete_current_graph.pin(observation["complete_source_binding"])
    complete_current_graph.pin(observation["normalized_graph"])
    require(observation["producer_head"] == graph["producer_head"]
            and observation["complete_source_binding"] == expected_binding
            and observation["normalized_graph"] == expected_normalized
            and all(observation[name] is False for name in
                    ("complete_thirty_six_qualified", "historical_execution_qualifies_current",
                     "native_execution_qualified"))
            and all(type(observation[name]) is str and Path(observation[name]).is_absolute()
                    and ".." not in Path(observation[name]).parts
                    and str(Path(observation[name])) == observation[name]
                    for name in ("workspace_root", "cargo_home")),
            "Current metadata head, complete source binding, normalized graph or qualification scope differ")
    require(type(observation) is dict
            and observation.get("schema") == selected["metadata_schema"]
            and type(observation.get("workspace_members")) is int
            and observation["workspace_members"] == 30
            and type(observation.get("active_registry_packages")) is int
            and observation["active_registry_packages"] == 157
            and observation.get("native_feature_default_enabled") is False
            and type(observation.get("packages")) is int and observation["packages"] == 187
            and type(observation.get("local_targets")) is int and observation["local_targets"] == 481
            and observation.get("normalized_graph", {}).get("sha256")
                == graph["current_graph_summaries"]["workspace_default"]["sha256"]
            and observation.get("local_resolved_features")
                == graph["current_graph_summaries"]["workspace_default"]["local_resolved_features"],
            "Default metadata and actual producer graph are not an admitted pair")
    return selected


def require_authority(root, graph, authority):
    selected = profile(graph)
    require(Path(authority.__file__).resolve(strict=True) ==
            Path(root).resolve(strict=True) / selected["authority"],
            "Current graph authority belongs to another namespace or producer")
    return selected


def verify_reader_bytes(raw):
    observed = identity(raw)
    require(observed == CURRENT_READER_IDENTITY,
            "Current V48 input reader differs from its reviewed actual authority")
    return observed


def verify_tracked_reader(raw, mode, tree, expected_head, actual_head):
    """Pure byte/record check; the caller obtains tree and head from actual Git."""
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and actual_head == expected_head,
            "Current input reader requires the exact triggering Git head")
    observed = verify_reader_bytes(raw)
    entries = [entry for entry in tree.split(b"\0") if entry]
    require(len(entries) == 1, "Current input reader has no unique tracked Git blob")
    header, filename = entries[0].split(b"\t", 1)
    git_mode, kind, oid = header.decode("ascii").split()
    actual_oid = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                              usedforsecurity=False).hexdigest()
    require(filename == CURRENT_INPUTS.encode("ascii") and kind == "blob"
            and git_mode in ("100644", "100755") and oid == actual_oid
            and (mode & 0o7777) == int(git_mode[-3:], 8),
            "Current input reader bytes or executable mode differ from actual Git")
    return observed


def load_reader(root, expected_head):
    root = Path(root).resolve(strict=True)
    path = root / CURRENT_INPUTS
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Current input reader is not an ordinary producer file")
    raw = path.read_bytes()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}

    def git(*arguments):
        return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *arguments],
            cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)

    actual_head = git("rev-parse", "HEAD").decode("ascii").strip()
    tree = git("ls-tree", "-z", expected_head, "--", CURRENT_INPUTS)
    verify_tracked_reader(raw, info.st_mode, tree, expected_head, actual_head)
    module = types.ModuleType("trnm_native31_complete_current_input_reader")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.__file__ == str(path), "Current input reader changed its source root")
    return module
