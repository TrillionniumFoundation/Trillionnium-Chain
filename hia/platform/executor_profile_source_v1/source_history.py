"""Finite Profile source relation and an independent, genuine C1 execution view.

This module does not project files or qualify native products. Publishers must
bind their complete input domains and actual production/readback separately.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.executor_schedule_source_v1 import source_history as prior

PREFIX = "hia/platform/executor_profile_source_v1/"
CONTRACT = PREFIX + "source-transition.json"
MODULE = PREFIX + "source_history.py"
CONTRACT_IDENTITY = {"bytes": 10986, "sha256": "2af9a162602fb904fcc165797c921713d81cd4e93c22936edb2f510e243ede6b"}
BASELINE_COMMIT = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
BASELINE_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
HISTORICAL_COMMIT = "56eb81595334cead1980e5efc7a1370cd2175728"
HISTORICAL_TREE = "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6"
RUST_PREFIX = "trillionnium/crates/trnm-executor/"
PATHS = (RUST_PREFIX + "Cargo.toml", RUST_PREFIX + "build.rs", RUST_PREFIX + "src/lib.rs")
ADDED = (RUST_PREFIX + "build_profile_native.rs", RUST_PREFIX + "src/profile_native.rs")
HUNK_COUNTS = {PATHS[0]: 1, PATHS[1]: 2, PATHS[2]: 3}
COMPONENTS = "hia/components.json"
ORIGINS = {
    "profile_dispatch": PREFIX + "profile-dispatch-origin.json",
    "profile_components": PREFIX + "profile-components-origin.json",
}
CHECK_SCHEMA = "trnm.executor-profile-source-epoch-check.v1"
VIEW_SCHEMA = "trnm.executor-profile-historical-view.v1"
SCOPE = {"finite_shared_source_relation": True, "file_projection_performed": False,
         "native_execution_qualified": False, "profile_node_integration_complete": False,
         "whole_chain_native": False}


def need(ok, message):
    if not ok:
        raise ValueError("Profile source epoch: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def object_id(kind, raw):
    return hashlib.sha1(kind.encode() + b" " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def exact_json(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    def constant(value):
        raise ValueError("Profile source epoch: nonfinite JSON constant " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def canonical_root(value):
    path = Path(value)
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_dir(),
         "independent canonical source directory required")
    return path


def state(info):
    return {key: getattr(info, key) for key in
            ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid",
             "st_gid", "st_mtime_ns", "st_ctime_ns")}


def read(root, name):
    checked.relative(name)
    path = root / name
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 < before.st_size <= 16 << 20, "bounded single-link source required: " + name)
    raw = checked.read_file(path)
    after = path.lstat()
    need(state(before) == state(after), "source changed during read: " + name)
    return raw, {"identity": identity(raw), "git_blob": object_id("blob", raw),
                 "mode": format(stat.S_IMODE(after.st_mode), "04o"), "state": state(after)}


def git(root, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    result = subprocess.run(["git", "--no-replace-objects", "-c", "core.fsmonitor=false", *args],
                            cwd=root, env=env, capture_output=True, timeout=30)
    need(result.returncode == 0, "Git source query failed: " +
         result.stderr.decode(errors="replace")[:2048])
    need(len(result.stdout) <= 16 << 20, "unbounded Git source response")
    return result.stdout


def commit(root, expected, *, tree=None):
    need(type(expected) is str and re.fullmatch(r"[0-9a-f]{40}", expected),
         "canonical actual commit required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
         "Git directory is not the declared worktree")
    need(git(root, "rev-parse", "HEAD").decode().strip() == expected,
         "actual worktree HEAD differs")
    raw = git(root, "cat-file", "commit", expected)
    need(object_id("commit", raw) == expected, "actual commit object differs")
    first = raw.split(b"\n", 1)[0]
    need(re.fullmatch(rb"tree [0-9a-f]{40}", first), "actual commit tree header differs")
    actual_tree = first[5:].decode()
    need(tree is None or actual_tree == tree, "actual commit tree differs")
    return actual_tree


def blob(root, head, name):
    checked.relative(name)
    entry = git(root, "ls-tree", "-z", head, "--", name)
    rows = entry.split(b"\0")
    need(len(rows) == 2 and rows[-1] == b"", "one committed source entry required: " + name)
    metadata, actual_name = rows[0].split(b"\t", 1)
    parts = metadata.split()
    need(len(parts) == 3 and parts[:2] == [b"100644", b"blob"]
         and actual_name.decode() == name, "committed source geometry differs: " + name)
    raw = git(root, "cat-file", "blob", parts[2].decode())
    need(object_id("blob", raw) == parts[2].decode(), "actual Git blob differs: " + name)
    return raw


def validate_manifest(raw):
    need(type(raw) is bytes and identity(raw) == CONTRACT_IDENTITY,
         "frozen Profile relation manifest differs")
    value = exact_json(raw)
    need(set(value) == {"schema", "baseline_commit", "baseline_tree", "historical_commit",
         "historical_tree", "files", "added_sources", "components", "originals",
         "relation_inputs", "scope"}, "exact relation fields required")
    need(value["schema"] == "trnm.executor-profile-source-epoch.v1"
         and value["baseline_commit"] == BASELINE_COMMIT and value["baseline_tree"] == BASELINE_TREE
         and value["historical_commit"] == HISTORICAL_COMMIT
         and value["historical_tree"] == HISTORICAL_TREE, "fixed historical domains differ")
    need(tuple(value["files"]) == PATHS and tuple(value["added_sources"]) == ADDED,
         "finite Rust source roster differs")
    for name, row in value["files"].items():
        prior.validate_row(row, HUNK_COUNTS[name])
    need(value["components"]["path"] == COMPONENTS
         and value["components"]["added_entry"] == "src/executor/profile.hepta",
         "finite component insertion differs")
    need(len(value["originals"]) == 24 and set(value["relation_inputs"]) == set(ORIGINS),
         "retained guard or origin roster differs")
    need(value["scope"] == SCOPE and all(type(x) is bool for x in value["scope"].values()),
         "source-relation scope differs")
    need(encoded(value) == raw, "canonical relation encoding required")
    return value


def authorized(value):
    return validate_manifest(encoded(value))


def compare_components(current, baseline, row):
    need(identity(current) == row["current"] and identity(baseline) == row["prior"],
         "complete component source identity differs")
    old, new = exact_json(baseline), exact_json(current)
    need(type(old) is dict and type(new) is dict
         and type(old.get("includes")) is dict and type(new.get("includes")) is dict,
         "component include dictionaries required")
    key = row["added_entry"]
    need(key not in old["includes"] and key in new["includes"]
         and new["includes"].pop(key) == row["entry_value"] and new == old,
         "component change exceeds the one declared Profile entry")


def _capture(root, names):
    data, records = {}, {}
    for name in sorted(names):
        data[name], records[name] = read(root, name)
    return data, records


def _portable(records):
    return {name: {**row["identity"], "mode": row["mode"]}
            for name, row in sorted(records.items())}


def _prior_contract(baseline, expected):
    source = ("import json,sys; sys.path.insert(0,sys.argv[1]); "
              "from hia.platform.executor_schedule_source_v1 import source_history; "
              "print(json.dumps(source_history.contract(),sort_keys=True))")
    argv = [sys.executable, "-I", "-B", "-c", source, str(baseline)]
    result = subprocess.run(argv, cwd=baseline, capture_output=True, timeout=120)
    need(result.returncode == 0, "original C1 Schedule contract refused: " +
         result.stderr.decode(errors="replace")[:2048])
    need(len(result.stdout) <= 1 << 20 and exact_json(result.stdout) == expected,
         "original C1 Schedule contract returned another relation")
    return {"argv": argv, "cwd": str(baseline), "returncode": result.returncode,
            "timeout_seconds": 120, "stdout": identity(result.stdout),
            "stderr": identity(result.stderr), "contract": identity(encoded(expected)),
            "native_execution_qualified": False}


def relations(root, baseline_root):
    """Check actual bytes in two real worktrees; no current-commit acceptance."""
    root, baseline = canonical_root(root), canonical_root(baseline_root)
    need(root != baseline and not root.is_relative_to(baseline)
         and not baseline.is_relative_to(root), "source worktrees must be independent")
    need(Path(__file__).resolve(strict=True) == root / MODULE,
         "relation reader must be loaded from the declared current source")
    commit(baseline, BASELINE_COMMIT, tree=BASELINE_TREE)
    need(not git(baseline, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "historical C1 execution tree is not clean")
    observed_head = git(root, "rev-parse", "HEAD").decode().strip()
    raw, manifest_state = read(root, CONTRACT)
    value = validate_manifest(raw)
    baseline_names = set(PATHS) | {COMPONENTS} | set(value["originals"])
    current_names = baseline_names | set(ADDED) | {CONTRACT, MODULE, *ORIGINS.values()}
    current, current_before = _capture(root, current_names)
    historical, baseline_before = _capture(baseline, baseline_names)
    need(current_before[CONTRACT] == manifest_state, "relation manifest changed before capture")
    for role, name in ORIGINS.items():
        need(identity(current[name]) == value["relation_inputs"][role],
             "original relation input differs: " + role)
    dispatch = exact_json(current[ORIGINS["profile_dispatch"]])
    component = exact_json(current[ORIGINS["profile_components"]])
    need(dispatch["files"] == value["files"]
         and dispatch["absent_in_m06"] == value["added_sources"],
         "finite Rust relation differs from its preserved origin")
    need({key: component[key] for key in value["components"]} == value["components"],
         "component relation differs from its preserved origin")
    for name in baseline_names:
        need(blob(baseline, BASELINE_COMMIT, name) == historical[name],
             "actual C1 source differs from its committed blob: " + name)
    for name, row in value["files"].items():
        need(identity(historical[name]) == row["prior"]
             and prior.project(current[name], row, reverse=True) == historical[name]
             and prior.project(historical[name], row, reverse=False) == current[name],
             "actual bidirectional Rust relation differs: " + name)

    for name, expected in value["added_sources"].items():
        need(not git(baseline, "ls-tree", "-z", BASELINE_COMMIT, "--", name)
             and not os.path.lexists(baseline / name), "new Profile Rust source exists in C1: " + name)
        need(identity(current[name]) == expected, "new Profile Rust source differs: " + name)
    compare_components(current[COMPONENTS], historical[COMPONENTS], value["components"])
    for name, expected in value["originals"].items():
        need(current[name] == historical[name] and identity(current[name]) ==
             {key: expected[key] for key in ("bytes", "sha256")}
             and object_id("blob", current[name]) == expected["git_blob"],
             "retained historical guard differs: " + name)
    previous = exact_json(historical["hia/platform/executor_schedule_source_v1/source-transition.json"])
    prior_receipt = _prior_contract(baseline, previous)
    _, current_after = _capture(root, current_names)
    _, baseline_after = _capture(baseline, baseline_names)
    need(current_before == current_after and baseline_before == baseline_after,
         "source interval changed during the actual relation check")
    need(git(root, "rev-parse", "HEAD").decode().strip() == observed_head,
         "current HEAD changed during relation check")
    commit(baseline, BASELINE_COMMIT, tree=BASELINE_TREE)
    need(not git(baseline, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "historical C1 tree changed during the relation check")
    return {"schema": CHECK_SCHEMA, "root": str(root), "baseline_root": str(baseline),
            "observed_head": observed_head, "transition": value,
            "transition_identity": identity(raw), "current_sources": _portable(current_after),
            "baseline_sources": _portable(baseline_after),
            "interval": {"current": current_after, "baseline": baseline_after},
            "prior_history_receipt": prior_receipt, "committed_source_verified": False,
            "file_projection_performed": False, "native_execution_qualified": False}


def source_names(root):
    """Finite relation inputs; a publisher must add its complete group domain."""
    root = canonical_root(root)
    raw, _ = read(root, CONTRACT)
    value = validate_manifest(raw)
    return tuple(sorted(set(PATHS) | set(ADDED) | {COMPONENTS, CONTRACT, MODULE,
                        *ORIGINS.values()} | set(value["originals"])))


def contract(root, head, baseline_root):
    """Accept the finite relation only against actual committed current inputs."""
    root = canonical_root(root)
    current_tree = commit(root, head)
    git(root, "merge-base", "--is-ancestor", BASELINE_COMMIT, head)
    result = relations(root, baseline_root)
    need(result["observed_head"] == head, "source HEAD changed before committed checks")
    for name, expected in result["current_sources"].items():
        raw = blob(root, head, name)
        need(identity(raw) == {key: expected[key] for key in ("bytes", "sha256")},
             "current input is not the exact committed source: " + name)
    _, current_after = _capture(root, result["current_sources"])
    _, baseline_after = _capture(canonical_root(baseline_root), result["baseline_sources"])
    need(current_after == result["interval"]["current"]
         and baseline_after == result["interval"]["baseline"],
         "source interval changed during committed checks")
    need(commit(root, head) == current_tree, "current tree changed during committed checks")
    commit(canonical_root(baseline_root), BASELINE_COMMIT, tree=BASELINE_TREE)
    return {**result, "expected_head": head, "source_tree": current_tree,
            "committed_source_verified": True}


def prepare_view(root, head, baseline_root):
    """Admit an existing genuine C1 worktree without writing projected files."""
    value = contract(root, head, baseline_root)
    return {"schema": VIEW_SCHEMA, "historical_root": value["baseline_root"],
            "source_contract": value, "file_projection_performed": False}


def verify_view(root, head, baseline_root, view):
    need(type(view) is dict and set(view) ==
         {"schema", "historical_root", "source_contract", "file_projection_performed"},
         "exact historical-view receipt required")
    need(view["schema"] == VIEW_SCHEMA and view["file_projection_performed"] is False
         and view["historical_root"] == str(canonical_root(baseline_root)),
         "historical view root or scope differs")
    fresh = prepare_view(root, head, baseline_root)
    need(encoded(fresh) == encoded(view), "historical execution view or its current inputs changed")
    return fresh
