"""Admit only the reviewed three-file Worker inverse in a private source view."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
PARENT = "350b9d52cbe33ebdfe728065b0b261e37e7850a3"
PARENT_TREE = "a99e011b83f73024c5cde2a7d7b5837afddc0ecd"
CONTRACT = "hia/platform/worker_proc_source_v1/source-transition.json"
CONTRACT_SHA256 = "61f632e3f372e32f141071b0c48054aa870e7443b5f649b6dc78a3a5964ab911"
PREFIX = "trillionnium/crates/trnm-worker-agent/"
PATHS = (PREFIX + "Cargo.toml", PREFIX + "build.rs", PREFIX + "src/command_runtime_exec.rs")
ORIGINALS = (
    "hia/platform/worker_collector_source_v1/publish.py",
    "hia/platform/worker_collector_v1/static_build.py",
    "hia/platform/worker_group_signal_v1/static_build.py",
    "hia/platform/worker_journal_read_framing/static_build.py",
    "hia/platform/worker_pidfd_v1/static_build.py",
    "hia/platform/worker_pipe_borrowed_v1/static_build.py",
    "hia/platform/worker_profiles_dual_arch_v1/rebind.py",
    "hia/platform/worker_profiles_successor_v6/rebind.py",
    "hia/platform/worker_shell_leaf_v1/static_build.py",
    "hia/platform/worker_waitid_v1/static_build.py",
)


def need(ok, message):
    if not ok:
        raise ValueError("Worker proc source history: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact_json(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique)


def pin(value):
    need(isinstance(value, dict) and set(value) == {"bytes", "sha256"}, "exact identity fields required")
    need(type(value["bytes"]) is int and 0 < value["bytes"] <= 16 << 20,
         "bounded nonempty source length required")
    need(isinstance(value["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
         "canonical SHA256 required")


def validate_row(row):
    need(isinstance(row, dict) and set(row) == {"prior", "current", "hunks"},
         "exact source-transition fields required")
    pin(row["prior"]); pin(row["current"])
    need(row["prior"] != row["current"], "a source transition must change bytes")
    hunks = row["hunks"]
    need(isinstance(hunks, list) and 1 <= len(hunks) <= 16, "bounded nonempty exact hunk roster required")
    end = {"prior": 0, "current": 0}
    for hunk in hunks:
        need(isinstance(hunk, dict) and set(hunk) == {
            "prior_start", "prior_end", "current_start", "current_end", "prior", "current"},
            "exact hunk fields required")
        for side in ("prior", "current"):
            start, stop = hunk[side + "_start"], hunk[side + "_end"]
            need(type(start) is int and type(stop) is int
                 and end[side] <= start <= stop <= row[side]["bytes"],
                 "overlapping, reordered or out-of-range hunk")
            need(isinstance(hunk[side], str) and "\0" not in hunk[side], "literal UTF-8 source hunk required")
            need(len(hunk[side].encode()) == stop - start, "hunk byte extent differs")
            end[side] = stop
        need(hunk["prior"] != hunk["current"], "unchanged hunk is not a reviewed transition")


def project(raw, row, *, reverse):
    """Apply offset-bound literal hunks with complete identities on both ends."""
    validate_row(row)
    source, destination = ("current", "prior") if reverse else ("prior", "current")
    need(identity(raw) == row[source], "complete " + source + " source identity differs")
    result = raw
    for hunk in reversed(row["hunks"]):
        start, end = hunk[source + "_start"], hunk[source + "_end"]
        need(result[start:end] == hunk[source].encode(), "literal source hunk differs")
        result = result[:start] + hunk[destination].encode() + result[end:]
    need(identity(result) == row[destination], "complete " + destination + " source identity differs")
    return result


def blob(root, path):
    need(path in PATHS or path in ORIGINALS, "unreviewed Git source path")
    return subprocess.run(["git", "--no-replace-objects", "show", PARENT + ":" + path], cwd=root,
                          check=True, capture_output=True, timeout=30).stdout


def contract(root=ROOT):
    from hia.platform.mempool_durable_node_v1 import publish as checked
    root = Path(root)
    raw = checked.read_file(root / CONTRACT)
    need(re.fullmatch(r"[0-9a-f]{64}", CONTRACT_SHA256)
         and identity(raw)["sha256"] == CONTRACT_SHA256,
         "reviewed transition contract has not been frozen or differs")
    value = exact_json(raw)
    need(isinstance(value, dict) and set(value) == {
        "schema", "parent_commit", "parent_tree", "files", "original_publishers"},
        "exact transition contract fields required")
    need(value["schema"] == "trnm.worker-proc-source-transition.v1"
         and value["parent_commit"] == PARENT and value["parent_tree"] == PARENT_TREE,
         "true phase2 parent differs")
    need(tuple(value["files"]) == PATHS and tuple(value["original_publishers"]) == ORIGINALS,
         "exact reviewed source/publisher roster required")
    subprocess.run(["git", "--no-replace-objects", "merge-base", "--is-ancestor", PARENT, "HEAD"], cwd=root,
                   check=True, capture_output=True, timeout=30)
    tree = subprocess.run(["git", "--no-replace-objects", "rev-parse", PARENT + "^{tree}"], cwd=root,
                          check=True, capture_output=True, timeout=30).stdout.decode().strip()
    need(tree == PARENT_TREE, "actual phase2 tree differs")
    for path, row in value["files"].items():
        validate_row(row)
        old = blob(root, path)
        need(identity(old) == row["prior"], "actual Git parent bytes differ: " + path)
        current = checked.read_file(root / path)
        need(project(current, row, reverse=True) == old
             and project(old, row, reverse=False) == current,
             "reviewed source round trip differs: " + path)
    for path, expected in value["original_publishers"].items():
        pin(expected)
        need(identity(blob(root, path)) == expected
             and identity(checked.read_file(root / path)) == expected,
             "retained original publisher changed: " + path)
    return value


def inverse(path, raw, value):
    need(path in PATHS and set(value["files"]) == set(PATHS), "unreviewed inverse path")
    return project(raw, value["files"][path], reverse=True)
