#!/usr/bin/env python3
"""Finite V62 -> Oracle ID Cargo/source successor, metadata qualification only.

Generation requires eight real locked/offline metadata commands and complete
before/after source, tools, official archive and historical authority intervals.
The current authority pin is deliberately unset until final publication inputs
are frozen and an actual generation is reviewed. No V62 native result qualifies
this source, and the original 69/8/31/4 execution domain is not expanded here.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import io
import json
import os
import re
import sys
import tomllib
from pathlib import Path

import hia_exact_ci_graph_v58 as core
import hia_exact_ci_graph_v62 as predecessor

SCHEMA = "trnm.current-cargo-graph-observation.v63"
AUTHORITY = "config/pon/hia-current-cargo-graph-v63.json"
# A final real generation must be reviewed before verification can be enabled.
AUTHORITY_SHA = "b038902f0c16be9e1d821f74b2950451ce14127132f826de8654cc7e242337b6"
GRAPHS = "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz"
OLD = "47c6cd96499f945985fa022f06e4b20816b1fdb7"
OLD_TREE = "aa4c6eae8298697c5fdfeea315db024794ec02ed"
DISPATCHER = ".github/workflows/hia-current-cargo-graph-v56.yml"
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v63/historical-v62-dispatcher.yml"
FEATURE = "oracle-id-candidate"
ORACLE = "trillionnium/crates/trnm-oracle/"
ORACLE_ID = "local:crates/trnm-oracle@0.1.0"
SHA2_ID = "registry+https://github.com/rust-lang/crates.io-index#sha2@0.10.9"
CHANGED = frozenset((ORACLE + "Cargo.toml",))
TARGET_CHANGES = frozenset((ORACLE + "src/lib.rs",))
TARGET_ADDITIONS = frozenset((ORACLE + "build.rs",))
ORACLE_INPUTS = (
    "hia/components.json",
    "hia/platform/oracle_id_callable_v1/CONTRACT.md",
    "hia/platform/oracle_id_callable_v1/binding.rs",
    "hia/platform/oracle_id_callable_v1/entry.hepta",
    "hia/platform/oracle_id_callable_v1/oracle_id.h",
    "hia/platform/oracle_id_callable_v1/static_build.py",
    "hia/platform/oracle_id_consumer_v1/CONTRACT.md",
    "hia/platform/oracle_id_consumer_v1/publish.py",
    "hia/platform/oracle_id_consumer_v1/qualify.py",
    "hia/src/codec/json_primitives.hepta",
    "hia/src/control_plane/core.hepta",
    "hia/src/crypto/sha256_stream.hepta",
    "hia/src/oracle/values.hepta",
    "hia/tests/c_oracle_id_callable.c",
    "hia/tests/native_support.py",
    "hia/tests/oracle_cases.py",
    "hia/tests/oracle_native.py",
    "hia/tests/oracle_original.rs",
    "hia/tests/rust_oracle_id_callable.rs",
    "hia/tests/test_oracle.py",
    "hia/tests/test_oracle_id_callable.py",
    "hia/tests/test_oracle_id_consumer.py",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    ORACLE + "Cargo.toml",
    ORACLE + "build.rs",
    ORACLE + "src/id_hia.rs",
    ORACLE + "src/lib.rs",
)
ORACLE_OUTPUTS = (ORACLE + "native/oracle_id_selfhost.hex",
                  ORACLE + "native/oracle_id_selfhost.manifest")
ORACLE_DOCUMENT_TARGET_INPUTS = frozenset((
    "trillionnium/Cargo.lock", "trillionnium/Cargo.toml", ORACLE + "Cargo.toml",
    ORACLE + "build.rs", ORACLE + "src/lib.rs",
))
ORACLE_ADDED_INPUTS = frozenset((
    "hia/platform/oracle_id_callable_v1/CONTRACT.md",
    "hia/platform/oracle_id_callable_v1/binding.rs",
    "hia/platform/oracle_id_callable_v1/entry.hepta",
    "hia/platform/oracle_id_callable_v1/oracle_id.h",
    "hia/platform/oracle_id_callable_v1/static_build.py",
    "hia/platform/oracle_id_consumer_v1/CONTRACT.md",
    "hia/platform/oracle_id_consumer_v1/publish.py",
    "hia/platform/oracle_id_consumer_v1/qualify.py",
    "hia/tests/c_oracle_id_callable.c",
    "hia/tests/rust_oracle_id_callable.rs",
    "hia/tests/test_oracle_id_callable.py",
    "hia/tests/test_oracle_id_consumer.py",
    ORACLE + "src/id_hia.rs",
))
EXTRA_POLICY = {path: "unchanged" for path in predecessor.EXTRA_POLICY}
EXTRA_POLICY.update({
    "hia/components.json": "changed",
    "hia/platform/mempool_durable_node_v1/test_runner.py": "changed",
    "trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest": "changed",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.manifest": "changed",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest": "changed",
})
EXTRA_POLICY.update({path: ("added" if path in ORACLE_ADDED_INPUTS else "unchanged")
                     for path in ORACLE_INPUTS
                     if path not in ORACLE_DOCUMENT_TARGET_INPUTS and path != "hia/components.json"})
EXTRA_POLICY.update({path: "added" for path in ORACLE_OUTPUTS})
EXTRA_POLICY.update({
    ".github/workflows/hia-oracle-id-v1.yml": "added",
    "hia/tests/test_mempool_durable_node_cwd.py": "added",
})
RUNNERS = ("scripts/ci/hia_exact_ci_graph_v63.py", "scripts/ci/test_hia_exact_ci_graph_v63.py",
           "scripts/ci/test_hia_exact_ci_graph_v63_observed.py",
           DISPATCHER, ".github/workflows/hia-current-cargo-graph-v63.yml")
V62_FROZEN = {
    "scripts/ci/hia_exact_ci_graph_v62.py": "e310ce9bf21517408499ee5a11968fed29b095368ef5162cbc1c457bea11937e",
    "scripts/ci/test_hia_exact_ci_graph_v62.py": "a120c0b67e2dd9adfff249b4bab8b0ead0ec7444dfa6688561bbd883bb9152d1",
    "scripts/ci/hia_current_v61_history_v1.py": "fe8a7b05a8a737773454366852e8def7aba6831826179ac7bf7a8f23464c3efe",
    "scripts/ci/test_hia_current_v61_history_v1.py": "96225a70ad78eaf97c0e992462aed31945d971fcda3193aa78bee6a17698f147",
    ".github/workflows/hia-current-cargo-graph-v62.yml": "e7c3ee86885f7b4bdbe05f4c2df8c3f87bf5212198dd495cae4e384bb8169d80",
}
HISTORICAL_AUTHORITIES = predecessor.HISTORICAL_AUTHORITIES | V62_FROZEN | {
    predecessor.AUTHORITY: predecessor.AUTHORITY_SHA,
    predecessor.GRAPHS: "610729f4bd162bbef68fff3e802d3b3699daa1d41e850a6cf50c0516af92e107",
    HISTORICAL_WORKFLOW: "4b55ce200465158a5b1e053111b27ce9dd45d8653e9e5cec59e5e3d1f82d5e9f",
}
WORKSPACE, LOCK = core.WORKSPACE, core.LOCK
FUZZ_MANIFEST, FUZZ_LOCK = core.FUZZ_MANIFEST, core.FUZZ_LOCK
GRAPH_KEYS = core.GRAPH_KEYS
README_PATHS = core.BASE_README_PATHS
ident, blob, canonical, read_regular, strict_json, git, bind = (
    core.ident, core.blob, core.canonical,
    core.read_regular, core.strict_json, core.git, core.bind,
)
docs, summary, archive_union = core.docs, core.summary, core.archive_union


def retained_authority(root):
    """Read the frozen complete V62 authority, never a count-only substitute."""
    for path, digest in V62_FROZEN.items():
        need(ident(read_regular(Path(root) / path, 8 << 20))["sha256"] == digest,
             "retained V62 source changed: " + path)
    need(Path(predecessor.__file__).resolve(strict=True) ==
         Path(root).resolve(strict=True) / predecessor.RUNNERS[0],
         "retained V62 authority belongs to another checkout")
    return predecessor.authority(root)


def need(condition, message):
    if not condition:
        raise ValueError("V63 graph: " + message)


def source_identity(raw):
    return ident(raw) | {"git_blob": blob(raw)}


def manifest_transition(old, current):
    need(set(old) == set(current), "manifest document roster differs")
    need({path for path in old if old[path] != current[path]} == CHANGED,
         "only the reviewed Oracle feature/build manifest may differ")
    path = ORACLE + "Cargo.toml"
    before, after = tomllib.loads(old[path].decode()), tomllib.loads(current[path].decode())
    need("features" not in before and "build-dependencies" not in before
         and "build" not in before["package"] and before["dependencies"].get("sha2") == "0.10",
         "baseline Oracle default/build/dependency declaration differs")
    expected = copy.deepcopy(before)
    expected["package"]["build"] = "build.rs"
    expected["features"] = {FEATURE: ["dep:sha2"]}
    expected["build-dependencies"] = {"sha2": {"version": "0.10", "optional": True}}
    need(expected == after, "unreviewed Oracle manifest/default/runtime-dependency transition")
    return {path: {"old": source_identity(old[path]), "current": source_identity(current[path]),
                   "added_features": {FEATURE: ["dep:sha2"]},
                   "added_build_dependencies": {"sha2": {"version": "0.10", "optional": True}},
                   "added_build_target": "build.rs", "default_route_changed": False,
                   "normal_dependency_declarations_changed": False}}

def expected_oracle_package(original):
    owner = copy.deepcopy(original)
    need(owner["id"] == ORACLE_ID and owner["source"] is None and owner["features"] == {},
         "baseline Oracle feature owner differs")
    normal = [d for d in owner["dependencies"] if d["name"] == "sha2" and d["kind"] is None]
    need(len(normal) == 1 and normal[0] == {
        "features": [], "kind": None, "name": "sha2", "optional": False,
        "registry": None, "rename": None, "req": "^0.10",
        "source": "registry+https://github.com/rust-lang/crates.io-index",
        "target": None, "uses_default_features": True},
        "baseline normal sha2 dependency differs")
    dependency = copy.deepcopy(normal[0])
    dependency.update(kind="build", optional=True)
    need(not any(d["kind"] == "build" for d in owner["dependencies"]),
         "baseline Oracle already has a build dependency")
    owner["dependencies"] = sorted(owner["dependencies"] + [dependency], key=canonical)
    owner["features"][FEATURE] = ["dep:sha2"]
    need(not any(t["kind"] == ["custom-build"] for t in owner["targets"]),
         "baseline Oracle already has a custom-build target")
    target = {"crate_types": ["bin"], "doc": False, "doctest": False, "edition": "2021",
              "kind": ["custom-build"], "name": "build-script-build",
              "src_path": "@workspace/crates/trnm-oracle/build.rs", "test": False}
    owner["targets"] = sorted(owner["targets"] + [target], key=canonical)
    return owner


def expected_oracle_node(original, mode):
    need(mode in ("default", "all"), "unreviewed Oracle metadata mode")
    node = copy.deepcopy(original)
    need(node["id"] == ORACLE_ID and node["features"] == [], "baseline Oracle node differs")
    if mode == "all":
        node["features"] = [FEATURE]
        edges = [edge for edge in node["deps"] if edge["name"] == "sha2"]
        need(len(edges) == 1 and edges[0] == {
            "dep_kinds": [{"kind": None, "target": None}], "name": "sha2", "pkg": SHA2_ID},
            "baseline Oracle sha2 resolve edge differs")
        edges[0]["dep_kinds"] = [{"kind": "build", "target": None},
                                 {"kind": None, "target": None}]
        node["deps"] = sorted(node["deps"], key=canonical)
    return node


def graph_transition(graphs):
    need(set(graphs) == GRAPH_KEYS, "eight-graph roster differs")
    result = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            core._denominator(old, family, mode)
            row = summary(current)
            counts = ((30, 187 if mode == "default" else 192,
                       157 if mode == "default" else 162, 480)
                      if family == "workspace" else (1, 155, 142, 416))
            need((row["workspace_members"], row["packages"], row["active_registry_packages"],
                  row["local_targets"]) == counts and row["nodes"] == row["packages"],
                 "complete current workspace/fuzz graph denominators differ")
            expected = copy.deepcopy(old)
            owners = [index for index, p in enumerate(expected["packages"]) if p["name"] == "trnm-oracle"]
            if family == "fuzz":
                need(not owners, "the actual fuzz dependency graph must not gain Oracle")
            else:
                need(len(owners) == 1, "baseline Oracle owner is not unique")
                index = owners[0]
                expected["packages"][index] = expected_oracle_package(expected["packages"][index])
                nodes = [index for index, n in enumerate(expected["resolve"]["nodes"]) if n["id"] == ORACLE_ID]
                need(len(nodes) == 1, "baseline Oracle node is not unique")
                index = nodes[0]
                expected["resolve"]["nodes"][index] = expected_oracle_node(expected["resolve"]["nodes"][index], mode)
            need(expected == current, "unreviewed package/resolve/target/feature transition: " + key)
            result[key] = core._row_changes(old, current)
    return result

def baseline_binding(graphs, maps, retained_doc, retained_graphs):
    need(set(graphs) == GRAPH_KEYS, "baseline graph roster differs")
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            need(graphs["old_" + key] == retained_graphs["current_" + key],
                 "genuine V62 baseline differs from retained V62 current graph: " + key)
    retained = retained_doc["source_maps"]["current"]
    for field in ("documents", "targets", "readmes"):
        need(maps["old"][field] == retained[field],
             "genuine V62 baseline differs from retained V62 source binding: " + field)
    need(set(predecessor.EXTRA_POLICY) == set(retained["extra"])
         and all(maps["old"]["extra"].get(path) == retained["extra"][path]
                 for path in predecessor.EXTRA_POLICY),
         "genuine V62 supplemental inputs differ from retained V62 current")
    return {"commit": OLD, "tree": OLD_TREE, "v62_authority_sha256": predecessor.AUTHORITY_SHA,
            "old_graphs_equal_v62_current": True, "old_bound_sources_equal_v62_current": True,
            "old_supplemental_inputs_equal_v62_current": True,
            "historical_v62_qualifies_current": False, "v59_authority_used": False}


def target_paths(graphs, period="current"):
    need(period in ("old", "current") and set(graphs) == GRAPH_KEYS,
         "target graph period/roster differs")
    paths = sorted({t["src_path"].replace("@workspace/", "trillionnium/", 1)
                    .removeprefix("@repository/")
                    for key, graph in graphs.items() if key.startswith(period + "_")
                    for package in graph["packages"] if package["source"] is None
                    for t in package["targets"]})
    need(len(paths) == (482 if period == "old" else 483)
         and all(path.startswith(("trillionnium/crates/", "tests/fuzz/"))
                 and ".." not in Path(path).parts for path in paths),
         "exact current unique target roster differs")
    return paths

def _bind_records(root, commit, records):
    names = sorted(records)
    tree = {}
    for row in git(root, "ls-tree", "-rz", commit, "--", *names, raw=True).split(b"\0"):
        if row:
            metadata, path = row.split(b"\t", 1)
            tree[path.decode()] = tuple(metadata.decode().split())
    for path, record in records.items():
        if record is None:
            need(path not in tree and not (root / path).exists() and not (root / path).is_symlink(), "expected absent baseline source exists: " + path)
            continue
        mode = format((root / path).stat().st_mode & 0o7777, "o")
        need(mode in ("644", "755") and tree.get(path) == ("100" + mode, "blob", record["git_blob"]),
             "actual committed bytes/mode differ: " + path)


def supplemental_transition(maps):
    need(set(maps["old"]["extra"]) == set(maps["current"]["extra"]) == set(EXTRA_POLICY),
         "supplemental source roster differs")
    result = {}
    for path, policy in EXTRA_POLICY.items():
        old, current = maps["old"]["extra"][path], maps["current"]["extra"][path]
        need(current is not None, "current imported source is missing: " + path)
        if policy == "added":
            need(old is None, "new imported source existed in baseline: " + path)
        elif policy == "changed":
            need(old is not None and current != old, "reviewed imported source did not change: " + path)
        elif policy == "unchanged":
            need(old == current, "retained supplemental source changed: " + path)
        else:
            raise ValueError("unreviewed supplemental source policy")
        result[path] = {"policy": policy, "old": old, "current": current}
    return result


def target_transition(maps):
    old, current = maps["old"]["targets"], maps["current"]["targets"]
    need(set(old) < set(current) and set(current) - set(old) == TARGET_ADDITIONS,
         "only the reviewed Oracle build target may be added")
    changed = {path: {"old": old[path], "current": current[path]}
               for path in old if old[path] != current[path]}
    need(set(changed) == TARGET_CHANGES, "unreviewed existing target source byte transition")
    return changed | {path: {"old": None, "current": current[path]} for path in sorted(TARGET_ADDITIONS)}

def source_maps(root, old_root, graphs, committed_head=None, *, before_graph_execution=False):
    old, old_members = docs(old_root)
    current, current_members = docs(root)
    need(len(old_members) == len(current_members) == 30 and old_members == current_members
         and set(old) == set(current) and len(old) == 34, "workspace/fuzz document roster differs")
    manifest_transition(old, current)
    old_targets = target_paths(graphs, "old")
    current_targets = sorted(set(old_targets) | TARGET_ADDITIONS)
    need(not set(old_targets) & TARGET_ADDITIONS and len(current_targets) == 483,
         "reviewed added Oracle target already existed")
    if before_graph_execution:
        need(all(graphs["old_" + family + "_" + mode] == graphs["current_" + family + "_" + mode]
                 for family in ("workspace", "fuzz") for mode in ("default", "all")),
             "pre-command capture requires the genuine unchanged V62 seed")
    else:
        need(target_paths(graphs, "current") == current_targets, "actual Cargo target roster differs")
    maps = {}
    for period, base, documents, names in (
        ("old", old_root, old, old_targets), ("current", root, current, current_targets)):
        targets = {path: source_identity(read_regular(base / path, 16 << 20)) for path in names}
        readmes = {path: source_identity(read_regular(base / path, 4 << 20)) for path in README_PATHS}
        extra = {}
        for path, policy in EXTRA_POLICY.items():
            if period == "old" and policy == "added":
                need(not (base / path).exists() and not (base / path).is_symlink(), "new imported input present in baseline: " + path)
                extra[path] = None
            else:
                extra[path] = source_identity(read_regular(base / path, 16 << 20))
        maps[period] = {"documents": {path: source_identity(raw) for path, raw in sorted(documents.items())},
                        "targets": targets, "readmes": readmes, "extra": extra}
        commit = OLD if period == "old" else committed_head
        if commit is not None:
            _bind_records(base, commit, maps[period]["documents"] | targets | readmes | extra)
    need(maps["old"]["readmes"] == maps["current"]["readmes"], "README source bytes changed")
    current_names = set().union(*(set(rows) for rows in maps["current"].values()))
    need(len(ORACLE_INPUTS) == len(set(ORACLE_INPUTS)) == 31
         and set(ORACLE_INPUTS) | set(ORACLE_OUTPUTS) <= current_names,
         "complete ordinary Oracle input/output source binding is absent")
    target_transition(maps)
    supplemental_transition(maps)
    return old, current, maps

def historical_evidence(root, old_root=None, head=None):
    result = {}
    retained_doc, _ = retained_authority(root)
    need(retained_doc["normalized_graph_archive"]["sha256"] == HISTORICAL_AUTHORITIES[predecessor.GRAPHS],
         "retained V62 graph archive identity differs")
    for path, digest in sorted(HISTORICAL_AUTHORITIES.items()):
        raw = read_regular(root / path, 8 << 20)
        need(ident(raw)["sha256"] == digest, "historical evidence changed: " + path)
        if head is not None:
            bind(root, head, path, raw)
        result[path] = source_identity(raw)
    if old_root is not None:
        originals = {DISPATCHER if path == HISTORICAL_WORKFLOW else path: record
                     for path, record in result.items()}
        tree = {}
        for row in git(old_root, "ls-tree", "-rz", OLD, "--", *sorted(originals), raw=True).split(b"\0"):
            if row:
                metadata, path = row.split(b"\t", 1)
                tree[path.decode()] = tuple(metadata.decode().split())
        for path, record in originals.items():
            entry = tree.get(path)
            need(entry is not None and entry[0] in ("100644", "100755")
                 and entry[1:] == ("blob", record["git_blob"]),
                 "historical evidence is not the genuine V62 baseline Git blob: " + path)
    return result

def _read_graphs(root, doc):
    compressed = read_regular(root / GRAPHS, 8 << 20)
    need(ident(compressed) == doc["normalized_graph_archive"], "graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        payload = stream.read((32 << 20) + 1)
    need(len(payload) <= 32 << 20 and ident(payload) == doc["normalized_graph_payload"],
         "graph payload differs")
    graphs = strict_json(payload)
    need(set(graphs) == GRAPH_KEYS, "normalized graph roster differs")
    return graphs


def authority(root):
    need(type(AUTHORITY_SHA) is str and re.fullmatch("[0-9a-f]{64}", AUTHORITY_SHA) is not None,
         "V63 reviewed authority is not configured; final real generation is required")
    raw = read_regular(root / AUTHORITY, 8 << 20)
    need(ident(raw)["sha256"] == AUTHORITY_SHA, "unreviewed V63 authority")
    doc = strict_json(raw)
    need(doc["schema"] == "trnm.current-cargo-graph-authority.v63"
         and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
         and doc["historical_v62_qualifies_current"] is False and doc["v59_authority_used"] is False
         and doc["native_execution_qualified"] is False, "historical/current qualification scope differs")
    graphs = _read_graphs(root, doc)
    retained_doc, retained_graphs = retained_authority(root)
    need(baseline_binding(graphs, doc["source_maps"], retained_doc, retained_graphs) == doc["baseline_binding"],
         "baseline authority differs")
    need(graph_transition(graphs) == doc["graph_transition"], "graph transition authority differs")
    need(target_transition(doc["source_maps"]) == doc["target_transition"], "target transition authority differs")
    need(supplemental_transition(doc["source_maps"]) == doc["supplemental_transition"],
         "supplemental transition authority differs")
    for period in ("old", "current"):
        need(set(doc["source_maps"][period]["targets"]) == set(target_paths(graphs, period))
             and set(doc["source_maps"][period]["readmes"]) == set(README_PATHS),
             "source identity roster differs")
    names = set().union(*(set(rows) for rows in doc["source_maps"]["current"].values()))
    need(set(ORACLE_INPUTS) | set(ORACLE_OUTPUTS) <= names,
         "complete ordinary Oracle input/output authority is absent")
    need({key: summary(graph) for key, graph in graphs.items()} == doc["graph_summaries"],
         "graph summaries differ")
    need(historical_evidence(root) == doc["historical_evidence"], "historical evidence roster differs")
    return doc, graphs

def _source_tree_admission(root, old_root):
    need(root != old_root and root not in old_root.parents and old_root not in root.parents,
         "independent source roots required")
    for base in (root, old_root):
        need(git(base, "rev-parse", "--show-toplevel") == str(base), "source root is not the actual Git root")
    need(git(old_root, "rev-parse", "HEAD") == OLD
         and git(old_root, "rev-parse", "HEAD^{tree}") == OLD_TREE
         and not git(old_root, "status", "--porcelain=v1", "--untracked-files=no"),
         "genuine pristine qualified phase2 baseline required")
    head = git(root, "rev-parse", "HEAD")
    need(re.fullmatch("[0-9a-f]{40}", head) is not None, "current Git head required")
    return head


COMPILER_LOCK = "hia/toolchain.lock.json"
COMPILER_PIN = {
    "repository": "TrillionniumFoundation/Hepta",
    "revision": "f33d8da316de8fdf27b504371f1a5310997ff548",
    "language_schema": "hepta.hia.program.v8",
    "assembly_schema": "hia-asm.v1",
    "target": "x86_64-linux-gnu",
}


def _pinned_compiler_sources(root, modules):
    """Admit loaded upstream modules against the prepared compiler Git root.

    These modules are an independently pinned compiler input, not Chain graph
    readers. Names alone never grant an exception to current-root admission.
    """
    pin_bytes = read_regular(root / COMPILER_LOCK, 1 << 20)
    need(strict_json(pin_bytes) == COMPILER_PIN, "prepared compiler source pin differs")
    _bind_records(root, git(root, "rev-parse", "HEAD"),
                  {COMPILER_LOCK: source_identity(pin_bytes)})
    configured = os.environ.get("HIA_TOOLCHAIN_ROOT")
    need(type(configured) is str and bool(configured),
         "loaded compiler imports require the prepared compiler root")
    compiler = Path(configured)
    need(compiler.is_absolute() and ".." not in compiler.parts
         and compiler.resolve(strict=True) == compiler and compiler.is_dir(),
         "prepared compiler root is not canonical")
    revision = COMPILER_PIN["revision"]
    need(git(compiler, "rev-parse", "--show-toplevel") == str(compiler)
         and git(compiler, "rev-parse", "HEAD") == revision
         and not git(compiler, "status", "--porcelain=v1", "--untracked-files=no"),
         "prepared compiler root differs from its complete pinned Git source")
    loaded = {name: module for name, module in modules.items()
              if name == "hepta" or name.startswith("hepta.")}
    need("hepta" in loaded, "loaded compiler package is absent")
    sources = {}
    for name, module in loaded.items():
        need(re.fullmatch(r"hepta(?:\.[A-Za-z_][A-Za-z0-9_]*)*", name) is not None
             and getattr(module, "__name__", None) == name,
             "loaded compiler module name is not its exact package identity")
        spec = getattr(module, "__spec__", None)
        need(spec is not None and spec.name == name,
             "loaded compiler module spec belongs to another name")
        package = spec.submodule_search_locations is not None
        relative = name.replace(".", "/") + ("/__init__.py" if package else ".py")
        path = compiler / relative
        need(getattr(module, "__file__", None) == str(path)
             and spec.origin == str(path)
             and getattr(module, "__package__", None)
                 == (name if package else name.rpartition(".")[0]),
             "loaded compiler module origin differs from the prepared root")
        if package:
            expected = (str(path.parent),)
            need(tuple(getattr(module, "__path__", ())) == expected
                 and tuple(spec.submodule_search_locations) == expected,
                 "loaded compiler package search path escapes the prepared root")
        sources[relative] = source_identity(read_regular(path, 8 << 20))
    _bind_records(compiler, revision, sources)
    need({name: source_identity(read_regular(compiler / name, 8 << 20))
          for name in sources} == sources
         and read_regular(root / COMPILER_LOCK, 1 << 20) == pin_bytes
         and git(compiler, "rev-parse", "HEAD") == revision
         and not git(compiler, "status", "--porcelain=v1", "--untracked-files=no"),
         "loaded compiler source interval changed")
    return {"root": str(compiler), "revision": revision, "sources": sources}


def _runner_sources(root, require_runners=False):
    names = set(HISTORICAL_AUTHORITIES)
    names.add(predecessor.GRAPHS)
    modules = dict(sys.modules)
    compiler_loaded = False
    for name, module in modules.items():
        path = getattr(module, "__file__", None)
        if path and Path(path).name.startswith("hia_") and Path(path).suffix == ".py":
            actual = Path(path).resolve(strict=True)
            if actual.is_relative_to(root / "scripts/ci"):
                names.add(actual.relative_to(root).as_posix())
            else:
                need(name.startswith("hepta.")
                     and getattr(module, "__name__", None) == name,
                     "graph import escapes current source root")
                compiler_loaded = True
    if compiler_loaded:
        _pinned_compiler_sources(root, modules)
    names.add(COMPILER_LOCK)
    need(Path(__file__).resolve() == root / RUNNERS[0], "executing V63 runner differs")
    for path in RUNNERS:
        if require_runners or (root / path).exists():
            names.add(path)
    return {path: source_identity(read_regular(root / path, 8 << 20)) for path in sorted(names)}

def verify_documents(root, old_root, head, doc):
    need(re.fullmatch("[0-9a-f]{40}", head) is not None
         and _source_tree_admission(root, old_root) == head, "exact current Git head differs")
    need(not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "tracked current source drift")
    graphs = _read_graphs(root, doc)
    old, current, maps = source_maps(root, old_root, graphs, committed_head=head)
    need(maps == doc["source_maps"], "exact historical/current source binding differs")
    need(manifest_transition(old, current) == doc["manifest_transition"], "manifest transition differs")
    locks = {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
             "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)}
    need(locks == doc["registry_transition"], "exact registry locks differ")
    need(historical_evidence(root, old_root, head) == doc["historical_evidence"], "retained evidence differs")
    obsolete = core.predecessor.OLD_WORKFLOW
    need(not (root / obsolete).exists() and not git(root, "ls-tree", head, obsolete),
         "obsolete V55 current-only workflow remains active")
    runners = {path: source_identity(read_regular(root / path, 8 << 20))
               for path in (*RUNNERS, AUTHORITY, GRAPHS)}
    _bind_records(root, head, runners)
    return old, current, {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
                          "historical_commit": OLD, "historical_tree": OLD_TREE,
                          "maps": maps, "runners": runners}


def _new_capture(output, root, old_root, home, mode):
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    receipt = {"schema": "trnm.current-cargo-graph-capture.v63", "status": "RUNNING", "mode": mode,
               "root": str(root), "historical_root": str(old_root), "cargo_home": str(home),
               "commands": [], "native_execution_qualified": False, "fuzz_execution_qualified": False,
               "whole_chain_native": False, "production_activation": False}
    core._write_json(output / "capture.json", receipt)
    return receipt


def generate(root, old_root, home, output):
    core._fresh_output(output, root, old_root)
    receipt = _new_capture(output, root, old_root, home, "generate")
    try:
        receipt["input_base_head"] = _source_tree_admission(root, old_root)
        retained_doc, retained_graphs = retained_authority(root)
        evidence = historical_evidence(root, old_root)
        seed = core._seed_graphs(retained_graphs)
        old, current, before = source_maps(root, old_root, seed, before_graph_execution=True)
        receipt["source_before"] = before
        receipt["runner_sources_before"] = _runner_sources(root)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(output, receipt, root, home)
        archives = archive_union(old, current, home)
        receipt["registry_archives_before"] = archives
        graphs = core._actual_graphs(output, receipt, root, old_root, home)
        baseline = baseline_binding(graphs, before, retained_doc, retained_graphs)
        transition = graph_transition(graphs)
        old_after, current_after, after = source_maps(root, old_root, graphs)
        receipt["source_after"] = after
        need((old_after, current_after, after) == (old, current, before), "source interval changed during metadata")
        receipt["runner_sources_after"] = _runner_sources(root)
        receipt["tools_after"] = core._tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        receipt["registry_archives_after"] = archive_union(old, current, home)
        need(receipt["registry_archives_after"] == archives
             and historical_evidence(root, old_root) == evidence
             and retained_authority(root) == (retained_doc, retained_graphs), "historical/archive interval changed")
        need(_source_tree_admission(root, old_root) == receipt["input_base_head"], "Git source interval changed")
        core._readback_commands(output, receipt)
        payload = canonical(graphs)
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(payload)
        compressed = buffer.getvalue()
        (output / "normalized-graphs.json.gz").write_bytes(compressed)
        doc = {"schema": "trnm.current-cargo-graph-authority.v63", "historical_commit": OLD,
               "historical_tree": OLD_TREE, "historical_v62_qualifies_current": False,
               "v59_authority_used": False, "native_execution_qualified": False,
               "source_maps": before, "historical_evidence": evidence,
               "manifest_transition": manifest_transition(old, current),
               "registry_transition": {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
                                       "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)},
               "registry_archives": archives, "normalized_graph_archive": ident(compressed),
               "normalized_graph_payload": ident(payload),
               "graph_summaries": {key: summary(graph) for key, graph in sorted(graphs.items())},
               "baseline_binding": baseline, "graph_transition": transition,
               "target_transition": target_transition(before),
               "supplemental_transition": supplemental_transition(before)}
        authority_identity = core._write_json(output / "authority.json", doc, exclusive=True)
        need(ident(read_regular(output / "authority.json", 8 << 20)) == authority_identity
             and read_regular(output / "normalized-graphs.json.gz", 8 << 20) == compressed,
             "generated authority readback differs")
        receipt.update(status="GENERATED_V63_EIGHT_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
                       exact_committed_current_qualified=False, metadata_command_count=8,
                       authority={"path": "authority.json", **authority_identity},
                       normalized_graph_archive={"path": "normalized-graphs.json.gz", **ident(compressed)})
        core._write_json(output / "capture.json", receipt)
        return receipt
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        core._write_json(output / "capture.json", receipt)
        raise


def verify(root, old_root, home, head, output, mode="local"):
    need(mode in ("local", "hosted"), "unreviewed verification mode")
    core._fresh_output(output, root, old_root)
    capture_dir = output.with_name(output.name + ".commands")
    core._fresh_output(capture_dir, root, old_root)
    arch, hosting = core.prior.hosted_binding(root, head, mode)
    doc, graphs = authority(root)
    old, current, binding = verify_documents(root, old_root, head, doc)
    archives = archive_union(old, current, home)
    need(archives == doc["registry_archives"], "locked registry archives differ")
    receipt = _new_capture(capture_dir, root, old_root, home, mode)
    try:
        receipt["source_before"] = binding
        receipt["runner_sources_before"] = _runner_sources(root, require_runners=True)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(capture_dir, receipt, root, home)
        actual = core._actual_graphs(capture_dir, receipt, root, old_root, home)
        need(actual == graphs, "actual locked eight-graph set differs")
        targets = {}
        for period, base, commit in (("old", old_root, OLD), ("current", root, head)):
            for family in ("workspace", "fuzz"):
                for graph_mode in ("default", "all"):
                    key = period + "_" + family + "_" + graph_mode
                    targets[key] = (core.v49.verify_target_bytes(base, base, commit, actual[key])
                                    if family == "workspace" else
                                    core.verify_fuzz_targets(base, base, commit, actual[key]))
                    need(targets[key] == ((479 if period == "old" else 480) if family == "workspace" else 416), "bound target count differs")
        need(verify_documents(root, old_root, head, doc) == (old, current, binding), "source interval changed")
        receipt["source_after"] = binding
        need(authority(root) == (doc, graphs) and archive_union(old, current, home) == archives,
             "authority/archive interval changed")
        receipt["runner_sources_after"] = _runner_sources(root, require_runners=True)
        receipt["tools_after"] = core._tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        need(_source_tree_admission(root, old_root) == head
             and core.prior.hosted_binding(root, head, mode) == (arch, hosting)
             and not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "Git/hosted interval changed")
        core._readback_commands(capture_dir, receipt)
        receipt.update(status="PASS_EXACT_COMMITTED_V63_METADATA_CAPTURE", metadata_command_count=8,
                       exact_committed_current_qualified=True)
        capture_identity = core._write_json(capture_dir / "capture.json", receipt)
        report = {"schema": SCHEMA, "status": "CURRENT_V63_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
                  "mode": mode, "hosted_interval": hosting, "metadata_host_architecture": arch,
                  "historical_v62_qualifies_current": False, "v59_authority_used": False,
                  "native_execution_qualified": False, "physical_arm64_qualified": False,
                  "fuzz_execution_qualified": False, "sqlite_writer_qualified": False,
                  "production_activation": False, "whole_chain_native": False,
                  "source_binding": binding, "graphs": {key: summary(graph) for key, graph in actual.items()},
                  "target_files_bound": targets, "registry_archives": archives,
                  "manifest_transition": doc["manifest_transition"], "target_transition": doc["target_transition"],
                  "supplemental_transition": doc["supplemental_transition"],
                  "baseline_binding": doc["baseline_binding"], "graph_transition": doc["graph_transition"],
                  "capture": {"path": str(capture_dir / "capture.json"), **capture_identity}}
        output.parent.mkdir(parents=True, exist_ok=True)
        core._write_json(output, report, exclusive=True)
        return report
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        core._write_json(capture_dir / "capture.json", receipt)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--head")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("generate", "local", "hosted"), default="local")
    args = parser.parse_args()
    root, old_root, home = (path.resolve(strict=True) for path in (args.root, args.historical_root, args.cargo_home))
    if args.mode == "generate":
        need(args.head is None, "generation cannot claim exact committed-current qualification")
        report = generate(root, old_root, home, args.output.absolute())
    else:
        need(args.head is not None, "exact current head required")
        report = verify(root, old_root, home, args.head, args.output.absolute(), args.mode)
    print(report["status"])


if __name__ == "__main__":
    main()
