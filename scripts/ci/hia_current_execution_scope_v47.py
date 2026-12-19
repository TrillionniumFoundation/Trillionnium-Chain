#!/usr/bin/env python3
"""Recovery digest and complete-library execution on the V8/V42 Cargo graph.

The four feature axes and all 31 contexts are unchanged. Every selected native
context must execute all four common components. Historical scopes and results
keep their own identities and cannot qualify this source domain.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = "scripts/ci/hia_current_execution_scope_v47.json"
# The implementation may be reviewed before the final carrier is committed.
# An unfrozen draft is refused, including when an old V45 document is supplied.
DOCUMENT_SHA256 = 'b4e1ef2c7de28c67673e12192071502585c137d7c51a1b5af2222f580b12db16'
SCHEMA = "trnm.generation-current-execution-scope.v47"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.v47"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.v47"
SUCCESS = "CURRENT_V47_ALL_FOUR_FEATURE_COMBINATIONS_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
GROUP_SUCCESS = "CURRENT_V47_REQUESTED_CONTEXT_GROUP_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS"
CONTEXT_SUCCESS = "CURRENT_V47_SELECTED_CONTEXT_WITH_COMMON_READBACK_CHECKPOINT_RECOVERY_DIGESTS_AND_BOUNDARY_PASS_NOT_FULL_QUALIFICATION"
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
READER_SOURCES = (DOCUMENT, "scripts/ci/README-hia-current-execution-v47.md",
    "scripts/ci/hia_current_execution_scope_v47.py",
    "scripts/ci/test_hia_current_execution_scope_v47.py",
    "scripts/ci/run_generation_current_consumers_v47.py",
    "scripts/ci/join_generation_current_consumers_v47.py",
    "scripts/ci/test_hia_generation_current_consumers_v47.py",
    "scripts/ci/test_hia_generation_current_join_v47.py",
    "scripts/ci/test_hia_generation_current_observation_v47.py",
    ".github/workflows/generation-recovery-digests-v47.yml")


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
            "Noncanonical V47 execution source")
    path = Path(root) / relative
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Linked or nonregular V47 execution source")
    return path.read_bytes()


def document(root=ROOT):
    require(type(DOCUMENT_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}", DOCUMENT_SHA256),
            "V47 execution authority has not been frozen on the final carrier source")
    raw = ordinary(root, DOCUMENT)
    require(identity(raw)["sha256"] == DOCUMENT_SHA256,
            "V47 execution authority differs from its explicit reviewed identity")
    value = json.loads(raw)
    exact(value["schema"], "trnm.generation-current-execution-authority.v47", "Wrong execution authority namespace")
    exact(value["common_components"], list(COMMON_COMPONENTS), "A common component was removed or reordered")
    exact(value["components"], COMMON_COORDINATORS, "A common native component changed")
    exact(value["test_libraries"], ["m12", "node", "boundary"], "Actual boundary suite is missing")
    exact(value["feature_axes"], ["verify", "dispatch", "payment", "settlement"], "Feature axes changed")
    exact(value["unique_contexts"], 31, "Current context roster changed")
    return value


def common_tests(kind, root=ROOT):
    require(kind in ("m12", "node", "boundary"), "Unknown V47 required test library")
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


def declared_scope(root=ROOT):
    """A source-only declaration; all execution qualification flags stay false."""
    value = document(root)
    return {"schema": SCHEMA, "document": {"path": DOCUMENT, **identity(ordinary(root, DOCUMENT))},
            "cargo_input_schema": value["cargo_input_schema"],
            "cargo_graph_schema": value["cargo_graph_schema"],
            "feature_axes": value["feature_axes"], "unique_contexts": value["unique_contexts"],
            "common_components": value["common_components"], "components": value["components"],
            "test_libraries": value["test_libraries"],
            "required_common_tests": value["required_common_tests"],
            "cargo_authority_sha256": value["cargo_authority_sha256"],
            "retained_execution_sources": value["retained_execution_sources"],
            "source_sha256": value["source_sha256"],
            "reader_sources": {name: identity(ordinary(root, name)) for name in READER_SOURCES},
            "historical_execution_qualifies_current": False,
            "source_controls_are_native_qualification": False,
            "whole_chain_native": False, "production_activation": False}


def capture(source, root=ROOT):
    scope = declared_scope(root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "V47 scope needs the actual triggering source snapshot")
    for group in ("cargo_authority_sha256", "retained_execution_sources", "source_sha256", "reader_sources"):
        for relative, expected in scope[group].items():
            exact(identity(ordinary(root, relative)), expected,
                  "A V47 execution or unchanged authority source changed: " + relative)
            exact(source["sources"].get(relative), expected,
                  "A V47 execution input was omitted from the actual source interval: " + relative)
    for kind in ("m12", "node", "boundary"):
        common_tests(kind, root)
    return scope


def admit(observed, root=ROOT):
    exact(observed, declared_scope(root), "Missing, altered or historically relabelled V47 execution scope")
