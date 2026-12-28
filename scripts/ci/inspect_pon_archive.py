#!/usr/bin/env python3
"""Offline comparison for the fixed pon-v1 archive, not an acceptance gate.

Usage: python3 -ISB inspect_pon_archive.py LOCAL_REPO
This command checks byte bindings on the selected immutable trees. Its exit
status describes whether the *comparison* completed. The emitted report keeps
the original direct-byte mismatch explicit. The existing CI checker is required.
"""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

HEAD = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
ARCHIVE = "5d59b9540268914794a62e8fa237caf999499314"
PREFIX = "evidence/pon-v1/"
INDEX = "docs/security/public-evidence-redaction-20261224-r004.json"
MANIFEST_ID = "1b2dba58b6a5f5ebdeb06dd55304443612d91d2f"


def check(value, label):
    if not value:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect(repo):
    def git(*args, data=b""):
        environment = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
                           GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
        result = subprocess.run(["git", *args], cwd=repo, env=environment, input=data,
                                capture_output=True, timeout=120, check=False)
        check(not result.returncode, "Local objects required; no fetching in this tool")
        return result.stdout

    def tree(commit):
        records = {}
        for row in git("ls-tree", "-rz", commit).split(b"\0"):
            if row:
                info, path = row.split(b"\t", 1)
                _, kind, oid = info.decode().split()
                if kind == "blob":
                    records[path.decode()] = oid
        return records

    def obj(oid):
        return json.loads(git("cat-file", "blob", oid))

    def batch(ids):
        ordered = sorted(set(ids))
        raw = git("cat-file", "--batch", data=("\n".join(ordered)+"\n").encode())
        start = 0
        values = {}
        for oid in ordered:
            end = raw.index(b"\n", start)
            rec = raw[start:end].decode().split()
            check(rec[:2] == [oid, "blob"], "Local blob missing")
            n = int(rec[2])
            values[oid] = raw[end+1:end+1+n]
            start = end+2+n
            check(len(values[oid]) == n and raw[start-1:start] == b"\n", "Object framing")
        check(start == len(raw), "Object count")
        return values

    before, now = tree(ARCHIVE), tree(HEAD)
    key = PREFIX+"manifest.json"
    check(before[key] == now[key] == MANIFEST_ID, "Archive identity")
    archive = obj(MANIFEST_ID)
    check(archive["independent_accepted"] is False and archive["production_activation"] is False,
          "Scope changed")
    files = archive["files"]
    sources = archive["source_files_sha256"]
    check(len(files) == 43 and len(sources) == 704, "Manifest counts")
    summary = obj(now[INDEX])
    check(summary["schema"] == "public-evidence-redaction.v2.summary", "Index")
    check(len(summary["batches"]) == 34, "Batch count")
    affected = {}
    entries = 0
    for entry in summary["batches"]:
        check(now[entry["path"]] == entry["blob"], "Index tree binding")
        projection = obj(entry["blob"])
        check(projection["source_ref"] == summary["source_ref"] and
              projection["source_backup_sha256"] == summary["source_original_bundle_sha256"],
              "Metadata refs")
        check(len(projection["paths"]) == entry["paths"], "Batch size")
        entries += entry["paths"]
        for row in projection["paths"]:
            path = row["path"]
            if path.startswith(PREFIX):
                check(path not in affected, "Repeated projection")
                affected[path] = (row, projection["batch"], entry["blob"])
    check(entries == summary["total_redacted_paths"], "Aggregate count")

    evidence = batch(t[PREFIX+path] for t in [before, now] for path in files)
    rows = []
    for path, expected in files.items():
        full = PREFIX+path
        earlier, current = evidence[before[full]], evidence[now[full]]
        original, present = sha(earlier), sha(current)
        check(original == expected, "Historical bytes differ from manifest")
        record = dict(path=path, expected=expected, historical_sha256=original, head_sha256=present,
                      historical_bytes=len(earlier), head_bytes=len(current),
                      archived_blob=before[full], head_blob=now[full], exact_current=present == expected)
        if full in affected:
            binding, number, blob = affected.pop(full)
            check(binding["source_sha256"] == expected and binding["redacted_sha256"] == present,
                  "Projection digest disagreement")
            check(present != original, "Expected a recorded difference")
            left, right = earlier.splitlines(keepends=True), current.splitlines(keepends=True)
            check(len(left) == len(right), "Line count")
            changed = sum(a != b for a, b in zip(left, right))
            check(changed == binding["redactions"], "Projection row count")
            record.update(batch=number, batch_blob=blob, changed_lines=changed,
                          recorded_source=binding["source_sha256"], recorded_projection=binding["redacted_sha256"])
        else:
            check(present == original, "Unlisted difference")
        rows.append(record)
    check(not affected, "Unmatched projection")
    objects = batch(before[name] for name in sources)
    historical_matches = sum(sha(objects[before[name]]) == expected for name, expected in sources.items())
    check(historical_matches == len(sources), "Historical source bytes")
    hit = sum(now.get(name) == before[name] for name in sources)
    absent = sum(name not in now for name in sources)
    direct = sum(r["exact_current"] for r in rows)
    return dict(schema="pon-v1-archive-comparison-v1", head=HEAD, archive=ARCHIVE, manifest=MANIFEST_ID,
                metadata_source=summary["source_ref"], summary_blob=now[INDEX], total_index_paths=entries,
                indexed_batches=len(summary["batches"]), files=rows, current_exact_count=direct,
                archive_exact_count=len(rows), historical_source_matches=historical_matches,
                current_same_source_blobs=hit, current_absent_source_paths=absent,
                current_other_source_blobs=len(sources)-hit-absent,
                original_head_file_check_satisfied=direct == len(rows),
                independent_acceptance=False, production_authority=False, qualification_granted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Local Git repository containing the pinned objects")
    options = parser.parse_args()
    print(json.dumps(inspect(options.repo), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
