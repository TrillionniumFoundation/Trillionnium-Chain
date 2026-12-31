"""Exact composition of retained Worker provenance and two ARM source successors."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from . import lineage

SUCCESSOR = "generated-source-successor.json"
SUCCESSOR_ID = {"bytes": 38897, "sha256": "1130b1562eb3b0962b5d9dc0004e521066556e9af36a88de885843f53beb0de1"}
CHECKPOINT = "10cb977cbe800b282ba304f63ddc96b3f181f2ba"
CHECKPOINT_TREE = "f7ce4e4eaa13bd38dfdf8027eca925d66d848680"
SCHEMA = "trnm.worker-current-finite-lineage.v64"
GENERATED = frozenset("trillionnium/crates/trnm-worker-agent/native/" + name for name in (
    "worker_process_aarch64_binding.rs", "worker_process_aarch64_manifest.json"))


def compose(directory):
    original = lineage.load_relation(Path(directory))
    raw, _ = lineage.read_exact(Path(directory), SUCCESSOR, 0o644)
    lineage.require(lineage.content_identity(raw) == SUCCESSOR_ID,
                    "complete generated successor bytes changed")
    successor = lineage.unique_json(raw)
    lineage.require(type(successor) is dict and set(successor) == {
        "schema", "lineage_commit", "checkpoint_commit", "checkpoint_tree", "changes",
        "native_execution_qualified", "source_tree_modified"}
        and successor["schema"] == "trnm.worker-generated-source-successor.v64"
        and successor["lineage_commit"] == lineage.CURRENT
        and successor["checkpoint_commit"] == CHECKPOINT
        and successor["checkpoint_tree"] == CHECKPOINT_TREE
        and successor["native_execution_qualified"] is False
        and successor["source_tree_modified"] is False
        and type(successor["changes"]) is dict and set(successor["changes"]) == GENERATED,
        "generated successor envelope differs")
    result = copy.deepcopy(original)
    result.update(schema=SCHEMA, current=CHECKPOINT)
    for name, relation in successor["changes"].items():
        before = original["changes"][name]
        lineage.require(type(relation) is dict and set(relation) == {
            "kind", "before", "after", "edits"} and relation["kind"] == "modified"
            and before["kind"] == "added" and relation["before"] == before["after"],
            "generated successor does not start at the genuine first epoch")
        prior = lineage.decode_hex(before["payload_hex"])
        current = lineage.apply_modified(prior, relation)
        lineage.require(lineage.apply_modified(current, relation, reverse=True) == prior,
                        "complete generated successor inverse differs")
        result["changes"][name] = {"kind": "added", "after": relation["after"],
                                   "payload_hex": current.hex()}
        result["current_entries"][name] = {
            "mode": format(0o100000 | relation["after"]["mode"], "o"),
            "blob": relation["after"]["git_blob"]}
    return result


def verify(candidate, directory):
    expected = compose(directory)
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    lineage.require(canonical(candidate) == canonical(expected),
                    "complete current lineage differs from the two exact source epochs")
    return {"historical_commit": lineage.DONOR, "first_lineage_commit": lineage.CURRENT,
            "generated_checkpoint_commit": CHECKPOINT, "generated_checkpoint_tree": CHECKPOINT_TREE,
            "generated_successor_paths": sorted(GENERATED), "native_execution_qualified": False}
