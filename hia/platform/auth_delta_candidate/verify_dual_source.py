"""Read-only explicit dual-tree proof; never overrides default qualifier guards."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat

from .build import git, need

ORACLE = "f7dc1ba73ad1354af5aa776a4a715b1ac343eb24"
RUST = "563bb7e471b3db278d50feceb3cbac7de4ab281a"
PON = "21737d3958285a3113170c45633edf89e318c016"
LOCK = "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e"
ROOTS = ("trillionnium", "config/pon")


def object_id(value):
    need(bool(re.fullmatch("[a-f0-9]{40}", value)), "an explicit full Git object ID is required")
    return value


def git_oid(spec):
    return git("rev-parse", "--verify", spec).decode().strip()


def expected(commit):
    out = {}
    for item in git("ls-tree", "-rz", "--full-tree", commit, "--", *ROOTS).split(b"\0"):
        if not item:
            continue
        metadata, path = item.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split(" ")
        name = path.decode("utf-8", errors="strict")
        need(kind == "blob" and mode in {"100644", "100755"} and name not in out and
             all(part not in ("", ".", "..") for part in name.split("/")),
             "unexpected source inventory object")
        out[name] = (mode, oid)
    need(bool(out) and "trillionnium/Cargo.lock" in out, "incomplete source inventory")
    return out


def physical(root, inventory):
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(),
         "expected a canonical physical source root")
    observed = {}
    def walk(folder):
        need(stat.S_ISDIR(folder.lstat().st_mode), "source directory is not ordinary")
        for item in sorted(folder.iterdir()):
            info = item.lstat()
            if stat.S_ISDIR(info.st_mode):
                walk(item)
                continue
            name = item.relative_to(root).as_posix()
            need(name in inventory and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                 "unexpected, linked or nonregular source entry")
            raw = item.read_bytes()
            need(len(raw) == info.st_size, "source changed during read")
            mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
            header = b"blob " + str(len(raw)).encode() + b"\0"
            got = (mode, hashlib.sha1(header + raw, usedforsecurity=False).hexdigest())
            need(got == inventory[name], "source byte/mode differs: " + name)
            observed[name] = (info.st_dev, info.st_ino)
    for path in ROOTS:
        target = root / path
        need(all(not p.is_symlink() for p in (target, *target.parents)), "linked source directory")
        walk(target)
    need(set(observed) == set(inventory), "missing source inventory entries")
    return set(observed.values())


def verify(oracle_root, candidate_root, candidate_commit, candidate_tree):
    candidate_commit, candidate_tree = object_id(candidate_commit), object_id(candidate_tree)
    need(git_oid(ORACLE + ":trillionnium") == RUST and git_oid(ORACLE + ":config/pon") == PON,
         "wrong immutable oracle anchor")
    need(candidate_commit != ORACLE and git_oid(candidate_commit + "^{commit}") == candidate_commit
         and git_oid(candidate_commit + "^{tree}") == candidate_tree,
         "wrong exact reviewed candidate commit/tree")
    git("merge-base", "--is-ancestor", ORACLE, candidate_commit)
    rust = git_oid(candidate_commit + ":trillionnium")
    need(rust != RUST and git_oid(candidate_commit + ":config/pon") == PON,
         "candidate must change Rust and retain the frozen PoN configuration")
    need(candidate_root != oracle_root and not candidate_root.is_relative_to(oracle_root)
         and not oracle_root.is_relative_to(candidate_root), "source roles must be disjoint")
    a, b = expected(ORACLE), expected(candidate_commit)
    physical_a, physical_b = physical(oracle_root, a), physical(candidate_root, b)
    for root in (oracle_root, candidate_root):
        need(hashlib.sha256((root / "trillionnium/Cargo.lock").read_bytes()).hexdigest() == LOCK,
             "frozen Cargo.lock differs")
    need(physical_a.isdisjoint(physical_b), "source roles share a physical file")
    return {"schema": "trnm.auth-dual-source.v1",
            "oracle": {"commit": ORACLE, "rust_tree": RUST, "files": len(a)},
            "candidate": {"commit": candidate_commit, "tree": candidate_tree, "rust_tree": rust, "files": len(b)},
            "pon_tree": PON, "lock_sha256": LOCK,
            "scope": "separate source roots only; no compile, runtime or default guard override"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--oracle-root", required=True, type=Path)
    p.add_argument("--candidate-root", required=True, type=Path)
    p.add_argument("--candidate-commit", required=True)
    p.add_argument("--candidate-tree", required=True)
    a = p.parse_args()
    print(json.dumps(verify(a.oracle_root, a.candidate_root, a.candidate_commit, a.candidate_tree), sort_keys=True))


if __name__ == "__main__":
    main()
