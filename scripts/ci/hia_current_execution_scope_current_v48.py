#!/usr/bin/env python3
"""Current V48 input-domain successor over the unchanged V48.3 execution scope.

The original 69 production inputs, eight Cargo authorities, four feature axes,
31 selections and all runtime/test parameters retain their original admission.
Only the independently source-bound current Cargo/input reader domain is added.
"""
from __future__ import annotations

import copy
from pathlib import Path

import hia_current_execution_scope_v48 as retained
import hia_exact_ci_inputs_current_v48 as current_inputs

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_current_execution_scope_current_v48.py"
RETAINED = "scripts/ci/hia_current_execution_scope_v48.py"
RETAINED_IDENTITY = {
    "bytes": 27624,
    "sha256": "bb073df83a4fa95f7627d9668a602612910fe31dcee0561e5ef069734f08e65c",
}
SCHEMA = "trnm.generation-current-execution-scope.current-v48-v62"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.current-v48-v62"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.current-v48-v62"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v62"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v62"
CURRENT_READERS = (
    SELF,
    "scripts/ci/hia_current_cargo_graph_v48.py",
    "scripts/ci/hia_exact_ci_inputs_current_v48.py",
    "scripts/ci/hia_current_graph_compat_current_v48.py",
    "scripts/ci/hia_registry_source_snapshot_current_v48.py",
    "scripts/ci/test_hia_registry_source_snapshot_current_v48.py",
    "scripts/ci/test_hia_current_cargo_graph_v48.py",
    "scripts/ci/test_hia_exact_ci_inputs_current_v48.py",
    "scripts/ci/test_hia_current_execution_scope_current_v48.py",
    "scripts/ci/hia_current_inputs_workflow_v48.py",
    "config/pon/hia-current-cargo-graph-v62.json",
    "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz",
)
COMMON_COMPONENTS, COMMON_COORDINATORS = retained.COMMON_COMPONENTS, retained.COMMON_COORDINATORS
STREAM_COMPONENTS, DIGEST_COMPONENTS = retained.STREAM_COMPONENTS, retained.DIGEST_COMPONENTS
SUCCESS, GROUP_SUCCESS, CONTEXT_SUCCESS = retained.SUCCESS, retained.GROUP_SUCCESS, retained.CONTEXT_SUCCESS
PROFILE_SUCCESS = retained.PROFILE_SUCCESS
require, exact, identity, ordinary = retained.require, retained.exact, retained.identity, retained.ordinary
common_tests = retained.common_tests
verify_original_test_profile = retained.verify_original_test_profile
fresh_components, common_archives, linked_recovery = (
    retained.fresh_components, retained.common_archives, retained.linked_recovery)


def verify_retained_reader(root):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(retained.__file__).resolve(strict=True) == root / RETAINED
            and Path(current_inputs.__file__).resolve(strict=True) == root / current_inputs.SELF,
            "Current execution source reader belongs to another checkout")
    exact(identity(ordinary(root, RETAINED)), RETAINED_IDENTITY,
          "The original complete V48.3 execution authority changed")


def _extend(value, root):
    verify_retained_reader(root)
    require(len(value["source_sha256"]) == 69 and len(value["cargo_authority_sha256"]) == 8
            and value["feature_axes"] == ["verify", "dispatch", "payment", "settlement"]
            and value["unique_contexts"] == 31
            and value["cargo_input_schema"] == "trnm.hia-public-exact-ci-inputs.v8"
            and value["cargo_graph_schema"] == "trnm.generation-settlement-producer-graph.v42",
            "Original production/Cargo/context/feature authority changed")
    current = copy.deepcopy(value)
    current.update(schema=SCHEMA, cargo_input_schema=INPUT_SCHEMA, cargo_graph_schema=GRAPH_SCHEMA)
    current["current_cargo_input_transition"] = {
        "schema": "trnm.generation-current-input-transition.v48-v62",
        "retained_execution_schema": retained.SCHEMA,
        "retained_execution_reader": {"path": RETAINED, **RETAINED_IDENTITY},
        "retained_execution_authority": copy.deepcopy(value["document"]),
        "previous_input_schema": value["cargo_input_schema"],
        "previous_graph_schema": value["cargo_graph_schema"],
        "current_input_schema": INPUT_SCHEMA, "current_graph_schema": GRAPH_SCHEMA,
        "required_actual_metadata_commands": 16,
        "historical_execution_qualifies_current": False,
        "source_controls_are_native_qualification": False,
    }
    current["current_cargo_reader_sources"] = {
        name: identity(ordinary(root, name)) for name in CURRENT_READERS}
    current["current_cargo_capture_extension"] = current_inputs.capture_extension_declaration()
    for key in ("source_sha256", "cargo_authority_sha256", "retained_execution_sources",
                "reader_sources", "feature_axes", "unique_contexts", "common_components",
                "components", "test_libraries", "required_common_tests", "current_source_transition"):
        exact(current[key], value[key], "Original execution scope changed during input-domain extension")
    return current


def declared_scope(root=ROOT):
    verify_retained_reader(root)
    return _extend(retained.declared_scope(root), root)


def capture(source, root=ROOT):
    verify_retained_reader(root)
    current = _extend(retained.capture(source, root), root)
    exact(source.get(current_inputs.CURRENT_CAPTURE_KEY), current["current_cargo_capture_extension"],
          "Current reader capture extension is absent, changed or incomplete")
    for name, expected in current["current_cargo_reader_sources"].items():
        observed = source["sources"].get(name)
        if name in current_inputs.CURRENT_CAPTURE_INPUTS:
            require(name not in source["sources"],
                    "Current reader capture aliases the retained source map: " + name)
            observed = source[current_inputs.CURRENT_CAPTURE_KEY]["sources"].get(name)
        exact(observed, expected,
              "A current Cargo reader input is absent or changed: " + name)
    return current


def admit(value, root=ROOT):
    exact(value, declared_scope(root),
          "Missing, altered or historically relabelled current V48/V62 execution scope")
