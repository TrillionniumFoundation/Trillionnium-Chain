#!/usr/bin/env python3
"""C1 -> Profile/Bench twelve-graph Cargo successor; source and metadata only.

The original eight workspace/fuzz roles remain independently executed. Four
additional crate-manifest roles preserve the actual Executor or Bench resolve
root and single default member. Retained V62/56eb records are historical evidence,
not a replay of their commands and not current native qualification.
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
import hia_exact_ci_graph_v62 as predecessor
import hia_exact_c1_baseline_v63 as baseline
import hia_selected_consumer_graph_v63 as selected

SCHEMA = "trnm.current-cargo-graph-observation.v63"
AUTHORITY = "config/pon/hia-current-cargo-graph-v63.json"
AUTHORITY_SHA = "UNFROZEN_ACTUAL_TWELVE_GRAPH_CAPTURE_REQUIRED"
GRAPHS = "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz"
OLD, OLD_TREE = baseline.C1, baseline.C1_TREE
DISPATCHER = baseline.DISPATCH_ORIGINAL
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v63/historical-v62-dispatcher.yml"
FEATURE = "hia-profile-native"
SCHEDULE = "hia-schedule-native"
EXECUTOR = "local:crates/trnm-executor@0.1.0"
EXECUTOR_MANIFEST = "trillionnium/crates/trnm-executor/Cargo.toml"
EXECUTOR_LIB = "trillionnium/crates/trnm-executor/src/lib.rs"
EXECUTOR_BUILD = "trillionnium/crates/trnm-executor/build.rs"
CHANGED = frozenset((EXECUTOR_MANIFEST,))
TARGET_CHANGES = frozenset((EXECUTOR_LIB, EXECUTOR_BUILD))
TARGET_ADDITIONS = frozenset()
BUILD_TARGET = predecessor.BUILD_TARGET
LEGACY_KEYS = baseline.LEGACY_KEYS
SELECTED_KEYS = {
    "current_executor_profile_only": "executor-profile-only",
    "current_executor_native_both": "executor-native-both",
    "current_bench_profile_only": "bench-profile-only",
    "current_bench_native_both": "bench-native-both",
}
GRAPH_KEYS = LEGACY_KEYS | frozenset(SELECTED_KEYS)
METADATA_COMMAND_COUNT = 12
COMMAND_COUNT = 14
RAW_STREAM_COUNT = 28
# This external draft cannot capture or admit an unfinished integrated source set.
DRAFT_PENDING_FINAL_SCOPE = True
EXTRA_POLICY = {path: "unchanged" for path in predecessor.EXTRA_POLICY} | {
    path: "unchanged" for path in baseline.C1_ADDITIONS
} | {
    "scripts/ci/hia_exact_c1_baseline_v63.py": "added",
    "scripts/ci/hia_selected_consumer_graph_v63.py": "added",
    "scripts/ci/hia_exact_current_graph_v63.py": "added",
    "scripts/ci/hia_exact_ci_inputs_v63.py": "added",
    HISTORICAL_WORKFLOW: "added",
}
RUNNERS = (
    "scripts/ci/hia_exact_ci_graph_v63.py",
    "scripts/ci/test_hia_exact_ci_graph_v63.py",
    DISPATCHER,
    ".github/workflows/hia-current-cargo-graph-v63.yml",
)
README_PATHS = core.BASE_README_PATHS
WORKFLOW_ADDED_PATHS = [
    ".github/workflows/hia-current-cargo-graph-v63.yml",
    "scripts/ci/hia_exact_ci_graph_v63.py",
    "scripts/ci/test_hia_exact_ci_graph_v63.py",
    "config/pon/hia-current-cargo-graph-v63.json",
    "hia/qualification/current-cargo-graph-v63/**",
    "scripts/ci/hia_exact_c1_baseline_v63.py",
    "scripts/ci/hia_selected_consumer_graph_v63.py",
    "scripts/ci/hia_exact_current_graph_v63.py",
    "scripts/ci/hia_exact_ci_inputs_v63.py",
    "scripts/ci/checkout_source_permissions_v1.py",
    "config/hia/checkout-source-modes-v1.json",
    "scripts/ci/tests/test_checkout_source_permissions_v1.py",
    "scripts/ci/verify_checked_checkout_publications_v1.py",
    ".github/workflows/hia-checked-checkout-modes-v1.yml",
    "hia/platform/executor_profile_native_v1/**",
    "hia/src/bench/**",
    "hia/platform/bench_profile_epoch_text_v1/**",
    "hia/platform/bench_profile_report_v1/**"
]
WORKFLOW_CONES = [
    "trillionnium",
    "tests/fuzz",
    "scripts/ci",
    "config/pon",
    "config/systemd",
    "hia/qualification/current-cargo-graph-v49",
    "hia/qualification/current-cargo-graph-v50",
    "hia/qualification/current-cargo-graph-v51",
    "hia/qualification/current-cargo-graph-v52",
    "hia/qualification/current-cargo-graph-v53",
    "hia/qualification/current-cargo-graph-v54",
    "hia/qualification/current-cargo-graph-v55",
    "hia/qualification/current-cargo-graph-v56",
    "hia/qualification/current-cargo-graph-v58",
    "hia/qualification/current-cargo-graph-v60",
    "hia/qualification/current-cargo-graph-v62",
    "hia/qualification/current-cargo-graph-v57-bpro-inert-20261224",
    "hia/platform/mempool_durable_batch_v1",
    "hia/platform/mempool_terminal_gc_v1",
    "hia/platform/mempool_durable_node_v1",
    "hia/platform/worker_proc_identity_callable_v1",
    "hia/platform/worker_proc_identity_consumer_v1",
    "hia/src/codec",
    "hia/src/worker_agent",
    "hia/tests",
    "hia/tools",
    ".github/workflows",
    "hia/qualification/current-cargo-graph-v61",
    "hia/platform/executor_schedule_native_v1",
    "hia/platform/executor_schedule_source_v1",
    "hia/platform/executor_schedule_arm_source_v1",
    "hia/platform/node_integrated_source_v4",
    "hia/src/executor",
    "hia/src/math",
    "docs/development",
    "config/hia",
    "hia/qualification/current-cargo-graph-v63",
    "hia/platform/executor_profile_native_v1",
    "hia/src/bench",
    "hia/platform/bench_profile_epoch_text_v1",
    "hia/platform/bench_profile_report_v1"
]
WORKSPACE, LOCK = core.WORKSPACE, core.LOCK
FUZZ_MANIFEST, FUZZ_LOCK = core.FUZZ_MANIFEST, core.FUZZ_LOCK
ident, blob, read_regular, git = core.ident, core.blob, core.read_regular, core.git
canonical, strict_json = baseline.canonical, baseline.strict_json
docs, summary, archive_union = core.docs, core.summary, core.archive_union


def need(condition, message):
    if not condition:
        raise ValueError("V63 graph: " + message)


def same(left, right):
    return canonical(left) == canonical(right)


def source_identity(raw):
    return ident(raw) | {"git_blob": blob(raw)}


def manifest_transition(old, current):
    need(set(old) == set(current), "manifest document roster differs")
    need({path for path in old if old[path] != current[path]} == CHANGED,
         "only the finite Executor Profile feature manifest may differ")
    path = EXECUTOR_MANIFEST
    before, after = tomllib.loads(old[path].decode()), tomllib.loads(current[path].decode())
    need(same(before.get("features"), {SCHEDULE: []}), "C1 Executor feature declaration differs")
    expected = copy.deepcopy(before)
    expected["features"][FEATURE] = []
    need(same(expected, after), "unreviewed manifest/default/dependency transition")
    return {path: {"old": source_identity(old[path]), "current": source_identity(current[path]),
                   "added_features": {FEATURE: []}, "default_route_changed": False,
                   "dependency_declarations_changed": False}}


def denominator(graph, family, mode):
    need(family in ("workspace", "fuzz") and mode in ("default", "all"), "unknown graph family/mode")
    row = summary(graph)
    expected = ((30, 187 if mode == "default" else 192,
                 157 if mode == "default" else 162, 480)
                if family == "workspace" else (1, 155, 142, 416))
    need((row["workspace_members"], row["packages"], row["active_registry_packages"],
          row["local_targets"]) == expected and row["nodes"] == row["packages"],
         "finite workspace/fuzz graph denominator differs")
    need(type(graph.get("version")) is int and graph["version"] == 1,
         "typed Cargo graph version differs")


def expected_current_graph(old, family, mode):
    denominator(old, family, mode)
    expected = copy.deepcopy(old)
    owners = [package for package in expected["packages"] if package["name"] == "trnm-executor"]
    if family == "fuzz":
        need(not owners, "fuzz graph must not acquire Executor")
        return expected
    need(len(owners) == 1 and owners[0]["id"] == EXECUTOR and owners[0]["source"] is None
         and same(owners[0]["features"], {SCHEDULE: []}), "C1 Executor package features differ")
    owners[0]["features"][FEATURE] = []
    nodes = [node for node in expected["resolve"]["nodes"] if node["id"] == EXECUTOR]
    need(len(nodes) == 1 and nodes[0]["features"] == ([SCHEDULE] if mode == "all" else []),
         "C1 Executor resolved feature selection differs")
    if mode == "all":
        nodes[0]["features"] = [FEATURE, SCHEDULE]
    return expected


def expected_selected_graph(current_default, role):
    need(type(role) is str and role in selected.ROLES, "unknown selected-consumer role")
    denominator(current_default, "workspace", "default")
    need(current_default["resolve"]["root"] is None
         and current_default["workspace_default_members"] == current_default["workspace_members"],
         "selected graph requires the complete current workspace default graph")
    consumer, both = selected.ROLES[role]
    expected = copy.deepcopy(current_default)
    consumer_id = "local:crates/" + consumer + "@0.1.0"
    owners = [p for p in expected["packages"] if p["id"] == consumer_id]
    need(len(owners) == 1 and owners[0]["source"] is None
         and owners[0]["manifest_path"] == "@workspace/crates/" + consumer + "/Cargo.toml",
         "actual selected consumer package differs")
    expected["resolve"]["root"] = consumer_id
    expected["workspace_default_members"] = [consumer_id]
    executors = [n for n in expected["resolve"]["nodes"] if n["id"] == EXECUTOR]
    need(len(executors) == 1 and executors[0]["features"] == [],
         "current default Executor feature selection differs")
    executors[0]["features"] = [FEATURE] + ([SCHEDULE] if both else [])
    return expected


def graph_transition(graphs):
    need(type(graphs) is dict and set(graphs) == GRAPH_KEYS, "complete twelve-graph roster differs")
    result = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            need(same(expected_current_graph(old, family, mode), current),
                 "unreviewed complete package/resolve/target/feature transition: " + key)
            denominator(current, family, mode)
            result[key] = core._row_changes(old, current)
    for key, role in SELECTED_KEYS.items():
        expected = expected_selected_graph(graphs["current_workspace_default"], role)
        need(same(expected, graphs[key]), "complete selected-consumer graph differs: " + role)
        result[key] = {
            "role": role, "consumer": selected.ROLES[role][0],
            "resolve_root": graphs[key]["resolve"]["root"],
            "workspace_default_members": graphs[key]["workspace_default_members"],
            "relative_to_current_workspace_default": core._row_changes(
                graphs["current_workspace_default"], graphs[key]),
            "normalized_graph": ident(canonical(graphs[key])),
        }
    return result


def seed_source_graphs(retained):
    # Source-reading shape only. Actual capture always executes all twelve commands.
    graphs = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            graphs["old_" + key] = copy.deepcopy(retained["current_" + key])
            graphs["current_" + key] = expected_current_graph(graphs["old_" + key], family, mode)
    for key, role in SELECTED_KEYS.items():
        graphs[key] = expected_selected_graph(graphs["current_workspace_default"], role)
    return graphs


def baseline_binding(graphs, maps, retained_doc, retained_graphs, proof):
    need(type(graphs) is dict and set(graphs) == GRAPH_KEYS, "baseline graph roster differs")
    graph_binding = baseline.validate_baseline_graphs(
        {key: graphs[key] for key in baseline.BASELINE_KEYS}, retained_graphs)
    retained = retained_doc["source_maps"]["current"]
    projected = {field: {name: maps["old"][field][name] for name in retained[field]}
                 for field in baseline.MAP_COUNTS}
    baseline.validate_retained_source_maps(projected, retained)
    for name, wanted in proof["c1_added_products"].items():
        need(same(maps["old"]["extra"].get(name), wanted),
             "C1 added product source binding differs: " + name)
    return {"commit": OLD, "tree": OLD_TREE,
            "retained_v62_authority": proof["retained_v62_products"][baseline.AUTHORITY],
            "retained_v62_source_maps": ident(canonical(projected)),
            "c1_source_evidence": ident(canonical(proof)),
            "old_graphs_equal_retained_v62_current": graph_binding,
            "historical_v62_qualifies_current": False,
            "historical_56eb_metadata_reexecuted": False}


def target_paths(graphs, period):
    need(period in ("old", "current"), "unknown target period")
    paths = sorted({target["src_path"].replace("@workspace/", "trillionnium/", 1)
                    .removeprefix("@repository/")
                    for key, graph in graphs.items() if key.startswith(period + "_")
                    for package in graph["packages"] if package["source"] is None
                    for target in package["targets"]})
    need(len(paths) == 483
         and all(path.startswith(("trillionnium/crates/", "tests/fuzz/"))
                 and ".." not in Path(path).parts for path in paths), "exact source target roster differs")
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
         "finite source target additions/removals differ")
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
         "finite Cargo target roster differs")
    for path in TARGET_ADDITIONS:
        need(not (old_root / path).exists() and not (old_root / path).is_symlink(),
             "new target source exists in genuine baseline: " + path)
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
    _, _, proof = baseline.load_c1_baseline(old_root)
    expected = dict(proof["retained_v62_products"]) | dict(proof["c1_added_products"])
    # The sole current dispatcher successor retains its genuine C1 bytes here.
    expected[HISTORICAL_WORKFLOW] = expected.pop(DISPATCHER)
    for path, record in proof["historical_evidence"].items():
        if record["source_domain"] == "genuine-v61-baseline":
            need(path == baseline.HISTORICAL_ONLY, "unknown historical-only input")
            continue
        wanted = {key: record[key] for key in ("bytes", "sha256", "git_blob")}
        need(path not in expected or same(expected[path], wanted), "conflicting retained source")
        expected[path] = wanted
    observed = {path: source_identity(read_regular(root / path, 8 << 20))
                for path in sorted(expected)}
    need(same(observed, expected), "retained V62/C1/current-and-history source changed")
    if head is not None:
        _bind_records(root, head, observed)
    return {"c1_baseline": proof, "current_preserved_sources": observed,
            "c1_historical_aliases": {HISTORICAL_WORKFLOW: DISPATCHER},
            "historical_only_domain": {"commit": baseline.HISTORY, "tree": baseline.HISTORY_TREE},
            "historical_56eb_metadata_reexecuted": False,
            "historical_v62_qualifies_current": False}


def _read_graphs(root, doc):
    compressed = read_regular(root / GRAPHS, 8 << 20)
    need(same(ident(compressed), doc["normalized_graph_archive"]), "graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        payload = stream.read((32 << 20) + 1)
    need(len(payload) <= 32 << 20 and same(ident(payload), doc["normalized_graph_payload"]),
         "graph payload differs")
    graphs = strict_json(payload)
    need(type(graphs) is dict and set(graphs) == GRAPH_KEYS and canonical(graphs) == payload,
         "complete canonical twelve-graph roster differs")
    return graphs


def authority(root, old_root):
    _source_tree_admission(root, old_root)
    raw = read_regular(root / AUTHORITY, 8 << 20)
    need(re.fullmatch("[0-9a-f]{64}", AUTHORITY_SHA) is not None
         and ident(raw)["sha256"] == AUTHORITY_SHA, "unreviewed V63 authority")
    doc = strict_json(raw)
    need(doc["schema"] == "trnm.current-cargo-graph-authority.v63"
         and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
         and doc["historical_v62_qualifies_current"] is False
         and doc["historical_56eb_metadata_reexecuted"] is False
         and doc["native_execution_qualified"] is False,
         "historical/current qualification scope differs")
    need(same(doc["command_roles"], command_roles()), "finite command role authority differs")
    graphs = _read_graphs(root, doc)
    retained_doc, retained_graphs, proof = baseline.load_c1_baseline(old_root)
    need(same(baseline_binding(graphs, doc["source_maps"], retained_doc, retained_graphs, proof),
              doc["baseline_binding"]), "C1 baseline authority differs")
    need(same(graph_transition(graphs), doc["graph_transition"]), "graph transition authority differs")
    need(same(target_transition(doc["source_maps"]), doc["target_transition"]),
         "target transition authority differs")
    need(same(supplemental_transition(doc["source_maps"]), doc["supplemental_transition"]),
         "supplemental source transition authority differs")
    for period in ("old", "current"):
        need(set(doc["source_maps"][period]["targets"]) == set(target_paths(graphs, period))
             and set(doc["source_maps"][period]["readmes"]) == set(README_PATHS),
             "source identity roster differs")
    need(same({key: summary(graph) for key, graph in graphs.items()}, doc["graph_summaries"]),
         "complete graph summaries differ")
    need(same(historical_evidence(root, old_root), doc["historical_evidence"]),
         "historical evidence differs")
    return doc, graphs


def _source_tree_admission(root, old_root):
    need(not DRAFT_PENDING_FINAL_SCOPE, "draft has no final integrated supplemental source scope")
    need(root.is_absolute() and old_root.is_absolute()
         and root.resolve(strict=True) == root and old_root.resolve(strict=True) == old_root,
         "canonical actual source roots required")
    need(root != old_root and root not in old_root.parents and old_root not in root.parents,
         "independent source roots required")
    baseline.admit(old_root)
    need(git(root, "rev-parse", "--show-toplevel") == str(root), "actual current Git root required")
    need(not git(root, "for-each-ref", "--format=%(refname)", "refs/replace/"),
         "replacement current history is not admitted")
    graft = Path(git(root, "rev-parse", "--git-path", "info/grafts"))
    need(not (graft if graft.is_absolute() else root / graft).exists(), "grafted current history")
    head = git(root, "rev-parse", "HEAD")
    need(re.fullmatch("[0-9a-f]{40}", head) is not None, "current Git head required")
    return head


def _runner_sources(root, require_runners=False):
    names = set(predecessor.HISTORICAL_AUTHORITIES) - {baseline.HISTORICAL_ONLY, DISPATCHER}
    names.update(set(baseline.PINNED_V62) - {DISPATCHER})
    names.add(HISTORICAL_WORKFLOW)
    allowed = names | set(EXTRA_POLICY) | set(RUNNERS)
    for module in tuple(sys.modules.values()):
        filename = getattr(module, "__file__", None)
        if not filename or Path(filename).suffix != ".py":
            continue
        actual = Path(filename).resolve(strict=True)
        if actual.is_relative_to(root):
            name = actual.relative_to(root).as_posix()
            need(name in allowed, "executed Python dependency outside finite source roster: " + name)
            names.add(name)
        elif Path(filename).name.startswith("hia_"):
            raise ValueError("V63 graph: imported graph dependency came from another checkout")
    need(Path(__file__).resolve() == root / RUNNERS[0], "executing V63 runner differs")
    for path in RUNNERS:
        if require_runners or (root / path).exists():
            names.add(path)
    result = {path: source_identity(read_regular(root / path, 8 << 20)) for path in sorted(names)}
    # Presence is also required by candidate controls; exact Git binding belongs
    # to verify_documents and its finite source/history/runner domains.
    return result


def verify_documents(root, old_root, head, doc):
    need(type(head) is str and re.fullmatch("[0-9a-f]{40}", head) is not None
         and _source_tree_admission(root, old_root) == head, "exact current Git head differs")
    need(not git(root, "status", "--porcelain=v1", "--untracked-files=all"), "current source is not clean")
    graphs = _read_graphs(root, doc)
    old, current, maps = source_maps(root, old_root, graphs, committed_head=head)
    need(same(maps, doc["source_maps"]), "exact C1/current source binding differs")
    need(same(manifest_transition(old, current), doc["manifest_transition"]), "manifest transition differs")
    locks = {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
             "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)}
    need(same(locks, doc["registry_transition"]), "exact registry locks differ")
    need(same(historical_evidence(root, old_root, head), doc["historical_evidence"]),
         "retained historical evidence differs")
    obsolete = core.predecessor.OLD_WORKFLOW
    need(not (root / obsolete).exists() and not git(root, "ls-tree", head, obsolete),
         "obsolete V55 current-only workflow remains active")
    runners = {path: source_identity(read_regular(root / path, 8 << 20))
               for path in (*RUNNERS, AUTHORITY, GRAPHS)}
    _bind_records(root, head, runners)
    return old, current, {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
                          "historical_commit": OLD, "historical_tree": OLD_TREE,
                          "maps": maps, "runners": runners}


def command_roles():
    roles = {}
    for period in ("old", "current"):
        for family, manifest in (("workspace", WORKSPACE), ("fuzz", FUZZ_MANIFEST)):
            for mode in ("default", "all"):
                key = period + "_" + family + "_" + mode
                roles[key] = {"period": period, "family": family, "mode": mode,
                              "manifest": manifest, "all_features": mode == "all",
                              "selected_consumer": None}
    need(set(selected.ROLES) == set(SELECTED_KEYS.values()), "selected-consumer normalizer roles differ")
    for key, role in SELECTED_KEYS.items():
        consumer, both = selected.ROLES[role]
        features = [FEATURE] + ([SCHEDULE] if both else [])
        selection = ",".join((name if consumer == "trnm-executor" else "trnm-executor/" + name)
                             for name in features)
        roles[key] = {"period": "current", "family": "selected", "role": role,
                      "manifest": "trillionnium/crates/" + consumer + "/Cargo.toml",
                      "all_features": False, "features_argument": selection,
                      "selected_consumer": consumer,
                      "resolve_root": "local:crates/" + consumer + "@0.1.0",
                      "workspace_default_members": ["local:crates/" + consumer + "@0.1.0"]}
    need(set(roles) == GRAPH_KEYS and len(roles) == METADATA_COMMAND_COUNT,
         "complete twelve command roles required")
    return roles


def command_plan(root, old_root):
    plan = {
        "cargo-version": {"argv": ["cargo", "--version"], "cwd": str(root), "timeout_seconds": 15},
        "rustc-version": {"argv": ["rustc", "-Vv"], "cwd": str(root), "timeout_seconds": 15},
    }
    for key, row in command_roles().items():
        source = old_root if row["period"] == "old" else root
        argv = ["cargo", "metadata", "--locked", "--offline", "--manifest-path",
                str(source / row["manifest"]), "--format-version", "1"]
        if row["all_features"]:
            argv.append("--all-features")
        if row["family"] == "selected":
            argv.extend(("--features", row["features_argument"]))
        plan[key] = {"argv": argv, "cwd": str(source), "timeout_seconds": 120}
    need(len(plan) == COMMAND_COUNT, "complete fourteen command plan required")
    return plan


def _actual_graphs(output, receipt, root, old_root, home):
    # Execute the original eight unchanged primitive commands, then the four new roles.
    graphs = core._actual_graphs(output, receipt, root, old_root, home)
    need(set(graphs) == LEGACY_KEYS, "original eight actual metadata observations incomplete")
    env = core._metadata_env(home)
    plan = command_plan(root, old_root)
    for key, role in SELECTED_KEYS.items():
        row = plan[key]
        raw = core._execute(output, receipt, key, row["argv"], root, env, row["timeout_seconds"])
        graphs[key] = selected.normalize_selected_consumer(
            strict_json(raw), root / "trillionnium", home, role,
            target_directory=root / "trillionnium/target")
    need(set(graphs) == GRAPH_KEYS, "twelve actual metadata observations incomplete")
    return graphs


def _readback_commands(output, receipt, root, old_root):
    plan = command_plan(root, old_root)
    rows = receipt["commands"]
    need(type(rows) is list and len(rows) == COMMAND_COUNT
         and {r["key"] for r in rows} == set(plan), "actual fourteen command outcome roster differs")
    streams = 0
    for row in rows:
        wanted = plan[row["key"]]
        need(type(row["returncode"]) is int and row["returncode"] == 0
             and row["timed_out"] is False and "launch_failure" not in row,
             "actual command did not finish successfully")
        need(same({field: row[field] for field in ("argv", "cwd", "timeout_seconds")}, wanted),
             "actual Cargo command selection differs: " + row["key"])
        for stream in ("stdout", "stderr"):
            ref = row[stream]
            expected_path = "raw/" + row["key"] + "." + stream
            need(type(ref) is dict and set(ref) == {"path", "bytes", "sha256"}
                 and ref["path"] == expected_path and type(ref["bytes"]) is int,
                 "exact raw command stream reference differs")
            raw = read_regular(output / expected_path, 32 << 20)
            need(same(ident(raw), {key: ref[key] for key in ("bytes", "sha256")}),
                 "actual command stream changed")
            streams += 1
    need(streams == RAW_STREAM_COUNT, "complete twenty-eight raw streams required")
    return {"commands": COMMAND_COUNT, "metadata_commands": METADATA_COMMAND_COUNT,
            "raw_streams": streams}


def _new_capture(output, root, old_root, home, mode):
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    receipt = {"schema": "trnm.current-cargo-graph-capture.v63", "status": "RUNNING", "mode": mode,
               "root": str(root), "historical_root": str(old_root), "cargo_home": str(home),
               "commands": [], "command_roles": command_roles(), "command_plan": command_plan(root, old_root),
               "selected_target_directory": str(root / "trillionnium/target"),
               "native_execution_qualified": False, "fuzz_execution_qualified": False,
               "whole_chain_native": False, "production_activation": False}
    core._write_json(output / "capture.json", receipt)
    return receipt


def generate(root, old_root, home, output):
    core._fresh_output(output, root, old_root)
    receipt = _new_capture(output, root, old_root, home, "generate")
    try:
        receipt["input_base_head"] = _source_tree_admission(root, old_root)
        retained_doc, retained_graphs, proof = baseline.load_c1_baseline(old_root)
        evidence = historical_evidence(root, old_root)
        seed = seed_source_graphs(retained_graphs)
        old, current, before = source_maps(root, old_root, seed)
        receipt["source_before"] = before
        receipt["runner_sources_before"] = _runner_sources(root)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(output, receipt, root, home)
        archives = archive_union(old, current, home)
        receipt["registry_archives_before"] = archives
        graphs = _actual_graphs(output, receipt, root, old_root, home)
        binding = baseline_binding(graphs, before, retained_doc, retained_graphs, proof)
        transition = graph_transition(graphs)
        old_after, current_after, after = source_maps(root, old_root, graphs)
        receipt["source_after"] = after
        need((old_after, current_after) == (old, current) and same(after, before),
             "source interval changed during metadata")
        receipt["runner_sources_after"] = _runner_sources(root)
        receipt["tools_after"] = core._tool_paths()
        need(same(receipt["runner_sources_after"], receipt["runner_sources_before"])
             and same(receipt["tools_after"], receipt["tools_before"]), "runner/tool interval changed")
        receipt["registry_archives_after"] = archive_union(old, current, home)
        need(same(receipt["registry_archives_after"], archives)
             and same(historical_evidence(root, old_root), evidence)
             and same(baseline.load_c1_baseline(old_root), (retained_doc, retained_graphs, proof)),
             "C1/historical/archive interval changed")
        need(_source_tree_admission(root, old_root) == receipt["input_base_head"], "Git source interval changed")
        receipt["raw_readback"] = _readback_commands(output, receipt, root, old_root)
        payload = canonical(graphs)
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(payload)
        compressed = buffer.getvalue()
        (output / "normalized-graphs.json.gz").write_bytes(compressed)
        doc = {"schema": "trnm.current-cargo-graph-authority.v63",
               "historical_commit": OLD, "historical_tree": OLD_TREE,
               "historical_v62_qualifies_current": False,
               "historical_56eb_metadata_reexecuted": False, "native_execution_qualified": False,
               "command_roles": command_roles(),
               "source_maps": before, "historical_evidence": evidence,
               "manifest_transition": manifest_transition(old, current),
               "registry_transition": {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
                                       "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)},
               "registry_archives": archives, "normalized_graph_archive": ident(compressed),
               "normalized_graph_payload": ident(payload),
               "graph_summaries": {key: summary(graph) for key, graph in sorted(graphs.items())},
               "baseline_binding": binding, "graph_transition": transition,
               "target_transition": target_transition(before),
               "supplemental_transition": supplemental_transition(before)}
        authority_identity = core._write_json(output / "authority.json", doc, exclusive=True)
        need(same(ident(read_regular(output / "authority.json", 8 << 20)), authority_identity)
             and read_regular(output / "normalized-graphs.json.gz", 8 << 20) == compressed,
             "generated authority readback differs")
        receipt.update(status="GENERATED_V63_TWELVE_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
                       exact_committed_current_qualified=False, metadata_command_count=METADATA_COMMAND_COUNT,
                       raw_stream_count=RAW_STREAM_COUNT,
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
    need(same(archives, doc["registry_archives"]), "locked registry archives differ")
    receipt = _new_capture(capture_dir, root, old_root, home, mode)
    try:
        receipt["source_before"] = binding
        receipt["runner_sources_before"] = _runner_sources(root, require_runners=True)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(capture_dir, receipt, root, home)
        actual = _actual_graphs(capture_dir, receipt, root, old_root, home)
        need(same(actual, graphs), "actual locked twelve-graph set differs")
        targets = {}
        for key, role in command_roles().items():
            base, commit = (old_root, OLD) if role["period"] == "old" else (root, head)
            family = role["family"]
            targets[key] = (core.verify_fuzz_targets(base, base, commit, actual[key])
                            if family == "fuzz" else
                            core.v49.verify_target_bytes(base, base, commit, actual[key]))
            need(targets[key] == (416 if family == "fuzz" else 480),
                 "bound target count differs: " + key)
        after_old, after_current, after_binding = verify_documents(root, old_root, head, doc)
        need((after_old, after_current) == (old, current) and same(after_binding, binding),
             "source interval changed")
        receipt["source_after"] = after_binding
        need(same(authority(root, old_root), (doc, graphs))
             and same(archive_union(old, current, home), archives), "authority/archive interval changed")
        receipt["runner_sources_after"] = _runner_sources(root, require_runners=True)
        receipt["tools_after"] = core._tool_paths()
        need(same(receipt["runner_sources_after"], receipt["runner_sources_before"])
             and same(receipt["tools_after"], receipt["tools_before"]), "runner/tool interval changed")
        need(_source_tree_admission(root, old_root) == head
             and same(core.prior.hosted_binding(root, head, mode), (arch, hosting))
             and not git(root, "status", "--porcelain=v1", "--untracked-files=all"),
             "Git/hosted interval changed")
        receipt["raw_readback"] = _readback_commands(capture_dir, receipt, root, old_root)
        receipt.update(status="PASS_EXACT_COMMITTED_V63_TWELVE_GRAPH_METADATA_CAPTURE",
                       metadata_command_count=METADATA_COMMAND_COUNT, raw_stream_count=RAW_STREAM_COUNT,
                       exact_committed_current_qualified=True)
        capture_identity = core._write_json(capture_dir / "capture.json", receipt)
        report = {"schema": SCHEMA,
                  "status": "CURRENT_V63_TWELVE_LOCKED_METADATA_GRAPHS_PASS_NOT_NATIVE_QUALIFICATION",
                  "mode": mode, "hosted_interval": hosting, "metadata_host_architecture": arch,
                  "historical_v62_qualifies_current": False,
                  "historical_56eb_metadata_reexecuted": False,
                  "native_execution_qualified": False, "physical_arm64_qualified": False,
                  "fuzz_execution_qualified": False, "sqlite_writer_qualified": False,
                  "production_activation": False, "whole_chain_native": False,
                  "source_binding": binding, "graphs": {key: summary(graph) for key, graph in actual.items()},
                  "command_roles": command_roles(), "raw_readback": receipt["raw_readback"],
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
