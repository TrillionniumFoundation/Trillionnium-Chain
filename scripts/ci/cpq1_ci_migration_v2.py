#!/usr/bin/env python3
"""Exact, versioned CI byte migration; no native or cryptographic qualification.

This new orchestration domain is separate from V4's preserved 2676-path domain.
Integration must separately rebind V4's changed existing-path content map.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

BASELINE_COMMIT = "fb77b83597e913c476876cb221ca9dfa5dbe8646"
SCHEMA = "trnm-cpq1-explicit-ci-migration-v2"
MAX_BYTES = 4 * 1024 * 1024
WORKFLOWS = {
    ".github/workflows/cpq1-full-content.yml":
        "9ed66362ce3576b568ebfff7df8a6a8e81c2bba4af7b41742ce228c68950fc1b",
    ".github/workflows/pon-pq-system-continuation.yml":
        "f9febd55fc8416ace730988f54ee711a1ca9f99b680601ac67f7ba9362db0934",
    ".github/workflows/pon-throughput-evidence.yml":
        "a3dfdaac60a0687b1eb4529df957ddd85f37791bfc766a0f60647308d88bbff4",
}
ADDED_PATHS = (
    "scripts/ci/cpq1_provider_current_gate_v2.py",
    "scripts/ci/cpq1_ci_migration_v2.py",
    "scripts/ci/test_cpq1_provider_current_gate_v2.py",
    "scripts/ci/test_pq_provider_current_ci_v4.py",
    "config/pon/cpq1-provider-current-gate-v2.json",
    "scripts/ci/check_pq_source_provider_candidate_v4.py",
    "config/pon/pq-source-provider-candidate-v4.json",
    *WORKFLOWS,
)


class MigrationError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise MigrationError(message)


def source_path(value):
    require(type(value) is str and value and "\\" not in value, "invalid source path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and all(x not in ("", ".", "..") for x in value.split("/")),
            "noncanonical source path")
    return value


def read_regular(root: Path, relative: str) -> bytes:
    """Bounded local read; not an immutable or hostile-host snapshot."""
    source_path(relative)
    root = root.absolute()
    target = root
    for part in relative.split("/"):
        target = target / part
        require(not target.is_symlink(), "symlink in local source path")
    before = target.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_BYTES,
            "nonregular or oversized local source")
    with target.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(MAX_BYTES + 1)
        after_fd = os.fstat(stream.fileno())
    after = target.stat()
    identity = lambda x: (x.st_dev, x.st_ino, x.st_mode, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    require(identity(before) == identity(opened) == identity(after_fd) == identity(after)
            and len(data) == before.st_size and len(data) <= MAX_BYTES,
            "local source changed during bounded read")
    return data


class GitSnapshot:
    """Read actual local Git objects. No network, writes, or missing-object substitution."""

    def __init__(self, root: Path, revision="HEAD"):
        require(revision == "HEAD" or re.fullmatch(r"[0-9a-f]{40}", revision) is not None,
                "revision must be HEAD or a full commit")
        self.root = Path(root).absolute()
        self.env = os.environ.copy()
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
            self.env.pop(key, None)
        self.env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
        self.head = self.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        self.commit = self.run("rev-parse", "--verify", revision + "^{commit}").decode().strip()
        self.tree = self.run("rev-parse", "--verify", self.commit + "^{tree}").decode().strip()
        self.parents = self.run("show", "-s", "--format=%P", self.commit).decode().strip().split()

    def run(self, *args):
        process = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(self.root), *args],
            env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=30, check=False)
        require(process.returncode == 0, "required local Git object/read unavailable")
        require(len(process.stdout) <= MAX_BYTES, "Git output exceeds source cap")
        return process.stdout

    def read(self, path):
        source_path(path)
        records = self.run("ls-tree", "-z", "--full-tree", self.commit, "--", path).split(b"\0")
        require(len(records) == 2 and records[1] == b"", "source path is absent or ambiguous")
        meta, name = records[0].split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        require(name.decode("utf-8") == path and mode in ("100644", "100755") and kind == "blob",
                "source path is not a regular committed blob")
        size = int(self.run("cat-file", "-s", oid).decode())
        require(0 <= size <= MAX_BYTES, "committed source exceeds cap")
        data = self.run("cat-file", "blob", oid)
        require(len(data) == size, "Git source size differs")
        actual = hashlib.sha1(b"blob " + str(size).encode() + b"\0" + data).hexdigest()
        require(actual == oid, "Git source content identity differs")
        return data

    def unchanged(self):
        require(self.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip() == self.head,
                "HEAD changed during inspection")


def substitutions(path):
    require(path in WORKFLOWS, "workflow outside migration domain")
    trigger = b"      - scripts/ci/test_cpq1_current_gate.py\n"
    # Each baseline already triggers on its own workflow. The other two are
    # now direct inputs of the shared complete-workflow comparison as well.
    added = b"".join(b"      - " + item.encode() + b"\n"
                     for item in ADDED_PATHS if item != path)
    if path.endswith("/cpq1-full-content.yml"):
        old = b"          record source-integrity python3 -B scripts/ci/cpq1_current_gate.py\n"
        new = (
            b"          record provider-current-contract-controls python3 -B scripts/ci/test_cpq1_provider_current_gate_v2.py -v\n"
            b'          record source-integrity python3 -B scripts/ci/cpq1_provider_current_gate_v2.py --kind head --candidate "$EXPECTED_HEAD" --expected-commit "$EXPECTED_HEAD"\n'
        )
    elif path.endswith("/pon-pq-system-continuation.yml"):
        old = b'          bash "$PQ_OUT/run-command.sh" pq-source python3 -B scripts/ci/cpq1_current_gate.py\n'
        new = (
            b'          bash "$PQ_OUT/run-command.sh" provider-current-contract-controls python3 -B scripts/ci/test_cpq1_provider_current_gate_v2.py -v\n'
            b'          bash "$PQ_OUT/run-command.sh" pq-source python3 -B scripts/ci/cpq1_provider_current_gate_v2.py --kind "$SOURCE_KIND" --candidate "$EXPECTED_HEAD" --base "$EXPECTED_BASE" --expected-commit "$EXPECTED_TESTED"\n'
        )
    else:
        old = b"          python3 -B scripts/ci/cpq1_current_gate.py\n"
        new = (
            b"          python3 -B scripts/ci/test_cpq1_provider_current_gate_v2.py -v\n"
            b'          python3 -B scripts/ci/cpq1_provider_current_gate_v2.py --kind head --candidate "$TRNM_EXPECTED_SOURCE_SHA" --expected-commit "$TRNM_EXPECTED_SOURCE_SHA"\n'
        )
    return ((trigger, trigger + added), (old, new))


def apply_exact_substitutions(original: bytes, changes):
    require(type(original) is bytes, "original must be bytes")
    current = original
    for old, new in changes:
        require(type(old) is bytes and type(new) is bytes and old and old != new,
                "invalid explicit substitution")
        require(current.count(old) == 1, "substitution must match exactly once")
        current = current.replace(old, new, 1)
    return current


def compare_workflow_bytes(path, historical: bytes, proposed: bytes):
    require(path in WORKFLOWS, "workflow outside migration domain")
    require(hashlib.sha256(historical).hexdigest() == WORKFLOWS[path],
            "historical workflow differs from fixed reviewed bytes")
    expected = apply_exact_substitutions(historical, substitutions(path))
    require(proposed == expected, "workflow differs beyond exact declared substitutions")
    return {
        "path": path, "baseline_sha256": WORKFLOWS[path],
        "candidate_sha256": hashlib.sha256(proposed).hexdigest(),
        "scope": "exact-workflow-byte-migration-only",
        "native_execution_qualified": False,
    }


def historical_workflow(root, path):
    snapshot = GitSnapshot(Path(root), BASELINE_COMMIT)
    raw = snapshot.read(path)
    require(path in WORKFLOWS and hashlib.sha256(raw).hexdigest() == WORKFLOWS[path],
            "historical workflow identity differs")
    snapshot.unchanged()
    return raw


def inspect_repository_workflows(root, expected_commit=None):
    current = GitSnapshot(Path(root))
    if expected_commit is not None:
        require(current.commit == expected_commit, "workflow review uses a different commit")
    baseline = GitSnapshot(Path(root), BASELINE_COMMIT)
    rows = []
    for path in WORKFLOWS:
        proposed = current.read(path)
        require(read_regular(Path(root), path) == proposed, "workflow worktree/commit mismatch")
        rows.append(compare_workflow_bytes(path, baseline.read(path), proposed))
    current.unchanged()
    baseline.unchanged()
    return {"schema": SCHEMA, "status": "PASS_MIGRATION_BYTES_ONLY",
            "baseline_commit": BASELINE_COMMIT, "source_commit": current.commit,
            "source_tree": current.tree, "workflows": rows,
            "native_or_provider_qualification_granted": False}


def check_execution_identity(commit, parents, expected_commit, kind, candidate, base=None):
    for name, value in (("expected", expected_commit), ("candidate", candidate)):
        require(type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value) is not None,
                name + " must be a complete commit")
    require(commit == expected_commit, "actual tested commit differs")
    if kind == "head":
        require(commit == candidate, "head is not the expected candidate")
    elif kind == "prospective-merge":
        require(type(base) is str and re.fullmatch(r"[0-9a-f]{40}", base) is not None,
                "merge requires an exact base")
        require(parents == [base, candidate], "prospective merge parents differ")
    else:
        raise MigrationError("unknown source kind")
