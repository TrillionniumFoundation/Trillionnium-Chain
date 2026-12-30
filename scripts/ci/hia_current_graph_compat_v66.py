#!/usr/bin/env python3
"""Admit generation consumers through the complete current V66 authority.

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

CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v66.py"
READER_IDENTITY = {"bytes":33074,"sha256":"94c5a8cddf31cd20c5b63c31fe7037a051e6f8344d3039910a0233b9f17e0b42"}
GRAPH_SCHEMA = "trnm.current-native-input-source-graph.v66"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v12"
METADATA_SCHEMA = "trnm.current-native-input-default-metadata.v66"
ROOTS = {'baseline': ('bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48', '7dcbaee45bb3e432ceb4c96816874d952a24fba4'), 'source_parent': ('b2db49104fc746e3af1fffae045edd2bee45eb9d', '64163625ddc886cb2c3fd95b36838887ec7174d2'), 'incoming': ('ef8b3d4c758e222b0cc156601f94078e5a90ef65', 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf'), 'node_parent': ('825a83e79108ec509cdd21e20d318c9f91711945', 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03')}
ROOT_PARAMETERS = (('baseline', 'baseline_root', 'TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT'), ('source_parent', 'source_parent_root', 'TRNM_HIA_CURRENT_GRAPH_SOURCE_PARENT_ROOT'), ('incoming', 'incoming_root', 'TRNM_HIA_CURRENT_GRAPH_INCOMING_ROOT'), ('publication_parent', 'publication_parent_root', 'TRNM_HIA_CURRENT_GRAPH_PUBLICATION_PARENT_ROOT'), ('subreaper', 'subreaper_root', 'TRNM_HIA_CURRENT_GRAPH_SUBREAPER_ROOT'), ('T', 'bounded_root', 'TRNM_HIA_CURRENT_GRAPH_BOUNDED_ROOT'), ('S', 'arm_child_root', 'TRNM_HIA_CURRENT_GRAPH_ARM_CHILD_ROOT'), ('D', 'subreaper_parent_root', 'TRNM_HIA_CURRENT_GRAPH_SUBREAPER_PARENT_ROOT'), ('N', 'node_parent_root', 'TRNM_HIA_CURRENT_GRAPH_NODE_PARENT_ROOT'), ('phase2', 'phase2_root', 'TRNM_HIA_CURRENT_GRAPH_PHASE2_ROOT'), ('predecessor', 'predecessor_root', 'TRNM_HIA_CURRENT_GRAPH_PREDECESSOR_ROOT'))
GRAPH_FIELDS = frozenset((
    "schema", "source_root", "expected_head", "source_tree", "historical_commit", "historical_tree",
    "historical_root", "historical_roots", "historical_domains", "phase2_commit", "phase2_tree",
    "authority", "normalized_graph_archive", "full_source_binding", "reader_closure",
    "main_source_epoch", "current_product_inputs", "default_normalized_graph", "producer_lock",
    "workspace_members", "locked_registry_packages", "resolved_registry_packages",
    "native_execution_qualified", "whole_chain_native", "graph_keys", "normalized_graphs",
    "selected_consumers", "authority_graph_count", "metadata_capture_contract"))
METADATA_FIELDS = frozenset((
    "schema", "expected_head", "source_graph", "normalized_graph", "workspace_members",
    "resolved_registry_packages", "locked_registry_packages", "locked_archives", "historical_domains",
    "main_source_epoch", "current_product_inputs", "metadata_value_verified",
    "raw_command_receipt_required", "registry_extracted_sources_verified", "native_execution_qualified"))
GRAPH_KEYS = frozenset(period + "_" + family + "_" + mode
    for period in ("old", "current") for family in ("workspace", "fuzz") for mode in ("default", "all")) | frozenset((
    "current_executor_profile_only", "current_executor_native_both",
    "current_bench_profile_only", "current_bench_native_both"))

def source_identity_record(value):
    return (type(value) is dict and set(value) == {"bytes", "sha256", "git_blob"}
            and identity_record({"bytes": value["bytes"], "sha256": value["sha256"]})
            and type(value["git_blob"]) is str and re.fullmatch(r"[0-9a-f]{40}", value["git_blob"]) is not None)
PROFILE = {"input_schema": INPUT_SCHEMA, "metadata_schema": METADATA_SCHEMA,
           "authority": "scripts/ci/hia_exact_ci_graph_v66.py",
           "document_controls": "scripts/ci/test_hia_generation_feature_metadata_v66.py",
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
    require(type(graph) is dict and set(graph) == GRAPH_FIELDS and graph.get("schema") == GRAPH_SCHEMA,
            "Generation V66 requires the complete separately admitted main source graph")
    for key in ("workspace_members", "locked_registry_packages", "resolved_registry_packages"):
        require(type(graph.get(key)) is int and graph[key] > 0, "Graph denominator must be an exact positive integer: " + key)
    for key in ("authority", "normalized_graph_archive", "full_source_binding", "default_normalized_graph",
                "producer_lock", "main_source_epoch", "current_product_inputs"):
        require(identity_record(graph.get(key)), "Complete V66 identity required: " + key)
    for key in ("expected_head", "source_tree"):
        require(type(graph[key]) is str and re.fullmatch(r"[0-9a-f]{40}", graph[key]) is not None,
                "Actual source head/tree identity required: " + key)
    require(graph.get("native_execution_qualified") is False and graph.get("whole_chain_native") is False,
            "Graph observation cannot supply native execution qualification")
    roots = graph.get("historical_roots")
    require(type(roots) is dict and set(roots) == {row[0] for row in ROOT_PARAMETERS},
            "Eleven separately verified historical roots are required")
    paths = [graph.get("source_root"), *roots.values()]
    require(all(type(value) is str and Path(value).is_absolute() and Path(value).as_posix() == value
                and ".." not in Path(value).parts for value in paths),
            "Current and historical roots must have canonical absolute spellings")
    require(all(left != right and not Path(left).is_relative_to(right) and not Path(right).is_relative_to(left)
                for index, left in enumerate(paths) for right in paths[index + 1:]),
            "Current and historical roots must be independent")
    require(graph["historical_root"] == roots["baseline"]
            and graph["historical_commit"] == ROOTS["baseline"][0]
            and graph["historical_tree"] == ROOTS["baseline"][1], "The genuine C1 root identity differs")
    require(type(graph.get("historical_domains")) is dict and set(graph["historical_domains"]) == set(ROOTS),
            "Four separately verified historical graph domains are required")
    for role, (head, tree) in ROOTS.items():
        row = graph["historical_domains"][role]
        require(type(row) is dict and set(row) == {"head", "tree", "artifacts", "source_maps", "normalized_payload"}
                and row["head"] == head and row["tree"] == tree
                and type(row["artifacts"]) is dict and bool(row["artifacts"])
                and all(type(name) is str and source_identity_record(pin) for name, pin in row["artifacts"].items())
                and identity_record(row["source_maps"]) and identity_record(row["normalized_payload"]),
                "Wrong complete genuine historical graph domain: " + role)
    require(graph.get("phase2_commit") == "56eb81595334cead1980e5efc7a1370cd2175728"
            and graph.get("phase2_tree") == "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6",
            "The independent phase2 source root is required")
    require(type(graph["reader_closure"]) is dict and bool(graph["reader_closure"])
            and all(type(name) is str and identity_record(pin) for name, pin in graph["reader_closure"].items()),
            "Complete current committed reader identities are required")
    require(type(graph["graph_keys"]) is list and graph["graph_keys"] == sorted(GRAPH_KEYS)
            and type(graph["normalized_graphs"]) is dict and set(graph["normalized_graphs"]) == GRAPH_KEYS
            and all(identity_record(pin) for pin in graph["normalized_graphs"].values())
            and type(graph["authority_graph_count"]) is int and graph["authority_graph_count"] == 12
            and same(graph["metadata_capture_contract"],
                     {"metadata_commands": 12, "tool_version_commands": 2, "raw_streams": 28})
            and type(graph["selected_consumers"]) is dict and set(graph["selected_consumers"]) == {
                "current_executor_profile_only", "current_executor_native_both",
                "current_bench_profile_only", "current_bench_native_both"},
            "The full twelve-role graph and raw capture contract are required")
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
    require(type(observation) is dict and set(observation) == METADATA_FIELDS
            and observation.get("schema") == METADATA_SCHEMA, "Main metadata must keep its complete namespace")
    for key in ("workspace_members", "resolved_registry_packages", "locked_registry_packages"):
        require(type(observation.get(key)) is int and observation[key] == graph[key],
                "Metadata denominator differs from the exact graph: " + key)
    require(observation.get("expected_head") == graph.get("expected_head")
            and same(observation.get("source_graph"), identity(encoded(graph)))
            and same(observation.get("normalized_graph"), graph["default_normalized_graph"])
            and same(observation.get("historical_domains"), identity(encoded(graph["historical_domains"])))
            and same(observation.get("main_source_epoch"), graph["main_source_epoch"])
            and same(observation.get("current_product_inputs"), graph["current_product_inputs"])
            and observation.get("metadata_value_verified") is True
            and observation.get("raw_command_receipt_required") is True
            and observation.get("registry_extracted_sources_verified") is False
            and observation.get("native_execution_qualified") is False,
            "Metadata is not bound to the complete current source graph")
    archives = observation.get("locked_archives")
    require(type(archives) is dict and len(archives) == graph["locked_registry_packages"]
            and all(type(name) is str and identity_record(pin) for name, pin in archives.items()),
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
    require(same(identity(raw), READER_IDENTITY), "Current V66 input reader bytes differ")
    rows = [row for row in tree.split(b"\0") if row]
    require(len(rows) == 1, "Unique committed V66 input reader required")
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
            and before.st_nlink == 1, "Current V66 input reader must be an ordinary unaliased file")
    raw = path.read_bytes()
    verify_tracked_reader(raw, before.st_mode, git(root, "ls-tree", "-z", expected_head, "--", CURRENT_INPUTS),
                          expected_head, git(root, "rev-parse", "HEAD").decode().strip())
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid", "st_gid", "st_mtime_ns", "st_ctime_ns")
    require(tuple(getattr(before, key) for key in fields) == tuple(getattr(after, key) for key in fields),
            "Current V66 input reader changed during admission")
    module = types.ModuleType("trnm_generation_current_v66_input_reader")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.__file__ == str(path), "Current input reader changed its source path")
    return module
