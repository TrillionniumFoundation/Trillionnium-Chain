#!/usr/bin/env python3
"""Run the retained Worker cohort with explicit journal, shell and named-clock source views."""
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
from hia.tools import worker_suite_current_journal_observer_v1 as worker_suite
from hia.tools import worker_journal_observer_current_v1 as journal_observer
from hia.tests import worker_journal_historical_views_v1 as journal_views
from hia.tests import worker_shell_historical_views_v1 as shell_views
from hia.tests import worker_clock_named29_historical_view_v1 as clock_views
from hia.tools import worker_runtime_profile_current_v3 as current_runtime
from hia.tools import qualify_worker_public577_v1 as original_entry
from hia.tools import worker_node_public577_source_route_v1 as original_fifty
from hia.tools import worker_proc_children_public577_route_v1 as children
from hia.tools import worker_public577_partition_v1 as current_partition
from hia.platform.worker_proc_public577_source_v1 import source_history as history

SELF = 'hia/tools/qualify_worker_public577_journal_observer_v1.py'
LOADED = Path(__file__).read_bytes()
ORACLE_FENCE_SCHEMA = "trnm.hia.worker-public577-journal-observer-qualification.v1"
RETAINED_V3_SOURCES = {
    "hia/tools/qualify_worker_public577_runtime_v3.py": {"bytes": 17644, "sha256": "823e2d520163d4892e5f35cce71a5dd1b03cd24a77fbb6f136f580100e1c1bc2"},
    "hia/tools/worker_suite_runtime_current_v3.py": {"bytes": 18112, "sha256": "86a38b9a1a4d45eb3ddb00d92edb118a1c55276ee3d6bc2730f7bbb6454327a7"},
    "hia/tools/worker_runtime_profile_current_v3.py": {"bytes": 22620, "sha256": "438d27c009a87e4317ced9ba4b06224f6a8750e95046d56bbdc341984d8fa6f0"},
}
RETAINED_V4_SOURCES = {
    "hia/tests/worker_journal_historical_views_v1.py": {
        "bytes": 15227,
        "sha256": "4610b9d4202877d6286c4240efcc4616fb0d08c9af42bdae51029941870977fd"
    },
    "hia/tools/qualify_worker_public577_runtime_v4.py": {
        "bytes": 18830,
        "sha256": "e1f29fff4b8ffda736a039faf35385504b14269c290113817f1e25137ab559b1"
    },
    "hia/tools/worker_suite_runtime_current_v4.py": {
        "bytes": 21045,
        "sha256": "d9a3f199e5b0f0561dc29a6704538e89f36ac1f362912e6912e4554a1f43adb2"
    }
}
RETAINED_V5_SOURCES = {'hia/tests/worker_shell_historical_views_v1.py': {'bytes': 35121, 'sha256': 'ffb05e4da3659b7becc60926f43b5bb9ef0280372e6588036c67a72f0c4c9552'}, 'hia/tools/qualify_worker_public577_runtime_v5.py': {'bytes': 20132, 'sha256': '8dc7795e1ddfb17b46b641cf4987f5bb28b34aa7498aa9b016f58ffff59503db'}, 'hia/tools/worker_suite_runtime_current_v5.py': {'bytes': 23991, 'sha256': 'd82a1f3a78e6141188803167825d662cebf2c7ee4026f1e63c192f4e695604ba'}}
CLOCK_SOURCES = {'hia/tests/worker_clock_named29_historical_view_v1.py': {'bytes': 26882, 'sha256': '611e542ceadb11b7095bb7acfc824bc77c6d07d96a5f5de88264de8d1dd5370f'}, 'hia/tests/worker_clock_named29_historical_sources_v1.json': {'bytes': 107237, 'sha256': '635a77b4caef49f8bb027c89147f8ac5ad8ca650976c44a9b177cc2fe6495e19'}}
RETAINED_V6_SOURCES = {'hia/tools/qualify_worker_public577_runtime_v6.py': {'bytes': 22163, 'sha256': 'adf2dc2692fe0b60859ad142fdb6f2179724d4efa69ce4effbecbf016b3bb3d8'}, 'hia/tools/worker_suite_runtime_current_v6.py': {'bytes': 27227, 'sha256': 'c7387f7a82165136fd4c1541541d7276380be659f486d23fea8000bbe11b0239'}}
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
validate_linked_build = journal_observer.validate_linked_build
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
    """Bind original readers, retained v3/v4/v5 and the exact three source-view domains."""
    root = history.canonical_root(root)
    base = original_entry.source_binding(root, expected_head)
    require(history.identity(original_entry.LOADED) == {
        "bytes": 17792, "sha256": "a7fafa34e3ee873f3c25111236ae02a72775aa2e4ce235917a23e91c36d8a8f8"},
        "The immutable original current Worker entry changed")
    modules = {worker_suite: worker_suite.SELF, current_runtime: current_runtime.SELF,
               journal_views: journal_views.SELF, shell_views: shell_views.SELF,
               clock_views: clock_views.SELF, original_entry: original_entry.SELF,
               journal_observer: journal_observer.SELF,
               journal_observer.evidence: journal_observer.evidence.HELPER}
    require(Path(__file__).resolve(strict=True) == root / SELF
            and all(Path(module.__file__).resolve(strict=True) == root / name
                    for module, name in modules.items()),
            "A current runtime reader was imported from another checkout")
    names = sorted({SELF, worker_suite.SELF, journal_views.SELF, shell_views.SELF,
                    clock_views.SELF, clock_views.DATA, current_runtime.ORIGINAL_RUNTIME,
                    *RETAINED_V3_SOURCES, *RETAINED_V4_SOURCES, *RETAINED_V5_SOURCES,
                    *RETAINED_V6_SOURCES, *journal_observer.SOURCE_NAMES, *journal_observer.FROZEN})
    before = {name: history.read_bound(root / name) for name in names}
    require(before[SELF][0] == LOADED
            and before[worker_suite.SELF][0] == worker_suite.LOADED
            and before[current_runtime.SELF][0] == current_runtime.LOADED
            and before[journal_views.SELF][0] == journal_views._LOADED
            and before[shell_views.SELF][0] == shell_views._LOADED
            and before[clock_views.SELF][0] == clock_views.LOADED
            and before[journal_observer.SELF][0] == journal_observer.LOADED
            and before[journal_observer.evidence.HELPER][0] == journal_observer.EVIDENCE_LOADED,
            "An executing current runtime reader differs from its complete source")
    require(all(history.identity(before[name][0]) == expected
                for name, expected in RETAINED_V3_SOURCES.items()),
            "A retained complete v3 Worker reader changed")
    require(all(history.identity(before[name][0]) == expected
                for name, expected in RETAINED_V4_SOURCES.items()),
            "A retained complete v4 Worker reader changed")
    require(all(history.identity(before[name][0]) == expected
                for name, expected in RETAINED_V5_SOURCES.items()),
            "A retained complete v5 Worker reader changed")
    require(set(CLOCK_SOURCES) == {clock_views.SELF, clock_views.DATA}
            and all(history.identity(before[name][0]) == expected
                    for name, expected in CLOCK_SOURCES.items()),
            "A reviewed complete named-clock source or capsule changed")
    require(all(history.identity(before[name][0]) == expected
                for name, expected in RETAINED_V6_SOURCES.items()),
            "A retained complete v6 Worker reader changed")
    journal_sources, _ = journal_observer.binding({name: history.identity(row[0])["sha256"]
                                                  for name, row in before.items()})
    require(not set(journal_observer.MODULE_FACTORIES).intersection(
                set(journal_views.MODULE_STAGES) | set(shell_views.MODULE_STAGES) | {clock_views.MODULE}),
            "Current native journal and historical source-only domains overlap")
    require(not set(journal_views.MODULE_STAGES).intersection(shell_views.MODULE_STAGES),
            "Historical source module domains overlap")
    require(clock_views.MODULE not in set(journal_views.MODULE_STAGES) | set(shell_views.MODULE_STAGES)
            and len(clock_views.METHODS) == 13
            and len(set(clock_views.METHODS)) == 13,
            "The named-clock historical module or method domain overlaps")
    require(history.identity(before[current_runtime.ORIGINAL_RUNTIME][0])
            == current_runtime.ORIGINAL_RUNTIME_PIN,
            "The immutable original v2 runtime reader changed")
    records = {}
    for name, (raw, state) in before.items():
        require(stat.S_IMODE(state[2]) == 0o644, "Runtime source mode differs: " + name)
        records[name] = {**history.identity(raw), "mode": 0o644,
                         "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                                  usedforsecurity=False).hexdigest(),
                         "physical": list(state)}
    wanted = b"".join(b"100644 blob " + records[name]["git_blob"].encode()
                      + b"\t" + name.encode() + b"\0" for name in names)
    require(git(root, "ls-tree", "-r", "-z", expected_head, "--", *names) == wanted,
            "A complete runtime reader is not its actual committed blob")
    require(all(history.read_bound(root / name) == row for name, row in before.items())
            and original_entry.source_binding(root, expected_head) == base,
            "Original/current Worker reader interval changed")
    return {"schema": "trnm.hia.worker-public577-journal-observer-source-relation.v1",
            "producer_head": expected_head, "producer_tree": base["producer_tree"],
            "original_worker_source_relation": base, "runtime_readers": records,
            "new_namespace_paths": [SELF, worker_suite.SELF, *journal_observer.SOURCE_NAMES],
            "original_v6_runtime_unchanged": True,
            "journal_native_observer_sources": journal_sources,
            "journal_native_observer_modules": sorted(journal_observer.MODULE_FACTORIES),
            "original_v2_runtime_unchanged": True, "original_v3_runtime_unchanged": True,
            "original_v4_runtime_unchanged": True, "original_v5_runtime_unchanged": True,
            "historical_unit_module_stages": dict(journal_views.MODULE_STAGES),
            "historical_shell_unit_module_stages": dict(shell_views.MODULE_STAGES),
            "historical_clock_unit_module_stages": {clock_views.MODULE: clock_views.STAGE},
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
            from hia.tools.worker_suite_current_journal_observer_v1 import run_parallel_suite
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
        "retained_worker_cohort_execution_qualified": accepted and not result.skipped,
        "current_worker_execution_qualified": False,
        "historical_unit_module_stages": dict(journal_views.MODULE_STAGES),
        "historical_shell_unit_module_stages": dict(shell_views.MODULE_STAGES),
        "historical_clock_unit_module_stages": {clock_views.MODULE: clock_views.STAGE},
        "historical_unit_tests_qualify_current_native": False,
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
