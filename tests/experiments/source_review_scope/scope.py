"""Read public Git trees to distinguish log references from named-source coverage."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

HEAD = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
TREE = "61d589a3f3803d3a5d2cf4dde7c6987d912e8c51"
CHECKPOINT = "75952bcbacded0f7dfb2c7eb3d491b0b100d2b13"
V9 = "800125f7ef772c33ad41270e190828332d40fea5"
REVIEW = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V10.json"
MANIFEST = "config/pon/pq-current-source-successor-v10.json"
LEDGER_SHA = "6d5d9c1be315b2c1cf901dd2a2a87649553c1d1306f628d4ce0fd6775578a2b9"
MANIFEST_SHA = "d79b7ce224c46a9e9a2b0c8618dc4afba99fbfcca56dade24c957518f1748329"
STATIC = "manual-static-delta-review"
LOG = "actual-test-log-digest"
OBS = "test-observation-without-raw-log"
LIMITS = dict(native_test_result_inferred=False, log_bytes_replayed=False, signer_verified=False,
              production_activation=False, whole_chain_pq_qualified=False)


def need(test, name):
    if not test:
        raise ValueError(name)


def dump(data):
    return json.dumps(data, sort_keys=True, indent=2)+"\n"


def canonical(r):
    return json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()


def digest(data):
    return sha256(data).hexdigest()


def git(root, *args):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "--literal-pathspecs", "-C", str(root), *args], env=env)


def blobs(root, commit, paths):
    need(re.fullmatch("[a-f0-9]{40}", commit) is not None and paths, "tree")
    output = git(root, "ls-tree", "-rz", commit, "--", *sorted(paths))
    result = {}
    for entry in output.split(b"\0"):
        if not entry:
            continue
        meta, name = entry.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        if name in paths and kind == "blob" and mode in {"100644", "100755"}:
            result[name] = oid
    return result


def group(rows, receipts, trees):
    kinds = Counter()
    labels = Counter()
    references = Counter()
    links = 0
    logs, sources, distinct = set(), set(), set()
    for path, record in rows.items():
        scores = set()
        for ref in record["validation_receipts"]:
            links += 1
            key = ref["sha256"]
            r = receipts[key]
            need(r["scope"] == ref["scope"], "scope")
            distinct.add(key)
            kind = r["kind"]
            need(kind in {LOG, STATIC, OBS}, "receipt kind")
            if kind != LOG:
                scores.add("other_observation" if kind == OBS else "static_only")
                continue
            logs.add(r["log_sha256"])
            commit = r["tested_source_commit"]
            if commit is None:
                label = "unnamed_log"
            else:
                sources.add(commit)
                oid = trees[commit].get(path)
                if oid is None:
                    label = "absent_path"
                elif oid != record["new_blob"]:
                    label = "different_blob"
                elif commit != record["origin_commit"]:
                    label = "same_blob_other_commit"
                else:
                    label = "same_origin"
            references[label] += 1
            scores.add(label)
        need(scores, "unreferenced record")
        for tag in ("same_origin", "same_blob_other_commit", "different_blob", "absent_path",
                    "unnamed_log", "other_observation", "static_only"):
            if tag in scores:
                labels[tag] += 1
                break
    for key in distinct:
        kinds[receipts[key]["kind"]] += 1
    return dict(paths=len(rows), references=links, distinct_receipts=len(distinct),
                kinds=dict(kinds), distinct_log_digests=len(logs), named_log_commits=len(sources),
                log_reference_counts=dict(references), strongest_source_link_per_path=dict(labels))


def examine(root):
    need(git(root, "rev-parse", HEAD+"^{tree}").decode().strip() == TREE, "pinned tree")
    for a, b in [(V9, CHECKPOINT), (CHECKPOINT, HEAD)]:
        need(git(root, "rev-list", "--parents", "-n1", b).decode().split() == [b, a], "parent")
    raw = git(root, "cat-file", "blob", HEAD+":"+REVIEW)
    manifest = git(root, "cat-file", "blob", HEAD+":"+MANIFEST)
    need(digest(raw) == LEDGER_SHA and digest(manifest) == MANIFEST_SHA, "ledger pins")
    review, metadata = json.loads(raw), json.loads(manifest)
    need(review["reviewed_source_commit"] == metadata["reviewed_source_commit"] == CHECKPOINT,
         "checkpoint")
    need(metadata["review_ledger_sha256"] == LEDGER_SHA, "review")
    need(all(x is False for x in metadata["qualification"].values()), "qualification")
    rows, receipts = review["rows"], review["receipt_index"]
    need(set(rows) == set(metadata["source_advancements"]) | set(metadata["new_coverage_paths"]),
         "public review roster")
    current = {p: v for p, v in rows.items() if v["origin_commit"] == CHECKPOINT}
    changed = git(root, "diff-tree", "--no-renames", "-r", "--no-commit-id", "--name-only", V9, CHECKPOINT)
    need(set(current) == set(changed.decode().splitlines()), "direct delta")
    need({p: r["new_blob"] for p, r in rows.items()} == blobs(root, HEAD, set(rows)), "all tip paths")
    for identity, r in receipts.items():
        need(digest(canonical(r)) == identity, "canonical receipt")
    wants = defaultdict(set)
    for p, row in rows.items():
        need(row["path"] == p, "path")
        for ref in row["validation_receipts"]:
            r = receipts[ref["sha256"]]
            if r["kind"] == LOG and r["tested_source_commit"] is not None:
                wants[r["tested_source_commit"]].add(p)
    trees = {commit: blobs(root, commit, paths) for commit, paths in sorted(wants.items())}
    total = group(rows, receipts, trees)
    need(total["distinct_receipts"] == len(receipts), "receipt coverage")
    return dict(commit=HEAD, tree=TREE, review=LEDGER_SHA, manifest=MANIFEST_SHA, all_rows=total,
                current_delta=group(current, receipts, trees),
                log_source_trees={k: git(root, "rev-parse", k+"^{tree}").decode().strip()
                                  for k in sorted(wants)}, **LIMITS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    print(dump(examine(parser.parse_args().repository)), end="")
