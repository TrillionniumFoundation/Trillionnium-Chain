"""Genuine, separately identified Git checkouts and complete active source maps."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from . import contract as c

ORIGINS = {
    "https://github.com/TrillionniumFoundation/Trillionnium-Chain",
    "https://github.com/TrillionniumFoundation/Trillionnium-Chain.git",
    "git@github.com:TrillionniumFoundation/Trillionnium-Chain.git",
}
SPARSE = "/*\n!/evidence/\n!/qualification/\n!/hia/qualification/*\n/hia/qualification/compiler-binding.json\n"
POLICY = "all tracked paths except root evidence/, root qualification/, and hia/qualification/ except compiler-binding.json"


def archived(name):
    return (name.startswith(("evidence/", "qualification/"))
            or name.startswith("hia/qualification/")
            and name != "hia/qualification/compiler-binding.json")


def environment():
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.update(PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
    return env


class Commands:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=False)
        self.records = []

    def run(self, name, argv, *, cwd, timeout=60):
        c.canonical(name)
        where = self.output / name
        where.mkdir(parents=True, exist_ok=False)
        args = list(map(str, argv))
        tool = Path(shutil.which(args[0]) or args[0]).resolve(strict=True)
        args[0] = str(tool)
        tool_before = c.identity(tool.read_bytes())
        started = time.monotonic()
        code, expired, stdout, stderr = None, False, b"", b""
        try:
            process = subprocess.run(args, cwd=cwd, env=environment(), capture_output=True, timeout=timeout)
            code, stdout, stderr = process.returncode, process.stdout, process.stderr
        except subprocess.TimeoutExpired as error:
            expired, stdout, stderr = True, error.stdout or b"", error.stderr or b""
        finally:
            (where / "stdout.raw").write_bytes(stdout)
            (where / "stderr.raw").write_bytes(stderr)
            receipt = {"argv": args, "cwd": str(cwd), "exit_code": code, "timed_out": expired,
                       "timeout_seconds": timeout, "seconds": time.monotonic() - started,
                       "stdout": c.identity(stdout), "stderr": c.identity(stderr),
                       "tool_before": tool_before, "tool_after": c.identity(tool.read_bytes())}
            c.save(where / "command.json", receipt)
            self.records.append({"name": name, **receipt})
        c.require(code == 0 and not expired, "Retained source command failed: " + str(where))
        c.require(receipt["tool_before"] == receipt["tool_after"], "Source command executable changed")
        return stdout


def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", *map(str, args)], cwd=root,
                                   env=environment(), stderr=subprocess.PIPE)


def context(root, role):
    root = Path(root).resolve(strict=True)
    c.require(role in {"candidate", "reference"}, "Unknown source domain")
    c.require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
              "Source domain is not its actual Git worktree root")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    tree = git(root, "rev-parse", "HEAD^{tree}").decode().strip()
    c.require(re.fullmatch(r"[0-9a-f]{40}", head) and re.fullmatch(r"[0-9a-f]{40}", tree),
              "Unsupported Git object identity")
    c.require(git(root, "cat-file", "-t", head) == b"commit\n", "Source HEAD is not a genuine commit")
    origin = git(root, "remote", "get-url", "origin").decode().strip()
    c.require(origin in ORIGINS, "Foreign source repository")
    status = git(root, "status", "--porcelain=v1", "--untracked-files=all")
    c.require(not status, "Source checkout is dirty; commit the actual candidate before qualification")
    c.require(not git(root, "for-each-ref", "--format=%(refname)", "refs/replace/"),
              "Replacement Git history is not admitted")
    grafts = Path(git(root, "rev-parse", "--git-path", "info/grafts").decode().strip())
    if not grafts.is_absolute():
        grafts = root / grafts
    c.require(not grafts.exists(), "Grafted Git history is not admitted")
    return {"role": role, "root": str(root), "head": head, "tree": tree,
            "origin": origin, "clean_worktree": True,
            "reference_is_original_rust_commit": False if role == "reference" else None}


def tree_entries(root):
    raw = git(root, "ls-tree", "-r", "-z", "HEAD")
    entries = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, name = record.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split(" ")
        name = name.decode("utf-8")
        c.canonical(name)
        c.require(kind == "blob" and mode in {"100644", "100755"}
                  and re.fullmatch(r"[0-9a-f]{40}", oid) and name not in entries,
                  "Unsupported or duplicate tracked source entry")
        entries[name] = {"mode": mode, "blob": oid}
    c.require(entries, "Empty genuine Git source tree")
    return entries


def capture(root, role):
    """Bind every active tracked path to both actual bytes and its genuine blob."""
    root = Path(root).resolve(strict=True)
    before = context(root, role)
    if role == "reference":
        c.require_reference_context(before)
    entries = tree_entries(root)
    sources, bindings, omitted = {}, {}, []
    for name, entry in entries.items():
        if archived(name):
            # These archive payloads are outside the declared active snapshot.
            # Their real tree entries remain identified by the genuine tree.
            omitted.append(name)
            continue
        raw = c.read_source(root, name)
        c.require(c.git_blob(raw) == entry["blob"], "Actual source differs from its Git blob: " + name)
        executable = bool((root / name).stat().st_mode & 0o111)
        c.require(executable == (entry["mode"] == "100755"), "Tracked source mode differs: " + name)
        sources[name], bindings[name] = c.identity(raw), entry
    after = context(root, role)
    c.require(before == after, "Git context changed while capturing " + role)
    return {"context": before, "sources": dict(sorted(sources.items())),
            "git_bindings": dict(sorted(bindings.items())), "materialization_policy": POLICY,
            "tracked_tree_entries": len(entries), "active_source_count": len(sources),
            "archived_paths_outside_snapshot": len(omitted),
            "archived_path_roster": c.identity(("\n".join(sorted(omitted)) + "\n").encode()),
            "all_active_sources_match_genuine_git_blobs": True,
            "complete_archive_payload_checkout_claimed": False}


def require_origin_payload(root, retained):
    tree = git(root, "rev-parse", c.ORIGINAL_COMMIT + ":trillionnium").decode().strip()
    c.require(tree == c.ORIGINAL_RUST_TREE, "Original Rust tree object differs")
    c.require(git(root, "cat-file", "-t", c.ORIGINAL_COMMIT) == b"commit\n",
              "Original body origin is not a genuine Git commit")
    original = git(root, "show", c.ORIGINAL_COMMIT + ":" + c.MAIN)
    c.require(c.identity(original) == c.MAIN_IDENTITY and original == retained,
              "Retained original payload is not the real historical Git blob")


def materialize(candidate, destination, commands):
    candidate, destination = Path(candidate).resolve(strict=True), Path(destination).resolve()
    c.require(not destination.exists() and not destination.is_relative_to(candidate),
              "Use a fresh separate reference checkout")
    commands.run("reference-clone", ["git", "clone", "--shared", "--no-hardlinks", "--no-checkout",
                 candidate, destination], cwd=candidate)
    # Only this new local clone's origin is set. No server policy or other
    # checkout configuration is touched; objects remain genuine Git objects.
    origin = git(candidate, "remote", "get-url", "origin").decode().strip()
    commands.run("reference-origin", ["git", "remote", "set-url", "origin", origin], cwd=destination)
    sparse = Path(git(destination, "rev-parse", "--git-path", "info/sparse-checkout").decode().strip())
    if not sparse.is_absolute():
        sparse = destination / sparse
    sparse.parent.mkdir(parents=True, exist_ok=True)
    sparse.write_text(SPARSE)
    commands.run("reference-checkout", ["git", "-c", "core.sparseCheckout=true", "-c",
                 "core.sparseCheckoutCone=false", "checkout", "--detach", c.REFERENCE_COMMIT],
                 cwd=destination)
    raw = commands.run("reference-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                       cwd=destination, timeout=30)
    result = c.unique_json(raw)
    c.require(result == {"result": "PASS", "mode": "--audit", "project": "trillionnium-chain",
                         "packages": 28, "branch": "", "remote_policy_mutated": False},
              "Actual reference project preflight differs")
    c.require(commands.records[-1]["stderr"] == c.identity(b""), "Reference preflight emitted stderr")
    return capture(destination, "reference")


def probe(reference, candidate, commands, name):
    script = Path(candidate) / "hia/platform/worker_private_consumer_source_v2/reference_probe.py"
    raw = commands.run(name, [sys.executable, "-B", script, "--reference-root", reference], cwd=reference)
    return c.unique_json(raw)
