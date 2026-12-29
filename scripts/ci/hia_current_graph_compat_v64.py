#!/usr/bin/env python3
"""Admit generation consumers through the complete current V64 authority.

The original V42 reader remains unchanged. These structural checks do not
replace fresh committed source, archive and full graph verification.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import types

CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v64.py"
READER_IDENTITY = {"bytes": 31489, "sha256": "e1153c3d88203be6124f882a547810c6767773b80139f4daeef5a086f7bc01ed"}
GRAPH_SCHEMA = "trnm.current-native-input-source-graph.v64"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v10"
METADATA_SCHEMA = "trnm.current-native-input-default-metadata.v64"
ROOTS = {
    "baseline": ("bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48", "7dcbaee45bb3e432ceb4c96816874d952a24fba4"),
    "source_parent": ("b2db49104fc746e3af1fffae045edd2bee45eb9d", "64163625ddc886cb2c3fd95b36838887ec7174d2"),
    "incoming": ("ef8b3d4c758e222b0cc156601f94078e5a90ef65", "bf32eda9cc5a185c8bc6ba7a595b228594a102cf"),
}
PROFILE = {"input_schema": INPUT_SCHEMA, "metadata_schema": METADATA_SCHEMA,
           "authority": "scripts/ci/hia_exact_ci_graph_v64.py",
           "document_controls": "scripts/ci/test_hia_generation_feature_metadata_v64.py",
           "document_arguments": ("--metadata",)}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def same(a, b):
    return encoded(a) == encoded(b)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def identity_record(value):
    return (type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] > 0
            and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None)

def profile(graph):
    require(type(graph) is dict and graph.get("schema") == GRAPH_SCHEMA,
            "Generation V64 requires the separately admitted merged source graph")
    for key in ("workspace_members", "locked_registry_packages", "resolved_registry_packages"):
        require(type(graph.get(key)) is int and graph[key] > 0, "Graph denominator must be an exact positive integer: " + key)
    for key in ("authority", "normalized_graph_archive", "full_source_binding", "default_normalized_graph", "producer_lock"):
        require(identity_record(graph.get(key)), "Complete V64 identity required: " + key)
    require(graph.get("native_execution_qualified") is False and graph.get("whole_chain_native") is False,
            "Graph observation cannot supply native execution qualification")
    require(type(graph.get("historical_domains")) is dict and set(graph["historical_domains"]) == set(ROOTS),
            "Three separately verified historical domains are required")
    for role, (head, tree) in ROOTS.items():
        row = graph["historical_domains"][role]
        require(type(row) is dict and row.get("head") == head and row.get("tree") == tree,
                "Wrong genuine historical graph domain: " + role)
    require(graph.get("phase2_commit") == "56eb81595334cead1980e5efc7a1370cd2175728"
            and graph.get("phase2_tree") == "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6",
            "The independent phase2 source root is required")
    return dict(PROFILE)

def input_profile(prepared, graph=None):
    require(type(prepared) is dict and type(prepared.get("producer_graph")) is dict,
            "Complete current producer graph required")
    actual = prepared["producer_graph"]
    selected = profile(actual)
    require(graph is None or same(actual, graph), "Prepared inputs belong to another complete current graph")
    require(prepared.get("schema") == INPUT_SCHEMA
            and type(prepared.get("workspace_members")) is int
            and prepared["workspace_members"] == actual["workspace_members"],
            "Current input schema and graph are not an admitted pair")
    return selected

def metadata_profile(graph, observation):
    selected = profile(graph)
    require(type(observation) is dict and observation.get("schema") == METADATA_SCHEMA,
            "Merged metadata must keep its own namespace")
    for key in ("workspace_members", "resolved_registry_packages", "locked_registry_packages"):
        require(type(observation.get(key)) is int and observation[key] == graph[key],
                "Metadata denominator differs from the exact graph: " + key)
    require(observation.get("expected_head") == graph.get("expected_head")
            and same(observation.get("source_graph"), identity(encoded(graph)))
            and same(observation.get("normalized_graph"), graph["default_normalized_graph"])
            and same(observation.get("historical_domains"), identity(encoded(graph["historical_domains"])))
            and observation.get("metadata_value_verified") is True
            and observation.get("raw_command_receipt_required") is True
            and observation.get("registry_extracted_sources_verified") is False
            and observation.get("native_execution_qualified") is False,
            "Metadata is not bound to the complete current source graph")
    archives = observation.get("locked_archives")
    require(type(archives) is dict and len(archives) == graph["locked_registry_packages"],
            "Complete original locked archive identities are required")
    return selected

def git(root, *arguments):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *arguments],
        cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)

def verify_tracked_reader(raw, mode, tree, expected_head, actual_head):
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and actual_head == expected_head, "Exact triggering current Git head required")
    require(same(identity(raw), READER_IDENTITY), "Current V64 input reader bytes differ")
    rows = [row for row in tree.split(b"\0") if row]
    require(len(rows) == 1, "Unique committed V64 input reader required")
    header, name = rows[0].split(b"\t", 1)
    git_mode, kind, oid = header.decode("ascii").split()
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
    require(name == CURRENT_INPUTS.encode() and kind == "blob"
            and git_mode in ("100644", "100755") and oid == actual
            and bool(mode & 0o111) == (git_mode == "100755"), "Current reader Git bytes or executable class differ")
    return identity(raw)

def load_reader(root, expected_head):
    root = Path(root).resolve(strict=True)
    path = root / CURRENT_INPUTS
    before = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1, "Current V64 input reader must be an ordinary unaliased file")
    raw = path.read_bytes()
    verify_tracked_reader(raw, before.st_mode, git(root, "ls-tree", "-z", expected_head, "--", CURRENT_INPUTS),
                          expected_head, git(root, "rev-parse", "HEAD").decode().strip())
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid", "st_gid", "st_mtime_ns", "st_ctime_ns")
    require(tuple(getattr(before, key) for key in fields) == tuple(getattr(after, key) for key in fields),
            "Current V64 input reader changed during admission")
    module = types.ModuleType("trnm_generation_current_v64_input_reader")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.__file__ == str(path), "Current input reader changed its source path")
    return module
