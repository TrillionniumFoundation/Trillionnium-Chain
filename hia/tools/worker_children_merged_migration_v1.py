"""Finite registry and caller relation for the merged Worker source domain.

Historical helpers remain immutable. This successor checks the reviewed
registry union and current caller bytes against genuine Git source objects.
Native production and ordinary execution require their separate qualifiers.
"""
from __future__ import annotations
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[2]
MODULE = "hia/tools/worker_children_merged_migration_v1.py"
SIDECAR = "config/hia-migration-worker-children-merged-v1.json"
REGISTRY = "config/hia-migration-additions-v2.json"
SIDECAR_IDENTITY = {'bytes': 18801, 'sha256': 'c95876522724b70a6c2e7016551385ae5f01f68fadccc8e89d353e6bfd0d5b3c'}
REFERENCE_COMMITS = {'base': '4229fe6c84ea6d956cb37425062fd5313daf7d1c', 'profile': 'e3df13b16f500c026d48d50a564e1cd9de4ab142', 'incoming': 'e982b70904538c1a05288a9573e9b429de08ec61'}
CALLERS = ('hia/platform/node_current_snapshot_v1/README.md', 'hia/platform/node_current_snapshot_v1/qualification_controller.py', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_source_v1/CONTRACT.md', 'hia/platform/worker_proc_children_source_v1/arm-source-additions.json', 'hia/platform/worker_proc_children_source_v1/source-transition.json', 'hia/platform/worker_proc_children_source_v1/source_history.py', 'hia/tests/node_init_current_test_fixtures.py', 'hia/tests/test_bench_emitter_capacity.py', 'hia/tests/test_migration_external_worker_children_witness_paths.py', 'hia/tests/test_node_current_snapshot_qualification.py', 'hia/tests/test_node_init_current_test_fixtures.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_children_source_history.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
PRESERVED = (
    "config/hia-migration-worker-children-v1.json",
    "hia/tools/worker_children_migration_v1.py",
)
OWNER = "worker-agent/proc-children"
EXTERNAL = (
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
)
SCOPE = {
    "source_registration_only": True,
    "historical_readers_changed": False,
    "native_source_count_change": 0,
    "native_foundation_count_change": 0,
    "retired_package_count_change": 0,
    "ordinary_worker_execution_qualified": False,
    "node_integration_complete": False,
    "whole_chain_native": False,
    "production_activation": False,
}
LOADED = Path(__file__).read_bytes()


def need(ok, message):
    if not ok:
        raise ValueError("merged Worker migration: " + message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def registry_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def unique(pairs):
    value = dict(pairs)
    need(len(value) == len(pairs), "duplicate JSON field")
    return value


def parse(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("merged Worker migration: invalid JSON") from error


def relative(name):
    need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_./-]+", name), "relative source name required")
    path = PurePosixPath(name)
    need(bool(path.parts) and not path.is_absolute() and ".." not in path.parts
         and path.as_posix() == name, "escaping or noncanonical source name")
    return name


def file_state(value):
    return tuple(getattr(value, name) for name in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
        "st_size", "st_mtime_ns", "st_ctime_ns"))


def read(root, name):
    path = root / relative(name)
    need(path.resolve(strict=True) == path, "aliased source path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= 4 << 20, "source type, links or extent")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read((4 << 20) + 1)
        need(len(raw) == before.st_size
             and file_state(os.fstat(fd)) == file_state(before)
             and file_state(path.lstat()) == file_state(before)
             and path.resolve(strict=True) == path, "source changed during read")
        return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode),
                     "state": file_state(before)}
    finally:
        os.close(fd)


def git_environment():
    value = {key: val for key, val in os.environ.items()
             if not key.startswith("GIT_")}
    value.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                 GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return value


def git(root, *args):
    result = subprocess.run(
        ["git", "--no-replace-objects", "--no-lazy-fetch", *args],
        cwd=root, env=git_environment(), capture_output=True, timeout=120)
    need(result.returncode == 0, "genuine source object unavailable: " + repr(args))
    return result.stdout


def object_id(kind, raw):
    return hashlib.sha1(kind.encode() + b" " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def pin(row, *, git_source=False):
    fields = {"bytes", "sha256", "git_blob", "git_mode"} if git_source else {"bytes", "sha256", "mode"}
    need(type(row) is dict and set(row) == fields
         and type(row["bytes"]) is int and 0 <= row["bytes"] <= 4 << 20
         and type(row["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "complete bounded source pin required")
    if git_source:
        need(type(row["git_blob"]) is str and re.fullmatch(r"[0-9a-f]{40}", row["git_blob"])
             and row["git_mode"] == "100644", "actual regular Git source required")
    else:
        need(type(row["mode"]) is int and row["mode"] == 0o644, "exact nonexecutable caller mode required")


def validate_manifest(raw):
    need(type(raw) is bytes and identity(raw) == SIDECAR_IDENTITY,
         "frozen merged relation differs")
    value = parse(raw)
    need(type(value) is dict and set(value) == {
        "schema", "references", "parent_registries", "current_registry",
        "parent_sources", "current_sources", "preserved_readers", "scope"},
        "complete finite relation fields required")
    need(value["schema"] == "trnm.hia.migration.worker-children-merged.v1"
         and encoded(value) == raw, "canonical merged relation required")
    references = value["references"]
    need(type(references) is dict and set(references) == set(REFERENCE_COMMITS),
         "complete historical source references required")
    for label, expected in REFERENCE_COMMITS.items():
        row = references[label]
        need(type(row) is dict and set(row) == {"commit", "tree"}
             and row["commit"] == expected and type(row["tree"]) is str
             and re.fullmatch(r"[0-9a-f]{40}", row["tree"]), "source reference differs")
    need(type(value["parent_registries"]) is dict
         and set(value["parent_registries"]) == set(references), "parent registry roster differs")
    for row in value["parent_registries"].values():
        pin(row, git_source=True)
    pin(value["current_registry"])
    need(type(value["parent_sources"]) is dict
         and set(value["parent_sources"]) == {"profile", "incoming"}, "caller source domains differ")
    for rows in value["parent_sources"].values():
        need(type(rows) is dict and set(rows) == set(CALLERS), "complete parent caller roster required")
        for row in rows.values():
            if row is not None:
                pin(row, git_source=True)
    for key, names in (("current_sources", CALLERS), ("preserved_readers", PRESERVED)):
        rows = value[key]
        need(type(rows) is dict and set(rows) == set(names), "complete current roster required: " + key)
        for name, row in rows.items():
            relative(name)
            pin(row)
    need(type(value["scope"]) is dict and encoded(value["scope"]) == encoded(SCOPE),
         "source-only scope differs")
    return value


def registry_union(base_raw, profile_raw, incoming_raw):
    raw = {"base": base_raw, "profile": profile_raw, "incoming": incoming_raw}
    values = {label: parse(data) for label, data in raw.items()}
    need(all(type(value) is dict and registry_bytes(value) == raw[label]
             for label, value in values.items()), "parent registry representation differs")
    base, profile, incoming = (values[name] for name in ("base", "profile", "incoming"))
    fields = {"schema", "base", "caller_extensions", "native_foundations",
              "whole_chain_native", "production_activation"}
    need(all(set(value) == fields and value["whole_chain_native"] is False
             and value["production_activation"] is False for value in values.values()),
         "finite source-only parent registries required")
    result = copy.deepcopy(profile)
    callers = [value["caller_extensions"] for value in (base, profile, incoming)]
    need(all(type(value) is dict for value in callers), "parent caller maps required")
    for owner in dict.fromkeys(name for value in callers for name in value):
        before, ours, theirs = (value.get(owner, []) for value in callers)
        need(all(type(paths) is list and all(type(name) is str for name in paths)
                 and len(set(paths)) == len(paths) for paths in (before, ours, theirs)),
             "distinct ordered caller lists required")
        need(ours[:len(before)] == before and theirs[:len(before)] == before,
             "retained caller order changed: " + owner)
        result["caller_extensions"][owner] = ours + [name for name in theirs if name not in ours]
    def by_id(rows):
        need(type(rows) is list and all(type(row) is dict and type(row.get("id")) is str
                                       for row in rows), "foundation records required")
        value = {row["id"]: row for row in rows}
        need(len(value) == len(rows), "duplicate foundation")
        need(all(row.get("node_integration_complete") is False
                 and row.get("retirement_accepted") is False for row in rows),
             "premature foundation acceptance")
        return value
    old, ours, theirs = (by_id(value["native_foundations"]) for value in (base, profile, incoming))
    need(set(old) <= set(ours) and set(old) <= set(theirs), "retained foundation removed")
    merged = copy.deepcopy(profile["native_foundations"])
    for name, row in theirs.items():
        if name not in ours:
            merged.append(copy.deepcopy(row))
        elif ours[name] != row:
            need(name in old and (ours[name] == old[name] or row == old[name]),
                 "two-sided foundation change requires a separate review")
            if ours[name] == old[name]:
                index = next(i for i, current in enumerate(merged) if current["id"] == name)
                merged[index] = copy.deepcopy(row)
    result["native_foundations"] = merged
    for key in fields - {"caller_extensions", "native_foundations"}:
        ours, old, theirs = profile[key], base[key], incoming[key]
        need(ours == theirs or ours == old or theirs == old,
             "two-sided metadata change requires a separate review")
        result[key] = copy.deepcopy(theirs if ours == old else ours)
    return registry_bytes(result)


def source_entry(root, commit, name, expected):
    listing = git(root, "ls-tree", "-z", commit, "--", name)
    if expected is None:
        need(listing == b"", "unexpected historical caller path: " + name)
        return None
    pin(expected, git_source=True)
    rows = listing.split(b"\0")
    need(len(rows) == 2 and rows[-1] == b"", "one actual historical caller required")
    fields, actual_name = rows[0].split(b"\t", 1)
    mode, kind, oid = fields.decode().split()
    need(kind == "blob" and actual_name.decode() == name
         and mode == expected["git_mode"] and oid == expected["git_blob"],
         "actual historical tree entry differs: " + name)
    raw = git(root, "cat-file", "blob", oid)
    need(object_id("blob", raw) == oid
         and identity(raw) == {key: expected[key] for key in ("bytes", "sha256")},
         "actual historical blob differs: " + name)
    return raw


def external_witnesses():
    return {OWNER: EXTERNAL}


def validate_relation(root=ROOT, extra=None):
    root = Path(root).absolute()
    need(root.resolve(strict=True) == root and root.is_dir()
         and Path(__file__).resolve(strict=True) == root / MODULE,
         "actual declared merged helper and canonical root required")
    raw, side_state = read(root, SIDECAR)
    value = validate_manifest(raw)
    current, current_state = read(root, REGISTRY)
    loaded, loaded_state = read(root, MODULE)
    need(loaded == LOADED, "loaded merged helper changed")
    captured = {SIDECAR: side_state, REGISTRY: current_state, MODULE: loaded_state}
    need({key: current_state[key] for key in ("bytes", "sha256", "mode")}
         == value["current_registry"], "current merged registry differs")
    registries = {}
    for label, reference in value["references"].items():
        commit_raw = git(root, "cat-file", "commit", reference["commit"])
        need(object_id("commit", commit_raw) == reference["commit"]
             and commit_raw.split(b"\n", 1)[0] == ("tree " + reference["tree"]).encode(),
             "actual historical commit or tree differs")
        registries[label] = source_entry(
            root, reference["commit"], REGISTRY, value["parent_registries"][label])
    for label in ("profile", "incoming"):
        git(root, "merge-base", "--is-ancestor",
            value["references"]["base"]["commit"], value["references"][label]["commit"])
        for name, row in value["parent_sources"][label].items():
            source_entry(root, value["references"][label]["commit"], name, row)
    need(registry_union(registries["base"], registries["profile"], registries["incoming"]) == current,
         "complete registry differs beyond the reviewed ordered union")
    if extra is not None:
        need(encoded(extra) == encoded(parse(current)), "caller-supplied registry differs")
    for key in ("current_sources", "preserved_readers"):
        for name, row in value[key].items():
            _, captured[name] = read(root, name)
            need({field: captured[name][field] for field in ("bytes", "sha256", "mode")} == row,
                 "reviewed caller or retained reader differs: " + name)
    need(all(read(root, name)[1] == row for name, row in captured.items()),
         "complete registry/caller interval changed")
    return value
