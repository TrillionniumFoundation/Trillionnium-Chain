#!/usr/bin/env python3
"""Committed current V48/V65 admission for the observed candidate Cargo graph.

The V63 and V64 readers keep their original epochs and refusal behavior. This
namespace admits only the complete V65 source authority and actual metadata.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re

import hia_exact_ci_graph_v65 as observed
import hia_current_cargo_graph_v48_v64 as retained_reader

SELF = "scripts/ci/hia_current_cargo_graph_v48_v65.py"
SCHEMA = "trnm.generation-current-producer-graph.v48-v65"
METADATA_SCHEMA = "trnm.generation-current-default-metadata.v48-v65"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v65"
SOURCE_COUNTS = observed.SOURCE_COUNTS
BASE_COMMIT = observed.OLD
WORKSPACE, LOCK = observed.WORKSPACE, observed.LOCK
NODE, M12, BOUNDARY = retained_reader.NODE, retained_reader.M12, retained_reader.BOUNDARY
PACKAGE, BULK = retained_reader.PACKAGE, retained_reader.BULK
WORKER_FEATURE, ORACLE_FEATURE = retained_reader.WORKER_FEATURE, retained_reader.ORACLE_FEATURE
FEATURE, DISPATCH, PAYMENT = retained_reader.FEATURE, retained_reader.DISPATCH, retained_reader.PAYMENT
FEATURE_DELTAS = retained_reader.FEATURE_DELTAS
retained_v39_authority = retained_reader.retained_v39_authority
retained_v40_authority = retained_reader.retained_v40_authority
retained_v41_authority = retained_reader.retained_v41_authority
require_unique_metadata_entries = retained_reader.require_unique_metadata_entries
identity = observed.identity


def require(condition, message):
    if not condition:
        raise ValueError("Current V48/V65 Cargo graph: " + message)


def read_regular(root, name):
    return observed._read(Path(root), name)[0]


def admit(root, expected_head=None):
    root = Path(root).resolve(strict=True)
    head = observed.git(root, "rev-parse", "HEAD")
    require(re.fullmatch(r"[0-9a-f]{40}", head) is not None
            and (expected_head is None or head == expected_head), "exact triggering Git head differs")
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(observed.__file__).resolve(strict=True) == root / observed.SELF,
            "current readers belong to another checkout")
    document, graphs, binding = observed.admit(root, head)
    current = document["source_maps"]["current"]
    summaries = {key: observed.summary(graphs["current_" + key])
                 for key in ("workspace_default", "workspace_all", "fuzz_default", "fuzz_all")}
    return {
        "schema": SCHEMA, "producer_head": head,
        "baseline_commit": observed.OLD, "baseline_tree": observed.OLD_TREE,
        "baseline_document_identities_sha256": hashlib.sha256(
            observed.canonical(document["source_maps"]["old"]["documents"])).hexdigest(),
        "producer_lock": current["documents"][LOCK],
        "producer_manifests": current["documents"],
        "workspace_members": 30, "registry_packages": 162,
        "source_maps": current, "source_modes": document["source_modes"]["current"],
        "source_counts": dict(SOURCE_COUNTS), "authority_sources": binding["authority_sources"],
        "source_successor": document["source_transition"],
        "frozen_authority_binding": document["frozen_authority_binding"],
        "native_input_roster": document["native_input_roster"],
        "authority": {"path": observed.AUTHORITY, **identity(read_regular(root, observed.AUTHORITY))},
        "normalized_graph_archive": document["normalized_graph_archive"],
        "current_graph_summaries": summaries,
        "historical_v63_qualifies_current": False, "historical_v64_qualifies_current": False,
        "runtime_equivalence_claimed": False, **observed.FALSE_CLAIMS,
    }


def validate_normalized_default(root, graph, metadata, workspace, cargo_home):
    """Compare complete unmodified normalized metadata and replay both admissions."""
    root = Path(root).resolve(strict=True)
    workspace, cargo_home = Path(workspace), Path(cargo_home)
    require(workspace.is_absolute() and cargo_home.is_absolute()
            and ".." not in workspace.parts and ".." not in cargo_home.parts,
            "recorded metadata roots are not canonical absolute paths")
    require(type(graph) is dict and graph.get("schema") == SCHEMA, "metadata belongs to another producer graph")
    require_unique_metadata_entries(metadata)
    document, graphs = observed.authority(root)
    normalized = observed.core.v49.normalize(metadata, workspace, cargo_home)
    require(normalized == graphs["current_workspace_default"],
            "complete default metadata differs from the observed V65 graph")
    require(graph == admit(root, graph.get("producer_head")), "producer source/head admission differs")
    require(observed.authority(root) == (document, graphs), "complete metadata authority interval changed")
    actual = observed.summary(normalized)
    require(actual == graph["current_graph_summaries"]["workspace_default"], "complete default graph summary differs")
    return {
        "schema": METADATA_SCHEMA, "workspace_root": str(workspace), "cargo_home": str(cargo_home),
        "packages": actual["packages"], "workspace_members": actual["workspace_members"],
        "active_registry_packages": actual["active_registry_packages"], "local_targets": actual["local_targets"],
        "normalized_graph": identity(observed.canonical(normalized)),
        "local_resolved_features": actual["local_resolved_features"],
        "native_feature_default_enabled": False,
        "historical_execution_qualifies_current": False, "native_execution_qualified": False,
    }


def validate_metadata(root, graph, metadata, cargo_home):
    return validate_normalized_default(root, graph, metadata, Path(root).resolve(strict=True) / "trillionnium", cargo_home)


def validate_documents(baseline, candidate, root=None):
    root = Path(__file__).resolve().parents[2] if root is None else Path(root).resolve(strict=True)
    document, graphs = observed.authority(root)
    old = document["source_maps"]["old"]["documents"]
    current = document["source_maps"]["current"]["documents"]
    require(set(baseline) == set(old)
            and {name: observed.source_identity(raw) for name, raw in baseline.items()} == old,
            "genuine V64 manifest/lock roster differs")
    require(set(candidate) == set(current)
            and {name: observed.source_identity(raw) for name, raw in candidate.items()} == current,
            "reviewed current manifest/lock bytes differ")
    transition = observed.manifest_transition(baseline, candidate)
    require(transition == document["manifest_transition"], "reviewed manifest transition differs")
    require(observed.authority(root) == (document, graphs), "complete document authority interval changed")
    return {
        "workspace_members": 30, "registry_packages": 162,
        "feature_declarations": transition,
        "retained_generation_feature_definitions_unchanged": True,
        "runtime_equivalence_claimed": False,
        "baseline_document_identities_sha256": hashlib.sha256(observed.canonical(old)).hexdigest(),
    }
