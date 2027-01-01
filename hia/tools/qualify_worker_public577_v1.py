#!/usr/bin/env python3
"""Qualify the current Worker shard with the original native observation lifecycle."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hia.tools import qualify as retained
from hia.tools import component_partition as original_partition
from hia.tools import worker_suite
from hia.tools import worker_node_public577_source_route_v1 as original_fifty
from hia.tools import worker_proc_children_public577_route_v1 as children
from hia.tools import worker_public577_partition_v1 as current_partition
from hia.platform.worker_proc_public577_source_v1 import source_history as history

SELF = "hia/tools/qualify_worker_public577_v1.py"
LOADED = Path(__file__).read_bytes()
ORACLE_FENCE_SCHEMA = "trnm.hia.worker-public577-qualification.v1"
ORIGINAL_SOURCES = {
    "hia/tools/qualify.py": {"bytes": 64040, "sha256": "765dcac4b8a9d19de9e81efc6e1f757cb615606194795dac155fa47c4645d920"},
    "hia/tools/component_partition.py": {"bytes": 41798, "sha256": "8835a3d86fa63160af412565f2e2bcdc711e258f4d1506ed76bc8df1cc1900f5"},
    "hia/tools/worker_suite.py": {"bytes": 17909, "sha256": "14362d3c7d663b0f4ff406f6a361ab5b73558e1d86da5bae29bfc43382fd81bb"},
    "hia/tools/worker_node_public577_source_route_v1.py": {"bytes": 14786, "sha256": "44634639430aaf4e890564b922ce6ef4ade6c5cd2136cfd36e6843385897a39a"},
    "hia/tools/worker_proc_children_public577_route_v1.py": {"bytes": 9137, "sha256": "e7fae4e240c57b1f3e80d696f8433b07c72c7257f93a89d080d981f0c3feab87"},
    "hia/tests/worker_proc_children_public577_source_scope_v1.py": {"bytes": 24961, "sha256": "35ce16437d4f4548f7206f5ed54e9b0767cc8481b322513210de1316c493d711"},
    "hia/platform/worker_proc_public577_source_v1/source_history.py": {"bytes": 15592, "sha256": "4b31736a6f7b3c72a97e38f62fb23df8e39d124f470ec85e93f9dac8cc8b0e48"},
}
SPLIT_GROUPS = retained.SPLIT_GROUPS
SQLITE_COLD_NODE_SHARDS = retained.SQLITE_COLD_NODE_SHARDS
PQ_ROTATION_RECEIVERS = retained.PQ_ROTATION_RECEIVERS
SNAPSHOT_SHARD = retained.SNAPSHOT_SHARD
PLANS = retained.PLANS
ObservedResult = retained.ObservedResult
lineage = retained.lineage
record_completion = retained.record_completion
source_bound_plan = retained.source_bound_plan
rust_oracle_names = retained.rust_oracle_names
pinned_rust_oracles = retained.pinned_rust_oracles
oracle_snapshot = retained.oracle_snapshot
oracle_records = retained.oracle_records
sources = retained.sources
observe_suite = retained.observe_suite
validate_linked_build = retained.validate_linked_build
digest = retained.digest
select_suite = current_partition.select_suite


def require(value, message):
    if not value:
        raise ValueError(message)


def git(root, *arguments):
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "--no-replace-objects", *arguments], cwd=root, env=env,
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=30).stdout


def source_binding(root, expected_head):
    """Bind every changed reader and its immutable dependencies to this actual commit."""
    root = history.canonical_root(root)
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head),
            "An exact current source commit is required")
    require(Path(__file__).resolve(strict=True) == root / SELF and retained.ROOT == root
            and worker_suite.ROOT == root, "Current Worker entry belongs to another checkout")
    modules = {retained: "hia/tools/qualify.py", original_partition: "hia/tools/component_partition.py",
               worker_suite: "hia/tools/worker_suite.py",
               original_fifty: "hia/tools/worker_node_public577_source_route_v1.py",
               children: "hia/tools/worker_proc_children_public577_route_v1.py",
               current_partition: current_partition.SELF,
               history: "hia/platform/worker_proc_public577_source_v1/source_history.py"}
    require(all(Path(module.__file__).resolve(strict=True) == root / name
                for module, name in modules.items()), "A Worker reader was imported from another checkout")
    require(git(root, "rev-parse", "HEAD") == (expected_head + "\n").encode(),
            "The Worker entry is not running on its actual triggering commit")
    tree = git(root, "rev-parse", "HEAD^{tree}").decode("ascii").strip()
    names = sorted({SELF, current_partition.SELF, *ORIGINAL_SOURCES})
    before = {name: history.read_bound(root / name) for name in names}
    require(before[SELF][0] == LOADED
            and before[current_partition.SELF][0] == current_partition.LOADED,
            "The executing new Worker readers differ from their complete physical sources")
    for name, wanted in ORIGINAL_SOURCES.items():
        require(history.identity(before[name][0]) == wanted,
                "An immutable original Worker reader changed: " + name)
    records = {}
    for name, (raw, physical) in before.items():
        require(stat.S_IMODE(physical[2]) == 0o644, "An executable source mode changed: " + name)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                            usedforsecurity=False).hexdigest()
        records[name] = {**history.identity(raw), "git_blob": blob, "mode": 0o644,
                         "physical": list(physical)}
    entries = git(root, "ls-tree", "-r", "-z", expected_head, "--", *names)
    wanted = b"".join(b"100644 blob " + records[name]["git_blob"].encode() + b"\t"
                      + name.encode() + b"\0" for name in names)
    require(entries == wanted, "A complete Worker reader is not its actual committed blob")
    require(all(history.read_bound(root / name) == row for name, row in before.items()),
            "The Worker reader source interval changed")
    require(git(root, "rev-parse", "HEAD") == (expected_head + "\n").encode(),
            "The triggering commit changed during Worker source binding")
    return {"schema": "trnm.hia.worker-public577-source-relation.v1",
            "producer_head": expected_head, "producer_tree": tree, "readers": records,
            "new_namespace_paths": [SELF, current_partition.SELF],
            "original_source_readers_unchanged": True,
            "historical_execution_qualifies_current": False,
            "source_relation_qualifies_native_execution": False}


def route_current_suite(suite, root):
    """Keep all original routing and replace only the exact children-history cohort."""
    original = retained.route_current_suite(suite, root)
    before = list(original_partition.flatten(original))
    identifiers = [children.real_identifier(case) for case in before]
    require({name for name in identifiers if name.startswith(original_fifty.PREFIXES)}
            == original_fifty.CURRENT, "The original fifty current route identities differ")
    routed = children.route(original, root)
    after = list(original_partition.flatten(routed))
    expected = [next((current for current, old in children.ALIASES.items() if old == name), name)
                for name in identifiers]
    require([children.real_identifier(case) for case in after] == expected,
            "Routing changed another current test identity or its order")
    require(len(after) == len(before)
            and {case.id() for case in after if case.id().startswith(original_fifty.PREFIXES)}
                == original_fifty.CURRENT,
            "The complete original route denominator changed")
    return routed



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--require-rust-oracle", action="store_true", required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--shard", choices=("general-worker",), default="general-worker")
    parser.add_argument("--partition-plan", choices=PLANS)
    args = parser.parse_args()
    if sys.flags.optimize or os.environ.get("PYTHONOPTIMIZE") not in (None, "", "0"):
        parser.error("Native component qualification refuses optimized Python")
    if args.output.exists() or args.output.is_symlink():
        parser.error("Observation output must be a new file")
    oracle_names = rust_oracle_names(args.shard)
    missing = [key for key in oracle_names if not os.environ.get(key)]
    if args.require_rust_oracle and missing:
        parser.error("The independent Rust oracles are required: " + ", ".join(missing))
    pinned_oracles = pinned_rust_oracles(args.shard)
    oracles_before = oracle_snapshot(args.shard)
    oracle_before_records = oracle_records(oracles_before)
    if args.require_rust_oracle and set(oracles_before) != set(oracle_names):
        parser.error("Original Rust oracle roster changed before execution")
    actual_lineage = lineage()
    head_before = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual_lineage is not None and actual_lineage["git_head"] != head_before:
        parser.error("Actual component checkout differs from CI lineage")
    plan = source_bound_plan(ROOT, args.partition_plan)
    current_binding_before = source_binding(ROOT, args.expected_head)
    before = sources()
    started = time.monotonic()

    def execute():
        suite = unittest.defaultTestLoader.discover(str(ROOT / "hia/tests"),
                                                   pattern="test_*.py", top_level_dir=str(ROOT))
        suite = route_current_suite(suite, ROOT)
        suite, selected_partition = select_suite(suite, args.shard, plan)
        if args.shard == "general-worker":
            from hia.tools.worker_suite import run_parallel_suite
            child_observation = run_parallel_suite(suite, before, head_before,
                args.output.parent / (args.output.stem + "-worker-processes"))
            return child_observation[0], selected_partition, child_observation
        observed = unittest.TextTestRunner(stream=sys.stderr, verbosity=2,
                                           resultclass=ObservedResult).run(suite)
        return observed, selected_partition, None

    observed, builds, calls, linked_builds = observe_suite(before, execute)
    result, partition, children = observed
    process_observation = None
    if children is not None:
        _, child_builds, child_calls, child_linked, process_observation = children
        builds.extend(child_builds)
        calls.update(child_calls)
        linked_builds.update(child_linked)
    after = sources()
    head_after = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    current_binding_after = source_binding(ROOT, args.expected_head)
    stable = (before == after and head_before == head_after == args.expected_head
              and current_binding_before == current_binding_after)
    partition = record_completion(partition, result)
    accepted = (result.wasSuccessful() and stable and partition["all_selected_completed"]
                and (not args.require_rust_oracle or not result.skipped))
    binding_path = ROOT / "hia/qualification/compiler-binding.json"
    compiler_binding = json.loads(binding_path.read_text())
    compiler_matches = all(b["compiler_sha256"] == compiler_binding["compiler_sha256"]
        for b in builds if b["chain_migration"]["backend"] == "selfhost")
    compiler_matches = compiler_matches and all(
        pins <= {compiler_binding["compiler_sha256"]}
        for _, pins in (validate_linked_build(record, before) for record in linked_builds.values()))
    oracle_failure = None
    try:
        oracles_after = oracle_snapshot(args.shard)
    except (OSError, ValueError) as exc:
        oracles_after = {}
        oracle_failure = str(exc)
    oracle_after_records = oracle_records(oracles_after)
    oracles_unchanged = oracle_failure is None and oracles_before == oracles_after
    pins_unchanged = all(oracle_before_records.get(key) == oracle_after_records.get(key)
                         == {"executable_sha256": wanted} for key, wanted in pinned_oracles.items())
    accepted = accepted and compiler_matches and pins_unchanged and oracles_unchanged
    reference = oracle_after_records.get("TRNM_HIA_RUST_REFERENCE")
    report = {"schema": ORACLE_FENCE_SCHEMA,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if accepted and not result.skipped else "PASS_WITH_SKIPS" if accepted else "FAIL",
        "source_commit_observed": head_before,
        "lineage": actual_lineage,
        "current_worker_source_relation": current_binding_after,
        "current_worker_source_relation_unchanged": current_binding_before == current_binding_after,
        "current_worker_execution_qualified": accepted and not result.skipped,
        "test_partition": partition,
        "worker_processes": process_observation,
        "independent_rust_oracles_required": args.require_rust_oracle,
        "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True)),
        "source_inputs": before, "source_set_sha256": digest(json.dumps(before, sort_keys=True, separators=(",", ":")).encode()),
        "source_unchanged_during_tests": stable,
        "tests": {"run": result.testsRun, "failures": [(str(test), error) for test, error in result.failures],
            "errors": [(str(test), error) for test, error in result.errors],
            "skipped": [(str(test), why) for test, why in result.skipped]},
        "native_calls_through_shared_runner": [{"backend": b, "outcome": s, "count": count}
                                               for (b, s), count in sorted(calls.items())],
        "additional_raw_abi_probes": "The crypto, closed-round, state-root and executor suites also execute explicit native pointer/capacity probes outside the shared-runner counts. M05 lane-owner tests retain actual private contexts across raw native calls, compare complete public-operation histories with the original Rust crate and exercise a real allocator refusal. State-root executes the original 65536-row limit in a separately bounded native child; executor executes an 8192-transaction arena with real misalignment. RS46 executes the original 4 MiB chunk and 6292022-byte six-shard input through its separately bounded native runner; these byte calls are outside the shared-runner counts. Escrow and governance execute complete private mutable sessions through bounded native runners, including real allocation failures; their calls and complete original comparisons remain in dedicated raw artifacts outside shared-runner counts. Peer-lease values use another bounded native runner and retain both the complete actual original crate baseline and all private value comparisons in their own artifact. Oracle values and serde_json use separate sealed native children; their calls, four complete original crate configurations, checked-overflow traps and raw comparisons remain in a dedicated artifact outside shared-runner counts. Control-plane value, private-registry and local signature-guard suites retain their actual original Rust and native observations in separate artifacts; the new local Ed25519 provider profile does not establish production identity. Reactor synthetic API contracts are separate native ELF calls, not real OS fault injection. Complete OS reactor, persistence, executor-original, transport-original and RS46-original controls run in their own mandatory workflow steps. Work's deterministic hardware-scheduled handshake regression and complete native runtime regression have dedicated actual process and raw evidence.",
        "builds": builds, "linked_builds": list(linked_builds.values()),
        "wall_seconds": time.monotonic() - started,
        "rust_reference": None if reference is None else {
            "executable_sha256": reference["executable_sha256"],
            "compiler": subprocess.check_output(["rustc", "-Vv"], text=True)},
        "rust_oracles": oracle_after_records, "rust_oracles_before": oracle_before_records,
        "rust_oracles_unchanged": oracles_unchanged, "rust_oracle_measurement_failure": oracle_failure,
        "pinned_rust_oracles": pinned_oracles,
        "pinned_rust_oracles_unchanged": pins_unchanged,
        "rust_libraries": {key: {"rlib_sha256": digest(Path(os.environ[key]).read_bytes())}
                           for key in ("TRNM_HIA_RUST_TYPES_RLIB",) if os.environ.get(key)},
        "upstream_cold_gate_executed_in_this_run": False,
        "retained_compiler_binding_sha256": digest(binding_path.read_bytes()),
        "selfhost_compiler_matches_cold_qualified_image": compiler_matches,
        "whole_chain_native": False,
        "old_stack_can_be_removed": False, "production_activation": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "tests": result.testsRun, "shard": args.shard,
                      "skipped": len(result.skipped), "source_set_sha256": report["source_set_sha256"],
                      "shared_runner_calls": sum(calls.values()), "wall_seconds": report["wall_seconds"]}))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
