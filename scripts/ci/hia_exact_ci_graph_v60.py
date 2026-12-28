#!/usr/bin/env python3
"""Exact d2 -> ordinary durable-mempool Cargo successor, metadata only.

V58 and its historical authorities remain immutable. Generation observes eight
real locked Cargo commands on independent source trees. It never qualifies an
uncommitted candidate. Verification repeats those commands on a committed head,
binding manifests, targets, selected imported sources, tools and registry bytes.
Native behavior, SQL ownership and production activation are separate gates.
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

import hia_exact_ci_graph_v58 as predecessor

SCHEMA = "trnm.current-cargo-graph-observation.v60"
AUTHORITY = "config/pon/hia-current-cargo-graph-v60.json"
# Filled only after the genuine eight-command generation has been reviewed.
AUTHORITY_SHA = "5143fe18a081d334d6976e28290deb8b65f2102f0f6257e03768cdcc43fa150d"
GRAPHS = "hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz"
OLD = "d2fdf1054ac7ad6682b5bdc7c538be4971284d7a"
OLD_TREE = "1cdf43b4253a59579a02a15d5df945ae52aa681d"
DISPATCHER = ".github/workflows/hia-current-cargo-graph-v56.yml"
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v60/historical-v58-dispatcher.yml"
FEATURE = "hia-mempool-durable-native"
FEATURE_ADDITIONS = {
    "trnm-mempool": ["dep:sha2"],
    "trnm-pon-node": ["trnm-mempool/hia-mempool-durable-native"],
}
CHANGED = frozenset("trillionnium/crates/" + name + "/Cargo.toml" for name in FEATURE_ADDITIONS)
TARGET_CHANGES = frozenset((
    "trillionnium/crates/trnm-mempool/build.rs",
    "trillionnium/crates/trnm-mempool/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/tests/local_mempool.rs",
))
# These are explicitly bound imported/build sources, not additional Cargo
# targets and not a claim to capture every transitive native compilation input.
# The final roster is frozen before generation, together with the implementation.
EXTRA_POLICY = {
    "trillionnium/crates/trnm-pon-node/src/store/mempool.rs": "changed",
    "trillionnium/crates/trnm-pon-node/src/store/mempool_durable_tests.rs": "added",
    "trillionnium/crates/trnm-mempool/durable_build.rs": "added",
    "trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest": "added",
    "trillionnium/crates/trnm-mempool/native/mempool_durable_batch_selfhost.hex": "added",
    "trillionnium/crates/trnm-mempool/native/mempool_terminal_gc_selfhost.hex": "added",
    "hia/platform/mempool_durable_batch_v1/consumer.rs": "unchanged",
    "hia/platform/mempool_terminal_gc_v1/bridge.rs": "unchanged",
    "hia/platform/mempool_durable_batch_v1/batch.hepta": "unchanged",
    "hia/platform/mempool_terminal_gc_v1/decision.hepta": "unchanged",
    # These README fields were already present in the V58 graphs. V58's 24
    # separately pinned README files cover its later discovery correction;
    # these three earlier discovery inputs are additionally bound here.
    "trillionnium/crates/trnm-types/README.md": "unchanged",
    "trillionnium/crates/trnm-worker-agent/README.md": "unchanged",
    "trillionnium/crates/trnm-worker-task-state-boundary/README.md": "unchanged",
    "hia/platform/mempool_durable_node_v1/test_runner.py": "added",
    "config/systemd/trnmponpublic.slice": "unchanged",
    "scripts/ci/public_host_ci_observation.py": "unchanged",
    "trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs": "unchanged",
    "trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs": "unchanged",
}
RUNNERS = (
    "scripts/ci/hia_exact_ci_graph_v60.py",
    "scripts/ci/test_hia_exact_ci_graph_v60.py",
    DISPATCHER,
    ".github/workflows/hia-current-cargo-graph-v60.yml",
)
HISTORICAL_AUTHORITIES = predecessor.HISTORICAL_AUTHORITIES | {
    "scripts/ci/hia_exact_ci_graph_v58.py": "4e3c0876ff2500654ce4da77c02729e4c58e5558541f3118cbb36b3e0a622d9f",
    "scripts/ci/test_hia_exact_ci_graph_v58.py": "4bd309c3866f2ba3aa7df79d3fc38767fe60c06ea4e53315c86b29665d1bb784",
    ".github/workflows/hia-current-cargo-graph-v58.yml": "a6d056db47bd822ab566d617f5076f25c88194501a6ff95c874aef98189451f1",
    predecessor.AUTHORITY: predecessor.AUTHORITY_SHA,
    HISTORICAL_WORKFLOW: "7a3eeb6084b69da7ee5fd5e98c46e45b9d4557ed83cb07e28ff526ed8eddb1da",
}
WORKSPACE, LOCK = predecessor.WORKSPACE, predecessor.LOCK
FUZZ_MANIFEST, FUZZ_LOCK = predecessor.FUZZ_MANIFEST, predecessor.FUZZ_LOCK
GRAPH_KEYS = predecessor.GRAPH_KEYS
README_PATHS = predecessor.BASE_README_PATHS
ident, blob, canonical, read_regular, strict_json, git, bind = (
    predecessor.ident, predecessor.blob, predecessor.canonical,
    predecessor.read_regular, predecessor.strict_json, predecessor.git, predecessor.bind,
)
docs, summary, archive_union = predecessor.docs, predecessor.summary, predecessor.archive_union


def need(condition, message):
    if not condition:
        raise ValueError("V60 graph: " + message)


def source_identity(raw):
    return ident(raw) | {"git_blob": blob(raw)}


def manifest_transition(old, current):
    need(set(old) == set(current), "manifest document roster differs")
    need({path for path in old if old[path] != current[path]} == CHANGED,
         "only the two reviewed feature manifests may differ")
    result = {}
    for name, forwarding in FEATURE_ADDITIONS.items():
        path = "trillionnium/crates/" + name + "/Cargo.toml"
        before, after = tomllib.loads(old[path].decode()), tomllib.loads(current[path].decode())
        need(before["features"]["default"] == [] and FEATURE not in before["features"],
             "baseline default/feature declaration differs: " + name)
        expected = copy.deepcopy(before)
        expected["features"][FEATURE] = forwarding
        need(expected == after, "unreviewed manifest/default/dependency transition: " + name)
        if name == "trnm-mempool":
            need(before["build-dependencies"]["sha2"] == {"version": "=0.10.9", "optional": True},
                 "existing optional sha2 build dependency differs")
        result[path] = {"old": source_identity(old[path]), "current": source_identity(current[path]),
                        "added_features": {FEATURE: forwarding}, "default_route_changed": False,
                        "dependency_declarations_changed": False}
    return result


def graph_transition(graphs):
    need(set(graphs) == GRAPH_KEYS, "eight-graph roster differs")
    result = {}
    for family in ("workspace", "fuzz"):
        prefix = "local:crates/" if family == "workspace" else "local:trillionnium/crates/"
        ids = {prefix + name + "@0.1.0": name for name in FEATURE_ADDITIONS}
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            predecessor._denominator(old, family, mode)
            predecessor._denominator(current, family, mode)
            expected = copy.deepcopy(old)
            changed = set()
            for package in expected["packages"]:
                name = ids.get(package["id"])
                if name is not None:
                    need(package["source"] is None and package["name"] == name
                         and FEATURE not in package["features"], "baseline feature owner differs")
                    package["features"][FEATURE] = copy.deepcopy(FEATURE_ADDITIONS[name])
                    changed.add(package["id"])
            need(changed == set(ids), "both reviewed feature owners must be present")
            activated = set()
            for node in expected["resolve"]["nodes"]:
                if node["id"] in ids:
                    need(FEATURE not in node["features"], "baseline already resolves the new feature")
                    if family == "workspace" and mode == "all":
                        node["features"] = sorted(node["features"] + [FEATURE])
                        activated.add(node["id"])
            need(activated == (set(ids) if family == "workspace" and mode == "all" else set()),
                 "reviewed feature activation roster differs")
            need(expected == current, "unreviewed package/resolve/target/feature transition: " + key)
            result[key] = predecessor._row_changes(old, current)
    return result


def baseline_binding(graphs, maps, retained_doc, retained_graphs):
    need(set(graphs) == GRAPH_KEYS, "baseline graph roster differs")
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            need(graphs["old_" + key] == retained_graphs["current_" + key],
                 "genuine d2 baseline differs from retained V58 current graph: " + key)
    for field, retained in (("documents", "current_documents"),
                            ("targets", "current_target_sources"),
                            ("readmes", "current_readme_sources")):
        need(maps["old"][field] == retained_doc[retained],
             "genuine d2 baseline differs from retained V58 source binding: " + field)
    return {"commit": OLD, "tree": OLD_TREE, "v58_authority_sha256": predecessor.AUTHORITY_SHA,
            "old_graphs_equal_v58_current": True, "old_bound_sources_equal_v58_current": True,
            "historical_v58_qualifies_current": False, "v59_authority_used": False}


def target_paths(graphs, period):
    # The feature addition introduces no new Cargo target; preserve the complete
    # original roster and the existing workspace/fuzz normalization rules.
    return predecessor.target_paths(graphs, period)


def _bind_records(root, commit, records):
    names = sorted(records)
    tree = {}
    for row in git(root, "ls-tree", "-rz", commit, "--", *names, raw=True).split(b"\0"):
        if row:
            metadata, path = row.split(b"\t", 1)
            tree[path.decode()] = tuple(metadata.decode().split())
    for path, record in records.items():
        if record is None:
            need(path not in tree and not (root / path).exists(), "expected absent baseline source exists: " + path)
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
    need(set(old) == set(current), "Cargo target source roster changed")
    changed = {path: {"old": old[path], "current": current[path]}
               for path in old if old[path] != current[path]}
    need(set(changed) == TARGET_CHANGES, "unreviewed target source byte transition")
    return changed


def source_maps(root, old_root, graphs, committed_head=None):
    old, old_members = docs(old_root)
    current, current_members = docs(root)
    need(len(old_members) == len(current_members) == 30 and old_members == current_members
         and set(old) == set(current) and len(old) == 34, "workspace/fuzz document roster differs")
    manifest_transition(old, current)
    need(target_paths(graphs, "old") == target_paths(graphs, "current"), "Cargo target roster differs")
    maps = {}
    for period, base, documents in (("old", old_root, old), ("current", root, current)):
        targets = {path: source_identity(read_regular(base / path, 16 << 20))
                   for path in target_paths(graphs, period)}
        readmes = {path: source_identity(read_regular(base / path, 4 << 20)) for path in README_PATHS}
        extra = {}
        for path, policy in EXTRA_POLICY.items():
            if period == "old" and policy == "added":
                need(not (base / path).exists(), "new imported input present in baseline: " + path)
                extra[path] = None
            else:
                extra[path] = source_identity(read_regular(base / path, 16 << 20))
        maps[period] = {"documents": {path: source_identity(raw) for path, raw in sorted(documents.items())},
                        "targets": targets, "readmes": readmes, "extra": extra}
        commit = OLD if period == "old" else committed_head
        if commit is not None:
            _bind_records(base, commit, maps[period]["documents"] | targets | readmes | extra)
    need(maps["old"]["readmes"] == maps["current"]["readmes"], "README source bytes changed")
    target_transition(maps)
    supplemental_transition(maps)
    return old, current, maps


def historical_evidence(root, old_root=None, head=None):
    result = {}
    retained_doc, _ = predecessor.authority(root)
    expected = HISTORICAL_AUTHORITIES | {predecessor.GRAPHS: retained_doc["normalized_graph_archive"]["sha256"]}
    for path, digest in sorted(expected.items()):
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
                 "historical evidence is not the original d2 Git blob: " + path)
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
    raw = read_regular(root / AUTHORITY, 8 << 20)
    need(re.fullmatch("[0-9a-f]{64}", AUTHORITY_SHA) is not None
         and ident(raw)["sha256"] == AUTHORITY_SHA, "unreviewed V60 authority")
    doc = strict_json(raw)
    need(doc["schema"] == "trnm.current-cargo-graph-authority.v60"
         and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
         and doc["historical_v58_qualifies_current"] is False and doc["v59_authority_used"] is False
         and doc["native_execution_qualified"] is False, "historical/current qualification scope differs")
    graphs = _read_graphs(root, doc)
    retained_doc, retained_graphs = predecessor.authority(root)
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
         "genuine pristine d2 baseline required")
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
    need(Path(__file__).resolve() == root / RUNNERS[0], "executing V60 runner differs")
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
    locks = {"workspace": predecessor.lock_transition(old[LOCK], current[LOCK], 162),
             "fuzz": predecessor.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)}
    need(locks == doc["registry_transition"], "exact registry locks differ")
    need(historical_evidence(root, old_root, head) == doc["historical_evidence"], "retained evidence differs")
    obsolete = predecessor.predecessor.OLD_WORKFLOW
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
    receipt = {"schema": "trnm.current-cargo-graph-capture.v60", "status": "RUNNING", "mode": mode,
               "root": str(root), "historical_root": str(old_root), "cargo_home": str(home),
               "commands": [], "native_execution_qualified": False, "fuzz_execution_qualified": False,
               "whole_chain_native": False, "production_activation": False}
    predecessor._write_json(output / "capture.json", receipt)
    return receipt


def generate(root, old_root, home, output):
    predecessor._fresh_output(output, root, old_root)
    receipt = _new_capture(output, root, old_root, home, "generate")
    try:
        receipt["input_base_head"] = _source_tree_admission(root, old_root)
        retained_doc, retained_graphs = predecessor.authority(root)
        evidence = historical_evidence(root, old_root)
        seed = predecessor._seed_graphs(retained_graphs)
        old, current, before = source_maps(root, old_root, seed)
        receipt["source_before"] = before
        receipt["runner_sources_before"] = _runner_sources(root)
        receipt["tools_before"] = predecessor._tool_paths()
        receipt["versions"] = predecessor._versions(output, receipt, root, home)
        archives = archive_union(old, current, home)
        receipt["registry_archives_before"] = archives
        graphs = predecessor._actual_graphs(output, receipt, root, old_root, home)
        baseline = baseline_binding(graphs, before, retained_doc, retained_graphs)
        transition = graph_transition(graphs)
        old_after, current_after, after = source_maps(root, old_root, graphs)
        receipt["source_after"] = after
        need((old_after, current_after, after) == (old, current, before), "source interval changed during metadata")
        receipt["runner_sources_after"] = _runner_sources(root)
        receipt["tools_after"] = predecessor._tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        receipt["registry_archives_after"] = archive_union(old, current, home)
        need(receipt["registry_archives_after"] == archives
             and historical_evidence(root, old_root) == evidence
             and predecessor.authority(root) == (retained_doc, retained_graphs), "historical/archive interval changed")
        need(_source_tree_admission(root, old_root) == receipt["input_base_head"], "Git source interval changed")
        predecessor._readback_commands(output, receipt)
        payload = canonical(graphs)
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(payload)
        compressed = buffer.getvalue()
        (output / "normalized-graphs.json.gz").write_bytes(compressed)
        doc = {"schema": "trnm.current-cargo-graph-authority.v60", "historical_commit": OLD,
               "historical_tree": OLD_TREE, "historical_v58_qualifies_current": False,
               "v59_authority_used": False, "native_execution_qualified": False,
               "source_maps": before, "historical_evidence": evidence,
               "manifest_transition": manifest_transition(old, current),
               "registry_transition": {"workspace": predecessor.lock_transition(old[LOCK], current[LOCK], 162),
                                       "fuzz": predecessor.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)},
               "registry_archives": archives, "normalized_graph_archive": ident(compressed),
               "normalized_graph_payload": ident(payload),
               "graph_summaries": {key: summary(graph) for key, graph in sorted(graphs.items())},
               "baseline_binding": baseline, "graph_transition": transition,
               "target_transition": target_transition(before),
               "supplemental_transition": supplemental_transition(before)}
        authority_identity = predecessor._write_json(output / "authority.json", doc, exclusive=True)
        need(ident(read_regular(output / "authority.json", 8 << 20)) == authority_identity
             and read_regular(output / "normalized-graphs.json.gz", 8 << 20) == compressed,
             "generated authority readback differs")
        receipt.update(status="GENERATED_V60_EIGHT_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
                       exact_committed_current_qualified=False, metadata_command_count=8,
                       authority={"path": "authority.json", **authority_identity},
                       normalized_graph_archive={"path": "normalized-graphs.json.gz", **ident(compressed)})
        predecessor._write_json(output / "capture.json", receipt)
        return receipt
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        predecessor._write_json(output / "capture.json", receipt)
        raise


def verify(root, old_root, home, head, output, mode="local"):
    need(mode in ("local", "hosted"), "unreviewed verification mode")
    predecessor._fresh_output(output, root, old_root)
    capture_dir = output.with_name(output.name + ".commands")
    predecessor._fresh_output(capture_dir, root, old_root)
    arch, hosting = predecessor.prior.hosted_binding(root, head, mode)
    doc, graphs = authority(root)
    old, current, binding = verify_documents(root, old_root, head, doc)
    archives = archive_union(old, current, home)
    need(archives == doc["registry_archives"], "locked registry archives differ")
    receipt = _new_capture(capture_dir, root, old_root, home, mode)
    try:
        receipt["source_before"] = binding
        receipt["runner_sources_before"] = _runner_sources(root, require_runners=True)
        receipt["tools_before"] = predecessor._tool_paths()
        receipt["versions"] = predecessor._versions(capture_dir, receipt, root, home)
        actual = predecessor._actual_graphs(capture_dir, receipt, root, old_root, home)
        need(actual == graphs, "actual locked eight-graph set differs")
        targets = {}
        for period, base, commit in (("old", old_root, OLD), ("current", root, head)):
            for family in ("workspace", "fuzz"):
                for graph_mode in ("default", "all"):
                    key = period + "_" + family + "_" + graph_mode
                    targets[key] = (predecessor.v49.verify_target_bytes(base, base, commit, actual[key])
                                    if family == "workspace" else
                                    predecessor.verify_fuzz_targets(base, base, commit, actual[key]))
                    need(targets[key] == (479 if family == "workspace" else 416), "bound target count differs")
        need(verify_documents(root, old_root, head, doc) == (old, current, binding), "source interval changed")
        receipt["source_after"] = binding
        need(authority(root) == (doc, graphs) and archive_union(old, current, home) == archives,
             "authority/archive interval changed")
        receipt["runner_sources_after"] = _runner_sources(root, require_runners=True)
        receipt["tools_after"] = predecessor._tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        need(_source_tree_admission(root, old_root) == head
             and predecessor.prior.hosted_binding(root, head, mode) == (arch, hosting)
             and not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "Git/hosted interval changed")
        predecessor._readback_commands(capture_dir, receipt)
        receipt.update(status="PASS_EXACT_COMMITTED_V60_METADATA_CAPTURE", metadata_command_count=8,
                       exact_committed_current_qualified=True)
        capture_identity = predecessor._write_json(capture_dir / "capture.json", receipt)
        report = {"schema": SCHEMA, "status": "CURRENT_V60_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
                  "mode": mode, "hosted_interval": hosting, "metadata_host_architecture": arch,
                  "historical_v58_qualifies_current": False, "v59_authority_used": False,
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
        predecessor._write_json(output, report, exclusive=True)
        return report
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        predecessor._write_json(capture_dir / "capture.json", receipt)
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
