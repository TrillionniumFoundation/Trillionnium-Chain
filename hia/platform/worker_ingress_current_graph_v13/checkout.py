"""Retain the complete frozen clone under an exact current V49 source graph.

This module executes only the enumerated derivation below in its own namespace.
The historical checkout module, object-store policy, sparse scope, branch
commands and preflight command are unchanged. The current package count comes
from the complete admitted graph before and after the real clone.
"""
from __future__ import annotations

import ast
from pathlib import Path
import re

from . import contract as current

RETAINED_PATH = "hia/platform/worker_private_consumer_v3_qualification/checkout.py"
RETAINED_IDENTITY = {
    "bytes": 5545,
    "sha256": "402719e5bb89f6f78ca2ea27e166e523c8f63e9925cd6f6a834636a5ce1b1d56",
}
SCHEMA = "trnm.worker-current-v49-checkout-interval.v13"
BRANCH = "feature/chain-worker-current-graph-v13-qualified"
DERIVATIONS = (
    ("from . import contract as c",
     "from hia.platform.worker_private_consumer_v3_qualification import contract as c"),
    ("    stores, before = object_stores(source)",
     "    graph_before = begin_graph(source, commit, branch)\n"
     "    stores, before = object_stores(source)"),
    ('parsed["packages"] == 28',
     'type(parsed["packages"]) is int\n'
     '              and parsed["packages"] == graph_before["producer_graph"]["workspace_members"]'),
    ('              "Actual Git object-store metadata changed during checkout")',
     '              "Actual Git object-store metadata changed during checkout")\n'
     '    return close_graph(commands, source, destination, commit, branch, graph_before)'),
)


def retained_bytes(root=current.ROOT):
    raw = current.read(Path(root), RETAINED_PATH)
    current.require(current.identity(raw) == RETAINED_IDENTITY,
                    "The frozen original checkout implementation changed")
    return raw


def retained_clone_source(root=current.ROOT):
    raw = retained_bytes(root)
    current.require(raw.count(b"\ndef materialize(") == 1,
                    "The frozen checkout module boundary changed")
    prefix = raw.split(b"\ndef materialize(", 1)[0]
    functions = [node.name for node in ast.parse(prefix).body if isinstance(node, ast.FunctionDef)]
    current.require(functions == ["clone"], "The frozen complete clone function changed")
    return prefix


def derived_source(root=current.ROOT):
    text = retained_clone_source(root).decode("utf-8")
    for before, after in DERIVATIONS:
        current.require(text.count(before) == 1, "Ambiguous V13 checkout derivation: " + repr(before))
        text = text.replace(before, after, 1)
    return text.encode("utf-8")


def graph_snapshot(root, commit):
    root = Path(root).resolve(strict=True)
    current.require(type(commit) is str and re.fullmatch(r"[0-9a-f]{40}", commit) is not None,
                    "Current checkout requires an immutable commit")
    git = current.original.snapshot.git
    head = git(root, "rev-parse", "HEAD").decode().strip()
    current.require(head == commit, "Current checkout source head differs from its requested commit")
    admitted, _ = current.current_graph(root)
    members = admitted.get("workspace_roster")
    documents = admitted.get("producer_manifests")
    current.require(admitted.get("schema") == current.GRAPH_SCHEMA
                    and type(admitted.get("workspace_members")) is int
                    and admitted["workspace_members"] == 29
                    and type(members) is list
                    and all(type(name) is str and name.startswith("crates/")
                            and Path(name).as_posix() == name and len(Path(name).parts) == 2
                            for name in members)
                    and len(members) == len(set(members)) == 29
                    and type(documents) is dict
                    and set(documents) == {"trillionnium/Cargo.toml", "trillionnium/Cargo.lock"}
                    | {"trillionnium/" + name + "/Cargo.toml" for name in members}
                    and documents["trillionnium/Cargo.lock"] == admitted.get("producer_lock"),
                    "Current checkout needs the complete exact V49 manifest/lock graph")
    retained_bytes(root)
    return {"root": str(root), "head": head,
            "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "branch": git(root, "rev-parse", "--abbrev-ref", "HEAD").decode().strip(),
            "producer_graph": admitted, "retained_checkout": dict(RETAINED_IDENTITY)}


def begin_graph(source, commit, branch):
    current.require(branch is None or branch == BRANCH,
                    "Current checkout branch is not the exact V13 candidate branch")
    return graph_snapshot(source, commit)


def close_graph(commands, source, destination, commit, branch, before):
    after = graph_snapshot(source, commit)
    copied = graph_snapshot(destination, commit)
    current.require(before == after, "Current checkout source graph or Git context changed")
    current.require(copied["tree"] == before["tree"]
                    and copied["producer_graph"] == before["producer_graph"]
                    and copied["retained_checkout"] == before["retained_checkout"]
                    and copied["branch"] == (BRANCH if branch is not None else "HEAD"),
                    "Current checkout did not retain the exact source tree, graph and branch")
    report = {"schema": SCHEMA, "status": "PASS", "source": before,
              "checkout": copied, "requested_branch": branch,
              "through_end_verified": True, "complete_manifest_lock_graph_verified": True,
              "original_clone_commands_preserved": True, "original_sparse_scope_preserved": True,
              "metadata_execution_claimed": False, "native_execution_claimed": False}
    current.save(Path(commands.output) / (Path(destination).name + "-current-graph.json"), report)
    return report


# Only this new namespace receives the complete derived clone implementation.
exec(compile(derived_source(), __file__ + " [reviewed original clone derivation]",
             "exec", dont_inherit=True), globals())
