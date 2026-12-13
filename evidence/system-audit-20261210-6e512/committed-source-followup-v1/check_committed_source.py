#!/usr/bin/env python3
"""Bind a reviewed declared-path map to one exact local committed tree.

Only Git objects are read. This does not execute project code or transfer
historical native, whole-repository, cryptographic or production qualification.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

if not __debug__:
    raise SystemExit("run this audit reader with assertions enabled")

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repository", type=Path, default=Path.cwd())
parser.add_argument("--commit", required=True)
parser.add_argument("--map-sha256", required=True)
args = parser.parse_args()
assert re.fullmatch("[0-9a-f]{40}", args.commit), "exact commit required"
assert re.fullmatch("[0-9a-f]{64}", args.map_sha256), "reviewed digest required"
env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
prefix = ["git", "--no-replace-objects", "-C", str(args.repository)]
def git(*argv):
    return subprocess.check_output(prefix + list(argv), env=env, timeout=60)
def raw(path):
    assert not path.startswith("/") and ".." not in Path(path).parts
    assert "\n" not in path and "\r" not in path
    return git("cat-file", "blob", args.commit + ":" + path)
def sha(value):
    return hashlib.sha256(value).hexdigest()
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()
map_raw = raw("config/pon/pq-corpus-current-source-v2.json")
assert sha(map_raw) == args.map_sha256, "committed map is not reviewed map"
mapping = json.loads(map_raw)
assert mapping["schema"] == "trnm-pq-corpus-current-source-v2"
assert mapping["status"] == "HOLD"
assert all(value is False or value is None for value in mapping["qualification"].values())
for path, digest in mapping["frozen_inputs_sha256"].items():
    assert sha(raw(path)) == digest, ("frozen input differs", path)
original = json.loads(raw("config/pon/pq-cross-branch-corpus-v1.json"))["pinned_blobs"]
expected = dict(original)
for path, row in mapping["replacements"].items():
    assert row["frozen_git_blob"] == original[path]
    expected[path] = row["current_git_blob"]
for path, row in mapping["additions"].items():
    assert path not in original
    expected[path] = row["current_git_blob"]
assert sha(canonical(expected)) == mapping["current_git_blob_map_sha256"]
actual = {}
for entry in git("ls-tree", "-rz", args.commit).split(b"\0"):
    if not entry:
        continue
    fields, name = entry.split(b"\t", 1)
    mode, kind, blob = fields.decode().split()
    path = name.decode()
    if path in expected:
        actual[path] = (mode, kind, blob)
for path, blob in expected.items():
    assert path in actual and actual[path][1:] == ("blob", blob), ("committed source differs", path)
    assert actual[path][0] in ("100644", "100755"), ("source is not a regular Git file", path)
for path, row in {**mapping["replacements"], **mapping["additions"]}.items():
    assert sha(raw(path)) == row["current_sha256"], ("committed source SHA-256 differs", path)
print(json.dumps({
    "schema": "trnm-reviewed-committed-corpus-correspondence-v1",
    "status": "PASS_DECLARED_COMMITTED_SOURCE_ONLY",
    "source_commit": args.commit,
    "source_tree": git("rev-parse", args.commit + "^{tree}").decode().strip(),
    "reviewed_map_sha256": args.map_sha256,
    "frozen_declared_paths": len(original), "current_declared_paths": len(expected),
    "source_revision_bound": True, "whole_repository_coverage": False,
    "project_code_executed": False, "network_fetch_allowed": False,
    "qualification": mapping["qualification"]
}, indent=2, sort_keys=True))
