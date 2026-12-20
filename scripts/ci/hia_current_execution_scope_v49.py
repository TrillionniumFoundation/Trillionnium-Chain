#!/usr/bin/env python3
"""Recovery digest and complete-library execution on the V8/V42 Cargo graph.

The four feature axes and all 31 contexts are unchanged. Every selected native
context must execute all four common components. Historical scopes and results
keep their own identities and cannot qualify this source domain.
"""
from __future__ import annotations

import hashlib
import importlib
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = "scripts/ci/hia_current_execution_scope_v49.json"
# The implementation may be reviewed before the final carrier is committed.
# An unfrozen draft is refused, including when an old V45 document is supplied.
DOCUMENT_SHA256 = 'a6f9f34f43bd894da1e3d78d3eaba3145cbd62458b22f3a73141b00a2ff3f8a3'
SCHEMA = "trnm.generation-current-execution-scope.v49"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.v49"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.v49"
SUCCESS = "CURRENT_V49_ALL_FOUR_FEATURE_COMBINATIONS_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
GROUP_SUCCESS = "CURRENT_V49_REQUESTED_CONTEXT_GROUP_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
CONTEXT_SUCCESS = "CURRENT_V49_SELECTED_CONTEXT_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS_NOT_FULL_QUALIFICATION"
PROFILE_SUCCESS = "CURRENT_V49_RETAINED_PROFILE_WITH_COMMON_READBACK_CHECKPOINT_AND_G47_RECOVERY_DIGESTS_PASS"
HISTORICAL_HEAD = "5c2631ba6723e8b65d683e365fe61103370c8771"
HISTORY_PREFIX = ".github/workflow-history/current-routing-v49/"
HISTORY_MANIFEST = HISTORY_PREFIX + "manifest.json"

REGISTRY = 'hia/components.json'
REGISTRY_ARCHIVE = HISTORY_PREFIX + 'hia-components-v48.json'
PREVIOUS_COMPONENT_HEAD = '5be21c02d969765a145caaab166ee73652d455fa'
ADDED_COMPONENTS = ('src/worker_agent/adapter_error_truncate_v2.hepta', 'src/worker_agent/adapter_retry_config_v2.hepta', 'src/worker_agent/adapter_terminal_strip.hepta', 'src/worker_agent/assigned_eligibility.hepta', 'src/worker_agent/model_output_verify.hepta')
ROUTING_FILES = (
    ".github/workflows/generation-current-consumers-v42.yml",
    ".github/workflows/generation-recovery-digests-v47.yml",
    ".github/workflows/hia-current-profiles-v42.yml",
    "scripts/ci/hia_current_profile_adapters_v42.json",
    "scripts/ci/hia_current_profile_v42.py",
    "scripts/ci/hia_current_profiles_v42.json",
    "scripts/ci/hia_current_workflow_v42.py",
    "scripts/ci/test_generation_witness_owned_transport_current_v3.py",
    "scripts/ci/test_hia_current_profiles_v42.py",
    "scripts/ci/test_hia_workflow_source_scope_v42.py",
)
STREAM_COMPONENTS = ("readback", "checkpoint")
DIGEST_COMPONENTS = ("recovery_context", "recovery_checkpoint")
COMMON_COMPONENTS = (*STREAM_COMPONENTS, *DIGEST_COMPONENTS)
COMMON_COORDINATORS = {
    "readback": {
        "feature": "hia-generation-checked-bulk-fold-native", "entry": "trnm_g44_readback_step",
        "profile": "hia/platform/generation_streaming_readback_v44", "directory": "readback-v44",
        "receipt": "v44-native-build.json", "archive": "libtrnm_generation_readback_v44.a",
        "schema": "trnm.hia.generation-streaming-readback-static.v44",
        "qualification_schema": "trnm.generation-streaming-readback-qualification.v44",
        "qualification_status": "ACTUAL_NATIVE_READBACK_AND_MACHINE_READBACK_PASS", "cases": 60},
    "checkpoint": {
        "feature": "hia-generation-checked-bulk-fold-native", "entry": "trnm_g45_checkpoint_step",
        "profile": "hia/platform/generation_streaming_checkpoint_v45", "directory": "checkpoint-v45",
        "receipt": "v45-native-build.json", "archive": "libtrnm_generation_checkpoint_v45.a",
        "schema": "trnm.hia.generation-streaming-checkpoint-static.v45",
        "qualification_schema": "trnm.generation-streaming-checkpoint-qualification.v45",
        "qualification_status": "ACTUAL_NATIVE_CHECKPOINT_AND_MACHINE_READBACK_PASS", "cases": 96},
}
COMMON_COORDINATORS.update({"recovery_" + role: {
    "feature": "hia-generation-checked-bulk-fold-native", "entry": "trnm_g47_recovery_" + role,
    "profile": "hia/platform/generation_recovery_digests_v47", "directory": "recovery-" + role + "-v47",
    "receipt": "v47-native-build.json", "archive": "libtrnm_generation_recovery_" + role + "_v47.a",
    "schema": "trnm.hia.recovery-digest-static.v47", "object_stem": role,
} for role in ("context", "checkpoint")})
READER_SOURCES = (DOCUMENT, "scripts/ci/README-hia-current-execution-v49.md",
    "scripts/ci/hia_current_execution_scope_v49.py",
    "scripts/ci/test_hia_current_execution_scope_v49.py",
    "scripts/ci/run_generation_current_consumers_v49.py",
    "scripts/ci/join_generation_current_consumers_v49.py",
    "scripts/ci/test_hia_generation_current_consumers_v49.py",
    "scripts/ci/test_hia_generation_current_join_v49.py",
    "scripts/ci/test_hia_generation_current_observation_v49.py",
    *ROUTING_FILES,
    "scripts/ci/run_current_profile_v49_generation_checked_bulk_consumer_v37.py",
    "scripts/ci/run_current_profile_v49_generation_verify_consumer_v39.py",
    "scripts/ci/hia_current_profile_common_v49.py",
    "scripts/ci/test_hia_current_profile_common_v49.py")

READER_SOURCES = tuple(dict.fromkeys((*READER_SOURCES, *('scripts/ci/hia_current_cargo_migration_v49.json', 'scripts/ci/test_generation_witness_owned_transport_current_v49.py'))))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(actual, expected, message):
    require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def ordinary(root, relative):
    require(type(relative) is str and relative and "\\" not in relative
            and not relative.startswith("/")
            and all(part not in ("", ".", "..") for part in relative.split("/")),
            "Noncanonical V49 execution source")
    path = Path(root) / relative
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Linked or nonregular V49 execution source")
    return path.read_bytes()


def document(root=ROOT):
    require(type(DOCUMENT_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}", DOCUMENT_SHA256),
            "V49 execution authority has not been frozen on the final carrier source")
    raw = ordinary(root, DOCUMENT)
    require(identity(raw)["sha256"] == DOCUMENT_SHA256,
            "V49 execution authority differs from its explicit reviewed identity")
    value = json.loads(raw)
    exact(value["schema"], "trnm.generation-current-execution-authority.v49", "Wrong execution authority namespace")
    exact(value["common_components"], list(COMMON_COMPONENTS), "A common component was removed or reordered")
    exact(value["components"], COMMON_COORDINATORS, "A common native component changed")
    exact(value["test_libraries"], ["m12", "node", "boundary"], "Actual boundary suite is missing")
    exact(value["feature_axes"], ["verify", "dispatch", "payment", "settlement"], "Feature axes changed")
    exact(value["unique_contexts"], 31, "Current context roster changed")
    return value


def common_tests(kind, root=ROOT):
    require(kind in ("m12", "node", "boundary"), "Unknown V49 required test library")
    specifications = document(root)["required_common_tests"][kind]
    require(type(specifications) is list and specifications, "Missing common test source roster")
    names = []
    for spec in specifications:
        source = ordinary(root, spec["path"]).decode("utf-8")
        require(re.search(r"#\[\s*ignore(?:\s|\]|=)", source) is None,
                "A required common recovery, checkpoint or readback test was ignored")
        declared = re.findall(r"(?m)^\s*#\[test\]\s*\n\s*fn ([A-Za-z_][A-Za-z0-9_]*)\s*\(", source)
        require(len(declared) == source.count("#[test]") and len(declared) == len(set(declared)),
                "Unaccounted or duplicate common test declarations")
        observed = sorted(spec["selector"] + name for name in declared)
        exact(observed, spec["names"], "The complete common recovery, checkpoint or readback test roster changed")
        names.extend(observed)
    require(len(names) == len(set(names)), "Common component tests overlap")
    return sorted(names)


def historical_routing(value, root=ROOT):
    """Bind the original route bytes without using an old execution as current."""
    recorded = value["historical_routing"]
    exact(recorded["head"], HISTORICAL_HEAD, "Historical route producer changed")
    exact(recorded["historical_execution_qualifies_current"], False,
          "Historical routes cannot qualify current execution")
    expected_aliases = {name: HISTORY_PREFIX + name for name in ROUTING_FILES}
    exact(recorded["aliases"], expected_aliases, "A historical route was omitted or aliased")
    raw = ordinary(root, HISTORY_MANIFEST)
    exact(recorded["manifest"], {"path": HISTORY_MANIFEST, **identity(raw)},
          "Historical route manifest changed")
    manifest = json.loads(raw)
    exact(sorted(manifest), ["files", "historical_execution_qualifies_current", "historical_head", "schema"],
          "Historical route manifest fields differ")
    exact(manifest["schema"], "trnm.hia-current-routing-history.v49", "Historical route namespace changed")
    exact(manifest["historical_head"], HISTORICAL_HEAD, "Historical route head changed")
    exact(manifest["historical_execution_qualifies_current"], False,
          "Historical execution was relabelled as current")
    exact(sorted(manifest["files"]), sorted(ROUTING_FILES), "The complete original route roster changed")
    for name in ROUTING_FILES:
        row = manifest["files"][name]
        archive = expected_aliases[name]
        exact(sorted(row), ["archive", "bytes", "git_blob", "sha256"], "Historical route entry fields changed")
        exact(row["archive"], archive, "Historical route archive path changed")
        archived = ordinary(root, archive)
        expected = {key: row[key] for key in ("bytes", "sha256")}
        exact(identity(archived), expected, "Original historical route bytes changed: " + name)
        exact(value["retained_execution_sources"].get(archive), expected,
              "A historical route is absent from the retained source interval")
        blob = hashlib.sha1(b"blob " + str(len(archived)).encode() + b"\0" + archived,
                            usedforsecurity=False).hexdigest()
        exact(blob, row["git_blob"], "Historical route no longer matches its original Git blob")
    exact(value["retained_execution_sources"].get(HISTORY_MANIFEST), identity(raw),
          "The historical route manifest is absent from the retained source interval")
    return recorded



def unique_object(pairs):
    value = dict(pairs)
    require(len(value) == len(pairs), "Duplicate component registration field")
    return value


def registration_relation(previous, current, additions):
    """Check the complete immutable predecessor map and only the reviewed additions."""
    exact(sorted(previous), ["includes", "schema"], "Previous registry fields changed")
    exact(sorted(current), ["includes", "schema"], "Current registry fields changed")
    exact(previous["schema"], "trnm.hia.component-includes.v1", "Previous registry schema changed")
    exact(current["schema"], previous["schema"], "Current registry schema changed")
    require(type(previous["includes"]) is dict and type(current["includes"]) is dict
            and type(additions) is dict, "Component registration maps must be objects")
    old, new = previous["includes"], current["includes"]
    exact(len(old), 742, "Previous component registration count changed")
    exact(len(new), 747, "Current component registration count changed")
    exact(sorted(additions), list(ADDED_COMPONENTS), "Reviewed Worker additions changed")
    exact(sorted(set(old) - set(new)), [], "A prior component registration was removed")
    exact(sorted(set(new) - set(old)), list(ADDED_COMPONENTS),
          "Current registry has undeclared component additions")
    exact({name: new[name] for name in old}, old,
          "A prior component registration changed")
    exact({name: new[name] for name in ADDED_COMPONENTS}, additions,
          "A reviewed Worker registration changed")


def component_registration_migration(value, root=ROOT):
    """Bind both complete registry byte identities; source evidence is not execution."""
    recorded = value["component_registration_migration"]
    exact(sorted(recorded), ["added_components", "current_component_count", "current_registry",
          "historical_execution_qualifies_current", "native_execution_performed",
          "previous_component_count", "previous_registry", "previous_scope", "schema"],
          "Component registration migration fields changed")
    exact(recorded["schema"], "trnm.hia-component-registration-migration.v49",
          "Component registration migration namespace changed")
    for flag in ("historical_execution_qualifies_current", "native_execution_performed"):
        exact(recorded[flag], False, "Component source comparison cannot qualify execution")
    previous_scope_name = "scripts/ci/hia_current_execution_scope_v48.json"
    previous_scope_raw = ordinary(root, previous_scope_name)
    exact(recorded["previous_scope"], {"path": previous_scope_name, **identity(previous_scope_raw)},
          "The complete previous V48 authority changed")
    previous_scope = json.loads(previous_scope_raw, object_pairs_hook=unique_object)
    exact(previous_scope["schema"], "trnm.generation-current-execution-authority.v48",
          "The migration predecessor is not the retained V48 authority")
    old_raw = ordinary(root, REGISTRY_ARCHIVE)
    current_raw = ordinary(root, REGISTRY)
    expected_previous = previous_scope["source_sha256"][REGISTRY]
    exact(identity(old_raw), expected_previous, "The frozen previous complete registry changed")
    old_blob = hashlib.sha1(b"blob " + str(len(old_raw)).encode() + b"\0" + old_raw,
                           usedforsecurity=False).hexdigest()
    exact(recorded["previous_registry"], {
        "head": PREVIOUS_COMPONENT_HEAD, "path": REGISTRY, "archive": REGISTRY_ARCHIVE,
        **expected_previous, "git_blob": old_blob}, "Previous registry provenance changed")
    exact(recorded["current_registry"], {"path": REGISTRY, **identity(current_raw)},
          "The current registry differs from the reviewed migration")
    exact(value["source_sha256"][REGISTRY], identity(current_raw),
          "Current registry is absent from the complete production source interval")
    exact(value["retained_execution_sources"][REGISTRY_ARCHIVE], expected_previous,
          "Previous registry is absent from the retained source interval")
    exact(recorded["previous_component_count"], 742, "Previous registration count changed")
    exact(recorded["current_component_count"], 747, "Current registration count changed")
    registration_relation(json.loads(old_raw, object_pairs_hook=unique_object),
                          json.loads(current_raw, object_pairs_hook=unique_object),
                          recorded["added_components"])
    return recorded


def cargo_feature_migration(value, root=ROOT):
    recorded = value["cargo_feature_migration"]
    raw = ordinary(root, recorded["path"])
    exact(identity(raw), {key: recorded[key] for key in ("bytes", "sha256")},
          "Current Cargo migration source identity changed")
    migration = json.loads(raw, object_pairs_hook=unique_object)
    exact(migration["input_schema"], value["cargo_input_schema"], "Current input namespace changed")
    exact(migration["graph_schema"], value["cargo_graph_schema"], "Current graph namespace changed")
    exact(recorded["complete_current_cargo_documents"], 31, "Incomplete Cargo source migration")
    exact(recorded["reviewed_worker_declarations"], 2, "Unexpected Worker feature declaration set")
    for key in ("historical_execution_qualifies_current", "native_execution_performed", "cargo_metadata_executed"):
        exact(recorded[key], False, "A source migration cannot claim native or metadata execution")
        exact(migration[key], False, "Current source data cannot relabel an execution")
    previous = json.loads(ordinary(root, "scripts/ci/hia_current_execution_scope_v48.json"))
    exact(recorded["previous_authorities"], previous["cargo_authority_sha256"],
          "A retained V48 Cargo source authority changed")
    expected = {**recorded["previous_authorities"], **migration["current_manifest_sha256"],
                **migration["current_authorities"]}
    exact(value["cargo_authority_sha256"], expected, "The complete old and current Cargo interval differs")
    for name, wanted in expected.items():
        exact(identity(ordinary(root, name)), wanted, "A current or historical Cargo input changed: " + name)
    return recorded


def declared_scope(root=ROOT):
    """A source-only declaration; all execution qualification flags stay false."""
    value = document(root)
    require(len(READER_SOURCES) == len(set(READER_SOURCES)), "Duplicate current reader source")
    history = historical_routing(value, root)
    return {"schema": SCHEMA, "document": {"path": DOCUMENT, **identity(ordinary(root, DOCUMENT))},
            "cargo_input_schema": value["cargo_input_schema"],
            "cargo_graph_schema": value["cargo_graph_schema"],
            "feature_axes": value["feature_axes"], "unique_contexts": value["unique_contexts"],
            "common_components": value["common_components"], "components": value["components"],
            "test_libraries": value["test_libraries"],
            "required_common_tests": value["required_common_tests"],
            "cargo_authority_sha256": value["cargo_authority_sha256"],
            "retained_execution_sources": value["retained_execution_sources"],
            "historical_routing": history,
            "component_registration_migration": component_registration_migration(value, root),
            "cargo_feature_migration": cargo_feature_migration(value, root),
            "source_sha256": value["source_sha256"],
            "reader_sources": {name: identity(ordinary(root, name)) for name in READER_SOURCES},
            "historical_execution_qualifies_current": False,
            "source_controls_are_native_qualification": False,
            "whole_chain_native": False, "production_activation": False}


def capture(source, root=ROOT):
    scope = declared_scope(root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "V49 scope needs the actual triggering source snapshot")
    for group in ("cargo_authority_sha256", "retained_execution_sources", "source_sha256", "reader_sources"):
        for relative, expected in scope[group].items():
            exact(identity(ordinary(root, relative)), expected,
                  "A V49 execution or unchanged authority source changed: " + relative)
            exact(source["sources"].get(relative), expected,
                  "A V49 execution input was omitted from the actual source interval: " + relative)
    for kind in ("m12", "node", "boundary"):
        common_tests(kind, root)
    return scope


def admit(observed, root=ROOT):
    exact(observed, declared_scope(root), "Missing, altered or historically relabelled V49 execution scope")


def profile_common():
    """Load the current tracked implementation used by retained profile adapters."""
    module = importlib.import_module("hia_current_profile_common_v49")
    require(Path(module.__file__).resolve(strict=True)
            == ROOT / "scripts/ci/hia_current_profile_common_v49.py",
            "Current profile helpers belong to another source tree")
    return module


def verify_original_test_profile(profile, kind):
    return profile_common().verify_original_test_profile(profile, kind)


def fresh_components(output, env, source):
    return profile_common().fresh_components(output, env, source)


def common_archives(output, target, backend, source, env, prepare_archives, components):
    return profile_common().common_archives(output, target, backend, source, env, prepare_archives, components)


def linked_recovery(context, suites, archives, permitted):
    return profile_common().linked_recovery(context, suites, archives, permitted)
