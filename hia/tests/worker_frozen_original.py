"""Bind a reviewed candidate while retaining the immutable original Worker oracle."""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile
from hia.tests import check_worker_task_lock_consumer as retained
from scripts.ci.verify_ci_source import verify

ROOT = Path(__file__).resolve().parents[2]
BASE = "906e6320803fc3218f0f3b87de4d1c714873b2c4"
RUST_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
REVIEW = Path("hia/qualification/worker-frozen-oracle-binding-20261212/review.json")


def git(root, *arguments):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *arguments],
        capture_output=True, check=True, timeout=45,
    ).stdout


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def tree_entries(root, tree):
    entries = {}
    for entry in git(root, "ls-tree", "-r", "-z", tree).split(b"\0"):
        if not entry:
            continue
        descriptor, raw_name = entry.split(b"\t", 1)
        mode, kind, oid = descriptor.decode().split()
        name = raw_name.decode()
        if (kind != "blob" or mode not in ("100644", "100755")
                or name != Path(name).as_posix() or ".." in Path(name).parts):
            raise ValueError("noncanonical reviewed Rust entry")
        entries[name] = (mode, oid)
    return entries


def render_review(root, candidate_tree):
    """Record exact per-file changes; the caller must review the entire delta."""
    if (not re.fullmatch(r"[0-9a-f]{40}", candidate_tree)
            or git(root, "cat-file", "-t", candidate_tree).strip() != b"tree"):
        raise ValueError("review requires one exact candidate Rust tree")
    if git(root, "rev-parse", BASE + ":trillionnium").decode().strip() != RUST_TREE:
        raise ValueError("immutable original Worker tree changed")
    before, after = tree_entries(root, RUST_TREE), tree_entries(root, candidate_tree)

    def identity(entry):
        if entry is None:
            return None
        mode, oid = entry
        raw = git(root, "cat-file", "blob", oid)
        return {"mode": mode, "git_blob": oid, "bytes": len(raw),
                "sha256": sha256(raw).hexdigest()}

    changes = [{"path": "trillionnium/" + name,
                "before": identity(before.get(name)), "after": identity(after.get(name))}
               for name in sorted(set(before) | set(after))
               if before.get(name) != after.get(name)]
    return {"schema": "trnm.worker-frozen-oracle-candidate-review.v1",
            "frozen_commit": BASE, "frozen_rust_tree": RUST_TREE,
            "candidate_rust_tree": candidate_tree, "changes": changes}


def bind_candidate(root, expected_head):
    """Refuse dirty, hidden, wrongly bound and unreviewed committed source."""
    root = root.resolve(strict=True)
    before = verify("head", expected_head, root=root)
    tree = git(root, "rev-parse", "HEAD:trillionnium").decode().strip()
    raw_review = (root / REVIEW).read_bytes()
    review = render_review(root, tree)
    if raw_review != canonical(review):
        raise ValueError("candidate Rust changes lack the exact per-file review")
    if (retained.ROOT.resolve(strict=True) != root or retained.BASE != BASE
            or retained.BASE_RUST != RUST_TREE):
        raise ValueError("original restoration is bound to a different source")
    # Actual existing restoration and real Git commands, fenced on both sides.
    with tempfile.TemporaryDirectory(prefix="worker-frozen-source-proof-") as temporary:
        class Commands:
            output = Path(temporary)

            def run(self, name, arguments):
                result = subprocess.run(arguments, cwd=root, capture_output=True,
                                        check=True, timeout=45)
                (self.output / (name + ".stdout.raw")).write_bytes(result.stdout)
                (self.output / (name + ".stderr.raw")).write_bytes(result.stderr)
                return result

        original = retained.original_sources(Commands())
    if original["commit"] != BASE or original["rust_tree"] != RUST_TREE:
        raise ValueError("original restoration changed the immutable oracle")
    after = verify("head", expected_head, root=root)
    if after != before or (root / REVIEW).read_bytes() != raw_review:
        raise ValueError("candidate source changed during original restoration")
    return {"schema": "trnm.worker-frozen-original-source-binding.v1",
            "candidate": before, "candidate_rust_tree": tree,
            "review_sha256": sha256(raw_review).hexdigest(),
            "reviewed_changes": review["changes"], "original": original,
            "execution_oracle": "immutable-frozen-original-workspace",
            "whole_native_worker_qualified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rust-tree", required=True,
                        help="Explicitly reviewed Rust tree, including an exact staged tree")
    args = parser.parse_args()
    print(canonical(render_review(ROOT, args.rust_tree)).decode(), end="")


if __name__ == "__main__":
    main()
