#!/usr/bin/env python3
"""Exact V61 metadata baseline -> ordinary Executor schedule Cargo successor, metadata only.

V61, V58 and their historical authorities remain immutable. Generation observes eight
real locked Cargo commands on independent source trees. It never qualifies an
uncommitted candidate. Verification repeats those commands on a committed head,
binding manifests, targets, selected imported sources, tools and registry bytes.
Native behavior, process ownership and production activation are separate gates.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import io
import json
import re
import sys
import tomllib
from pathlib import Path

import hia_exact_ci_graph_v58 as core
import hia_exact_ci_graph_v61 as predecessor

SCHEMA = "trnm.current-cargo-graph-observation.v62"
AUTHORITY = "config/pon/hia-current-cargo-graph-v62.json"
# Filled only after the genuine eight-command generation has been reviewed.
AUTHORITY_SHA = "2e07e0f1a2dc3d903864706d768afe8d11b84bc3009f1a2d8919776fac97e046"
GRAPHS = "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz"
OLD = "56eb81595334cead1980e5efc7a1370cd2175728"
OLD_TREE = "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6"
DISPATCHER = ".github/workflows/hia-current-cargo-graph-v56.yml"
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml"
FEATURE = "hia-schedule-native"
EXECUTOR = "local:crates/trnm-executor@0.1.0"
EXECUTOR_MANIFEST = "trillionnium/crates/trnm-executor/Cargo.toml"
EXECUTOR_LIB = "trillionnium/crates/trnm-executor/src/lib.rs"
EXECUTOR_BUILD = "trillionnium/crates/trnm-executor/build.rs"
CHANGED = frozenset((EXECUTOR_MANIFEST,))
TARGET_CHANGES = frozenset((EXECUTOR_LIB,))
TARGET_ADDITIONS = frozenset((EXECUTOR_BUILD,))
# Actual Rust 1.95 Cargo compiler-artifact row; metadata must independently match.
BUILD_TARGET = {"kind": ["custom-build"], "crate_types": ["bin"], "name": "build-script-build",
    "src_path": "@workspace/crates/trnm-executor/build.rs", "edition": "2021",
    "doc": False, "doctest": False, "test": False}
# V48 JSON remains unchanged. Only this historical reader gains a V48.3 successor.
HISTORICAL_ONLY = frozenset(("scripts/ci/hia_current_execution_scope_v48.py",))
EXTRA_POLICY = {path: "unchanged" for path in predecessor.EXTRA_POLICY} | {
    ".github/workflows/hia-executor-schedule-native-v1.yml": "added",
    "config/hia-migration-additions-v2.json": "changed",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md": "changed",
    "hia/platform/executor_schedule_source_v1/publish.py": "added",
    "hia/platform/executor_schedule_source_v1/source_history.py": "added",
    "hia/platform/executor_schedule_source_v1/source-transition.json": "added",
    "hia/platform/executor_schedule_source_v1/README.md": "added",
    "hia/platform/node_integrated_source_v4/publish.py": "added",
    "hia/platform/node_integrated_source_v4/README.md": "added",
    "hia/platform/executor_schedule_arm_source_v1/publish.py": "added",
    "hia/platform/executor_schedule_arm_source_v1/README.md": "added",
    "hia/platform/executor_schedule_native_v1/README.md": "added",
    "hia/platform/executor_schedule_native_v1/abi.h": "added",
    "hia/platform/executor_schedule_native_v1/build.py": "added",
    "hia/platform/executor_schedule_native_v1/c_consumer.c": "added",
    "hia/platform/executor_schedule_native_v1/publish.py": "added",
    "hia/platform/executor_schedule_native_v1/qualify.py": "added",
    "hia/platform/executor_schedule_native_v1/rust_consumer.rs": "added",
    "hia/src/executor/schedule.hepta": "unchanged",
    "hia/src/math/binary64.hepta": "unchanged",
    "hia/tests/oracles/executor_original.rs": "unchanged",
    "hia/tests/oracles/executor_original_sources.json": "unchanged",
    "hia/tests/test_executor_schedule.py": "unchanged",
    "hia/tests/test_executor_schedule_native_publication.py": "added",
    "hia/tests/test_bench_reader_high_water.py": "unchanged",
    "hia/tests/test_executor_schedule_source_publication.py": "added",
    "hia/tests/test_node_integrated_publication_v4.py": "added",
    "hia/tests/test_executor_schedule_arm_source_publication.py": "added",
    "hia/tests/test_migration_external_executor_schedule_witness_paths.py": "added",
    "hia/tools/check_migration.py": "changed",
    "hia/tools/qualify_executor_original.py": "unchanged",
    "scripts/ci/hia_current_execution_scope_v48.py": "changed",
    "scripts/ci/test_hia_current_execution_scope_v48.py": "changed",
    "scripts/ci/README-hia-current-execution-v48.md": "changed",
    "trillionnium/crates/trnm-executor/build_schedule_native.rs": "added",
    "trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.hex": "added",
    "trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.manifest": "added",
    "trillionnium/crates/trnm-executor/src/schedule_native.rs": "added",
    "trillionnium/crates/trnm-executor/src/tests/hot_bucket_tests.rs": "unchanged",
    ".github/workflows/hia-mempool-durable-node-v1.yml": "changed",
    "hia/platform/mempool_durable_node_v1/qualify.py": "changed",
    "hia/tests/test_mempool_durable_node_publication.py": "changed",
    "trillionnium/crates/trnm-pon-node/src/ingress.rs": "changed",
    "trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest": "changed",
}
# The genuine V61 commit and the finite Executor/Node source roster are frozen.
DRAFT_PENDING_FINAL_V61_AND_SCOPE = False
RUNNERS = (
    "scripts/ci/hia_exact_ci_graph_v62.py",
    "scripts/ci/test_hia_exact_ci_graph_v62.py",
    DISPATCHER,
    ".github/workflows/hia-current-cargo-graph-v62.yml",
)
HISTORICAL_AUTHORITIES = predecessor.HISTORICAL_AUTHORITIES | {
    "scripts/ci/hia_exact_ci_graph_v61.py": "e1b04c5973f27aff6ea5b325790a22822e1127f2018aed189bf18b635a7368f0",
    "scripts/ci/test_hia_exact_ci_graph_v61.py": "410f4951dd600e012695f8e3e0bec36545555a6b4ecaefb1a88516718ce8f4a9",
    ".github/workflows/hia-current-cargo-graph-v61.yml": "f93ff1e5b1edaf4e97461ba4ab169dc48eb894a4dfdf31b4fb5a3cef0d45a93e",
    "hia/qualification/current-cargo-graph-v61/README.md": "29e21e8cc7990ebf89e9d8e54718075ac935fa0fe35681f20d8dac9c688ba281",
    predecessor.AUTHORITY: "4c47f739a785aa958b0712474666390217b2675ead29ff06d0d5a1db5a4883d5",
    HISTORICAL_WORKFLOW: "6f5fc794a19d5c34474f477736df8f48150fbe23a379b5c2134274f510cbb6c5",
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


def need(condition, message):
    if not condition:
        raise ValueError("V62 graph: " + message)


def source_identity(raw):
    return ident(raw) | {"git_blob": blob(raw)}


def manifest_transition(old, current):
    need(set(old) == set(current), "manifest document roster differs")
    need({path for path in old if old[path] != current[path]} == CHANGED,
         "only the reviewed Executor feature manifest may differ")
    path = EXECUTOR_MANIFEST
    before, after = tomllib.loads(old[path].decode()), tomllib.loads(current[path].decode())
    need("features" not in before, "baseline Executor feature declaration differs")
    expected = copy.deepcopy(before)
    expected["features"] = {FEATURE: []}
    need(expected == after, "unreviewed Executor manifest/default/dependency transition")
    return {path: {"old": source_identity(old[path]), "current": source_identity(current[path]),
                   "added_features": {FEATURE: []}, "default_route_changed": False,
                   "dependency_declarations_changed": False}}


def expected_current_graph(old, family, mode):
    need(family in ("workspace", "fuzz") and mode in ("default", "all"), "unknown graph family/mode")
    core._denominator(old, family, mode)
    expected = copy.deepcopy(old)
    owners = [package for package in expected["packages"] if package["name"] == "trnm-executor"]
    if family == "fuzz":
        need(not owners, "the actual fuzz graph must not gain Executor")
        return expected
    need(len(owners) == 1 and owners[0]["id"] == EXECUTOR and owners[0]["source"] is None
         and owners[0]["features"] == {}, "baseline Executor package/features differ")
    owner = owners[0]
    need(owner["targets"] == [{"kind": ["lib"], "crate_types": ["lib"], "name": "trnm_executor",
        "src_path": "@workspace/crates/trnm-executor/src/lib.rs", "edition": "2021",
        "doc": True, "doctest": True, "test": True}], "baseline Executor target differs")
    owner["features"][FEATURE] = []
    owner["targets"].append(copy.deepcopy(BUILD_TARGET))
    owner["targets"].sort(key=canonical)
    nodes = [node for node in expected["resolve"]["nodes"] if node["id"] == EXECUTOR]
    need(len(nodes) == 1 and nodes[0]["features"] == [], "baseline Executor resolve features differ")
    if mode == "all":
        nodes[0]["features"] = [FEATURE]
    return expected


def graph_transition(graphs):
    need(set(graphs) == GRAPH_KEYS, "eight-graph roster differs")
    result = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            need(expected_current_graph(old, family, mode) == current,
                 "unreviewed package/resolve/target/feature transition: " + key)
            need(summary(current)["local_targets"] == (480 if family == "workspace" else 416),
                 "exact current target denominator differs: " + key)
            result[key] = core._row_changes(old, current)
    return result


def seed_source_graphs(retained):
    # This shape reads source identities before commands. It is never evidence.
    # All generated graph payloads come from eight actual core._actual_graphs calls.
    graphs = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            graphs["old_" + key] = copy.deepcopy(retained["current_" + key])
            graphs["current_" + key] = expected_current_graph(graphs["old_" + key], family, mode)
    return graphs


def baseline_binding(graphs, maps, retained_doc, retained_graphs):
    need(set(graphs) == GRAPH_KEYS, "baseline graph roster differs")
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            need(graphs["old_" + key] == retained_graphs["current_" + key],
                 "genuine phase3 baseline differs from retained V61 current graph: " + key)
    retained = retained_doc["source_maps"]["current"]
    for field in ("documents", "targets", "readmes"):
        need(maps["old"][field] == retained[field],
             "genuine phase3 baseline differs from retained V61 source binding: " + field)
    need(set(predecessor.EXTRA_POLICY) == set(retained["extra"])
         and all(maps["old"]["extra"].get(path) == retained["extra"][path]
                 for path in predecessor.EXTRA_POLICY),
         "genuine phase3 supplemental inputs differ from retained V61 current")
    return {"commit": OLD, "tree": OLD_TREE, "v61_authority_sha256": predecessor.AUTHORITY_SHA,
            "old_graphs_equal_v61_current": True, "old_bound_sources_equal_v61_current": True,
            "old_supplemental_inputs_equal_v61_current": True,
            "historical_v61_qualifies_current": False, "v59_authority_used": False}


def target_paths(graphs, period):
    need(period in ("old", "current"), "unknown target period")
    paths = sorted({target["src_path"].replace("@workspace/", "trillionnium/", 1)
                    .removeprefix("@repository/")
                    for key, graph in graphs.items() if key.startswith(period + "_")
                    for package in graph["packages"] if package["source"] is None
                    for target in package["targets"]})
    need(len(paths) == (482 if period == "old" else 483)
         and all(path.startswith(("trillionnium/crates/", "tests/fuzz/"))
                 and ".." not in Path(path).parts for path in paths), "exact target source roster differs")
    return paths


def git_mode_for_source(mode):
    """Keep safe actual permissions while binding the execution bit Git records."""
    need(type(mode) is int and mode in (0o600, 0o644, 0o700, 0o755),
         "actual committed bytes/mode differ: unsafe source permissions")
    return "100755" if mode & 0o111 else "100644"


def _bind_records(root, commit, records):
    names = sorted(records)
    tree = {}
    for row in git(root, "ls-tree", "-rz", commit, "--", *names, raw=True).split(b"\0"):
        if row:
            metadata, path = row.split(b"\t", 1)
            tree[path.decode()] = tuple(metadata.decode().split())
    for path, record in records.items():
        if record is None:
            need(path not in tree and not (root / path).exists() and not (root / path).is_symlink(),
                 "expected absent baseline source exists: " + path)
            continue
        mode = git_mode_for_source((root / path).stat().st_mode & 0o7777)
        need(tree.get(path) == (mode, "blob", record["git_blob"]),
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
    need(set(current) - set(old) == TARGET_ADDITIONS and not set(old) - set(current),
         "only the Executor custom-build target may be added; no target may be removed")
    changed = {path: {"old": old[path], "current": current[path]}
               for path in old if old[path] != current[path]}
    need(set(changed) == TARGET_CHANGES, "unreviewed existing target source byte transition")
    added = {path: {"old": None, "current": current[path]} for path in sorted(TARGET_ADDITIONS)}
    need(all(row["current"] is not None for row in added.values()), "new custom-build source missing")
    return {"changed": changed, "added": added, "removed": []}


def source_maps(root, old_root, graphs, committed_head=None):
    old, old_members = docs(old_root)
    current, current_members = docs(root)
    need(len(old_members) == len(current_members) == 30 and old_members == current_members
         and set(old) == set(current) and len(old) == 34, "workspace/fuzz document roster differs")
    manifest_transition(old, current)
    need(set(target_paths(graphs, "current")) == set(target_paths(graphs, "old")) | TARGET_ADDITIONS,
         "Cargo target roster differs")
    for path in TARGET_ADDITIONS:
        need(not (old_root / path).exists() and not (old_root / path).is_symlink(),
             "new custom-build source exists in genuine baseline: " + path)
    maps = {}
    for period, base, documents in (("old", old_root, old), ("current", root, current)):
        targets = {path: source_identity(read_regular(base / path, 16 << 20))
                   for path in target_paths(graphs, period)}
        readmes = {path: source_identity(read_regular(base / path, 4 << 20)) for path in README_PATHS}
        extra = {}
        for path, policy in EXTRA_POLICY.items():
            if period == "old" and policy == "added":
                need(not (base / path).exists() and not (base / path).is_symlink(),
                     "new imported input present in baseline: " + path)
                extra[path] = None
            else:
                extra[path] = source_identity(read_regular(base / path, 16 << 20))
        maps[period] = {"documents": {path: source_identity(raw) for path, raw in sorted(documents.items())},
                        "targets": targets, "readmes": readmes, "extra": extra}
        commit = OLD if period == "old" else committed_head
        if commit is not None:
            _bind_records(base, commit, maps[period]["documents"] | targets | readmes | extra
                          | ({path: None for path in TARGET_ADDITIONS} if period == "old" else {}))
    need(maps["old"]["readmes"] == maps["current"]["readmes"], "README source bytes changed")
    target_transition(maps)
    supplemental_transition(maps)
    return old, current, maps


def historical_evidence(root, old_root, head=None):
    result = {}
    retained_doc, _ = predecessor.authority(old_root)
    expected = HISTORICAL_AUTHORITIES | {predecessor.GRAPHS: retained_doc["normalized_graph_archive"]["sha256"]}
    need(HISTORICAL_ONLY <= expected.keys(), "historical V48 input roster differs")
    originals = {}
    for path, digest in sorted(expected.items()):
        historical_only = path in HISTORICAL_ONLY
        raw = read_regular((old_root if historical_only else root) / path, 8 << 20)
        need(ident(raw)["sha256"] == digest, "historical evidence changed: " + path)
        if head is not None and not historical_only:
            bind(root, head, path, raw)
        record = source_identity(raw)
        result[path] = record | {"source_domain": "genuine-v61-baseline" if historical_only else "current-and-history"}
        originals[DISPATCHER if path == HISTORICAL_WORKFLOW else path] = record
    tree = {}
    for row in git(old_root, "ls-tree", "-rz", OLD, "--", *sorted(originals), raw=True).split(b"\0"):
        if row:
            metadata, path = row.split(b"\t", 1)
            tree[path.decode()] = tuple(metadata.decode().split())
    for path, record in originals.items():
        entry = tree.get(path)
        need(entry is not None and entry[0] in ("100644", "100755")
             and entry[1:] == ("blob", record["git_blob"]),
             "historical evidence is not the original qualified phase3 Git blob: " + path)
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


def authority(root, old_root):
    _source_tree_admission(root, old_root)
    raw = read_regular(root / AUTHORITY, 8 << 20)
    need(re.fullmatch("[0-9a-f]{64}", AUTHORITY_SHA) is not None
         and ident(raw)["sha256"] == AUTHORITY_SHA, "unreviewed V62 authority")
    doc = strict_json(raw)
    need(doc["schema"] == "trnm.current-cargo-graph-authority.v62"
         and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
         and doc["historical_v61_qualifies_current"] is False and doc["v59_authority_used"] is False
         and doc["native_execution_qualified"] is False, "historical/current qualification scope differs")
    graphs = _read_graphs(root, doc)
    retained_doc, retained_graphs = predecessor.authority(old_root)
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
    need({key: summary(graph) for key, graph in graphs.items()} == doc["graph_summaries"],
         "graph summaries differ")
    need(historical_evidence(root, old_root) == doc["historical_evidence"], "historical evidence roster differs")
    return doc, graphs


def _source_tree_admission(root, old_root):
    need(not DRAFT_PENDING_FINAL_V61_AND_SCOPE and re.fullmatch("[0-9a-f]{40}", OLD) is not None
         and re.fullmatch("[0-9a-f]{40}", OLD_TREE) is not None,
         "draft is not admitted: genuine final V61 commit/tree and supplemental scope remain unfrozen")
    need(root != old_root and root not in old_root.parents and old_root not in root.parents,
         "independent source roots required")
    for base in (root, old_root):
        need(git(base, "rev-parse", "--show-toplevel") == str(base), "source root is not the actual Git root")
    need(git(old_root, "rev-parse", "HEAD") == OLD
         and git(old_root, "rev-parse", "HEAD^{tree}") == OLD_TREE
         and not git(old_root, "status", "--porcelain=v1", "--untracked-files=no"),
         "genuine pristine qualified phase3 baseline required")
    head = git(root, "rev-parse", "HEAD")
    need(re.fullmatch("[0-9a-f]{40}", head) is not None, "current Git head required")
    return head


def _runner_sources(root, require_runners=False):
    names = set(HISTORICAL_AUTHORITIES)
    names.add(predecessor.GRAPHS)
    for module in tuple(sys.modules.values()):
        path = getattr(module, "__file__", None)
        if path and Path(path).name.startswith("hia_") and Path(path).suffix == ".py":
            actual = Path(path).resolve(strict=True)
            need(actual.is_relative_to(root / "scripts/ci"), "graph import escapes current source root")
            names.add(actual.relative_to(root).as_posix())
    need(Path(__file__).resolve() == root / RUNNERS[0], "executing V62 runner differs")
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
    receipt = {"schema": "trnm.current-cargo-graph-capture.v62", "status": "RUNNING", "mode": mode,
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
        retained_doc, retained_graphs = predecessor.authority(old_root)
        evidence = historical_evidence(root, old_root)
        seed = seed_source_graphs(retained_graphs)
        old, current, before = source_maps(root, old_root, seed)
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
             and predecessor.authority(old_root) == (retained_doc, retained_graphs), "historical/archive interval changed")
        need(_source_tree_admission(root, old_root) == receipt["input_base_head"], "Git source interval changed")
        core._readback_commands(output, receipt)
        payload = canonical(graphs)
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(payload)
        compressed = buffer.getvalue()
        (output / "normalized-graphs.json.gz").write_bytes(compressed)
        doc = {"schema": "trnm.current-cargo-graph-authority.v62", "historical_commit": OLD,
               "historical_tree": OLD_TREE, "historical_v61_qualifies_current": False,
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
        receipt.update(status="GENERATED_V62_EIGHT_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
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
    doc, graphs = authority(root, old_root)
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
        need(authority(root, old_root) == (doc, graphs) and archive_union(old, current, home) == archives,
             "authority/archive interval changed")
        receipt["runner_sources_after"] = _runner_sources(root, require_runners=True)
        receipt["tools_after"] = core._tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        need(_source_tree_admission(root, old_root) == head
             and core.prior.hosted_binding(root, head, mode) == (arch, hosting)
             and not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "Git/hosted interval changed")
        core._readback_commands(capture_dir, receipt)
        receipt.update(status="PASS_EXACT_COMMITTED_V62_METADATA_CAPTURE", metadata_command_count=8,
                       exact_committed_current_qualified=True)
        capture_identity = core._write_json(capture_dir / "capture.json", receipt)
        report = {"schema": SCHEMA, "status": "CURRENT_V62_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
                  "mode": mode, "hosted_interval": hosting, "metadata_host_architecture": arch,
                  "historical_v61_qualifies_current": False, "v59_authority_used": False,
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
