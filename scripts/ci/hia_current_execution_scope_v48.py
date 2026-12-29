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
PRIOR_SOURCE_TRANSITION = {'schema': 'trnm.generation-current-source-transition.v48.2',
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

# The two exact committed lock successors add the ordinary bridge/mempool
# dependency edges and then update only serde_json. Retain the complete V48.2
# authority and recover its lock bytes before admitting a current execution.
PRIOR_TRANSITION_SHA256 = "5cb310749fb96ff77c721da6846fdc20311e99173e2574b7356fed39c9b9a845"
CURRENT_LOCK_IDENTITY = {
    "bytes": 42774, "sha256": "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae",
}
SERDE149_LOCK_IDENTITY = {
    "bytes": 42774, "sha256": "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2",
}
CURRENT_SOURCE_TRANSITION = json.loads(json.dumps(PRIOR_SOURCE_TRANSITION))
CURRENT_SOURCE_TRANSITION.update({
    "schema": "trnm.generation-current-source-transition.v48.3",
    "reviewed_predecessor": "4229fe6c84ea6d956cb37425062fd5313daf7d1c",
    "prior_transition_sha256": PRIOR_TRANSITION_SHA256,
})
CURRENT_SOURCE_TRANSITION["updates"]["cargo_authority_sha256"]["trillionnium/Cargo.lock"]["current"] = (
    dict(CURRENT_LOCK_IDENTITY))

CURRENT_MANIFEST_IDENTITIES = {
    'trillionnium/Cargo.toml': {
        "bytes": 2366,
        "sha256": '8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d',
    },
    'trillionnium/crates/trnm-pon-node/Cargo.toml': {
        "bytes": 5359,
        "sha256": '218c690ce4c93ae1e28fd1d97e1f069315540394a164cceadc26b53081f11ea3',
    },
}
PRIOR_MANIFEST_IDENTITIES = {
    'trillionnium/Cargo.toml': {
        "bytes": 2325,
        "sha256": '839b96802937793163c55ca63cc03837331bc53382d033840076d424c845e4e9',
    },
    'trillionnium/crates/trnm-pon-node/Cargo.toml': {
        "bytes": 4055,
        "sha256": '2bf04b495bf0fe3ff346578de3b7bd773ab2ef8d4f42ce66f706ced29fcae4ac',
    },
}
MANIFEST_INSERTIONS = {
    'trillionnium/Cargo.toml': (
        (
            b'  "crates/trnm-pq-public-verify-bridge",\n'
        ),
    ),
    'trillionnium/crates/trnm-pon-node/Cargo.toml': (
        (
            b'# Explicit read-only M05 QoS snapshot; queue, seen and authority stay original.\n'
            b'hia-mempool-qos-native = ["trnm-mempool/hia-mempool-qos-native"]\n'
            b'# Explicit ordered batch and admission-cache decisions; Node retains M06 and SQL.\n'
            b'hia-mempool-durable-native = ["trnm-mempool/hia-mempool-durable-native"]\n'
        ),
        (
            b'# Separately selected Linux x86-64 borrowed ordinary socket setup only.\n'
            b'hia-socket-nonblocking-native = ["trnm-transport/hia-socket-nonblocking-native"]\n'
            b'# Explicit borrowed ordinary TCP_NODELAY setup; no owner/authority transfer.\n'
            b'hia-socket-nodelay-native = ["trnm-transport/hia-socket-nodelay-native"]\n'
            b'hia-socket-peer-addr-native = ["trnm-transport/hia-socket-peer-addr-native"]\n'
            b'# Explicit borrowed fixed Duration/None socket timeout, distinct absolute framing.\n'
            b'hia-socket-timeout-native = ["trnm-transport/hia-socket-timeout-native"]\n'
            b'# Explicit borrowed TCP frame HIA state machine; original Rust profile remains default.\n'
            b'hia-tcp-frame-io-native = ["trnm-sqlite-io-boundary/hia-tcp-frame-io-native"]\n'
        ),
        (
            b'# Explicit selected reservation decision; original SQLite receipt owner retained.\n'
            b'hia-sqlite-reserve-growth-native = ["trnm-sqlite-io-boundary/hia-sqlite-reserve-growth-native"]\n'
        ),
        (
            b'# Explicit research-only checked history arithmetic; no native admission switch.\n'
            b'hia-research-schedule-precheck-native = []\n'
        ),
    ),
}
CURRENT_SOURCE_TRANSITION["updates"]["cargo_authority_sha256"]["trillionnium/Cargo.toml"] = {
    "previous": dict(PRIOR_MANIFEST_IDENTITIES["trillionnium/Cargo.toml"]),
    "current": dict(CURRENT_MANIFEST_IDENTITIES["trillionnium/Cargo.toml"]),
}
CURRENT_SOURCE_TRANSITION["updates"]["cargo_authority_sha256"]["trillionnium/crates/trnm-pon-node/Cargo.toml"]["current"] = dict(
    CURRENT_MANIFEST_IDENTITIES["trillionnium/crates/trnm-pon-node/Cargo.toml"])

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


def admit_current_lock(raw):
    """Reverse only the two committed lock successors and verify both parents."""
    exact(identity(raw), CURRENT_LOCK_IDENTITY, "Current V48 lock identity differs")

    def replace_once(source, current, previous):
        require(source.count(current) == 1, "Current V48 lock successor is missing or ambiguous")
        return source.replace(current, previous, 1)

    serde = replace_once(
        raw,
        b'name = "serde_json"\nversion = "1.0.157"\n'
        b'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
        b'checksum = "debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc"\n',
        b'name = "serde_json"\nversion = "1.0.149"\n'
        b'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
        b'checksum = "83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86"\n',
    )
    exact(identity(serde), SERDE149_LOCK_IDENTITY, "Original serde149 lock bytes differ")
    previous = replace_once(
        serde,
        b' "sha2 0.10.9",\n "trnm-pq-public-verify-bridge",\n "trnm-protocol",\n',
        b' "sha2 0.10.9",\n "trnm-protocol",\n',
    )
    previous = replace_once(
        previous,
        b'name = "trnm-mempool"\nversion = "0.1.0"\ndependencies = [\n "sha2 0.10.9",\n]\n',
        b'name = "trnm-mempool"\nversion = "0.1.0"\n',
    )
    previous = replace_once(
        previous,
        b'[[package]]\nname = "trnm-pq-public-verify-bridge"\nversion = "0.1.0"\n'
        b'dependencies = [\n "sha2 0.10.9",\n]\n\n',
        b'',
    )
    original = PRIOR_SOURCE_TRANSITION["updates"]["cargo_authority_sha256"]["trillionnium/Cargo.lock"]["current"]
    exact(identity(previous), original, "Original V48.2 lock bytes differ")
    return {"current": identity(raw), "serde149": identity(serde), "v48_2": identity(previous)}


def admit_current_manifests(root=ROOT):
    """Recover each complete prior manifest by removing exact additive blocks."""
    observed = {}
    for name, additions in MANIFEST_INSERTIONS.items():
        raw = ordinary(root, name)
        exact(identity(raw), CURRENT_MANIFEST_IDENTITIES[name], "Current V48 manifest identity differs: " + name)
        previous = raw
        for addition in additions:
            require(previous.count(addition) == 1, "Current V48 manifest insertion is missing or ambiguous: " + name)
            previous = previous.replace(addition, b"", 1)
        exact(identity(previous), PRIOR_MANIFEST_IDENTITIES[name], "Original V48.2 manifest bytes differ: " + name)
        observed[name] = {"current": identity(raw), "previous": identity(previous)}
    return observed


def current_source_authority(value):
    """Derive an exact current interval from the unchanged historical document."""
    transition = json.loads(json.dumps(CURRENT_SOURCE_TRANSITION))
    exact(sorted(transition), [
        "historical_authority_sha256", "historical_execution_qualifies_current",
        "prior_transition_sha256", "reviewed_predecessor", "schema", "updates",
    ], "Current source transition fields changed")
    exact(transition["schema"], "trnm.generation-current-source-transition.v48.3",
          "Current source transition namespace changed")
    exact(transition["reviewed_predecessor"], "4229fe6c84ea6d956cb37425062fd5313daf7d1c",
          "Current source transition predecessor changed")
    exact(transition["prior_transition_sha256"],
          hashlib.sha256(json.dumps(PRIOR_SOURCE_TRANSITION, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest(),
          "Current source transition lost the prior V48.2 authority")
    exact(transition["prior_transition_sha256"], PRIOR_TRANSITION_SHA256,
          "Retained V48.2 transition bytes changed")
    exact(PRIOR_SOURCE_TRANSITION["prior_transition_sha256"],
          hashlib.sha256(json.dumps(PREVIOUS_SOURCE_TRANSITION, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest(),
          "Current source transition lost the prior V48.1 authority")
    exact(transition["historical_authority_sha256"], DOCUMENT_SHA256,
          "Current source transition lost the historical authority")
    exact(transition["historical_execution_qualifies_current"], False,
          "Historical sources cannot qualify current execution")
    exact(PRIOR_MANIFEST_IDENTITIES["trillionnium/Cargo.toml"],
          value["cargo_authority_sha256"]["trillionnium/Cargo.toml"],
          "Workspace manifest inverse lost the original authority")
    exact(PRIOR_MANIFEST_IDENTITIES["trillionnium/crates/trnm-pon-node/Cargo.toml"],
          PRIOR_SOURCE_TRANSITION["updates"]["cargo_authority_sha256"]["trillionnium/crates/trnm-pon-node/Cargo.toml"]["current"],
          "Node manifest inverse lost the prior V48.2 authority")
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


def declared_scope(root=ROOT):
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
    admit_current_lock(ordinary(root, "trillionnium/Cargo.lock"))
    admit_current_manifests(root)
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
