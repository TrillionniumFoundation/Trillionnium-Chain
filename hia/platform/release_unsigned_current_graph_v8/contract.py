"""V8 binds current helpers and genuine historical executors as separate domains.

V1--V7 remain byte-frozen. This module never calls an older admission with a
substituted current root, modifies module globals, or promotes a V7 failure.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path
import re
import subprocess
import sys

from hia.platform.release_unsigned_current_graph_v7 import contract as previous
from hia.platform.release_unsigned_full_v2 import contract as frozen

DONOR = previous.DONOR
ORIGINAL = previous.ORIGINAL
RUST_TREE = previous.RUST_TREE
ORIGINAL_CONFIG_TREE = previous.ORIGINAL_CONFIG_TREE
PLATFORM = previous.PLATFORM
NEW_PLATFORM = "hia/platform/release_unsigned_current_graph_v8"
SCHEMA = "trnm.release-unsigned-explicit-source-domains.v8"
BRIDGE_SCHEMA = "trnm.release-unsigned-historical-reference-snapshot.v8"
POLICY = NEW_PLATFORM + "/source_policy.json"
POLICY_IDENTITY = {"bytes": 5209, "sha256": "30628fe0a89ba8e92d8e26ff020ca3a39a508821e8bff10d43fd772dc5e089fe"}
BRIDGE = "scripts/ci/hia_release_unsigned_legacy_reference_v8.py"
CURRENT_PROFILE = "release-unsigned-current-v6"
CURRENT_ROUTE = "scripts/ci/hia_current_profile_v50.py"
ROUTE_FILES = (
    CURRENT_ROUTE,
    "scripts/ci/hia_current_profiles_v50.json",
    "scripts/ci/hia_current_profile_adapters_v50.json",
    "scripts/ci/hia_current_workflow_v50.py",
    "scripts/ci/test_hia_current_profiles_v50.py",
    ".github/workflows/hia-current-profiles-v50.yml",
)
OWN_FILES = (
    NEW_PLATFORM + "/contract.py", NEW_PLATFORM + "/current.py",
    NEW_PLATFORM + "/README.md", POLICY, BRIDGE,
    "scripts/ci/hia_release_unsigned_current_v8.py",
    "scripts/ci/test_hia_release_unsigned_current_v8.py",
    *ROUTE_FILES,
)
SPLIT_HELPERS = frozenset((
    "hia/tests/test_worker_audit_active_scope.py",
    "hia/tests/test_worker_commitment_hash.py",
))
REFERENCE_GUARDS = (
    "hia/platform/auth_delta_candidate/run_signed_h1.py",
    "hia/tests/test_worker_commitment_hash.py",
)
BRIDGE_DEADLINE_SECONDS = 120

require = previous.require
identity = previous.identity
save = previous.save
read = previous.read
canonical = previous.canonical
tooling = previous.tooling
tools_snapshot = previous.tools_snapshot
graph_admission = previous.graph_admission
save_domains = previous.save_domains
current_input_reader = previous.current_input_reader
producer_graph = previous.producer_graph
validate_current_metadata = previous.validate_current_metadata
validate_current_metadata_report = previous.validate_current_metadata_report
metadata_command_snapshot = previous.metadata_command_snapshot
registry_snapshot = previous.registry_snapshot


def current_profile(root):
    """Load the distinct committed route without changing the retained V49 helper."""
    profile = importlib.import_module("scripts.ci.hia_current_profile_v50")
    require(Path(profile.__file__).resolve(strict=True) == Path(root) / CURRENT_ROUTE,
            "Current V50 Release route belongs to another producer")
    return profile


def validate_current_route_sources(current, names, captured):
    require(len(names) == len(set(names)) and set(OWN_FILES) <= set(names)
            and set(captured) == set(names),
            "V50 Release source route omitted or duplicated a required source")
    for name in names:
        canonical(name)
        require(name in current["git_bindings"]
                and current["sources"].get(name) == captured[name],
                "V50 Release route differs from the complete current Git domain: " + name)


def capture_current_route(root, expected_head, current):
    profile = current_profile(root)
    profile.source_relation(CURRENT_PROFILE, root=root)
    names = tuple(profile.source_files(CURRENT_PROFILE, root=root))
    captured = profile.capture_sources(CURRENT_PROFILE, root, expected_head)
    validate_current_route_sources(current, names, captured)
    return {
        "profile": CURRENT_PROFILE, "helper": CURRENT_ROUTE, "sources": captured,
        "old_v49_graph_retained": True, "old_v49_route_rewritten": False,
    }


def load_current_inputs(path, root, expected_head, reader, graph):
    require(Path(reader.__file__).resolve(strict=True) == Path(root) / previous.CURRENT_INPUTS,
            "The actual current Release input reader belongs to another source")
    previous.reviewed_worker_feature_declarations(graph)
    prepared, env = current_profile(root).load_inputs(
        CURRENT_PROFILE, path, root, expected_head)
    require(type(prepared) is dict and prepared.get("schema") == previous.INPUT_SCHEMA,
            "Current V8 Release requires genuine exact inputs.v9")
    previous.compat.input_profile(prepared, graph)
    validate_current_metadata_report(graph, prepared.get("producer_metadata"))
    return prepared, env


def source_policy(root):
    require(identity(Path(root) / POLICY) == POLICY_IDENTITY, "V8 source policy bytes changed")
    policy = read(Path(root) / POLICY)
    require(policy["schema"] == "trnm.release-unsigned-source-policy.v8"
            and policy["historical_donor"] == DONOR
            and policy["historical_original"] == ORIGINAL
            and policy["current_helper_baseline"] == "87707f07279df37ac628a6e26463d0a15650e7ba"
            and set(policy["historical_legacy_files"]) == set(frozen.LEGACY_FILES)
            and set(policy["current_separate_helpers"]) == SPLIT_HELPERS,
            "V8 source policy has another immutable extent")
    return policy


def legacy(root):
    policy = source_policy(root)
    for name, expected in policy["retained_v7"].items():
        canonical(name)
        require(identity(Path(root) / name) == expected,
                "The retained V7 source changed: " + name)
    return previous.legacy(root)


def validate_legacy_helpers(current, historical, policy):
    """Validate data captured by the actual Git domains; this is not a gate."""
    require(set(policy["historical_legacy_files"]) == set(frozen.LEGACY_FILES)
            and set(policy["current_separate_helpers"]) == SPLIT_HELPERS,
            "Historical and current helper rosters must be complete")
    result = {}
    for name in frozen.LEGACY_FILES:
        expected = policy["historical_legacy_files"][name]
        require(historical["sources"].get(name) == expected
                and name in historical["git_bindings"],
                "Actual historical helper differs from its donor: " + name)
        require(name in current["sources"] and name in current["git_bindings"],
                "Current helper is missing from its committed source domain: " + name)
        if name in SPLIT_HELPERS:
            require(current["sources"][name] == policy["current_separate_helpers"][name],
                    "Separately bound current helper differs: " + name)
            execution = "historical byte identity for legacy; separate current byte identity"
        else:
            require(current["sources"][name] == expected
                    and current["git_bindings"][name] == historical["git_bindings"][name],
                    "Unchanged shared helper differs: " + name)
            execution = "unchanged shared source"
        result[name] = {
            "historical": {"identity": expected, "git_binding": historical["git_bindings"][name]},
            "current": {"identity": current["sources"][name],
                        "git_binding": current["git_bindings"][name]},
            "selection": execution, "current_relabelled_as_historical": False,
        }
    return result


def hia_relation(root, donor, current, historical, helper_rows):
    """Retain the complete original HIA closure and exact include extension."""
    require(identity(donor / frozen.GRAPH) == frozen.GRAPH_ID,
            "Historical component graph pin differs")
    require(identity(root / frozen.SOURCE) == identity(donor / frozen.SOURCE) == frozen.SOURCE_ID,
            "Actual unsigned HIA source differs")
    binding_name = PLATFORM + "/source-binding.json"
    require(identity(root / binding_name) == identity(donor / binding_name) == frozen.BINDING_ID,
            "Original unsigned source binding differs")
    binding = read(donor / binding_name)
    require(binding["schema"] == "trnm.release-unsigned-full-source.v1"
            and len(binding["inputs"]) == 14
            and binding["inputs"][frozen.GRAPH] == frozen.GRAPH_ID
            and binding["source"] == frozen.SOURCE_ID
            and len(binding["unchanged_function_bodies"]) == 66
            and len(binding["adapted_functions"]) == 10
            and len(binding["added_functions"]) == 3, "Original unsigned closure changed")
    for name, expected in binding["inputs"].items():
        canonical(name)
        require(historical["sources"].get(name) == expected, "Historical HIA input differs: " + name)
        if name != frozen.GRAPH:
            require(current["sources"].get(name) == expected
                    and current["git_bindings"][name] == historical["git_bindings"][name],
                    "Current producer changed an unsigned HIA dependency: " + name)
    old, new = read(donor / frozen.GRAPH), read(root / frozen.GRAPH)
    require(set(old) == set(new)
            and all(frozen.canonical_json(old[key]) == frozen.canonical_json(new[key])
                    for key in old if key != "includes")
            and isinstance(old["includes"], dict) and isinstance(new["includes"], dict),
            "Current component graph changed a non-include field")
    before, after = old["includes"], new["includes"]
    require(set(before) <= set(after)
            and all(frozen.canonical_json(after[key]) == frozen.canonical_json(value)
                    for key, value in before.items()), "Original include mapping changed")
    additions = {}
    for name in sorted(set(after) - set(before)):
        canonical(name)
        source_name = "hia/" + name
        require(source_name in current["sources"], "Added include entry has no producer source")
        rows = after[name]
        require(isinstance(rows, list), "Added include mapping is not a list")
        dependencies = {}
        for row in rows:
            require(isinstance(row, dict) and set(row) == {"source", "functions"}
                    and isinstance(row["functions"], list) and row["functions"]
                    and all(isinstance(item, str) and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", item)
                            for item in row["functions"]), "Malformed added include mapping")
            dependency = "hia/" + canonical(row["source"])
            require(dependency in current["sources"], "Added dependency has no bound source")
            dependencies[dependency] = current["sources"][dependency]
        additions[name] = {"mapping": rows, "entry": current["sources"][source_name],
                           "dependencies": dependencies}
    return {
        "historical_and_current_helpers": helper_rows,
        "historical_inputs": binding["inputs"], "unchanged_current_hia_inputs": 13,
        "historical_graph": frozen.GRAPH_ID, "actual_current_graph": current["sources"][frozen.GRAPH],
        "all_original_include_mappings_unchanged": True, "non_include_fields_unchanged": True,
        "added_include_mappings": additions, "producer_graph_replaced": False,
        "old_source_binding_rewritten": False, "runtime_hia": frozen.SOURCE_ID,
        "function_count": 79, "old_v7_admission_executed": False,
    }


def historical_git(donor, helper, *arguments):
    env = {**helper.environment(), "GIT_NO_LAZY_FETCH": "1"}
    return subprocess.check_output(
        ["git", "--no-replace-objects", *map(str, arguments)], cwd=donor,
        env=env, stderr=subprocess.PIPE, timeout=60)


def validate_domain_roles(root, donor, expected_head, current, historical):
    require(root != donor and not root.is_relative_to(donor) and not donor.is_relative_to(root),
            "Current producer and historical executor must be separate real roots")
    require(expected_head != DONOR and current["context"]["root"] == str(root)
            and current["context"]["head"] == expected_head
            and historical["context"]["root"] == str(donor)
            and historical["context"]["head"] == DONOR,
            "Current and historical source roles or actual roots were exchanged")


def capture_domains(root, donor, expected_head, helper):
    root, donor = Path(root).resolve(strict=True), Path(donor).resolve(strict=True)
    require(root != donor and not root.is_relative_to(donor) and not donor.is_relative_to(root),
            "Current producer and historical executor must be separate real roots")
    current = helper.source_snapshot(root, expected_head)
    capture = importlib.import_module("hia.platform.worker_private_consumer_v3_qualification.contract")
    require(Path(capture.__file__).resolve() ==
            root / "hia/platform/worker_private_consumer_v3_qualification/contract.py",
            "Parameterized source capture has another source owner")
    historical = capture.capture(donor, "reference")
    validate_domain_roles(root, donor, expected_head, current, historical)
    require(all(name in current["sources"] for name in OWN_FILES),
            "V8 entry, bridge, policy, controls and V50 route must all be committed")
    current_route = capture_current_route(root, expected_head, current)
    policy = source_policy(root)
    for name, expected in policy["retained_v7"].items():
        require(current["sources"].get(name) == expected, "Committed V7 retention changed")
    helper_rows = validate_legacy_helpers(current, historical, policy)
    relation = hia_relation(root, donor, current, historical, helper_rows)
    require(historical_git(donor, helper, "cat-file", "-t", ORIGINAL) == b"commit\n",
            "Historical executor lacks the genuine original commit object")
    trees = {
        "current": {name: helper.git(root, "rev-parse", expected_head + ":" + name).decode().strip()
                    for name in ("trillionnium", "config/pon")},
        "donor": {name: historical_git(donor, helper, "rev-parse", DONOR + ":" + name).decode().strip()
                  for name in ("trillionnium", "config/pon")},
        "original": {name: historical_git(donor, helper, "rev-parse", ORIGINAL + ":" + name).decode().strip()
                     for name in ("trillionnium", "config/pon")},
    }
    require(trees["donor"]["trillionnium"] == trees["original"]["trillionnium"] == RUST_TREE
            and trees["original"]["config/pon"] == ORIGINAL_CONFIG_TREE,
            "Genuine original or donor source trees differ")
    original_guards = {}
    for name in REFERENCE_GUARDS:
        raw = historical_git(donor, helper, "show", ORIGINAL + ":" + name)
        require(raw == (donor / name).read_bytes(),
                "Historical reference guard must still equal its genuine original: " + name)
        original_guards[name] = identity(donor / name)
    return {
        "schema": SCHEMA, "producer": current, "hia_donor": historical,
        "current_source_route": current_route,
        "relation": relation, "rust_domains": trees,
        "original_rust_commit": ORIGINAL, "hia_donor_commit": DONOR,
        "historical_reference_guards": original_guards,
        "legacy_execution_root": str(donor), "current_execution_root": str(root),
        "legacy_execution_relabelled_as_current": False,
        "old_v7_gate_executed": False, "old_v7_failure_superseded": False,
        "retained_v7_sources": policy["retained_v7"],
        "qualifier_sources": {name: current["sources"][name] for name in OWN_FILES},
    }


def bridge_paths(output, label):
    require(re.fullmatch(r"[a-z0-9-]+", label) is not None, "Noncanonical bridge label")
    record = Path(output) / ("legacy-reference-" + label + ".json")
    return record, record.with_name(record.stem + "-source-before.json"), record.with_name(
        record.stem + "-source-after.json")


def reference_snapshot(root, donor, expected_head, output, stage, *, label):
    record, before, after = bridge_paths(output, label)
    process = stage(
        "historical-reference-snapshot-" + label,
        [Path(sys.executable).resolve(strict=True), "-B", root / BRIDGE,
         "--root", root, "--expected-head", expected_head, "--donor", donor,
         "--reference", output / "reference", "--record", record, "--label", label],
        BRIDGE_DEADLINE_SECONDS)
    observed = json.loads(process.stdout)
    require(not process.stderr and read(record) == observed
            and observed["schema"] == BRIDGE_SCHEMA and observed["status"] == "PASS"
            and observed["current_root"] == str(root)
            and observed["historical_root"] == str(donor)
            and observed["historical_head"] == DONOR
            and observed["current_head"] == expected_head
            and observed["source_unchanged"] is True
            and observed["historical_source_before"] == identity(before)
            and observed["historical_source_after"] == identity(after)
            and identity(before) == identity(after)
            and observed["current_relabelled_as_historical"] is False,
            "Historical process did not preserve its separate source and reference domain")
    return observed["snapshot"]


def reference_bridge_snapshot(output, label):
    record, before, after = bridge_paths(output, label)
    command = Path(output) / "commands" / ("historical-reference-snapshot-" + label)
    paths = (record, before, after, command / "command.json",
             command / "stdout.raw", command / "stderr.raw")
    return {path.relative_to(output).as_posix(): identity(path) for path in paths}


def verify_reference_bridge_interval(output, label, expected):
    observed = reference_bridge_snapshot(output, label)
    require(observed == expected, "Initial historical bridge evidence changed")
    return observed
