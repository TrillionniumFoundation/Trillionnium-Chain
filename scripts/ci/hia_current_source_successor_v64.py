#!/usr/bin/env python3
"""Finite V64 source successor for the two published M14 Git-index fix leaves.

The complete V63 graph observation remains frozen. This relation changes no
Cargo manifest, target, lock, graph or runtime command. Real current metadata and
the complete historical authority are still required by the V64 graph reader.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

SELF = "scripts/ci/hia_current_source_successor_v64.py"
RELATION = "config/pon/hia-current-source-successor-v64.json"
SCHEMA = "trnm.current-source-successor.v64"
BINDING_SCHEMA = "trnm.current-source-successor-binding.v64"
BEFORE = "8feb37bbe0c6289ccb2db910d33dadef442d11d9"
AFTER = "2565b636c352783d9f23e90856375e1dc4bb6e56"
AUTHORITY = "config/pon/hia-current-cargo-graph-v63.json"
PATHS = (
    "hia/platform/confirmation_query_v1/qualify.py",
    "trillionnium/crates/trnm-protocol/native/confirmation_query_selfhost.manifest",
)
COUNTS = {"documents": 34, "targets": 484, "readmes": 24, "extra": 146}
RELATION_IDENTITY = {'bytes': 4980, 'sha256': 'b3f74b2db6119bc3eee9a819aa2927bf9e6e91cfc0b256a1727c19fe775af1bd'}
RELATION_CANONICAL_SHA256 = 'b12f4a03d14d9a8dcb63ded6b28eea4d2c48d6e927cc9bb41162cfdf8ff4452b'


def require(condition, message):
    if not condition:
        raise ValueError("Current V64 finite source successor: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def source_identity(raw):
    return {**identity(raw), "git_blob": hashlib.sha1(
        b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
        usedforsecurity=False).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def exact(actual, expected, message):
    require(canonical(actual) == canonical(expected), message)


def unique(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, "duplicate JSON relation field")
        result[name] = value
    return result


def physical(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_uid,
            info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def regular(root, name):
    require(type(name) is str and name and not name.startswith("/")
            and all(part not in ("", ".", "..") for part in name.split("/"))
            and not any(character in name for character in "\0\r\n\\"),
            "noncanonical source path")
    root = Path(root).resolve(strict=True)
    path = root / name
    before = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1 and before.st_size <= 8 << 20,
            "linked, nonregular or oversized source: " + name)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        require(physical(os.fstat(descriptor)) == physical(before),
                "source changed before descriptor read: " + name)
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(before.st_size + 1)
        require(len(raw) == before.st_size
                and physical(os.fstat(descriptor)) == physical(before)
                and path.resolve(strict=True) == path
                and physical(path.lstat()) == physical(before),
                "source changed during descriptor read: " + name)
    finally:
        os.close(descriptor)
    return raw, stat.S_IMODE(before.st_mode)


def git(root, *arguments):
    environment = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
                   "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
                   "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    return subprocess.check_output(
        ["/usr/bin/git", "--no-replace-objects", *arguments],
        cwd=root, env=environment, stderr=subprocess.PIPE, timeout=60)


def validate_relation(document):
    require(type(document) is dict
            and hashlib.sha256(canonical(document)).hexdigest() == RELATION_CANONICAL_SHA256,
            "unreviewed complete source relation")
    require(document["schema"] == SCHEMA
            and document["before_commit"] == BEFORE and document["after_commit"] == AFTER
            and document["after_parent"] == BEFORE
            and set(document["changes"]) == set(PATHS)
            and document["source_counts"] == COUNTS
            and document["source_entry_count"] == 688
            and document["retained_source_entries"] == 686
            and document["changed_source_entries"] == 2
            and document["source_only_successor"] is True
            and document["graph_observation_changed"] is False
            and document["runtime_commands_changed"] is False
            and document["historical_native_qualifies_current"] is False,
            "source successor scope differs")
    return document


def load_relation(root):
    raw, mode = regular(root, RELATION)
    exact(identity(raw), RELATION_IDENTITY, "source relation file bytes changed")
    require(mode == 0o644, "source relation physical mode changed")
    return validate_relation(json.loads(raw, object_pairs_hook=unique))


def verify_retained_readers(root, relation):
    for name, expected in relation["retained_readers"].items():
        raw, mode = regular(root, name)
        exact(identity(raw), expected, "frozen V63 reader changed: " + name)
        require(mode == 0o644, "frozen V63 reader physical mode changed: " + name)


def apply_edits(raw, edits):
    text = raw.decode("utf-8")
    for row in edits:
        require(type(row) is dict and set(row) == {"old", "new", "occurrences"}
                and type(row["old"]) is str and row["old"]
                and type(row["new"]) is str and type(row["occurrences"]) is int
                and row["occurrences"] > 0 and text.count(row["old"]) == row["occurrences"],
                "ambiguous or incomplete finite source edit")
        text = text.replace(row["old"], row["new"])
    return text.encode("utf-8")


def validate_transition(before, after, relation):
    validate_relation(relation)
    require(set(before) == set(after) == set(PATHS), "finite source byte roster differs")
    for name in PATHS:
        row = relation["changes"][name]
        exact(source_identity(before[name]), row["before"], "genuine before bytes differ: " + name)
        exact(source_identity(after[name]), row["after"], "genuine after bytes differ: " + name)
        require(row["field"] == "extra" and row["git_mode"] == "100644"
                and row["physical_mode"] == "0644"
                and apply_edits(before[name], row["edits"]) == after[name],
                "complete finite source transform differs: " + name)


def source_maps(document, relation, before, after):
    validate_transition(before, after, relation)
    require(hashlib.sha256(canonical(document)).hexdigest() ==
            relation["retained_authority"]["canonical_sha256"],
            "complete frozen V63 authority document changed")
    original = document["source_maps"]["current"]
    require(set(original) == set(COUNTS)
            and {key: len(value) for key, value in original.items()} == COUNTS,
            "complete 688-entry source roster differs")
    current = copy.deepcopy(original)
    for name in PATHS:
        row = relation["changes"][name]
        exact(original["extra"][name], row["before"], "before source map identity differs: " + name)
        current["extra"][name] = copy.deepcopy(row["after"])
    changed = {(field, name) for field in original for name in original[field]
               if canonical(original[field][name]) != canonical(current[field][name])}
    require(changed == {("extra", name) for name in PATHS}
            and all(set(current[field]) == set(original[field]) for field in COUNTS)
            and sum(len(rows) for rows in current.values()) == 688,
            "source map successor exceeds the two reviewed leaves")
    return current


def git_blob(root, revision, name, expected, mode="100644"):
    require(type(revision) is str and re.fullmatch(r"[0-9a-f]{40}", revision),
            "immutable Git revision required")
    require(mode in ("100644", "100755"), "ordinary Git mode required")
    rows = [row for row in git(root, "ls-tree", "-z", revision, "--", name).split(b"\0") if row]
    require(len(rows) == 1, "source has no unique genuine Git blob: " + name)
    header, filename = rows[0].split(b"\t", 1)
    actual_mode, kind, oid = header.decode("ascii").split()
    require(filename.decode("utf-8") == name and kind == "blob"
            and actual_mode == mode and oid == expected["git_blob"],
            "genuine Git path/blob/mode differs: " + name)
    raw = git(root, "cat-file", "blob", oid)
    exact(source_identity(raw), expected, "genuine Git blob bytes differ: " + name)
    return raw


def anchor_bytes(root, relation):
    validate_relation(relation)
    require(git(root, "cat-file", "-t", BEFORE) == b"commit\n"
            and git(root, "cat-file", "-t", AFTER) == b"commit\n"
            and git(root, "rev-list", "--parents", "-n", "1", AFTER).decode("ascii").split()
                == [AFTER, BEFORE]
            and git(root, "rev-parse", BEFORE + "^{tree}").decode().strip() == relation["before_tree"]
            and git(root, "rev-parse", AFTER + "^{tree}").decode().strip() == relation["after_tree"],
            "genuine published source commits or exact parent differ")
    rows = {}
    for period, revision in (("before", BEFORE), ("after", AFTER)):
        rows[period] = {
            name: git_blob(root, revision, name, relation["changes"][name][period],
                           relation["changes"][name]["git_mode"])
            for name in PATHS}
    validate_transition(rows["before"], rows["after"], relation)
    return rows["before"], rows["after"]


def admit(root, expected_head, document):
    root = Path(root).resolve(strict=True)
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and git(root, "rev-parse", "HEAD").decode("ascii").strip() == expected_head,
            "exact triggering Git head required")
    require(Path(__file__).resolve(strict=True) == root / SELF,
            "source successor belongs to another checkout")
    relation = load_relation(root)
    verify_retained_readers(root, relation)
    authority_raw, authority_mode = regular(root, AUTHORITY)
    exact(identity(authority_raw), relation["retained_authority"]["identity"],
          "complete frozen graph authority bytes changed")
    require(authority_mode == 0o644 and
            json.loads(authority_raw, object_pairs_hook=unique) == document,
            "source successor received another complete graph authority")
    before, after = anchor_bytes(root, relation)
    git(root, "merge-base", "--is-ancestor", AFTER, expected_head)
    maps = source_maps(document, relation, before, after)
    current = {}
    for name in PATHS:
        raw, mode = regular(root, name)
        row = relation["changes"][name]
        require(raw == after[name] and mode == int(row["physical_mode"], 8),
                "actual current source bytes or full mode differ: " + name)
        require(git_blob(root, expected_head, name, row["after"], row["git_mode"]) == raw,
                "actual current source differs from triggering Git bytes: " + name)
        current[name] = (raw, mode)
    for name, original in current.items():
        require(regular(root, name) == original, "current source interval changed: " + name)
    exact(load_relation(root), relation, "source relation changed during admission")
    verify_retained_readers(root, relation)
    require(git(root, "rev-parse", "HEAD").decode("ascii").strip() == expected_head,
            "triggering Git head changed during source successor admission")
    return maps, {
        "schema": BINDING_SCHEMA,
        "path": RELATION, **RELATION_IDENTITY,
        "before_commit": BEFORE, "after_commit": AFTER,
        "after_is_triggering_head_ancestor": True,
        "source_entry_count": 688, "retained_source_entries": 686,
        "changed_source_entries": 2,
        "source_map_before": identity(canonical(document["source_maps"]["current"])),
        "source_map_after": identity(canonical(maps)),
        "changes": copy.deepcopy(relation["changes"]),
        "source_only_successor": True,
        "graph_observation_changed": False,
        "actual_current_metadata_required": True,
        "runtime_commands_changed": False,
        "historical_native_qualifies_current": False,
        "native_execution_qualified": False,
        "production_activation": False,
    }


def historical_git_records(root):
    relation = load_relation(root)
    records = []
    for period, revision in (("before", BEFORE), ("after", AFTER)):
        for name in PATHS:
            row = relation["changes"][name][period]
            records.append({"revision": revision, "tree": relation[period + "_tree"],
                            "path": name, "bytes": row["bytes"], "sha256": row["sha256"]})
    return records


def materialize_source_git(root, expected_head, *, commands=None, objects=None):
    """Materialize the four exact Git records before the source interval starts."""
    root = Path(root).resolve(strict=True)
    commands = [] if commands is None else commands
    objects = [] if objects is None else objects
    require(git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "triggering head changed before source Git preparation")
    relation = load_relation(root)
    verify_retained_readers(root, relation)
    for revision in (BEFORE, AFTER):
        try:
            kind = git(root, "cat-file", "-t", revision)
        except subprocess.CalledProcessError:
            argv = ("fetch", "--no-tags", "--filter=blob:none", "origin", revision)
            record = {"argv": ["/usr/bin/git", "--no-replace-objects", *argv],
                      "cwd": str(root), "timeout_seconds": 60, "returncode": None}
            commands.append(record)
            try:
                stdout = git(root, *argv)
                record.update(returncode=0, stdout=identity(stdout))
            except subprocess.CalledProcessError as error:
                record.update(returncode=error.returncode, stdout=identity(error.output),
                              stderr=identity(error.stderr),
                              stderr_text=error.stderr.decode("utf-8", errors="backslashreplace"))
                raise
            kind = git(root, "cat-file", "-t", revision)
        require(kind == b"commit\n", "source transition revision is not a genuine commit")
    import hia_current_inputs_workflow_v48_v63 as hydrator
    require(Path(hydrator.__file__).resolve(strict=True) ==
            root / "scripts/ci/hia_current_inputs_workflow_v48_v63.py",
            "original historical Git hydrator belongs to another checkout")
    result = hydrator._materialize_git_records(
        root, historical_git_records(root), expected_head=expected_head,
        commands=commands, objects=objects)
    anchor_bytes(root, relation)
    return result


def main():
    import argparse
    import traceback
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hydrate-source-git", required=True, action="store_true")
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = args.output.absolute()
    require(output.parent.resolve(strict=True) == output.parent and not output.exists()
            and not output.is_symlink() and not output.is_relative_to(root),
            "fresh canonical external source Git evidence required")
    report = {"schema": "trnm.current-source-successor-git-materialization.v64",
              "status": "FAIL", "native_execution_performed": False,
              "historical_native_qualifies_current": False,
              "production_activation": False, "commands": [], "objects": []}
    try:
        value = materialize_source_git(root, args.expected_head,
                                       commands=report["commands"], objects=report["objects"])
        report.update(value)
        report["status"] = "PASS"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        with output.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(json.dumps({"status": report["status"], "objects": len(report["objects"])}, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
