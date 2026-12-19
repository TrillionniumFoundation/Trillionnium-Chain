#!/usr/bin/env python3
"""Exact current V33/V37/V39 input and metadata pairs for retained CI consumers.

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

CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v32.py"
V33_READER_IDENTITY = {
    "bytes": 26642,
    "sha256": "5efc111509741359da45d7cac5b1f767e8f55863e49d8f62f8bf157c6957fe97",
}
V37_READER_IDENTITY = {
    "bytes": 27071,
    "sha256": "69512cd118e7ee2908e171e75062aca131ecd66ccc87b6fb33d51d0c40ab24fc",
}
V39_READER_IDENTITY = {
    "bytes": 27240,
    "sha256": "a305928b0d7f2c780184a541e974ebe2714ddaf91a09cf762c622e7b17eda9f5",
}
PROFILES = {
    "trnm.generation-verify-producer-graph.v39": {
        "input_schema": "trnm.hia-public-exact-ci-inputs.v5",
        "metadata_schema": "trnm.generation-verify-default-metadata.v39",
        "authority": "scripts/ci/hia_exact_ci_graph_v39.py",
        "document_controls": "scripts/ci/test_hia_exact_ci_graph_v39.py",
        "document_arguments": ("-v",),
    },
    "trnm.generation-local-mutation-producer-graph.v33": {
        "input_schema": "trnm.hia-public-exact-ci-inputs.v3",
        "metadata_schema": "trnm.generation-local-mutation-default-metadata.v33",
        "authority": "scripts/ci/hia_exact_ci_graph_v33.py",
        "document_controls": "scripts/ci/test_hia_exact_ci_graph_v33.py",
        "document_arguments": ("V33Documents", "-v"),
    },
    "trnm.generation-checked-bulk-fold-producer-graph.v37": {
        "input_schema": "trnm.hia-public-exact-ci-inputs.v4",
        "metadata_schema": "trnm.generation-checked-bulk-fold-default-metadata.v37",
        "authority": "scripts/ci/hia_exact_ci_graph_v37.py",
        "document_controls": "scripts/ci/test_hia_exact_ci_graph_v37.py",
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
            "Only separately admitted current V33, V37 and V39 graphs are supported")
    require(type(graph.get("workspace_members")) is int
            and graph["workspace_members"] == 29
            and type(graph.get("registry_packages")) is int
            and graph["registry_packages"] == 162,
            "The complete current graph roster differs")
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
    require(type(observation) is dict
            and observation.get("schema") == selected["metadata_schema"]
            and type(observation.get("workspace_members")) is int
            and observation["workspace_members"] == 29
            and type(observation.get("active_registry_packages")) is int
            and observation["active_registry_packages"] == 157
            and observation.get("native_feature_default_enabled") is False,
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
    require(observed in (V33_READER_IDENTITY, V37_READER_IDENTITY, V39_READER_IDENTITY),
            "Current input reader differs from every reviewed actual authority")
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
            and bool(mode & 0o111) == (git_mode == "100755"),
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
    module = types.ModuleType("trnm_current_v33_v37_v39_input_reader")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.__file__ == str(path), "Current input reader changed its source root")
    return module
