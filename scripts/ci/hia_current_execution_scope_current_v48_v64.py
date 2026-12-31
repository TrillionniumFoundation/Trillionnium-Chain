#!/usr/bin/env python3
"""Exact V64 input binding for the unchanged complete V48 execution domain.

The original V63 scope and both historical capture extensions are checked
unchanged. Only the current Cargo input namespace and its ordinary reader
sources are added; source checks never qualify native execution.
"""
from __future__ import annotations
import copy
from pathlib import Path
import hia_current_execution_scope_current_v48_v63 as previous
import hia_exact_ci_inputs_current_v48_v64 as current_inputs
import hia_current_cargo_graph_v48_v64 as current_graph

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_current_execution_scope_current_v48_v64.py"
PREVIOUS = "scripts/ci/hia_current_execution_scope_current_v48_v63.py"
PREVIOUS_IDENTITY = {'bytes': 12614,
 'sha256': '7df916a3cee7e1c05b2d7c0eaf8837ac609a0954618bbbfe6661c043692f9db8'}
SCHEMA = "trnm.generation-current-execution-scope.current-v48-v64"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.current-v48-v64"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.current-v48-v64"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v64"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
SUCCESSOR_READERS = ('.github/workflows/generation-current-consumers-v48-v64.yml',
 'scripts/ci/hia_current_consumers_source_successor_v64.py',
 'scripts/ci/hia_current_execution_scope_current_v48_v64.py',
 'scripts/ci/join_generation_current_consumers_v48_v64.py',
 'scripts/ci/run_generation_current_consumers_v48_v64.py',
 'scripts/ci/test_hia_current_execution_scope_current_v48_v64.py',
 'scripts/ci/test_hia_generation_current_consumers_v48_v64.py',
 'scripts/ci/test_hia_generation_current_join_v48_v64.py')
CURRENT_READERS = tuple(sorted(set(previous.CURRENT_READERS)
                              | set(current_graph.CURRENT_READERS)
                              | set(current_graph.SUCCESSOR_READERS) | set(SUCCESSOR_READERS)))
COMMON_COMPONENTS, COMMON_COORDINATORS = previous.COMMON_COMPONENTS, previous.COMMON_COORDINATORS
STREAM_COMPONENTS, DIGEST_COMPONENTS = previous.STREAM_COMPONENTS, previous.DIGEST_COMPONENTS
SUCCESS, GROUP_SUCCESS, CONTEXT_SUCCESS = previous.SUCCESS, previous.GROUP_SUCCESS, previous.CONTEXT_SUCCESS
PROFILE_SUCCESS = previous.PROFILE_SUCCESS
require, exact, identity, ordinary = previous.require, previous.exact, previous.identity, previous.ordinary
common_tests, verify_original_test_profile = previous.common_tests, previous.verify_original_test_profile
fresh_components, common_archives, linked_recovery = (
    previous.fresh_components, previous.common_archives, previous.linked_recovery)


def verify_retained_reader(root=ROOT):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(previous.__file__).resolve(strict=True) == root / PREVIOUS
            and Path(current_inputs.__file__).resolve(strict=True) == root / current_inputs.SELF
            and Path(current_graph.__file__).resolve(strict=True) == root / current_graph.SELF,
            "Current V64 execution reader belongs to another checkout")
    exact(identity(ordinary(root, PREVIOUS)), PREVIOUS_IDENTITY,
          "The complete V63 execution scope changed")
    previous.verify_retained_reader(root)
    current_graph.verify_retained_current_readers(root)


def _extend(value, root):
    verify_retained_reader(root)
    require(value["schema"] == previous.SCHEMA
            and len(value["source_sha256"]) == 69
            and len(value["cargo_authority_sha256"]) == 8
            and value["unique_contexts"] == 31
            and value["feature_axes"] == ["verify", "dispatch", "payment", "settlement"]
            and value["cargo_input_schema"] == previous.INPUT_SCHEMA
            and value["cargo_graph_schema"] == previous.GRAPH_SCHEMA
            and value["current_cargo_input_transition"]["required_actual_metadata_commands"] == 16,
            "The complete original V63 execution domain changed")
    current = copy.deepcopy(value)
    current.update(schema=SCHEMA, cargo_input_schema=INPUT_SCHEMA, cargo_graph_schema=GRAPH_SCHEMA)
    current["current_cargo_input_transition"] = {
        "schema": "trnm.generation-current-input-transition.v48-v64",
        "retained_execution_schema": previous.SCHEMA,
        "retained_execution_reader": {"path": PREVIOUS, **PREVIOUS_IDENTITY},
        "previous_input_transition": copy.deepcopy(value["current_cargo_input_transition"]),
        "previous_input_schema": previous.INPUT_SCHEMA,
        "previous_graph_schema": previous.GRAPH_SCHEMA,
        "current_input_schema": INPUT_SCHEMA,
        "current_graph_schema": GRAPH_SCHEMA,
        "current_graph_reader": current_graph.SELF,
        "required_actual_metadata_commands": 16,
        "original_production_path_roster_changed": False,
        "historical_execution_qualifies_current": False,
        "source_controls_are_native_qualification": False,
    }
    current["current_cargo_reader_sources"] = {
        name: identity(ordinary(root, name)) for name in CURRENT_READERS}
    for key in ("source_sha256", "cargo_authority_sha256", "retained_execution_sources",
                "reader_sources", "feature_axes", "unique_contexts", "common_components",
                "components", "test_libraries", "required_common_tests",
                "current_source_transition", "current_cargo_capture_extension",
                "current_cargo_capture_extension_v63"):
        exact(current[key], value[key], "An original execution or capture domain changed: " + key)
    return current


def declared_scope(root=ROOT):
    return _extend(previous.declared_scope(root), root)


def capture(source, root=ROOT):
    # Keep the complete original actual-source and historical-capture checks.
    original = previous.capture(source, root)
    current = _extend(original, root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "V64 scope requires an actual current source interval")
    historical_inputs = (previous.current_inputs.previous_current, previous.current_inputs)
    for name, expected in current["current_cargo_reader_sources"].items():
        selected = [reader for reader in historical_inputs if name in reader.CURRENT_CAPTURE_INPUTS]
        require(len(selected) <= 1, "Historical input namespaces overlap")
        if selected:
            require(name not in source["sources"], "A captured archive aliases ordinary source: " + name)
            observed = source[selected[0].CURRENT_CAPTURE_KEY]["sources"].get(name)
        else:
            observed = source["sources"].get(name)
        exact(observed, expected, "A complete V64 reader is missing or changed: " + name)
    return current


def admit(value, root=ROOT):
    exact(value, declared_scope(root),
          "Missing, altered or historically relabelled V48/V64 execution scope")
