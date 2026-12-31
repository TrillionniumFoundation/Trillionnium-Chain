#!/usr/bin/env python3
"""Current V48/V64 source admission over the complete observed V63 graph.

The complete two-leaf M14 successor runs before the one-registry source epoch.
Every other source, graph, historical replay and actual metadata comparison
remains required. No historical native qualification is transferred.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re

import hia_exact_ci_graph_v42 as retained
import hia_exact_ci_graph_v63 as observed
import hia_current_v61_history_v1 as history
import hia_current_source_successor_v64 as source_successor
import hia_current_registry_successor_v64 as registry_successor

SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
METADATA_SCHEMA = "trnm.generation-current-default-metadata.v48-v64"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v64"
SELF = "scripts/ci/hia_current_cargo_graph_v48_v64.py"
SUCCESSOR_READERS = (
    'scripts/ci/hia_current_execution_scope_current_v48_v64.py',
    'scripts/ci/run_generation_current_consumers_v48_v64.py',
    'scripts/ci/join_generation_current_consumers_v48_v64.py',
    'scripts/ci/test_hia_current_execution_scope_current_v48_v64.py',
    'scripts/ci/test_hia_generation_current_consumers_v48_v64.py',
    'scripts/ci/test_hia_generation_current_join_v48_v64.py',
    'scripts/ci/hia_current_consumers_source_successor_v64.py',
    '.github/workflows/generation-current-consumers-v48-v64.yml',
    source_successor.SELF, source_successor.RELATION,
    registry_successor.SELF, registry_successor.RELATION,
    "scripts/ci/hia_current_cargo_graph_v48_v63.py",
    SELF, "scripts/ci/hia_exact_ci_inputs_current_v48_v64.py",
    "scripts/ci/hia_current_graph_compat_current_v48_v64.py",
    "scripts/ci/test_hia_current_source_successor_v64.py",
    "scripts/ci/test_hia_current_cargo_graph_v48_v64.py",
    "scripts/ci/test_hia_exact_ci_inputs_current_v48_v64.py",
)
CURRENT_READERS = (
    "scripts/ci/test_hia_generation_current_consumers_v48_v63.py",
    "scripts/ci/test_hia_generation_current_join_v48_v63.py",
    SELF,
    "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py",
    "scripts/ci/hia_current_graph_compat_current_v48_v63.py",
    "scripts/ci/hia_registry_source_snapshot_current_v48_v63.py",
    "scripts/ci/test_hia_registry_source_snapshot_current_v48_v63.py",
    "scripts/ci/test_hia_current_cargo_graph_v48_v63.py",
    "scripts/ci/test_hia_exact_ci_inputs_current_v48_v63.py",
    'scripts/ci/hia_current_execution_scope_current_v48_v63.py',
    'scripts/ci/test_hia_current_execution_scope_current_v48_v63.py',
    'scripts/ci/test_hia_current_execution_scope_v48_v63.py',
    'scripts/ci/hia_current_inputs_workflow_v48_v63.py',
    'scripts/ci/test_hia_workflow_source_scope_v42_v63.py',
)
FROZEN_V62_CURRENT_READERS = {
    "scripts/ci/hia_current_cargo_graph_v48.py": {
        "bytes": 11021,
        "sha256": "1065a5e4b23c3dbbcd7048aeb6b28a9aebfcfef6f8c4d8f189f905739468b95c"
    },
    "scripts/ci/hia_exact_ci_inputs_current_v48.py": {
        "bytes": 23742,
        "sha256": "eaa0a826b5ff03c8dc0837006cfa0c2900e23d077f4098bb4ab74ca76750bccf"
    },
    "scripts/ci/hia_current_graph_compat_current_v48.py": {
        "bytes": 6336,
        "sha256": "5d86180ea9dadb9ee3c65dd5cafc883e7d147b87f2d4d9840e31ef0b5288c589"
    },
    "scripts/ci/hia_current_execution_scope_current_v48.py": {
        "bytes": 6202,
        "sha256": "2afd3085dd8980af3a707ee867cf2292c893f7ef4dce8f24ab48b4a22fc91039"
    },
    "scripts/ci/hia_registry_source_snapshot_current_v48.py": {
        "bytes": 13799,
        "sha256": "a319b1b080405c043f720b86964795a83f82b0165257a1984d4c35137e393b9b"
    },
    "scripts/ci/hia_current_inputs_workflow_v48.py": {
        "bytes": 12298,
        "sha256": "3b1834b81468fbd423d5102f18b8e40ecb550e82627de05504c2a887c4eb8a94"
    }
}
SOURCE_COUNTS = {"documents": 34, "targets": 484, "readmes": 24, "extra": 146}
BASE_COMMIT = observed.OLD
WORKSPACE, LOCK = observed.WORKSPACE, observed.LOCK
NODE, M12, BOUNDARY = retained.NODE, retained.M12, retained.BOUNDARY
PACKAGE, BULK = retained.PACKAGE, retained.BULK
WORKER_FEATURE = observed.predecessor.FEATURE
ORACLE_FEATURE = observed.FEATURE
FEATURE, DISPATCH, PAYMENT = retained.FEATURE, retained.DISPATCH, retained.PAYMENT
FEATURE_DELTAS = retained.FEATURE_DELTAS
retained_v39_authority = retained.retained_v39_authority
retained_v40_authority = retained.retained_v40_authority
retained_v41_authority = retained.retained_v41_authority
require_unique_metadata_entries = retained.require_unique_metadata_entries
identity = observed.ident


def require(condition, message):
    if not condition:
        raise ValueError("Current V48 Cargo graph: " + message)


def read_regular(root, name):
    return observed.read_regular(Path(root) / name, 32 << 20)


def verify_retained_current_readers(root):
    source_successor.verify_retained_readers(root, source_successor.load_relation(root))
    for name, expected in FROZEN_V62_CURRENT_READERS.items():
        require(identity(read_regular(root, name)) == expected,
                "frozen V48/V62 current reader changed: " + name)


def _reviewed_document(root):
    """Reject changed bytes before expensive graph replay; never admits a result."""
    verify_retained_current_readers(root)
    require(type(observed.AUTHORITY_SHA) is str,
            "final reviewed V63 authority has not been configured")
    raw = observed.read_regular(Path(root) / observed.AUTHORITY, 8 << 20)
    require(hashlib.sha256(raw).hexdigest() == observed.AUTHORITY_SHA,
            "unreviewed current authority bytes")
    return observed.strict_json(raw)


def _source_authority(root, expected_head, document):
    maps, successor_binding = registry_successor.admit(root, expected_head, document)
    require(set(maps) == set(SOURCE_COUNTS)
            and {key: len(value) for key, value in maps.items()} == SOURCE_COUNTS,
            "reviewed current source roster differs")
    records = {}
    for field, entries in maps.items():
        for name, expected in entries.items():
            require(expected is not None, "current source is absent: " + name)
            actual = observed.source_identity(read_regular(root, name))
            require(actual == expected, "reviewed current source changed: " + name)
            require(name not in records or records[name] == expected,
                    "overlapping source identities disagree: " + name)
            records[name] = actual
    observed._bind_records(root, expected_head, records)
    names = (set(observed.HISTORICAL_AUTHORITIES) | set(observed.RUNNERS)
             | {observed.AUTHORITY, observed.GRAPHS} | set(CURRENT_READERS)
             | set(FROZEN_V62_CURRENT_READERS) | set(SUCCESSOR_READERS)
             | {history.ALIASES.get(name, name) for name in history.SOURCES})
    authorities = {name: observed.source_identity(read_regular(root, name))
                   for name in sorted(names)}
    observed._bind_records(root, expected_head, authorities)
    # Admit every actually loaded source module without making the receipt's
    # finite authority roster depend on Python import order.
    observed._bind_records(root, expected_head,
                           observed._runner_sources(root, require_runners=True))
    return maps, authorities, successor_binding


def admit(root, expected_head=None):
    root = Path(root).resolve(strict=True)
    head = observed.git(root, "rev-parse", "HEAD")
    require(expected_head is None or head == expected_head,
            "triggering Git head differs")
    require(re.fullmatch(r"[0-9a-f]{40}", head) is not None,
            "immutable source head required")
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(observed.__file__).resolve(strict=True) == root / observed.RUNNERS[0]
            and Path(source_successor.__file__).resolve(strict=True) == root / source_successor.SELF
            and Path(history.__file__).resolve(strict=True)
                == root / "scripts/ci/hia_current_v61_history_v1.py"
            and Path(retained.__file__).resolve(strict=True)
                == root / "scripts/ci/hia_exact_ci_graph_v42.py",
            "authority imports belong to another checkout")
    verify_retained_current_readers(root)
    document, graphs = observed.authority(root)
    maps, authorities, successor_binding = _source_authority(root, head, document)
    summaries = {key: observed.summary(graphs["current_" + key])
                 for key in ("workspace_default", "workspace_all", "fuzz_default", "fuzz_all")}
    require((summaries["workspace_default"]["workspace_members"],
             summaries["workspace_default"]["packages"],
             summaries["workspace_default"]["active_registry_packages"],
             summaries["workspace_default"]["local_targets"]) == (30, 187, 157, 481)
            and (summaries["workspace_all"]["packages"],
                 summaries["workspace_all"]["active_registry_packages"]) == (192, 162)
            and all((summaries["fuzz_" + mode]["workspace_members"],
                     summaries["fuzz_" + mode]["active_registry_packages"],
                     summaries["fuzz_" + mode]["local_targets"]) == (1, 142, 417)
                    for mode in ("default", "all")),
            "complete observed graph denominators differ")
    baseline_documents = document["source_maps"]["old"]["documents"]
    return {
        "schema": SCHEMA, "producer_head": head,
        "baseline_commit": observed.OLD, "baseline_tree": observed.OLD_TREE,
        "baseline_document_identities_sha256":
            hashlib.sha256(observed.canonical(baseline_documents)).hexdigest(),
        "producer_lock": maps["documents"][LOCK],
        "producer_manifests": maps["documents"],
        "workspace_members": 30, "registry_packages": 162,
        "source_maps": maps, "authority_sources": authorities,
        "source_successor": successor_binding,
        "authority": {"path": observed.AUTHORITY,
                      **identity(read_regular(root, observed.AUTHORITY))},
        "normalized_graph_archive": document["normalized_graph_archive"],
        "current_graph_summaries": summaries,
        "source_counts": dict(SOURCE_COUNTS),
        "historical_v42_qualifies_current": False,
        "historical_v61_qualifies_current": False,
        "historical_v62_qualifies_current": False,
        "historical_v63_qualifies_current": False,
        "runtime_equivalence_claimed": False,
        "native_execution_qualified": False,
        "production_activation": False,
    }


def validate_normalized_default(root, graph, metadata, workspace, cargo_home):
    """Replay actual current or retained-root metadata without editing its data."""
    root = Path(root).resolve(strict=True)
    workspace, cargo_home = Path(workspace), Path(cargo_home)
    require(workspace.is_absolute() and cargo_home.is_absolute()
            and ".." not in workspace.parts and ".." not in cargo_home.parts,
            "recorded metadata roots are not canonical absolute paths")
    require(type(graph) is dict and graph.get("schema") == SCHEMA,
            "metadata belongs to another producer graph")
    require_unique_metadata_entries(metadata)
    document = _reviewed_document(root)
    graphs = observed._read_graphs(root, document)
    normalized = observed.core.v49.normalize(metadata, workspace, cargo_home)
    require(normalized == graphs["current_workspace_default"],
            "complete default metadata differs from the actual V63 graph")
    # Matching metadata still requires the complete historical authority,
    # exact current Git/source/mode admission and the original second replay.
    # No successful result is cached or supplied by the early byte checks.
    require(graph == admit(root, graph.get("producer_head")),
            "metadata belongs to another producer graph")
    verified_document, verified_graphs = observed.authority(root)
    require(verified_document == document and verified_graphs == graphs,
            "complete metadata authority interval changed")
    summary = observed.summary(normalized)
    require(summary == graph["current_graph_summaries"]["workspace_default"],
            "complete default graph summary differs")
    return {
        "schema": METADATA_SCHEMA,
        "workspace_root": str(workspace), "cargo_home": str(cargo_home),
        "packages": summary["packages"],
        "workspace_members": summary["workspace_members"],
        "active_registry_packages": summary["active_registry_packages"],
        "local_targets": summary["local_targets"],
        "normalized_graph": identity(observed.canonical(normalized)),
        "local_resolved_features": summary["local_resolved_features"],
        "native_feature_default_enabled": False,
        "historical_execution_qualifies_current": False,
        "native_execution_qualified": False,
    }


def validate_metadata(root, graph, metadata, cargo_home):
    return validate_normalized_default(
        root, graph, metadata, Path(root).resolve(strict=True) / "trillionnium", cargo_home)


def validate_documents(baseline, candidate, root=None):
    root = Path(__file__).resolve().parents[2] if root is None else Path(root).resolve(strict=True)
    document = _reviewed_document(root)
    old = document["source_maps"]["old"]["documents"]
    current = document["source_maps"]["current"]["documents"]
    require(set(baseline) == set(old)
            and {name: observed.source_identity(raw) for name, raw in baseline.items()} == old,
            "genuine V62 manifest/lock roster differs")
    require(set(candidate) == set(current), "manifest was added or removed")
    require({name: observed.source_identity(raw) for name, raw in candidate.items()} == current,
            "reviewed current manifest/lock bytes changed")
    transition = observed.manifest_transition(baseline, candidate)
    require(transition == document["manifest_transition"], "reviewed feature transition changed")
    verified_document, _ = observed.authority(root)
    require(verified_document == document, "complete document authority interval changed")
    return {
        "workspace_members": 30, "registry_packages": 162,
        "feature_declarations": transition,
        "retained_generation_feature_definitions_unchanged": True,
        "runtime_equivalence_claimed": False,
        "baseline_document_identities_sha256": hashlib.sha256(observed.canonical(old)).hexdigest(),
    }
