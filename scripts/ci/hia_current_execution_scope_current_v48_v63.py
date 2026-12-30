#!/usr/bin/env python3
"""Finite V48/V63 source admission over the immutable complete V48/V62 scope."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import hia_current_execution_scope_current_v48 as previous
import hia_exact_ci_inputs_current_v48_v63 as current_inputs
import hia_current_cargo_graph_v48_v63 as current_graph

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_current_execution_scope_current_v48_v63.py"
PREVIOUS = "scripts/ci/hia_current_execution_scope_current_v48.py"
PREVIOUS_IDENTITY = {
    "bytes": 6202, "sha256": "2afd3085dd8980af3a707ee867cf2292c893f7ef4dce8f24ab48b4a22fc91039",
}
PREVIOUS_TRANSITION_IDENTITY = {
    "bytes": 1369, "sha256": "546be57a653a2d1064536cdf331fcc2d4fe6fc941b0122ec82c751489818d2f4",
}
COMPONENTS = "hia/components.json"
PREVIOUS_COMPONENTS = {
    "bytes": 1100655, "sha256": "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b",
}
CURRENT_COMPONENTS = {
    "bytes": 1101333, "sha256": "ddd5d3e0dcaaa4743c1dec364e146ca36011694e1d85fef43af0d59e0599ff4e",
}
SCHEMA = "trnm.generation-current-execution-scope.current-v48-v63"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.current-v48-v63"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.current-v48-v63"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v63"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v63"
CURRENT_READERS = tuple(sorted(set(previous.CURRENT_READERS) | set(current_graph.CURRENT_READERS) | {
    SELF, "scripts/ci/hia_exact_ci_graph_v63.py", "scripts/ci/test_hia_exact_ci_graph_v63.py",
    "config/pon/hia-current-cargo-graph-v63.json",
    "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz",
}))
COMMON_COMPONENTS, COMMON_COORDINATORS = previous.COMMON_COMPONENTS, previous.COMMON_COORDINATORS
STREAM_COMPONENTS, DIGEST_COMPONENTS = previous.STREAM_COMPONENTS, previous.DIGEST_COMPONENTS
SUCCESS, GROUP_SUCCESS, CONTEXT_SUCCESS = previous.SUCCESS, previous.GROUP_SUCCESS, previous.CONTEXT_SUCCESS
PROFILE_SUCCESS = previous.PROFILE_SUCCESS
require, exact, identity, ordinary = previous.require, previous.exact, previous.identity, previous.ordinary
common_tests = previous.common_tests
verify_original_test_profile = previous.verify_original_test_profile
fresh_components, common_archives, linked_recovery = (
    previous.fresh_components, previous.common_archives, previous.linked_recovery)


def verify_retained_reader(root):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(previous.__file__).resolve(strict=True) == root / PREVIOUS
            and Path(current_inputs.__file__).resolve(strict=True) == root / current_inputs.SELF
            and Path(current_graph.__file__).resolve(strict=True) == root / current_graph.SELF,
            "Current V63 execution reader belongs to another checkout")
    exact(identity(ordinary(root, PREVIOUS)), PREVIOUS_IDENTITY,
          "The complete previous V48/V62 execution reader changed")
    previous.verify_retained_reader(root)
    current_graph.verify_retained_current_readers(root)


def _extend(value, root):
    verify_retained_reader(root)
    require(value["schema"] == previous.SCHEMA
            and len(value["source_sha256"]) == 69 and len(value["cargo_authority_sha256"]) == 8
            and value["feature_axes"] == ["verify", "dispatch", "payment", "settlement"]
            and value["unique_contexts"] == 31
            and value["cargo_input_schema"] == previous.INPUT_SCHEMA
            and value["cargo_graph_schema"] == previous.GRAPH_SCHEMA,
            "The complete original V48/V62 execution domain changed")
    transition_bytes = json.dumps(value["current_source_transition"], sort_keys=True,
                                  separators=(",", ":"), allow_nan=False).encode()
    exact(identity(transition_bytes), PREVIOUS_TRANSITION_IDENTITY,
          "The complete preceding V48.3 source transition changed")
    exact(value["source_sha256"].get(COMPONENTS), PREVIOUS_COMPONENTS,
          "The sole finite source predecessor is not the actual V48.3 registry")
    current = copy.deepcopy(value)
    current.update(schema=SCHEMA, cargo_input_schema=INPUT_SCHEMA, cargo_graph_schema=GRAPH_SCHEMA)
    current["source_sha256"][COMPONENTS] = dict(CURRENT_COMPONENTS)
    current["current_source_transition"] = {
        "schema": "trnm.generation-current-source-transition.v48-v63",
        "reviewed_predecessor": "e982b70904538c1a05288a9573e9b429de08ec61",
        "previous_transition_identity": dict(PREVIOUS_TRANSITION_IDENTITY),
        "previous_transition": copy.deepcopy(value["current_source_transition"]),
        "updates": {"source_sha256": {COMPONENTS: {
            "previous": dict(PREVIOUS_COMPONENTS), "current": dict(CURRENT_COMPONENTS)}}},
        "original_production_path_roster_changed": False,
        "historical_execution_qualifies_current": False,
    }
    current["current_cargo_input_transition"] = {
        "schema": "trnm.generation-current-input-transition.v48-v63",
        "retained_execution_schema": previous.SCHEMA,
        "retained_execution_reader": {"path": PREVIOUS, **PREVIOUS_IDENTITY},
        "retained_execution_authority": copy.deepcopy(value["document"]),
        "previous_input_transition": copy.deepcopy(value["current_cargo_input_transition"]),
        "previous_input_schema": value["cargo_input_schema"],
        "previous_graph_schema": value["cargo_graph_schema"],
        "current_input_schema": INPUT_SCHEMA, "current_graph_schema": GRAPH_SCHEMA,
        "required_actual_metadata_commands": 16,
        "historical_execution_qualifies_current": False,
        "source_controls_are_native_qualification": False,
    }
    current["current_cargo_reader_sources"] = {
        name: identity(ordinary(root, name)) for name in CURRENT_READERS}
    current["current_cargo_capture_extension"] = copy.deepcopy(value["current_cargo_capture_extension"])
    current["current_cargo_capture_extension_v63"] = current_inputs.capture_extension_declaration()
    require(set(current["source_sha256"]) == set(value["source_sha256"])
            and {name for name in current["source_sha256"]
                 if current["source_sha256"][name] != value["source_sha256"][name]} == {COMPONENTS},
            "The finite source successor added, removed or changed another production input")
    for key in ("cargo_authority_sha256", "retained_execution_sources", "reader_sources",
                "feature_axes", "unique_contexts", "common_components", "components",
                "test_libraries", "required_common_tests"):
        exact(current[key], value[key], "Original execution authority changed during V63 admission")
    return current


def declared_scope(root=ROOT):
    verify_retained_reader(root)
    return _extend(previous.declared_scope(root), root)


def capture(source, root=ROOT):
    current = declared_scope(root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "V63 scope needs the actual triggering source snapshot")
    # Preserve the exact original lock inverses, manifest inverses and common
    # test declarations. Only the explicit component-registry bytes differ.
    original = previous.retained
    original.admit_current_lock(ordinary(root, "trillionnium/Cargo.lock"))
    original.admit_current_manifests(root)
    for group in ("cargo_authority_sha256", "retained_execution_sources", "source_sha256", "reader_sources"):
        for relative, expected in current[group].items():
            exact(identity(ordinary(root, relative)), expected,
                  "A V63 execution or retained authority source changed: " + relative)
            exact(source["sources"].get(relative), expected,
                  "An original execution input is missing from the actual V63 interval: " + relative)
    old_inputs = current_inputs.previous_current
    exact(source.get(old_inputs.CURRENT_CAPTURE_KEY), current["current_cargo_capture_extension"],
          "The complete retained V48/V62 capture extension is missing or changed")
    exact(source.get(current_inputs.CURRENT_CAPTURE_KEY), current["current_cargo_capture_extension_v63"],
          "The current V63 capture extension is missing or changed")
    for name, expected in current["current_cargo_reader_sources"].items():
        if name in old_inputs.CURRENT_CAPTURE_INPUTS:
            require(name not in source["sources"], "A retained V62 artifact aliases ordinary source: " + name)
            observed = source[old_inputs.CURRENT_CAPTURE_KEY]["sources"].get(name)
        elif name in current_inputs.CURRENT_CAPTURE_INPUTS:
            require(name not in source["sources"], "A V63 artifact aliases ordinary source: " + name)
            observed = source[current_inputs.CURRENT_CAPTURE_KEY]["sources"].get(name)
        else:
            observed = source["sources"].get(name)
        exact(observed, expected, "A complete current/retained Cargo reader input changed: " + name)
    for kind in ("m12", "node", "boundary"):
        common_tests(kind, root)
    return current


def admit(value, root=ROOT):
    exact(value, declared_scope(root),
          "Missing, altered or historically relabelled V48/V63 execution scope")
