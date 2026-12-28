#!/usr/bin/env python3
"""Exact e4ac -> live-collector Cargo metadata successor; no native qualification.

The retained V56 authority and its validators are immutable historical evidence.
Generation observes eight actual Cargo commands on genuine source trees.  It does
not certify an uncommitted candidate.  Local/hosted verification binds both trees,
all documents and targets, the locked registry archives, and the actual metadata
again on the exact committed current source.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import hia_exact_ci_graph_v56 as predecessor
import hia_exact_ci_graph_v51 as previous
import hia_exact_ci_graph_v50 as prior
import hia_exact_ci_graph_v49 as v49

SCHEMA = "trnm.current-cargo-graph-observation.v58"
AUTHORITY = "config/pon/hia-current-cargo-graph-v58.json"
# Replaced only after the genuine eight-command native generation is reviewed.
AUTHORITY_SHA = "a076e3ada4175edc6d6f8ef5d4e51b5b247b257f2c8e8aad115349e88f776b8c"
GRAPHS = "hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz"
OLD = "e4ac30788ab2a9f9e3d7d42ef3dae6e65a05d2f9"
OLD_TREE = "ed1bca579536f9831e19213867ac83d45f27b431"
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v56/historical-workflow.yml"
WORKER = "local:crates/trnm-worker-agent@0.1.0"
WORKER_MANIFEST = "trillionnium/crates/trnm-worker-agent/Cargo.toml"
WORKER_BUILD = "trillionnium/crates/trnm-worker-agent/build.rs"
FEATURE = "worker-collector-candidate"
CHANGED = {WORKER_MANIFEST}
WORKSPACE, LOCK = previous.WORKSPACE, previous.LOCK
FUZZ_MANIFEST, FUZZ_LOCK = previous.FUZZ_MANIFEST, previous.FUZZ_LOCK
FUZZ_ID = previous.FUZZ_ID
SOURCE = previous.SOURCE
RUNNERS = (
    "scripts/ci/hia_exact_ci_graph_v58.py",
    "scripts/ci/test_hia_exact_ci_graph_v58.py",
    ".github/workflows/hia-current-cargo-graph-v56.yml",
    ".github/workflows/hia-current-cargo-graph-v58.yml",
)
GRAPH_KEYS = frozenset(
    p + "_" + f + "_" + m
    for p in ("old", "current")
    for f in ("workspace", "fuzz")
    for m in ("default", "all")
)
HISTORICAL_AUTHORITIES = predecessor.HISTORICAL_AUTHORITIES | {
    "scripts/ci/hia_exact_ci_graph_v56.py": "eda40fcf92cda810fdc84fea4f5cd1bfee06dcc24a07895667f72579afe0651a",
    "scripts/ci/test_hia_exact_ci_graph_v56.py": "719405ae610e4f3a7f7643e5b7231069b9348cf9290088afb08d60c347a6245e",
    predecessor.AUTHORITY: predecessor.AUTHORITY_SHA,
    predecessor.GRAPHS: "dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60",
    "hia/qualification/current-cargo-graph-v56/observation.json": "11d061dc71d695fa48e3d4e49a64e8f1325461ded7b9d99f5340660f4edd7f67",
    HISTORICAL_WORKFLOW: "c4726ff7802e4b90f2b4d24efb133b64d486c067dea6d606d057b307d361f979",
    "hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json": "2037fb6ae6e655555446b94bb3dabf32e4c397dd078762666b38debb73a86fe1",
}
MANIFEST_PINS = {
    "old": {"bytes": 2428, "sha256": "14595cd73d659c15457feafd8067462d630715d802b93d65a17bb16538021f31", "git_blob": "bb28a550be66cf4a65983f3fdd2b0eaa59b3822f"},
    "current": {"bytes": 2460, "sha256": "34fb52455e6b5339169ec0a170e3c071f0437a22148c35746435a1ea81af8bf0", "git_blob": "43afa4aa1f0226ce27affed9c67386e67c2dabf4"},
}
TARGET_DELTA = {WORKER_BUILD: {
    "old": {"bytes": 25608, "sha256": "6ce00890a66a90ca002a3b70dd28d77876b94a8ff3630e3ab859e7a579cae35d", "git_blob": "35ef904e6366872b066d3d663411bc87d222682a"},
    "current": {"bytes": 26086, "sha256": "1ee00aecca2cf925697ab9222dda812ecf5d36917f77d700cb3de544149af716", "git_blob": "e7ee1d05f73b2c64444f02e327c4560a7f8c016f"},
}}
# These declarations were already present at the genuine e4ac baseline.  They
# are explicitly distinguished from the one declaration introduced by V58.
BASE_FEATURES = {
    "trnm-worker-agent": {
        "worker-clock-candidate": ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/clock-candidate"],
        "worker-group-signal-candidate": [],
        "worker-ingress-snapshot-candidate": ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/ingress-snapshot-candidate"],
        "worker-pidfd-candidate": [],
        "worker-pipe-drain-candidate": [],
        "worker-waitid-candidate": [],
    },
    "trnm-worker-task-state-boundary": {"clock-candidate": [], "ingress-snapshot-candidate": []},
    "trnm-pon-node": {"hia-tcp-frame-io-native": ["trnm-sqlite-io-boundary/hia-tcp-frame-io-native"]},
    "trnm-sqlite-io-boundary": {"hia-tcp-frame-io-native": []},
}
# V56 recorded null for these exact readme fields.  A complete genuine e4ac
# checkout reports README.md.  This is an observed discovery difference, not
# a claim that the files were introduced between the two recorded commits.
BASE_README_WORKSPACE_NAMES = frozenset((
    "trnm-audit-events", "trnm-bench", "trnm-checkpoint-store", "trnm-checkpoint-types",
    "trnm-control-plane", "trnm-crypto-primitives", "trnm-data-availability",
    "trnm-escrow-vault", "trnm-executor", "trnm-governance-guard", "trnm-mempool",
    "trnm-mvcc-fee", "trnm-oracle", "trnm-peer-lease", "trnm-pon-node", "trnm-protocol",
    "trnm-release-bundle", "trnm-research-protocol", "trnm-service-settlement",
    "trnm-state-import", "trnm-task-kernel", "trnm-transport", "trnm-verification-profiles",
))
BASE_README_FUZZ_NAMES = frozenset((
    "trnm-crypto-primitives", "trnm-data-availability", "trnm-mempool", "trnm-mvcc-fee",
    "trnm-pon-node", "trnm-protocol", "trnm-release-bundle", "trnm-service-settlement",
    "trnm-task-kernel", "trnm-transport", "trnm-verification-profiles",
))
BASE_README_IDS = {
    "workspace": frozenset("local:crates/" + n + "@0.1.0" for n in BASE_README_WORKSPACE_NAMES),
    "fuzz": frozenset("local:trillionnium/crates/" + n + "@0.1.0" for n in BASE_README_FUZZ_NAMES) | {FUZZ_ID},
}
BASE_README_PATHS = tuple(sorted(
    {"trillionnium/crates/" + n + "/README.md" for n in BASE_README_WORKSPACE_NAMES}
    | {"tests/fuzz/README.md"}
))
ident, blob, canonical, read_regular, strict_json, git, bind = (
    prior.ident, prior.blob, prior.canonical, prior.read_regular,
    prior.strict_json, prior.git, prior.bind,
)
docs = previous.docs
normalize_fuzz = previous.normalize_fuzz
summary = v49.graph_summary
archive_union = predecessor.archive_union


def need(ok, message):
    if not ok:
        raise ValueError("V58 graph: " + message)


def source_identity(raw):
    return ident(raw) | {"git_blob": blob(raw)}


def lock_transition(old, current, count):
    need(old == current, "unexpected registry or local lock transition")
    previous.registry(old, count)
    return {"unchanged": True, "lock": ident(current), "registry_packages": count}


def manifest_transition(old, current):
    need(source_identity(old) == MANIFEST_PINS["old"], "exact e4ac Worker manifest differs")
    need(source_identity(current) == MANIFEST_PINS["current"], "exact current Worker manifest differs")
    a, b = tomllib.loads(old.decode()), tomllib.loads(current.decode())
    expected = copy.deepcopy(a)
    need(FEATURE not in expected["features"], "e4ac already declares collector feature")
    expected["features"][FEATURE] = []
    need(expected == b, "unreviewed Worker manifest/dependency/default transition")
    return {"manifest": WORKER_MANIFEST, "previous": ident(old), "current": ident(current),
            "added_features": {FEATURE: []}, "default_route_changed": False,
            "dependency_edges_changed": False}


def _row_changes(a, b):
    result = {}
    for label, get in (("packages", lambda x: x["packages"]),
                       ("nodes", lambda x: x["resolve"]["nodes"])):
        aa, bb = ({r["id"]: r for r in get(x)} for x in (a, b))
        need(len(aa) == len(get(a)) and len(bb) == len(get(b)), "duplicate graph row identity")
        result[label] = {"added": sorted(bb.keys() - aa.keys()),
                         "removed": sorted(aa.keys() - bb.keys()),
                         "changed": sorted(k for k in aa.keys() & bb.keys() if aa[k] != bb[k])}
    return result


def _denominator(graph, family, mode):
    row = summary(graph)
    expected = ((30, 187 if mode == "default" else 192,
                 157 if mode == "default" else 162, 479)
                if family == "workspace" else (1, 155, 142, 416))
    need((row["workspace_members"], row["packages"], row["active_registry_packages"],
          row["local_targets"]) == expected and row["nodes"] == row["packages"],
         "workspace/fuzz graph denominator differs")


def baseline_graph_transition(graphs, retained_graphs):
    """Admit only the observed exact e4ac baseline, retaining every graph field."""
    need(set(graphs) == GRAPH_KEYS, "eight-graph roster differs")
    result = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            a, b = retained_graphs["current_" + key], graphs["old_" + key]
            expected = copy.deepcopy(a)
            additions = {}
            for package in expected["packages"]:
                name = package["name"]
                if package["source"] is None and name in BASE_FEATURES:
                    for feature, values in BASE_FEATURES[name].items():
                        need(feature not in package["features"], "V56 already has e4ac declaration")
                        package["features"][feature] = copy.deepcopy(values)
                    additions[package["id"]] = BASE_FEATURES[name]
            readmes = set()
            for package in expected["packages"]:
                if package["id"] in BASE_README_IDS[family]:
                    need(package["source"] is None and package["readme"] is None,
                         "retained V56 README discovery field differs")
                    package["readme"] = "README.md"
                    readmes.add(package["id"])
            need(readmes == BASE_README_IDS[family], "exact e4ac README package roster differs")
            if family == "workspace":
                [worker] = [p for p in expected["packages"] if p["id"] == WORKER]
                sha_rows = [d for d in worker["dependencies"] if d["name"] == "sha2"]
                need(len(sha_rows) == 1 and sha_rows[0] == {
                    "name": "sha2", "source": SOURCE, "req": "^0.10", "kind": None,
                    "rename": None, "optional": False, "uses_default_features": True,
                    "features": [], "target": None, "registry": None,
                }, "retained Worker normal sha2 declaration differs")
                worker["dependencies"].append(copy.deepcopy(sha_rows[0]) | {"kind": "build"})
                worker["dependencies"].sort(key=canonical)
                [node] = [n for n in expected["resolve"]["nodes"] if n["id"] == WORKER]
                sha_edges = [d for d in node["deps"] if d["name"] == "sha2"]
                need(len(sha_edges) == 1 and sha_edges[0] == {
                    "name": "sha2", "pkg": SOURCE + "#sha2@0.10.9",
                    "dep_kinds": [{"kind": None, "target": None}],
                }, "retained exact Worker sha2 resolve edge differs")
                sha_edges[0]["dep_kinds"].append({"kind": "build", "target": None})
                sha_edges[0]["dep_kinds"].sort(key=canonical)
                node["deps"].sort(key=canonical)
            if family == "workspace" and mode == "all":
                for node in expected["resolve"]["nodes"]:
                    if node["id"] in additions:
                        need(not (set(node["features"]) & set(additions[node["id"]])),
                             "V56 already resolves e4ac added feature")
                        node["features"] = sorted(node["features"] + list(additions[node["id"]]))
            _denominator(b, family, mode)
            need(expected == b, "unreviewed V56-to-e4ac baseline graph transition: " + key)
            result[key] = _row_changes(a, b)
    return result


def graph_transition(graphs):
    need(set(graphs) == GRAPH_KEYS, "eight-graph roster differs")
    result = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            _denominator(old, family, mode)
            _denominator(current, family, mode)
            expected = copy.deepcopy(old)
            if family == "workspace":
                packages = [p for p in expected["packages"] if p["id"] == WORKER]
                need(len(packages) == 1 and FEATURE not in packages[0]["features"],
                     "old exact Worker package/feature differs")
                packages[0]["features"][FEATURE] = []
                nodes = [n for n in expected["resolve"]["nodes"] if n["id"] == WORKER]
                need(len(nodes) == 1 and FEATURE not in nodes[0]["features"],
                     "old exact Worker node/feature differs")
                if mode == "all":
                    nodes[0]["features"] = sorted(nodes[0]["features"] + [FEATURE])
            need(expected == current, "unreviewed package/feature/resolve/target transition: " + key)
            result[key] = _row_changes(old, current)
    return result


def target_paths(graphs, period="current"):
    paths = sorted({t["src_path"].replace("@workspace/", "trillionnium/", 1)
                    .removeprefix("@repository/")
                    for k, graph in graphs.items() if k.startswith(period + "_")
                    for package in graph["packages"] if package["source"] is None
                    for t in package["targets"]})
    need(len(paths) == 482 and all(p.startswith(("trillionnium/crates/", "tests/fuzz/"))
                                 and ".." not in Path(p).parts for p in paths),
         "exact unique target roster differs")
    return paths


def source_maps(root, old_root, graphs, *, committed_head=None):
    old, om = docs(old_root)
    current, cm = docs(root)
    need(len(om) == len(cm) == 30 and om == cm and set(old) == set(current)
         and len(old) == 34, "workspace/fuzz document roster differs")
    need({p for p in old if old[p] != current[p]} == CHANGED,
         "exact document transition differs")
    manifest_transition(old[WORKER_MANIFEST], current[WORKER_MANIFEST])
    need(target_paths(graphs, "old") == target_paths(graphs, "current"),
         "old/current target roster differs")
    maps = {}
    for period, base, documents in (("old", old_root, old), ("current", root, current)):
        targets = {p: source_identity(read_regular(base / p, 16 << 20))
                   for p in target_paths(graphs, period)}
        readmes = {p: source_identity(read_regular(base / p, 4 << 20)) for p in BASE_README_PATHS}
        maps[period] = {"documents": {p: source_identity(b) for p, b in sorted(documents.items())},
                        "targets": targets, "readmes": readmes}
        commit = OLD if period == "old" else committed_head
        if commit is not None:
            tree = {}
            names = sorted(set(documents) | set(targets) | set(readmes))
            for row in git(base, "ls-tree", "-rz", commit, "--", *names, raw=True).split(b"\0"):
                if row:
                    meta, path = row.split(b"\t", 1)
                    mode, kind, oid = meta.decode().split()
                    tree[path.decode()] = (mode, kind, oid)
            for p, row in (maps[period]["documents"] | targets | readmes).items():
                mode = format((base / p).stat().st_mode & 0o7777, "o")
                need(mode in ("644", "755") and tree.get(p) == ("100" + mode, "blob", row["git_blob"]),
                     "actual committed source bytes/mode differ: " + period + ":" + p)
    changed = {p: {"old": maps["old"]["targets"][p], "current": row}
               for p, row in maps["current"]["targets"].items()
               if maps["old"]["targets"][p] != row}
    need(changed == TARGET_DELTA, "unreviewed target source byte transition")
    need(maps["old"]["readmes"] == maps["current"]["readmes"],
         "README discovery source bytes changed from genuine e4ac")
    return old, current, maps


def historical_evidence(root, head=None, old_root=None):
    result = {}
    for p, sha in sorted(HISTORICAL_AUTHORITIES.items()):
        raw = read_regular(root / p, 8 << 20)
        need(ident(raw)["sha256"] == sha, "historical evidence changed: " + p)
        if head is not None:
            bind(root, head, p, raw)
        result[p] = source_identity(raw)
    if old_root is not None:
        names = {p: (".github/workflows/hia-current-cargo-graph-v56.yml"
                     if p == HISTORICAL_WORKFLOW else p) for p in result}
        tree = {}
        for row in git(old_root, "ls-tree", "-rz", OLD, "--", *sorted(names.values()), raw=True).split(b"\0"):
            if row:
                meta, path = row.split(b"\t", 1)
                mode, kind, oid = meta.decode().split()
                tree[path.decode()] = (kind, oid)
        for p, record in result.items():
            need(tree.get(names[p]) == ("blob", record["git_blob"]),
                 "historical evidence is not the original e4ac Git blob: " + p)
    return result


def _read_graph_archive(root, doc):
    compressed = read_regular(root / GRAPHS, 8 << 20)
    need(ident(compressed) == doc["normalized_graph_archive"], "normalized graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        raw = stream.read((32 << 20) + 1)
    need(len(raw) <= 32 << 20 and ident(raw) == doc["normalized_graph_payload"],
         "normalized graph payload differs")
    graphs = strict_json(raw)
    need(set(graphs) == GRAPH_KEYS, "normalized graph roster differs")
    return graphs


def authority(root):
    raw = read_regular(root / AUTHORITY, 8 << 20)
    need(re.fullmatch("[0-9a-f]{64}", AUTHORITY_SHA) is not None
         and ident(raw)["sha256"] == AUTHORITY_SHA, "unreviewed current graph authority")
    doc = strict_json(raw)
    need(doc["schema"] == "trnm.current-cargo-graph-authority.v58"
         and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
         and doc["historical_v42_v48_v49_v50_v51_v52_v53_v54_v55_v56_qualify_current"] is False
         and doc["v57_bpro_inert_promoted"] is False, "historical/current authority differs")
    graphs = _read_graph_archive(root, doc)
    _, retained = predecessor.authority(root)
    need(baseline_graph_transition(graphs, retained) == doc["baseline_v56_graph_transition"],
         "e4ac inherited transition authority differs")
    need(graph_transition(graphs) == doc["graph_transition"], "exact graph transition differs")
    for name, graph in graphs.items():
        need(summary(graph) == doc["graph_summaries"][name], "graph summary differs: " + name)
    need(doc["target_transition"] == TARGET_DELTA, "reviewed target transition authority differs")
    need(doc["historical_documents"][WORKER_MANIFEST] == MANIFEST_PINS["old"]
         and doc["current_documents"][WORKER_MANIFEST] == MANIFEST_PINS["current"],
         "reviewed manifest pins differ")
    for period, name in (("old", "historical_target_sources"), ("current", "current_target_sources")):
        need(set(doc[name]) == set(target_paths(graphs, period)), "target identity roster differs")
    need(set(doc["historical_readme_sources"]) == set(BASE_README_PATHS)
         and doc["historical_readme_sources"] == doc["current_readme_sources"],
         "exact unchanged e4ac README source roster differs")
    need(historical_evidence(root) == doc["historical_evidence"], "historical evidence roster differs")
    return doc, graphs


def verify_documents(root, old_root, head, doc):
    need(re.fullmatch("[0-9a-f]{40}", head) is not None
         and git(root, "rev-parse", "HEAD") == head, "wrong current head")
    need(git(old_root, "rev-parse", "HEAD") == OLD
         and git(old_root, "rev-parse", "HEAD^{tree}") == OLD_TREE,
         "genuine e4ac historical checkout differs")
    graphs = _read_graph_archive(root, doc)
    old, current, maps = source_maps(root, old_root, graphs, committed_head=head)
    need(maps["old"]["documents"] == doc["historical_documents"]
         and maps["current"]["documents"] == doc["current_documents"],
         "exact historical/current documents differ")
    need(maps["old"]["targets"] == doc["historical_target_sources"]
         and maps["current"]["targets"] == doc["current_target_sources"],
         "exact historical/current target sources differ")
    need(maps["old"]["readmes"] == doc["historical_readme_sources"]
         and maps["current"]["readmes"] == doc["current_readme_sources"],
         "exact historical/current README sources differ")
    need(manifest_transition(old[WORKER_MANIFEST], current[WORKER_MANIFEST])
         == doc["manifest_transition"], "manifest transition authority differs")
    locks = {"workspace": lock_transition(old[LOCK], current[LOCK], 162),
             "fuzz": lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)}
    need(locks == doc["registry_transition"], "registry lock identity differs")
    need(historical_evidence(root, head, old_root) == doc["historical_evidence"],
         "retained evidence identity differs")
    need(not (root / predecessor.OLD_WORKFLOW).exists()
         and not git(root, "ls-tree", head, predecessor.OLD_WORKFLOW),
         "obsolete V55 current-only workflow remains active")
    runners = {}
    for p in (*RUNNERS, AUTHORITY, GRAPHS):
        raw = read_regular(root / p, 8 << 20)
        bind(root, head, p, raw)
        runners[p] = source_identity(raw)
    return old, current, {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
                          "historical_commit": OLD, "historical_tree": OLD_TREE,
                          "historical": maps["old"]["documents"],
                          "current": maps["current"]["documents"], "runners": runners,
                          "historical_targets": maps["old"]["targets"],
                          "current_targets": maps["current"]["targets"],
                          "historical_readmes": maps["old"]["readmes"],
                          "current_readmes": maps["current"]["readmes"]}


def verify_target_transition(root, old_root, head, graphs):
    _, _, maps = source_maps(root, old_root, graphs, committed_head=head)
    changed = {p: {"old": maps["old"]["targets"][p], "current": row}
               for p, row in maps["current"]["targets"].items()
               if maps["old"]["targets"][p] != row}
    need(changed == TARGET_DELTA, "unreviewed target source byte transition")
    return changed


def verify_fuzz_targets(root, source_root, commit, graph):
    return predecessor.verify_fuzz_targets(root, source_root, commit, graph)


def _metadata_env(home):
    env = {**os.environ, "CARGO_HOME": str(home), "CARGO_NET_OFFLINE": "true"}
    for key in ("CARGO_TARGET_DIR", "CARGO_BUILD_BUILD_DIR", "CARGO_BUILD_TARGET",
                "CARGO_ENCODED_RUSTFLAGS", "RUSTFLAGS"):
        env.pop(key, None)
    need(not any(env.get(key) for key in ("RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER")),
         "unbound Rust compiler override")
    return env


def cargo_fuzz(root, home, all_features):
    args = ["cargo", "metadata", "--locked", "--offline", "--manifest-path",
            str(root / FUZZ_MANIFEST), "--format-version", "1"]
    if all_features:
        args.append("--all-features")
    raw = subprocess.check_output(args, cwd=root, env=_metadata_env(home), timeout=120)
    return normalize_fuzz(strict_json(raw), root, home)


def _runner_sources(root, require_runners=False):
    names = set(HISTORICAL_AUTHORITIES)
    for module in list(sys.modules.values()):
        path = getattr(module, "__file__", None)
        if path and Path(path).name.startswith("hia_") and Path(path).suffix == ".py":
            actual = Path(path).resolve(strict=True)
            need(actual.is_relative_to(root / "scripts/ci"), "graph import escapes current source root")
            names.add(actual.relative_to(root).as_posix())
    need(Path(__file__).resolve(strict=True) == root / RUNNERS[0], "executing graph runner differs from source root")
    for name in RUNNERS:
        if require_runners or (root / name).exists():
            names.add(name)
    return {p: source_identity(read_regular(root / p, 8 << 20)) for p in sorted(names)}


def _tool_record(path):
    need(path.is_absolute() and path.is_file(), "actual tool unavailable")
    h = hashlib.sha256()
    count = 0
    before = path.stat()
    with path.open("rb") as stream:
        while data := stream.read(1 << 20):
            count += len(data)
            h.update(data)
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
         and count == after.st_size, "actual tool changed during read")
    return {"path": str(path), "bytes": count, "sha256": h.hexdigest(),
            "mode": after.st_mode & 0o7777}


def _tool_paths():
    result = {}
    for name in ("cargo", "rustc"):
        path = shutil.which(name)
        need(path is not None, "required actual tool unavailable: " + name)
        actual = Path(path).resolve(strict=True)
        need(actual.name == name, "unbound tool proxy; use the actual pinned toolchain bin: " + name)
        result[name] = _tool_record(actual)
    return result


def _fresh_output(output, root, old_root):
    need(output.is_absolute() and output.resolve(strict=False) == output and not output.exists()
         and output != root and root not in output.parents
         and output != old_root and old_root not in output.parents,
         "fresh external output required")


def _write_json(path, value, *, exclusive=False):
    raw = json.dumps(value, sort_keys=True, indent=2).encode() + b"\n"
    with path.open("xb" if exclusive else "wb") as stream:
        stream.write(raw)
    return ident(raw)


def _execute(output, receipt, key, args, cwd, env, timeout):
    stdout_path, stderr_path = output / "raw" / (key + ".stdout"), output / "raw" / (key + ".stderr")
    need(not stdout_path.exists() and not stderr_path.exists(), "raw command record already exists")
    started = time.monotonic()
    row = {"key": key, "argv": [str(x) for x in args], "cwd": str(cwd), "timeout_seconds": timeout}
    try:
        result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=timeout, check=False)
        stdout, stderr = result.stdout, result.stderr
        row.update(returncode=result.returncode, timed_out=False)
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        row.update(returncode=None, timed_out=True)
    except OSError as error:
        stdout, stderr = b"", (type(error).__name__ + ": " + str(error) + "\n").encode()
        row.update(returncode=None, timed_out=False, launch_failure=type(error).__name__)
    stdout_path.write_bytes(stdout)
    stderr_path.write_bytes(stderr)
    row.update(elapsed_seconds=time.monotonic() - started,
               stdout={"path": stdout_path.relative_to(output).as_posix(), **ident(stdout)},
               stderr={"path": stderr_path.relative_to(output).as_posix(), **ident(stderr)})
    receipt["commands"].append(row)
    _write_json(output / "capture.json", receipt)
    need(row["returncode"] == 0 and not row["timed_out"], "actual command failed: " + key)
    return stdout


def _versions(output, receipt, root, home):
    env = _metadata_env(home)
    cargo = _execute(output, receipt, "cargo-version", ["cargo", "--version"], root, env, 15).decode()
    rust = _execute(output, receipt, "rustc-version", ["rustc", "-Vv"], root, env, 15).decode()
    need(cargo.split()[:2] == ["cargo", "1.95.0"]
         and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860" in rust,
         "pinned Cargo/Rust version differs")
    need(platform.system() == "Linux" and platform.machine() in ("x86_64", "aarch64"),
         "actual Linux metadata host required")
    need("host: " + platform.machine() + "-unknown-linux-gnu" in rust,
         "actual compiler host differs from metadata host")
    return {"cargo": cargo, "rustc": rust, "platform": platform.system(),
            "machine": platform.machine()}


def _actual_graphs(output, receipt, root, old_root, home):
    graphs = {}
    env = _metadata_env(home)
    for period, source_root in (("old", old_root), ("current", root)):
        for family, manifest in (("workspace", WORKSPACE), ("fuzz", FUZZ_MANIFEST)):
            for mode, all_features in (("default", False), ("all", True)):
                key = period + "_" + family + "_" + mode
                args = ["cargo", "metadata", "--locked", "--offline", "--manifest-path",
                        str(source_root / manifest), "--format-version", "1"]
                if all_features:
                    args.append("--all-features")
                raw = _execute(output, receipt, key, args, source_root, env, 120)
                parsed = strict_json(raw)
                graphs[key] = (v49.normalize(parsed, source_root / "trillionnium", home)
                               if family == "workspace" else normalize_fuzz(parsed, source_root, home))
    need(set(graphs) == GRAPH_KEYS, "actual eight metadata commands incomplete")
    return graphs


def _readback_commands(output, receipt):
    expected = {"cargo-version", "rustc-version"} | GRAPH_KEYS
    rows = receipt["commands"]
    need(len(rows) == 10 and {r["key"] for r in rows} == expected,
         "actual command outcome roster differs")
    for row in rows:
        need(row["returncode"] == 0 and row["timed_out"] is False, "command outcome changed")
        for stream in ("stdout", "stderr"):
            ref = row[stream]
            path = Path(ref["path"])
            need(not path.is_absolute() and ".." not in path.parts and len(path.parts) == 2
                 and path.parts[0] == "raw", "raw command stream escapes output")
            actual = read_regular(output / path, 32 << 20)
            need(ident(actual) == {"bytes": ref["bytes"], "sha256": ref["sha256"]},
                 "raw command stream changed")


def _source_tree_admission(root, old_root):
    need(root != old_root and root not in old_root.parents and old_root not in root.parents,
         "independent roots required")
    need(git(old_root, "rev-parse", "HEAD") == OLD
         and git(old_root, "rev-parse", "HEAD^{tree}") == OLD_TREE
         and not git(old_root, "status", "--porcelain=v1", "--untracked-files=no"),
         "genuine clean e4ac historical checkout required")
    current_head = git(root, "rev-parse", "HEAD")
    need(re.fullmatch("[0-9a-f]{40}", current_head) is not None, "current Git source root required")
    return current_head


def _new_capture(output, root, old_root, home, mode):
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    receipt = {"schema": "trnm.current-cargo-graph-capture.v58", "status": "RUNNING",
               "mode": mode, "root": str(root), "historical_root": str(old_root),
               "cargo_home": str(home), "commands": [], "native_execution_qualified": False,
               "fuzz_execution_qualified": False, "production_activation": False}
    _write_json(output / "capture.json", receipt)
    return receipt


def _seed_graphs(retained):
    return {period + "_" + family + "_" + mode: retained["current_" + family + "_" + mode]
            for period in ("old", "current") for family in ("workspace", "fuzz")
            for mode in ("default", "all")}


def generate(root, old_root, home, output):
    """Observe real tools/source intervals; emit a proposed immutable authority.

    This mode is intentionally distinct from exact committed-source verification.
    It permits the known candidate Worker bytes in a dirty current checkout and
    never edits a source file, changes the authority pin, or installs its output.
    """
    _fresh_output(output, root, old_root)
    receipt = _new_capture(output, root, old_root, home, "generate")
    try:
        receipt["input_base_head"] = _source_tree_admission(root, old_root)
        _, retained = predecessor.authority(root)
        evidence = historical_evidence(root, old_root=old_root)
        old, current, before = source_maps(root, old_root, _seed_graphs(retained))
        receipt["source_before"] = before
        receipt["runner_sources_before"] = _runner_sources(root)
        receipt["tools_before"] = _tool_paths()
        receipt["versions"] = _versions(output, receipt, root, home)
        archives = archive_union(old, current, home)
        receipt["registry_archives_before"] = archives
        graphs = _actual_graphs(output, receipt, root, old_root, home)
        inherited = baseline_graph_transition(graphs, retained)
        transition = graph_transition(graphs)
        old_after, current_after, after = source_maps(root, old_root, graphs)
        receipt["source_after"] = after
        need((old_after, current_after, after) == (old, current, before),
             "source interval changed during actual eight metadata commands")
        receipt["runner_sources_after"] = _runner_sources(root)
        receipt["tools_after"] = _tool_paths()
        need(receipt["runner_sources_before"] == receipt["runner_sources_after"]
             and receipt["tools_before"] == receipt["tools_after"], "runner/tool interval changed")
        receipt["registry_archives_after"] = archive_union(old_after, current_after, home)
        need(receipt["registry_archives_after"] == archives, "registry archive interval changed")
        need(historical_evidence(root, old_root=old_root) == evidence and predecessor.authority(root)[1] == retained,
             "retained historical authority interval changed")
        need(_source_tree_admission(root, old_root) == receipt["input_base_head"],
             "Git source interval changed")
        _readback_commands(output, receipt)
        payload = canonical(graphs)
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(payload)
        compressed = buffer.getvalue()
        (output / "normalized-graphs.json.gz").write_bytes(compressed)
        doc = {
            "schema": "trnm.current-cargo-graph-authority.v58",
            "historical_commit": OLD, "historical_tree": OLD_TREE,
            "historical_v42_v48_v49_v50_v51_v52_v53_v54_v55_v56_qualify_current": False,
            "v57_bpro_inert_promoted": False,
            "historical_documents": before["old"]["documents"],
            "current_documents": before["current"]["documents"],
            "historical_target_sources": before["old"]["targets"],
            "current_target_sources": before["current"]["targets"],
            "historical_readme_sources": before["old"]["readmes"],
            "current_readme_sources": before["current"]["readmes"],
            "historical_evidence": evidence,
            "manifest_transition": manifest_transition(old[WORKER_MANIFEST], current[WORKER_MANIFEST]),
            "registry_transition": {"workspace": lock_transition(old[LOCK], current[LOCK], 162),
                                    "fuzz": lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)},
            "registry_archives": archives,
            "normalized_graph_archive": ident(compressed),
            "normalized_graph_payload": ident(payload),
            "graph_summaries": {key: summary(graph) for key, graph in sorted(graphs.items())},
            "baseline_v56_graph_transition": inherited,
            "graph_transition": transition,
            "target_transition": TARGET_DELTA,
        }
        authority_identity = _write_json(output / "authority.json", doc, exclusive=True)
        need(ident(read_regular(output / "authority.json", 8 << 20)) == authority_identity
             and read_regular(output / "normalized-graphs.json.gz", 8 << 20) == compressed,
             "generated authority readback differs")
        receipt.update(status="GENERATED_V58_EIGHT_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
                       exact_committed_current_qualified=False, metadata_command_count=8,
                       historical_target_count=482, current_target_count=482,
                       historical_readme_count=24, current_readme_count=24,
                       authority={"path": "authority.json", **authority_identity},
                       normalized_graph_archive={"path": "normalized-graphs.json.gz", **ident(compressed)})
        _write_json(output / "capture.json", receipt)
        return receipt
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        _write_json(output / "capture.json", receipt)
        raise


def verify(root, old_root, home, head, out, mode="local"):
    need(mode in ("local", "hosted"), "unreviewed verification mode")
    _fresh_output(out, root, old_root)
    capture_dir = out.with_name(out.name + ".commands")
    _fresh_output(capture_dir, root, old_root)
    arch, hosting = prior.hosted_binding(root, head, mode)
    need(_source_tree_admission(root, old_root) == head, "current Git source head differs")
    if mode == "hosted":
        need(not git(root, "status", "--porcelain=v1", "--untracked-files=no"),
             "tracked current source drift")
    doc, frozen = authority(root)
    old, current, binding = verify_documents(root, old_root, head, doc)
    target_transition = verify_target_transition(root, old_root, head, frozen)
    archives = archive_union(old, current, home)
    need(archives == doc["registry_archives"], "exact locked registry archive union differs")
    receipt = _new_capture(capture_dir, root, old_root, home, mode)
    try:
        receipt["source_before"] = binding
        receipt["runner_sources_before"] = _runner_sources(root, require_runners=True)
        receipt["tools_before"] = _tool_paths()
        receipt["versions"] = _versions(capture_dir, receipt, root, home)
        actual = _actual_graphs(capture_dir, receipt, root, old_root, home)
        need(actual == frozen, "actual locked normalized eight-graph set differs")
        targets = {}
        for period, source_root, commit in (("old", old_root, OLD), ("current", root, head)):
            for family in ("workspace", "fuzz"):
                for graph_mode in ("default", "all"):
                    key = period + "_" + family + "_" + graph_mode
                    graph = actual[key]
                    targets[key] = (v49.verify_target_bytes(source_root, source_root, commit, graph)
                                    if family == "workspace" else
                                    verify_fuzz_targets(source_root, source_root, commit, graph))
                    need(targets[key] == (479 if family == "workspace" else 416),
                         "actual target source binding count differs")
        need(verify_documents(root, old_root, head, doc) == (old, current, binding),
             "actual source interval changed")
        receipt["source_after"] = binding
        need(verify_target_transition(root, old_root, head, frozen) == target_transition,
             "target-byte interval changed")
        need(authority(root) == (doc, frozen) and archive_union(old, current, home) == archives,
             "authority/archive interval changed")
        receipt["runner_sources_after"] = _runner_sources(root, require_runners=True)
        receipt["tools_after"] = _tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        need(_source_tree_admission(root, old_root) == head
             and prior.hosted_binding(root, head, mode) == (arch, hosting),
             "hosted/Git source interval changed")
        if mode == "hosted":
            need(not git(root, "status", "--porcelain=v1", "--untracked-files=no"),
                 "tracked current interval drift")
        _readback_commands(capture_dir, receipt)
        receipt.update(status="PASS_EXACT_COMMITTED_V58_METADATA_CAPTURE", metadata_command_count=8,
                       exact_committed_current_qualified=True)
        capture_identity = _write_json(capture_dir / "capture.json", receipt)
        report = {
            "schema": SCHEMA,
            "status": "CURRENT_V58_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
            "mode": mode, "hosted_interval": hosting, "metadata_host_architecture": arch,
            "historical_v42_v48_v49_v50_v51_v52_v53_v54_v55_v56_qualify_current": False,
            "v57_bpro_inert_promoted": False, "native_execution_qualified": False,
            "physical_arm64_qualified": False, "production_activation": False,
            "whole_chain_native": False, "fuzz_execution_qualified": False,
            "security_native_parity_qualified_by_this_metadata_report": False,
            "source_binding": binding, "graphs": {k: summary(g) for k, g in actual.items()},
            "target_files_bound": targets, "registry_archives": archives,
            "registry_transition": doc["registry_transition"],
            "manifest_transition": doc["manifest_transition"],
            "target_transition": target_transition,
            "baseline_v56_graph_transition": doc["baseline_v56_graph_transition"],
            "capture": {"path": str(capture_dir / "capture.json"), **capture_identity},
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_json(out, report, exclusive=True)
        return report
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        _write_json(capture_dir / "capture.json", receipt)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--head")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("generate", "local", "hosted"), default="local")
    args = parser.parse_args()
    root, old_root, home = (p.resolve(strict=True) for p in
                            (args.root, args.historical_root, args.cargo_home))
    if args.mode == "generate":
        need(args.head is None, "generation does not claim exact committed current qualification")
        report = generate(root, old_root, home, args.output)
    else:
        need(args.head is not None, "exact current head required")
        report = verify(root, old_root, home, args.head, args.output, args.mode)
    print(report["status"])


if __name__ == "__main__":
    main()
