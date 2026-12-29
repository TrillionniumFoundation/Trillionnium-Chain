#!/usr/bin/env python3
"""Locally compare the 48 withheld originals without exporting private content.

Run on a custodian machine with a stable, read-only snapshot, outside the
public checkout. Supply the root that contains evidence/. Never add private
inputs to the checkout or to CI. No source is obtained from the network.
This checks bytes only. It cannot establish independent review, authority,
historical execution or release qualification. Use the existing public
diagnostic separately. Its exit status is unaffected.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

import diagnose_public_receipts as public


def original_set():
    report = public.diagnose()
    if (public.status(report) != 3 or len(report["groups"]) != 7
            or report["counts"] != {"exact": 673, "public_only": 48}):
        raise ValueError("unexpected public evidence set")
    summary = public.pinned(public.ROOT, public.SUMMARY, public.SUMMARY_PIN)
    records = public.records(public.ROOT, summary)
    pairs = {}
    for item in report["held"]:
        path = item["path"]
        entry = records[path]
        pairs[path] = entry["source_sha256"], entry["redacted_sha256"]
    if len(pairs) != 48 or len({v[0] for v in pairs.values()}) != 48:
        raise ValueError("unexpected original set")
    return pairs


def digest(root_fd, relative):
    """Read one fixed relative path in a trusted, quiescent Unix directory."""
    path = Path(relative)
    if not path.parts or path.parts[0] != "evidence" or ".." in path.parts:
        raise ValueError("unexpected receipt path")
    with ExitStack() as stack:
        current = root_fd
        for segment in path.parts[:-1]:
            current = os.open(segment, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=current)
            stack.callback(os.close, current)
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=current)
        stack.callback(os.close, fd)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("non-regular receipt")
        h = sha256()
        while chunk := os.read(fd, 1024 * 1024):
            h.update(chunk)
        after = os.fstat(fd)
        if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (
                before.st_size, before.st_mtime_ns, before.st_ctime_ns):
            raise ValueError("receipt changed")
        return h.hexdigest()


def measure(snapshot, pairs):
    counts = Counter()
    fd = os.open(snapshot, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for path, (original, projection) in sorted(pairs.items()):
            try:
                observed = digest(fd, path)
            except FileNotFoundError:
                counts["absent"] += 1
            else:
                if observed == original:
                    counts["matching"] += 1
                elif observed == projection:
                    counts["public_copy"] += 1
                else:
                    counts["different"] += 1
    finally:
        os.close(fd)
    if not pairs or sum(counts.values()) != len(pairs):
        raise ValueError("empty or incomplete count")
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    args = parser.parse_args()
    result = {"schema": "trnm-private-original-byte-count-v1", "original_qualification_granted": False,
              "independent_review": False, "production_activation": False}
    try:
        pairs = original_set()
        counts = measure(args.snapshot, pairs)
        result.update(counts=counts, expected=len(pairs), public_manifest_set=public.MANIFESTS_PIN,
                      public_summary=public.SUMMARY_PIN, comparison_complete=True)
        code = 0 if counts.get("matching") == len(pairs) else 3
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        result.update(comparison_complete=False)
        code = 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
