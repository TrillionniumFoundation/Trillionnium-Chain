#!/usr/bin/env python3
"""Read-only actual source observations shared by new native31 data controls.

The returned graph is a real complete admission at this process's natural
checkout. Mutated copies are control data only. No fixture replaces the
original source readers, ROOT, Git objects or native product qualification.
"""
from __future__ import annotations

import copy
from contextlib import contextmanager
import os
from pathlib import Path

import hia_native31_current_graph_v1 as graph_reader
import hia_native31_current_inputs_v1 as inputs

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_native31_current_test_support_v1.py"
_active = None


def require_active():
    graph_reader.require(type(_active) is dict,
                         "new controls must run inside their actual read-only source interval")
    return _active


def graph():
    return copy.deepcopy(require_active()["graph"])


def source():
    return copy.deepcopy(require_active()["source"])


def metadata(value=None):
    """Exact shape for data refusal tests; it makes no Cargo execution claim."""
    value = graph() if value is None else value
    binding = graph_reader.graph_binding(value)
    summary = value["current_graph_summaries"]["workspace_default"]
    cargo_home = os.environ.get("CARGO_HOME", str(ROOT / ".inert-control-cargo-home"))
    return {
        "schema": graph_reader.METADATA_SCHEMA, "workspace_root": str(ROOT / "trillionnium"),
        "cargo_home": cargo_home, "producer_head": value["producer_head"],
        "complete_source_binding": graph_reader.identity(graph_reader.canonical(binding)),
        "packages": summary["packages"], "workspace_members": summary["workspace_members"],
        "active_registry_packages": summary["active_registry_packages"],
        "local_targets": summary["local_targets"],
        "normalized_graph": copy.deepcopy(value["complete_current_admission"]
                                          ["current_graph_identities"]["workspace_default"]),
        "local_resolved_features": copy.deepcopy(summary["local_resolved_features"]),
        "native_feature_default_enabled": False, "complete_thirty_six_qualified": False,
        "historical_execution_qualifies_current": False, "native_execution_qualified": False,
    }


@contextmanager
def interval(root=ROOT):
    global _active
    root = Path(root).resolve(strict=True)
    graph_reader.require(root == ROOT and Path(__file__).resolve(strict=True) == root / SELF,
                         "controls cannot substitute another actual checkout")
    if _active is not None:
        yield _active
        return
    head = inputs.git(root, "rev-parse", "HEAD").decode().strip()
    before = inputs.source_snapshot(root, head)
    observed = graph_reader.admit(root, head)
    graph_reader.exact(inputs.source_snapshot(root, head), before,
                       "complete source changed during actual control admission")
    _active = {"head": head, "source": before, "graph": observed}
    try:
        yield _active
    finally:
        try:
            graph_reader.exact(inputs.source_snapshot(root, head), before,
                               "complete actual source changed during control execution")
            graph_reader.exact(graph_reader.admit(root, head), observed,
                               "original complete current admission changed during control execution")
        finally:
            _active = None
