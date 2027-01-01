#!/usr/bin/env python3
"""Explicit one-registry extension of the immutable original native31 scope.

The original 69 production paths, eight Cargo authorities, 41 retained
execution files, three complete libraries, four axes, and 31 selections stay
mandatory.  Only the exact current components body advances from the V64
declaration.  No old receipt or projected worktree is treated as current.
"""
from __future__ import annotations

import copy
from pathlib import Path

import hia_current_execution_scope_current_v48_v64 as previous
import hia_native31_current_graph_v1 as current_graph
import hia_native31_current_inputs_v1 as current_inputs

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_native31_current_scope_v1.py"
PREVIOUS = "scripts/ci/hia_current_execution_scope_current_v48_v64.py"
PREVIOUS_IDENTITY = {"bytes": 6913, "sha256": "c7541c6c93bb2d0305dd40edcfddfd10b3c3055a72fc8b540d507caaeaaedf02"}
COMPONENTS = "hia/components.json"
PRIOR_COMPONENTS = {"bytes": 1101573, "sha256": "817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68"}
CURRENT_COMPONENTS = {"bytes": 1101641, "sha256": "855b64538907ec0eaea20d8edc5ac80b03956a1e5c65e3298d15f7a6cbfd6a35"}
PRIOR_COMPONENTS_GIT_BLOB = "4fe454773746513a42fec7cebc1a6113b29d206e"
CURRENT_COMPONENTS_GIT_BLOB = "5983b03536c31dd317095c33903c2654e8c8d453"
PRIOR_HEAD = "d89dcb57cab7e54e8be30756db7b99fc4eee6925"
PRIOR_TREE = "553e7b04f8f30e6754697bf283e95231ea1550e7"
SCHEMA = "trnm.native31-complete-current-execution-scope.v1"
REPORT_SCHEMA = "trnm.native31-complete-current-consumer-group.v1"
JOIN_SCHEMA = "trnm.native31-complete-current-independent-join.v1"
INPUT_SCHEMA = current_inputs.SCHEMA
GRAPH_SCHEMA = current_graph.SCHEMA
SUCCESSOR_READERS = current_graph.NAMESPACE_SOURCES
CURRENT_READERS = tuple(sorted(set(previous.CURRENT_READERS) | set(SUCCESSOR_READERS)))
COMMON_COMPONENTS, COMMON_COORDINATORS = previous.COMMON_COMPONENTS, previous.COMMON_COORDINATORS
STREAM_COMPONENTS, DIGEST_COMPONENTS = previous.STREAM_COMPONENTS, previous.DIGEST_COMPONENTS
SUCCESS, GROUP_SUCCESS, CONTEXT_SUCCESS = previous.SUCCESS, previous.GROUP_SUCCESS, previous.CONTEXT_SUCCESS
PROFILE_SUCCESS = previous.PROFILE_SUCCESS
require, exact, identity, ordinary = previous.require, previous.exact, previous.identity, previous.ordinary
common_tests, verify_original_test_profile = previous.common_tests, previous.verify_original_test_profile
fresh_components, common_archives, linked_recovery = previous.fresh_components, previous.common_archives, previous.linked_recovery


def verify_retained_reader(root=ROOT):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(previous.__file__).resolve(strict=True) == root / PREVIOUS
            and Path(current_inputs.__file__).resolve(strict=True) == root / current_inputs.SELF
            and Path(current_graph.__file__).resolve(strict=True) == root / current_graph.SELF,
            "Complete-current native31 reader belongs to another checkout")
    exact(identity(ordinary(root, PREVIOUS)), PREVIOUS_IDENTITY, "The complete original V64 execution scope changed")
    previous.verify_retained_reader(root)


def _extend(value, root):
    verify_retained_reader(root)
    require(value["schema"] == previous.SCHEMA and len(value["source_sha256"]) == 69
            and len(value["cargo_authority_sha256"]) == 8
            and len(value["retained_execution_sources"]) == 41
            and value["feature_axes"] == ["verify", "dispatch", "payment", "settlement"]
            and value["unique_contexts"] == 31
            and value["test_libraries"] == ["m12", "node", "boundary"],
            "The complete original native31 execution domain changed")
    exact(value["source_sha256"][COMPONENTS], PRIOR_COMPONENTS, "The retained components predecessor differs")
    current = copy.deepcopy(value)
    current.update(schema=SCHEMA, cargo_input_schema=INPUT_SCHEMA, cargo_graph_schema=GRAPH_SCHEMA)
    current["source_sha256"][COMPONENTS] = dict(CURRENT_COMPONENTS)
    current["current_source_transition"] = {
        "schema": "trnm.native31-complete-current-components-transition.v1",
        "previous_transition": copy.deepcopy(value["current_source_transition"]),
        "updates": {"source_sha256": {COMPONENTS: {
            "previous": dict(PRIOR_COMPONENTS), "current": dict(CURRENT_COMPONENTS),
            "previous_git_blob": PRIOR_COMPONENTS_GIT_BLOB, "current_git_blob": CURRENT_COMPONENTS_GIT_BLOB}}},
        "genuine_predecessor": {"head": PRIOR_HEAD, "tree": PRIOR_TREE},
        "complete_current_relation": current_graph.complete.relation.RELATION,
        "original_production_path_roster_changed": False,
        "historical_execution_qualifies_current": False,
    }
    current["current_cargo_input_transition"] = {
        "schema": "trnm.native31-complete-current-input-transition.v1",
        "retained_execution_schema": previous.SCHEMA,
        "retained_execution_reader": {"path": PREVIOUS, **PREVIOUS_IDENTITY},
        "previous_input_transition": copy.deepcopy(value["current_cargo_input_transition"]),
        "previous_input_schema": previous.INPUT_SCHEMA, "previous_graph_schema": previous.GRAPH_SCHEMA,
        "current_input_schema": INPUT_SCHEMA, "current_graph_schema": GRAPH_SCHEMA,
        "current_input_reader": current_inputs.SELF, "current_graph_reader": current_graph.SELF,
        "required_actual_metadata_commands": 16,
        "original_production_path_roster_changed": False,
        "historical_execution_qualifies_current": False,
        "source_controls_are_native_qualification": False,
    }
    current["current_cargo_reader_sources"] = {name: identity(ordinary(root, name)) for name in CURRENT_READERS}
    require(set(current["source_sha256"]) == set(value["source_sha256"])
            and {name for name in current["source_sha256"]
                 if current["source_sha256"][name] != value["source_sha256"][name]} == {COMPONENTS},
            "The finite complete-current transition changed another production input")
    for field in ("cargo_authority_sha256", "retained_execution_sources", "reader_sources",
                  "feature_axes", "unique_contexts", "common_components", "components",
                  "test_libraries", "required_common_tests", "current_cargo_capture_extension",
                  "current_cargo_capture_extension_v63"):
        exact(current[field], value[field], "The original execution domain changed: " + field)
    return current


def declared_scope(root=ROOT):
    return _extend(previous.declared_scope(root), root)


def component_relation(root, source):
    """Verify both complete identities and real Git bodies; create no view."""
    reader = current_graph.complete
    head = source["context"]["head"]
    require(reader.git(root, "rev-parse", "HEAD").decode().strip() == head,
            "The native31 source snapshot belongs to another actual HEAD")
    require(reader.git(root, "cat-file", "-t", PRIOR_HEAD) == b"commit\n"
            and reader.git(root, "rev-parse", PRIOR_HEAD + "^{tree}").decode().strip() == PRIOR_TREE,
            "Genuine components predecessor commit/tree is absent or different")
    reader.git(root, "merge-base", "--is-ancestor", PRIOR_HEAD, head)
    old = reader.tree_rows(root, PRIOR_HEAD, {COMPONENTS})
    require(old == {COMPONENTS: ("100644", "blob", PRIOR_COMPONENTS_GIT_BLOB)},
            "Genuine components predecessor blob or mode differs")
    previous_raw = reader.git(root, "cat-file", "blob", PRIOR_COMPONENTS_GIT_BLOB)
    exact(reader.source_identity(previous_raw), {**PRIOR_COMPONENTS, "git_blob": PRIOR_COMPONENTS_GIT_BLOB},
          "The complete genuine components preimage differs")
    raw = ordinary(root, COMPONENTS)
    exact(reader.source_identity(raw), {**CURRENT_COMPONENTS, "git_blob": CURRENT_COMPONENTS_GIT_BLOB},
          "The complete current components body differs")
    rows = reader.tree_rows(root, head, {COMPONENTS})
    require(rows == {COMPONENTS: ("100644", "blob", CURRENT_COMPONENTS_GIT_BLOB)},
            "Current components are not the actual triggering committed source")
    doc_raw = ordinary(root, reader.relation.RELATION)
    exact(source["sources"].get(reader.relation.RELATION), identity(doc_raw),
          "The complete current source relation is absent from the real source interval")
    doc = reader.relation.load_relation(doc_raw)
    current = reader.relation.flatten(doc["current_source_maps"])
    exact(current[COMPONENTS], {**CURRENT_COMPONENTS, "git_blob": CURRENT_COMPONENTS_GIT_BLOB},
          "The current complete original-reader relation binds another components body")
    require(doc["current_source_modes"][COMPONENTS] == 0o644
            and doc["retained_projection_is_current_source"] is False,
            "The current components relation mode or projection scope differs")
    require(reader.git(root, "rev-parse", "HEAD").decode().strip() == head,
            "The real components source interval changed")


def capture(source, root=ROOT):
    root = Path(root).resolve(strict=True)
    current = declared_scope(root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "Complete-current native31 requires the actual source snapshot")
    # The old lock and both exact manifest inverses are executed unchanged.
    v63 = previous.previous
    original = v63.previous.retained
    original.admit_current_lock(ordinary(root, "trillionnium/Cargo.lock"))
    v63.admit_current_manifests(root)
    component_relation(root, source)
    for group in ("cargo_authority_sha256", "retained_execution_sources", "source_sha256", "reader_sources"):
        for name, expected in current[group].items():
            exact(identity(ordinary(root, name)), expected, "An original execution source changed: " + name)
            exact(source["sources"].get(name), expected, "An execution input is absent from the real interval: " + name)
    historical_inputs = (v63.current_inputs.previous_current, v63.current_inputs)
    for reader, field in zip(historical_inputs, ("current_cargo_capture_extension", "current_cargo_capture_extension_v63")):
        exact(source.get(reader.CURRENT_CAPTURE_KEY), current[field], "An original graph archive capture extension changed")
    for name, expected in current["current_cargo_reader_sources"].items():
        selected = [reader for reader in historical_inputs if name in reader.CURRENT_CAPTURE_INPUTS]
        require(len(selected) <= 1, "A reader aliases two historical capture domains")
        if selected:
            require(name not in source["sources"], "A historical graph artifact aliases ordinary source")
            actual = source[selected[0].CURRENT_CAPTURE_KEY]["sources"].get(name)
        else:
            actual = source["sources"].get(name)
        exact(actual, expected, "A complete current/retained native31 reader input changed: " + name)
    for kind in ("m12", "node", "boundary"):
        common_tests(kind, root)
    return current


def admit(value, root=ROOT):
    exact(value, declared_scope(root), "Missing, altered or historically relabelled complete-current native31 scope")
