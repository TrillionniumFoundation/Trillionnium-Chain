"""Exact two-file Executor inverse to the genuine committed V61 source."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
PARENT = "56eb81595334cead1980e5efc7a1370cd2175728"
PARENT_TREE = "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6"
CONTRACT = "hia/platform/executor_schedule_source_v1/source-transition.json"
CONTRACT_SHA256 = "36277b9ad5844eca7614ab4a362a065687a8c563a41c3f6c26a9f154b2342f2a"
PREFIX = "trillionnium/crates/trnm-executor/"
PATHS = (PREFIX + "Cargo.toml", PREFIX + "src/lib.rs")
ABSENT = (PREFIX + "build.rs", PREFIX + "build_schedule_native.rs", PREFIX + "src/schedule_native.rs")
EXPECTED_HUNKS = {PATHS[0]: 1, PATHS[1]: 20}
ORIGINALS = (
    "hia/platform/mempool_durable_node_v1/publish.py",
    "hia/platform/node_integrated_source_v1/publish.py",
    "hia/platform/node_integrated_source_v2/publish.py",
    "hia/platform/node_integrated_source_v3/publish.py",
    "hia/platform/worker_collector_source_v1/publish.py",
    "hia/platform/worker_collector_v1/static_build.py",
    "hia/platform/worker_group_signal_v1/static_build.py",
    "hia/platform/worker_journal_read_framing/static_build.py",
    "hia/platform/worker_pidfd_v1/static_build.py",
    "hia/platform/worker_pipe_borrowed_v1/static_build.py",
    "hia/platform/worker_proc_arm_source_v1/publish.py",
    "hia/platform/worker_proc_identity_consumer_v1/publish.py",
    "hia/platform/worker_proc_source_v1/publish.py",
    "hia/platform/worker_proc_source_v1/source-transition.json",
    "hia/platform/worker_proc_source_v1/source_history.py",
    "hia/platform/worker_profiles_dual_arch_v1/rebind.py",
    "hia/platform/worker_profiles_successor_v6/rebind.py",
    "hia/platform/worker_shell_leaf_v1/static_build.py",
    "hia/platform/worker_waitid_v1/static_build.py",
)


def need(ok, message):
    if not ok:
        raise ValueError("Executor schedule source history: " + message)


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


def validate_row(row, expected_hunks=None):
    need(isinstance(row, dict) and set(row) == {"prior", "current", "hunks"},
         "exact source-transition fields required")
    pin(row["prior"]); pin(row["current"])
    need(row["prior"] != row["current"], "a source transition must change bytes")
    hunks = row["hunks"]
    need(isinstance(hunks, list) and 1 <= len(hunks) <= 20, "bounded nonempty exact hunk roster required")
    if expected_hunks is not None:
        need(len(hunks) == expected_hunks, "exact per-file hunk count differs")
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


def absent_paths(value):
    need(isinstance(value, dict) and isinstance(value.get("absent_in_parent"), dict)
         and tuple(value["absent_in_parent"]) == ABSENT, "exact historical absence roster required")
    for expected in value["absent_in_parent"].values():
        pin(expected)
    return ABSENT


def shape(value):
    need(isinstance(value, dict) and set(value) == {
        "schema", "parent_commit", "parent_tree", "files", "absent_in_parent", "original_publishers"},
        "exact transition contract fields required")
    need(value["schema"] == "trnm.executor-schedule-source-transition.v1", "transition schema differs")
    need(isinstance(value["files"], dict) and isinstance(value["original_publishers"], dict)
         and tuple(value["files"]) == PATHS and tuple(value["original_publishers"]) == ORIGINALS,
         "exact reviewed source/publisher roster required")
    absent_paths(value)
    for path, row in value["files"].items():
        validate_row(row, EXPECTED_HUNKS[path])
    for expected in value["original_publishers"].values():
        pin(expected)


def authorized(value):
    """The public inverse and private-view check accept only the frozen contract."""
    shape(value)
    need(value["parent_commit"] == PARENT and value["parent_tree"] == PARENT_TREE,
         "reviewed historical authority differs")
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    need(identity(raw)["sha256"] == CONTRACT_SHA256, "canonical frozen contract differs")


def contract(root=ROOT):
    from hia.platform.mempool_durable_node_v1 import publish as checked
    need(re.fullmatch(r"[0-9a-f]{40}", PARENT) and re.fullmatch(r"[0-9a-f]{40}", PARENT_TREE)
         and re.fullmatch(r"[0-9a-f]{64}", CONTRACT_SHA256), "final V61 authority is not frozen")
    root = Path(root)
    raw = checked.read_file(root / CONTRACT)
    need(identity(raw)["sha256"] == CONTRACT_SHA256, "frozen source transition differs")
    value = exact_json(raw)
    authorized(value)
    need(value["parent_commit"] == PARENT and value["parent_tree"] == PARENT_TREE, "true V61 parent differs")
    subprocess.run(["git", "--no-replace-objects", "merge-base", "--is-ancestor", PARENT, "HEAD"],
                   cwd=root, check=True, capture_output=True, timeout=30)
    tree = subprocess.run(["git", "--no-replace-objects", "rev-parse", PARENT + "^{tree}"],
                          cwd=root, check=True, capture_output=True, timeout=30).stdout.decode().strip()
    need(tree == PARENT_TREE, "actual V61 tree differs")
    for path, row in value["files"].items():
        old = blob(root, path)
        current = checked.read_file(root / path)
        need(identity(old) == row["prior"] and project(current, row, reverse=True) == old
             and project(old, row, reverse=False) == current, "actual two-file inverse differs: " + path)
    for path in absent_paths(value):
        old = subprocess.run(["git", "--no-replace-objects", "ls-tree", "-z", PARENT, "--", path],
                             cwd=root, check=True, capture_output=True, timeout=30).stdout
        need(not old, "automatic Cargo input exists in actual historical tree: " + path)
        need(identity(checked.read_file(root / path)) == value["absent_in_parent"][path],
             "current new Cargo input differs: " + path)
    for path, expected in value["original_publishers"].items():
        need(identity(blob(root, path)) == expected and identity(checked.read_file(root / path)) == expected,
             "retained producer or guard differs: " + path)
    return value


def inverse(path, raw, value):
    authorized(value)
    need(path in PATHS and set(value["files"]) == set(PATHS), "unreviewed inverse path")
    validate_row(value["files"][path], EXPECTED_HUNKS[path])
    return project(raw, value["files"][path], reverse=True)


def verify_private(view, value):
    from hia.platform.mempool_durable_node_v1 import publish as checked
    authorized(value)
    view = Path(view)
    need(view.is_absolute() and view.resolve(strict=True) == view and view.is_dir(),
         "canonical private source view required")
    for path in PATHS:
        need(identity(checked.read_file(view / path)) == value["files"][path]["prior"],
             "private inverse source differs: " + path)
    for path in absent_paths(value):
        need(not os.path.lexists(view / path), "historically absent automatic Cargo input is present: " + path)
    for path, expected in value["original_publishers"].items():
        need(identity(checked.read_file(view / path)) == expected, "private retained guard differs: " + path)
