"""Reconcile public projections with a frozen Git tree, preserving HOLD.

This diagnostic reads the committed tree for the December 24 public snapshot.
Changed records and the projection manifests must also be present locally.
No historical private bytes are needed or retrieved.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
REVISION = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
CORPUS = "config/pon/pq-cross-branch-corpus-v1.json"
SUMMARY = "docs/security/public-evidence-redaction-20261224-r004.json"


def check(value, reason):
    if not value:
        raise ValueError(reason)


def tree_at_revision():
    raw = subprocess.check_output(
        ["git", "--no-replace-objects", "ls-tree", "-rz", REVISION], cwd=ROOT)
    blobs = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, name = record.split(b"\t", 1)
        mode, kind, oid = header.split()
        if mode in (b"100644", b"100755") and kind == b"blob":
            blobs[name.decode()] = oid.decode()
    return blobs


def load(blobs, path):
    expected = blobs[path]
    raw = (ROOT / path).read_bytes()
    digest = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    check(digest == expected, "checkout differs from pinned public Git blob")
    return raw


def index(blobs):
    summary = json.loads(load(blobs, SUMMARY))
    rows = {}
    for batch in summary["batches"]:
        path = batch["path"]
        check(blobs[path] == batch["blob"], "batch identity")
        data = json.loads(load(blobs, path))
        check(data["source_ref"] == summary["source_ref"], "source ref")
        check(len(data["paths"]) == batch["paths"], "batch count")
        for row in data["paths"]:
            check(row["path"] not in rows, "duplicate projection")
            rows[row["path"]] = row["redacted_sha256"]
    check(len(rows) == summary["total_redacted_paths"], "incomplete projection index")
    return rows


def reconcile(blobs, pins, rows, read):
    differences = sorted(path for path, oid in pins.items() if blobs.get(path) != oid)
    for path in differences:
        check(path.startswith("evidence/") and path in blobs, "missing or non-evidence input")
        check(path in rows, "unlisted projection")
        check(hashlib.sha256(read(path)).hexdigest() == rows[path], "public bytes differ")
    return {
        "schema": "trnm-public-pq-record-observation-v1",
        "revision": REVISION,
        "pinned_paths": len(pins),
        "matching_git_ids": len(pins) - len(differences),
        "different_public_blobs": len(differences),
        "declared_projection_bytes_verified": len(differences),
        "original_evidence_verified": False,
        "qualification": "HOLD_NO_GO",
        "production_activation": False,
    }


def main():
    try:
        blobs = tree_at_revision()
        pins = json.loads(load(blobs, CORPUS))["pinned_blobs"]
        result = reconcile(blobs, pins, index(blobs), lambda path: load(blobs, path))
        print(json.dumps(result, sort_keys=True, indent=2))
        return 1  # Successfully explained differences still withhold original approval.
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"qualification": "HOLD_NO_GO", "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
