"""Exact current Worker selection and immutable incoming native source relation.

The historical consumer's source guard retains its original Git epoch. This
module verifies the independently selected current epoch, including every
original source and the literal current selection edits, without presenting a
projected worktree to that guard.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from hia.platform.worker_subreaper_consumer_v1 import provenance
from hia.platform.worker_subreaper_consumer_v1 import source_contract as historical
from . import source_epoch

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_subreaper_current_v2/"
CONTRACT = PREFIX + "source-transition.json"
CONTRACT_BYTES = 9738
CONTRACT_SHA256 = "eb2d0922a685b9acd347370d0f7117917a6f650486d084e4a579995aea8bc5d5"
BASE = "010f1261d7afa6de31965a71b9ad878f9a0c4060"
DONOR = "41bc9f68e072c5fd1ecb4b5a31c00e1caf5dff23"
OWN = tuple(PREFIX + name for name in (
    "__init__.py", "README.md", "source-transition.json", "source_contract.py",
    "oracle.py", "pidfd.py", "qualify.py", "publish.py",
)) + (
    "hia/tests/test_worker_subreaper_current_v2.py",
    "hia/tests/worker_subreaper_consumer_current_scope_v2.py",
    "hia/tests/test_worker_subreaper_consumer_current_v2.py",
    "hia/tests/test_worker_subreaper_current_route_v2.py",
    "hia/tools/worker_subreaper_current_route_v2.py",
    "hia/tools/qualify_components_ci.py",
    "hia/tools/qualify.py",
    "hia/tools/component_partition.py",
    "hia/tools/worker_suite.py",
    "hia/tools/worker_runtime_profile.py",
    "hia/tests/test_worker_runtime_profile.py",
    "scripts/ci/prepare_worker_subreaper_runtime.sh",
    ".github/workflows/hia-native-migration.yml",
)
SOURCES = tuple(sorted(set(historical.SOURCES) | set(OWN) | {
    "hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py",
}))
RETAINED_SOURCES = SOURCES
CURRENT_OWN = (
    "hia/platform/worker_subreaper_current_v3/__init__.py",
    "hia/platform/worker_subreaper_current_v3/README.md",
    "hia/platform/worker_subreaper_current_v3/source-epoch.json",
    "hia/platform/worker_subreaper_current_v3/source_epoch.py",
    "hia/platform/worker_subreaper_current_v3/source_contract.py",
    "hia/platform/worker_subreaper_current_v3/oracle.py",
    "hia/platform/worker_subreaper_current_v3/pidfd.py",
    "hia/platform/worker_subreaper_current_v3/qualify.py",
    "hia/platform/worker_subreaper_current_v3/publish.py",
    "hia/tests/test_worker_subreaper_current_v3.py",
    "hia/tests/worker_subreaper_consumer_current_scope_v3.py",
    "hia/tests/test_worker_subreaper_consumer_current_v3.py",
    "hia/tests/test_worker_subreaper_current_route_v3.py",
    "hia/tests/test_worker_subreaper_current_epoch_v3.py",
    "hia/tools/worker_subreaper_current_route_v3.py",
)
OWN = (*OWN, *CURRENT_OWN)
SOURCES = tuple(sorted(set(RETAINED_SOURCES) | set(CURRENT_OWN)))

CHANGED = frozenset((
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
))
SCOPE = {
    "historical_source_guards_changed": False,
    "ordinary_runtime_qualified": False,
    "whole_chain_native": False,
    "production_activation": False,
}
IMAGE_SHA256 = "e50758cddb89b92be9123ad4a1b31255f6befc583d571efda43695e449e49cea"


def require(condition, message):
    if not condition:
        raise ValueError("Current Subreaper source: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def git(root, *args):
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("GIT_")}
    environment.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                       GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "--no-replace-objects", *args], cwd=root, env=environment,
        check=True, capture_output=True, timeout=30,
    )
    require(len(result.stdout) <= 16 << 20, "Git source response exceeds bound")
    return result.stdout


def relative(name):
    require(type(name) is str and bool(name) and name != "." and
            PurePosixPath(name).as_posix() == name and
            not PurePosixPath(name).is_absolute() and
            ".." not in PurePosixPath(name).parts and
            not any(char in name for char in "\r\n\0\\"),
            "noncanonical source path")
    return name


def canonical_root(root):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root,
            "canonical actual source root required")
    require(Path(git(root, "rev-parse", "--show-toplevel").decode().strip()) == root,
            "source must belong to the actual Git worktree")
    return root


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate transition field")
        result[key] = value
    return result


def load_contract(root=ROOT):
    pin = provenance.pin(Path(root) / CONTRACT)
    require(pin["mode"] == 0o644, "current source transition mode differs")
    raw = (Path(root) / CONTRACT).read_bytes()
    require(identity(raw) == {"bytes": CONTRACT_BYTES, "sha256": CONTRACT_SHA256},
            "complete current source transition differs")
    require({key: pin[key] for key in ("bytes", "sha256")} == identity(raw)
            and provenance.pin(Path(root) / CONTRACT) == pin,
            "source transition interval changed")
    contract = json.loads(raw, object_pairs_hook=unique_pairs)
    require(type(contract) is dict and set(contract) == {
        "schema", "baseline", "donor", "imported", "transitions",
        "native_image_sha256", "scope",
    }, "complete transition fields required")
    require(contract["schema"] == "trnm.worker-subreaper-current-source-transition.v2"
            and contract["baseline"]["commit"] == BASE
            and contract["donor"]["commit"] == DONOR
            and set(contract["transitions"]) == CHANGED
            and contract["native_image_sha256"] == IMAGE_SHA256
            and contract["scope"] == SCOPE,
            "source identity, finite edit scope or qualification scope differs")
    return contract


def committed_blob(root, head, name):
    relative(name)
    require(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head) is not None,
            "literal committed source identity required")
    entry = git(root, "ls-tree", "-z", head, "--", name)
    match = re.fullmatch(rb"(100644|100755) blob ([0-9a-f]{40})\t" +
                         re.escape(name.encode()) + rb"\0", entry)
    require(match is not None, "one regular committed source required: " + name)
    oid = match[2].decode()
    body = git(root, "cat-file", "blob", oid)
    computed = hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
    require(computed == oid, "complete committed blob identity differs: " + name)
    return body, oid, 0o644 if match[1] == b"100644" else 0o755


def reconstruct(prior, rule):
    require(type(prior) is bytes and hashlib.sha256(prior).hexdigest() == rule["prior_sha256"],
            "complete original Worker selection preimage differs")
    current = prior
    for before, after in rule["patches"]:
        require(type(before) is str and type(after) is str and before,
                "literal finite selection edit required")
        old, new = before.encode(), after.encode()
        require(current.count(old) == 1, "ambiguous finite Worker selection preimage")
        current = current.replace(old, new)
    require(hashlib.sha256(current).hexdigest() == rule["current_sha256"],
            "complete selected Worker source differs")
    return current


def verify(root=ROOT):
    root = canonical_root(root)
    complete_before = capture(root)
    contract = load_contract(root)
    for role in ("baseline", "donor"):
        row = contract[role]
        require(git(root, "rev-parse", row["commit"] + "^{tree}").decode().strip() == row["tree"],
                "genuine " + role + " tree differs")
        raw = git(root, "cat-file", "commit", row["commit"])
        require(hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                == row["commit"], "genuine " + role + " commit body differs")
    git(root, "merge-base", "--is-ancestor", BASE, "HEAD")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    expected = {}
    for name, row in contract["imported"].items():
        raw, oid, mode = committed_blob(root, DONOR, name)
        require(identity(raw) == {key: row[key] for key in ("bytes", "sha256")}
                and oid == row["git_blob"] and mode == row["mode"],
                "complete donor source differs: " + name)
        expected[name] = (raw, mode)
    for name, rule in contract["transitions"].items():
        prior, oid, mode = committed_blob(root, BASE, name)
        require(oid == rule["prior_git_blob"] and mode == 0o644,
                "genuine Worker selection preimage class differs")
        expected[name] = (reconstruct(prior, rule), mode)
    for name in historical.SOURCES:
        if name not in expected:
            raw, _, mode = committed_blob(root, BASE, name)
            expected[name] = (raw, mode)
    expected, registry_epoch = source_epoch.apply(root, expected)
    before = {}
    for name, (body, mode) in expected.items():
        pin = provenance.pin(root / name)
        require({key: pin[key] for key in ("bytes", "sha256")} == identity(body)
                and pin["mode"] == mode,
                "undeclared current source delta: " + name)
        before[name] = pin
    for name, pin in before.items():
        require(provenance.pin(root / name) == pin, "source interval changed: " + name)
    require(git(root, "rev-parse", "HEAD").decode().strip() == head,
            "actual Git source interval changed")
    unchanged(root, complete_before)
    return {
        "schema": "trnm.worker-subreaper-current-source-check.v3",
        "current_registry_epoch": registry_epoch,
        "complete_source_roster": list(SOURCES),
        "complete_source_physical": complete_before,
        "status": "PASS_CURRENT_FINITE_SOURCE_RELATION",
        "head": head, "baseline": contract["baseline"], "donor": contract["donor"],
        "source_count": len(before), "sources": before,
        "original_runtime_bodies_unchanged": True,
        "historical_guard_executed_as_current": False,
        "ordinary_runtime_qualified": False,
        "whole_chain_native": False,
    }


def capture(root=ROOT):
    return {name: provenance.pin(Path(root) / name) for name in SOURCES}


def unchanged(root, before):
    require({name: provenance.pin(Path(root) / name) for name in before} == before,
            "complete current source interval changed")


def committed(root, head, names=SOURCES):
    root = canonical_root(root)
    require(git(root, "rev-parse", "HEAD").decode().strip() == head,
            "actual committed head differs")
    result = {}
    for name in names:
        raw, _, mode = committed_blob(root, head, name)
        pin = provenance.pin(root / name)
        require(identity(raw) == {key: pin[key] for key in ("bytes", "sha256")}
                and mode == pin["mode"], "source is not the declared committed byte sequence: " + name)
        result[name] = pin
    unchanged(root, result)
    require(git(root, "rev-parse", "HEAD").decode().strip() == head,
            "committed source interval changed")
    return result
