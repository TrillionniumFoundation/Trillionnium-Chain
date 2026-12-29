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
DOCUMENT = "scripts/ci/hia_current_execution_scope_v48.json"
# The implementation may be reviewed before the final carrier is committed.
# An unfrozen draft is refused, including when an old V45 document is supplied.
DOCUMENT_SHA256 = '8b1d8c5ad16e496daecba1289eb369678a6648e04c69b6597ad977edcf437509'
# This additive source-authority transition does not replace the frozen V48
# document or its historical V45/V47 comparisons. The actual execution source
# snapshot must contain these reviewed current bytes, never the historical
# bytes or a calculated-on-demand substitute. Existing V48 receipts without the
# transition cannot qualify this source interval.
PREVIOUS_SOURCE_TRANSITION = {
    "schema": "trnm.generation-current-source-transition.v48.1",
    "reviewed_predecessor": "4e6de45cde63be5df266388683c2470d046eb5bd",
    "historical_authority_sha256": DOCUMENT_SHA256,
    "historical_execution_qualifies_current": False,
    "updates": {
        "cargo_authority_sha256": {
            "trillionnium/crates/trnm-pon-node/Cargo.toml": {
                "previous": {"bytes": 3777, "sha256": "85e1469ad6e5b23c8e31771f16c364202ba054b3d6321081120c07fc9938dddb"},
                "current": {"bytes": 3924, "sha256": "1ca2fdc7b4fa0f0655bef61c062ecdb62ecd6543f09abc4b160ef6069fcfb2d4"},
            },
        },
        "source_sha256": {
            "hia/components.json": {
                "previous": {"bytes": 1085559, "sha256": "6bcaf57af03d9dd4beb0e559f50b99c2cd08f495d89732276a9ae855ba827247"},
                "current": {"bytes": 1100655, "sha256": "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"},
            },
        },
    },
}

# V48.2 admits only the reviewed combined lock/Node declarations; V48.1 and
# historical native results do not qualify this new source interval.
PREVIOUS_SOURCE_TRANSITION_V48_2 = {'schema': 'trnm.generation-current-source-transition.v48.2',
 'reviewed_predecessor': '0d688de9eac96a1a43cc4fa487612199d4ce5d45',
 'historical_authority_sha256': '8b1d8c5ad16e496daecba1289eb369678a6648e04c69b6597ad977edcf437509',
 'prior_transition_sha256': 'e9b54ab23ee1597854a73360aaa6e83390635f822286477fa00be1351c7565c1',
 'historical_execution_qualifies_current': False,
 'updates': {'cargo_authority_sha256': {'trillionnium/Cargo.lock': {'previous': {'bytes': 42586,
                                                                                 'sha256': '994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87'},
                                                                    'current': {'bytes': 42602,
                                                                                'sha256': '478531ed8f2309b53ca1c2357f7987a43a2ac08d8b32ee0a8e7a976f76cd2119'}},
                                        'trillionnium/crates/trnm-pon-node/Cargo.toml': {'previous': {'bytes': 3777,
                                                                                                      'sha256': '85e1469ad6e5b23c8e31771f16c364202ba054b3d6321081120c07fc9938dddb'},
                                                                                         'current': {'bytes': 4055,
                                                                                                     'sha256': '2bf04b495bf0fe3ff346578de3b7bd773ab2ef8d4f42ce66f706ced29fcae4ac'}}},
             'source_sha256': {'hia/components.json': {'previous': {'bytes': 1085559,
                                                                    'sha256': '6bcaf57af03d9dd4beb0e559f50b99c2cd08f495d89732276a9ae855ba827247'},
                                                       'current': {'bytes': 1100655,
                                                                    'sha256': '94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b'}}}}}

# V48.3 binds the reviewed workspace member, locked dependencies and Node
# declarations at a20a6c2. The two earlier transitions remain exact history.
PREVIOUS_SOURCE_TRANSITION_V48_2_SHA256 = (
    "5cb310749fb96ff77c721da6846fdc20311e99173e2574b7356fed39c9b9a845"
)
CURRENT_SOURCE_TRANSITION = {
    "schema": "trnm.generation-current-source-transition.v48.3",
    "reviewed_predecessor": "a20a6c24e4e5ae888892f2923f74974f0356a587",
    "historical_authority_sha256": DOCUMENT_SHA256,
    "prior_transition_sha256": PREVIOUS_SOURCE_TRANSITION_V48_2_SHA256,
    "historical_execution_qualifies_current": False,
    "updates": {
        "cargo_authority_sha256": {
            "trillionnium/Cargo.lock": {
                "previous": {"bytes": 42586, "sha256": "994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87"},
                "current": {"bytes": 42774, "sha256": "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"},
            },
            "trillionnium/Cargo.toml": {
                "previous": {"bytes": 2325, "sha256": "839b96802937793163c55ca63cc03837331bc53382d033840076d424c845e4e9"},
                "current": {"bytes": 2366, "sha256": "8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d"},
            },
            "trillionnium/crates/trnm-pon-node/Cargo.toml": {
                "previous": {"bytes": 3777, "sha256": "85e1469ad6e5b23c8e31771f16c364202ba054b3d6321081120c07fc9938dddb"},
                "current": {"bytes": 5359, "sha256": "218c690ce4c93ae1e28fd1d97e1f069315540394a164cceadc26b53081f11ea3"},
            },
        },
        "source_sha256": {
            "hia/components.json": {
                "previous": {"bytes": 1085559, "sha256": "6bcaf57af03d9dd4beb0e559f50b99c2cd08f495d89732276a9ae855ba827247"},
                "current": {"bytes": 1100655, "sha256": "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"},
            },
        },
    },
}

SCHEMA = "trnm.generation-current-execution-scope.v48"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.v48"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.v48"
SUCCESS = "CURRENT_V48_ALL_FOUR_FEATURE_COMBINATIONS_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
GROUP_SUCCESS = "CURRENT_V48_REQUESTED_CONTEXT_GROUP_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
CONTEXT_SUCCESS = "CURRENT_V48_SELECTED_CONTEXT_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS_NOT_FULL_QUALIFICATION"
PROFILE_SUCCESS = "CURRENT_V48_RETAINED_PROFILE_WITH_COMMON_READBACK_CHECKPOINT_AND_G47_RECOVERY_DIGESTS_PASS"
HISTORICAL_HEAD = "5be21c02d969765a145caaab166ee73652d455fa"
HISTORY_PREFIX = ".github/workflow-history/current-routing-v48/"
HISTORY_MANIFEST = HISTORY_PREFIX + "manifest.json"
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
READER_SOURCES = (DOCUMENT, "scripts/ci/README-hia-current-execution-v48.md",
    "scripts/ci/hia_current_execution_scope_v48.py",
    "scripts/ci/test_hia_current_execution_scope_v48.py",
    "scripts/ci/run_generation_current_consumers_v48.py",
    "scripts/ci/join_generation_current_consumers_v48.py",
    "scripts/ci/test_hia_generation_current_consumers_v48.py",
    "scripts/ci/test_hia_generation_current_join_v48.py",
    "scripts/ci/test_hia_generation_current_observation_v48.py",
    *ROUTING_FILES,
    "scripts/ci/run_current_profile_v48_generation_checked_bulk_consumer_v37.py",
    "scripts/ci/run_current_profile_v48_generation_verify_consumer_v39.py",
    "scripts/ci/hia_current_profile_common_v48.py",
    "scripts/ci/test_hia_current_profile_common_v48.py")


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
            "Noncanonical V48 execution source")
    path = Path(root) / relative
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Linked or nonregular V48 execution source")
    return path.read_bytes()


def document(root=ROOT):
    require(type(DOCUMENT_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}", DOCUMENT_SHA256),
            "V48 execution authority has not been frozen on the final carrier source")
    raw = ordinary(root, DOCUMENT)
    require(identity(raw)["sha256"] == DOCUMENT_SHA256,
            "V48 execution authority differs from its explicit reviewed identity")
    value = json.loads(raw)
    exact(value["schema"], "trnm.generation-current-execution-authority.v48", "Wrong execution authority namespace")
    exact(value["common_components"], list(COMMON_COMPONENTS), "A common component was removed or reordered")
    exact(value["components"], COMMON_COORDINATORS, "A common native component changed")
    exact(value["test_libraries"], ["m12", "node", "boundary"], "Actual boundary suite is missing")
    exact(value["feature_axes"], ["verify", "dispatch", "payment", "settlement"], "Feature axes changed")
    exact(value["unique_contexts"], 31, "Current context roster changed")
    return value


def common_tests(kind, root=ROOT):
    require(kind in ("m12", "node", "boundary"), "Unknown V48 required test library")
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
    exact(manifest["schema"], "trnm.hia-current-routing-history.v48", "Historical route namespace changed")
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


def current_source_authority(value):
    """Derive an exact current interval from the unchanged historical document."""
    transition = json.loads(json.dumps(CURRENT_SOURCE_TRANSITION))
    exact(sorted(transition), [
        "historical_authority_sha256", "historical_execution_qualifies_current",
        "prior_transition_sha256", "reviewed_predecessor", "schema", "updates",
    ], "Current source transition fields changed")
    exact(transition["schema"], "trnm.generation-current-source-transition.v48.3",
          "Current source transition namespace changed")
    exact(transition["reviewed_predecessor"], "a20a6c24e4e5ae888892f2923f74974f0356a587",
          "Current source transition predecessor changed")
    previous_digest = hashlib.sha256(json.dumps(
        PREVIOUS_SOURCE_TRANSITION_V48_2, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()
    exact(previous_digest, PREVIOUS_SOURCE_TRANSITION_V48_2_SHA256,
          "The retained V48.2 source authority changed")
    exact(PREVIOUS_SOURCE_TRANSITION_V48_2["prior_transition_sha256"],
          hashlib.sha256(json.dumps(PREVIOUS_SOURCE_TRANSITION, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest(),
          "The retained V48.2 authority lost its V48.1 predecessor")
    exact(transition["prior_transition_sha256"], previous_digest,
          "Current source transition lost the prior V48.2 authority")
    exact(transition["historical_authority_sha256"], DOCUMENT_SHA256,
          "Current source transition lost the historical authority")
    exact(transition["historical_execution_qualifies_current"], False,
          "Historical sources cannot qualify current execution")
    admitted = {
        "cargo_authority_sha256": {"trillionnium/Cargo.lock", "trillionnium/Cargo.toml",
                                   "trillionnium/crates/trnm-pon-node/Cargo.toml"},
        "source_sha256": {"hia/components.json"},
    }
    exact(sorted(transition["updates"]), sorted(admitted), "Unexpected current source authority group")
    maps = {}
    for group, names in admitted.items():
        updates = transition["updates"][group]
        exact(sorted(updates), sorted(names), "Unexpected current source authority path")
        current = dict(value[group])
        for name, row in updates.items():
            exact(sorted(row), ["current", "previous"], "Current source identity fields changed")
            exact(row["previous"], value[group].get(name),
                  "Current source transition does not bind the historical authority: " + name)
            observed = row["current"]
            require(type(observed) is dict and set(observed) == {"bytes", "sha256"}
                    and type(observed["bytes"]) is int and observed["bytes"] > 0
                    and type(observed["sha256"]) is str
                    and re.fullmatch(r"[0-9a-f]{64}", observed["sha256"])
                    and observed != row["previous"],
                    "Invalid explicit successor source identity: " + name)
            current[name] = observed
        maps[group] = current
    return maps, transition


def _retained_declared_scope(root=ROOT):
    """A source-only declaration; all execution qualification flags stay false."""
    value = document(root)
    require(len(READER_SOURCES) == len(set(READER_SOURCES)), "Duplicate current reader source")
    history = historical_routing(value, root)
    current, transition = current_source_authority(value)
    return {"schema": SCHEMA, "document": {"path": DOCUMENT, **identity(ordinary(root, DOCUMENT))},
            "cargo_input_schema": value["cargo_input_schema"],
            "cargo_graph_schema": value["cargo_graph_schema"],
            "feature_axes": value["feature_axes"], "unique_contexts": value["unique_contexts"],
            "common_components": value["common_components"], "components": value["components"],
            "test_libraries": value["test_libraries"],
            "required_common_tests": value["required_common_tests"],
            "cargo_authority_sha256": current["cargo_authority_sha256"],
            "retained_execution_sources": value["retained_execution_sources"],
            "historical_routing": history,
            "source_sha256": current["source_sha256"],
            "current_source_transition": transition,
            "reader_sources": {name: identity(ordinary(root, name)) for name in READER_SOURCES},
            "historical_execution_qualifies_current": False,
            "source_controls_are_native_qualification": False,
            "whole_chain_native": False, "production_activation": False}


def capture(source, root=ROOT):
    scope = declared_scope(root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "V48 scope needs the actual triggering source snapshot")
    for group in ("cargo_authority_sha256", "retained_execution_sources", "source_sha256", "reader_sources"):
        for relative, expected in scope[group].items():
            exact(identity(ordinary(root, relative)), expected,
                  "A V48 execution or unchanged authority source changed: " + relative)
            exact(source["sources"].get(relative), expected,
                  "A V48 execution input was omitted from the actual source interval: " + relative)
    for kind in ("m12", "node", "boundary"):
        common_tests(kind, root)
    return scope


def admit(observed, root=ROOT):
    exact(observed, declared_scope(root), "Missing, altered or historically relabelled V48 execution scope")


def profile_common():
    """Load the current tracked implementation used by retained profile adapters."""
    module = importlib.import_module("hia_current_profile_common_v48")
    require(Path(module.__file__).resolve(strict=True)
            == ROOT / "scripts/ci/hia_current_profile_common_v48.py",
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

# Only the proven Profile registry entry extends the retained V48.3 interval.
COMPONENTS_ORIGIN = "hia/platform/executor_profile_source_v1/profile-components-origin.json"
COMPONENTS_ORIGIN_IDENTITY = {"bytes": 1529, "sha256": "dbf102c6b20999e6b8c7bcc05c6feb14c1a76306481e4fafa1bc7bc0d25c3ce2"}
PRIOR_COMPONENTS = {"bytes": 1100655, "sha256": "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"}
CURRENT_COMPONENTS = {"bytes": 1101952, "sha256": "65c47ce849d9fada10aee343630ea9155b3e7dbc3cc8dda8071ec0fcb6236ab8"}
OWN_SOURCES = (
    "scripts/ci/hia_current_execution_scope_v64.py",
    "scripts/ci/hia_current_graph_compat_v64.py",
    "scripts/ci/run_generation_current_consumers_v64.py",
    "scripts/ci/join_generation_current_consumers_v64.py",
    "scripts/ci/test_hia_generation_feature_metadata_v64.py",
    "scripts/ci/test_hia_generation_current_admission_v64.py",
    ".github/workflows/generation-current-consumers-v64.yml",
    "scripts/ci/README-hia-current-execution-v64.md",
)
SCHEMA = "trnm.generation-current-execution-scope.v64"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.v64"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.v64"
SUCCESS = "CURRENT_V64_ALL_FOUR_FEATURE_COMBINATIONS_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
GROUP_SUCCESS = "CURRENT_V64_REQUESTED_CONTEXT_GROUP_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
CONTEXT_SUCCESS = "CURRENT_V64_SELECTED_CONTEXT_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS_NOT_FULL_QUALIFICATION"

def strict_json(raw):
    def pairs(items):
        result = {}
        for name, value in items:
            require(name not in result, "Duplicate source document key")
            result[name] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def components_relation(prior_raw, current_raw, origin_raw):
    require(encoded(identity(prior_raw)) == encoded(PRIOR_COMPONENTS), "The genuine C1 components bytes differ")
    require(encoded(identity(current_raw)) == encoded(CURRENT_COMPONENTS), "The exact Profile components bytes differ")
    require(encoded(identity(origin_raw)) == encoded(COMPONENTS_ORIGIN_IDENTITY), "The reviewed single-entry origin differs")
    prior, current, origin = strict_json(prior_raw), strict_json(current_raw), strict_json(origin_raw)
    require(type(prior) is dict and type(current) is dict and set(prior) == set(current),
            "Profile transition changed top-level source keys")
    require(origin.get("path") == "hia/components.json" and origin.get("added_entry") == "src/executor/profile.hepta"
            and origin.get("semantic_inverse_equal") is True
            and encoded(origin.get("prior")) == encoded(PRIOR_COMPONENTS)
            and encoded(origin.get("current")) == encoded(CURRENT_COMPONENTS), "Profile origin has another source domain")
    name = origin["added_entry"]
    require(type(prior.get("includes")) is dict and type(current.get("includes")) is dict
            and name not in prior["includes"] and name in current["includes"]
            and encoded(current["includes"][name]) == encoded(origin["entry_value"]),
            "Profile components relation is not the exact single entry")
    inverse = strict_json(encoded(current))
    del inverse["includes"][name]
    require(encoded(inverse) == encoded(prior), "Removing the single Profile entry does not recover genuine C1")
    return {"schema": "trnm.generation-profile-components-transition.v64",
            "prior": identity(prior_raw), "current": identity(current_raw), "origin": identity(origin_raw),
            "added_entry": name, "inverse_equal": True, "native_execution_qualified": False}

def declared_scope(root=ROOT):
    import hia_current_graph_compat_v64 as compat
    root = Path(root).resolve(strict=True)
    require(Path(compat.__file__).resolve(strict=True) == root / "scripts/ci/hia_current_graph_compat_v64.py",
            "Current compatibility reader came from another source root")
    head = compat.git(root, "rev-parse", "HEAD").decode().strip()
    reader = compat.load_reader(root, head)
    graph, _ = reader.producer_graph(root, head)
    compat.profile(graph)
    baseline = Path(graph["historical_roots"]["baseline"]).resolve(strict=True)
    exact(compat.git(baseline, "rev-parse", "HEAD").decode().strip(), compat.ROOTS["baseline"][0], "True C1 source root required")
    exact(compat.git(baseline, "rev-parse", "HEAD^{tree}").decode().strip(), compat.ROOTS["baseline"][1], "True C1 source tree required")
    prior = ordinary(baseline, "hia/components.json")
    exact(prior, compat.git(baseline, "show", compat.ROOTS["baseline"][0] + ":hia/components.json"), "C1 physical components differ from Git")
    relation = components_relation(prior, ordinary(root, "hia/components.json"), ordinary(root, COMPONENTS_ORIGIN))
    value = _retained_declared_scope(root)
    exact(value["source_sha256"].get("hia/components.json"), PRIOR_COMPONENTS, "Retained scope lost the exact prior components")
    value["source_sha256"] = {**value["source_sha256"], "hia/components.json": dict(CURRENT_COMPONENTS)}
    value.update(schema=SCHEMA, cargo_input_schema=compat.INPUT_SCHEMA, cargo_graph_schema=compat.GRAPH_SCHEMA,
                 producer_graph=graph, profile_components_transition=relation,
                 inherited_execution_source_schema="trnm.generation-current-execution-scope.v48",
                 original_feature_axes_and_native_algorithms_retained=True)
    for name in (*OWN_SOURCES, COMPONENTS_ORIGIN):
        raw = ordinary(root, name)
        exact(raw, compat.git(root, "show", head + ":" + name), "Current consumer source differs from its true Git blob: " + name)
        value["reader_sources"][name] = identity(raw)
    reader.revalidate_producer_graph(root, head, graph)
    return value

CI_ROOT = ROOT / "scripts/ci"

# Bootstrap only actual current Git bytes, then use the complete verified import
# census. Repository pyc files and ambient same-name objects are not admitted.
def _committed_module(name):
    import hashlib
    import stat
    import subprocess
    import types
    path = CI_ROOT / (name + ".py")
    before = path.lstat()
    if path.resolve(strict=True) != path or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Nonordinary current bootstrap source: " + name)
    raw = path.read_bytes()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    command = ["/usr/bin/git", "--no-replace-objects"]
    head = subprocess.check_output([*command, "rev-parse", "HEAD"], cwd=ROOT, env=env).decode().strip()
    relative = "scripts/ci/" + name + ".py"
    row = subprocess.check_output([*command, "ls-tree", "-z", head, "--", relative], cwd=ROOT, env=env)
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
    mode = "100755" if before.st_mode & 0o111 else "100644"
    if row != (mode + " blob " + oid + "\t" + relative).encode() + b"\0":
        raise ValueError("Bootstrap source differs from actual current Git: " + name)
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid", "st_gid", "st_mtime_ns", "st_ctime_ns")
    after = path.lstat()
    if tuple(getattr(before, key) for key in fields) != tuple(getattr(after, key) for key in fields):
        raise ValueError("Bootstrap source changed while reading")
    module = types.ModuleType("trnm_generation_bootstrap_" + name)
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    if module.__file__ != str(path):
        raise ValueError("Bootstrap source changed its own path")
    return module

def main():
    import argparse
    import os
    parser = argparse.ArgumentParser(description="Capture the actual complete V64 generation source interval")
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    for name in ("baseline-root", "source-parent-root", "incoming-root", "phase2-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    compat = _committed_module("hia_current_graph_compat_v64")
    reader = compat.load_reader(ROOT, args.expected_head)
    for name, environment in (("baseline_root", reader.BASELINE_ENV), ("source_parent_root", reader.SOURCE_PARENT_ENV),
                              ("incoming_root", reader.INCOMING_ENV), ("phase2_root", reader.PHASE2_ENV)):
        os.environ[environment] = str(getattr(args, name).resolve(strict=True))
    output = args.output.resolve()
    require(not output.exists() and not output.is_relative_to(ROOT), "Fresh external source observation required")
    with reader.verified_imports(ROOT, args.expected_head):
        module = importlib.import_module("hia_current_execution_scope_v64")
        source = reader.source_snapshot(ROOT, args.expected_head)
        observed = module.capture(source)
        reader.save(output, {"schema": "trnm.generation-current-workflow-scope.v64", "phase": args.phase,
                             "expected_head": args.expected_head, "source": source, "execution_scope": observed,
                             "source_qualified": True, "native_execution_qualified": False})
    print(json.dumps({"phase": args.phase, "expected_head": args.expected_head, "source_qualified": True}))
if __name__ == "__main__":
    main()
