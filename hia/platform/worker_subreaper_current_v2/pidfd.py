"""Admit the retained pidfd archive for the current fixed callback comparison.

The old carrier is authenticated as the actual baseline publication. Every
baseline source is checked against its genuine Git blob; only the separately
declared Worker selection changes are allowed in the current worktree. This
does not claim acceptance by the historical carrier's current-source reader.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

from hia.platform.worker_proc_children_consumer_v1 import coexist
from hia.platform.worker_subreaper_consumer_v1 import provenance
from . import source_contract as source

GROUP = next(row for row in coexist.GROUPS if row[0] == "pidfd")
OUTPUTS = coexist.output_names(GROUP)
CALLBACK = "trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs"
CALLBACK_PATTERN = rb'(?ms)^pub\(super\) unsafe extern "C" fn ordinary_pidfd_open\(pid: u32\) -> i64 \{\n.*?^\}\n'


def callback(raw):
    matches = re.findall(CALLBACK_PATTERN, raw)
    source.require(len(matches) == 1, "one fixed ordinary pidfd callback required")
    return matches[0]


def archive(encoded):
    source.require(type(encoded) is bytes and len(encoded) == GROUP[6] * 2 + 1
                   and re.fullmatch(rb"[0-9a-f]+\n", encoded) is not None,
                   "retained pidfd archive hex differs")
    raw = bytes.fromhex(encoded[:-1].decode("ascii"))
    source.require(source.identity(raw) == {"bytes": GROUP[6], "sha256": GROUP[7]},
                   "complete retained pidfd machine archive differs")
    members = coexist.archive_members(raw)
    source.require(tuple(members) == GROUP[8], "retained pidfd archive member roster differs")
    return raw, members


def verify(root=source.ROOT):
    root = source.canonical_root(root)
    contract = source.load_contract(root)
    source.git(root, "merge-base", "--is-ancestor", source.BASE, "HEAD")
    physical = {}
    files = []
    for name in OUTPUTS:
        expected, _, mode = source.committed_blob(root, source.BASE, name)
        pin = provenance.pin(root / name)
        source.require({key: pin[key] for key in ("bytes", "sha256")} == source.identity(expected)
                       and pin["mode"] == mode == 0o644,
                       "pidfd output is not the genuine baseline publication: " + name)
        physical[name] = pin
        files.append(expected)
    manifest_raw, encoded, binding = files
    raw, members = archive(encoded)
    receipt = json.loads(manifest_raw, object_pairs_hook=source.unique_pairs)
    source.require(json.dumps(receipt, sort_keys=True, indent=2).encode() + b"\n" == manifest_raw,
                   "retained pidfd manifest encoding differs")
    source.require(receipt["schema"] == GROUP[3] and receipt["status"] == "PASS_STATIC_BUILD"
                   and receipt["whole_worker_qualified"] is False and receipt["actual_parent"] is None,
                   "retained pidfd publication scope differs")
    source.require(len(receipt["source_map"]) == GROUP[5]
                   and set(receipt["source_map"]) <= set(source.historical.SOURCES),
                   "retained pidfd publication source roster differs")
    for name, pin in receipt["source_map"].items():
        prior, _, mode = source.committed_blob(root, source.BASE, name)
        source.require(pin == {**source.identity(prior), "mode": mode},
                       "retained pidfd publication is not bound to genuine baseline source: " + name)
        current = source.reconstruct(prior, contract["transitions"][name]) if name in source.CHANGED else prior
        observed = provenance.pin(root / name)
        source.require({key: observed[key] for key in ("bytes", "sha256")} == source.identity(current)
                       and observed["mode"] == mode,
                       "undeclared current pidfd source delta: " + name)
        physical[name] = observed
    source.require(binding == coexist.binding_bytes(GROUP, manifest_raw, encoded, receipt["source_map"], raw),
                   "retained pidfd loader binding differs")
    source.require(receipt["members"] == list(GROUP[8]) and receipt["public_symbols"] == list(GROUP[9]),
                   "retained pidfd complete ABI differs")
    row = contract["imported"][CALLBACK]
    adapter = (root / CALLBACK).read_bytes()
    observed = provenance.pin(root / CALLBACK)
    source.require(source.identity(adapter) == {key: row[key] for key in ("bytes", "sha256")}
                   and {key: observed[key] for key in ("bytes", "sha256", "mode")}
                   == {key: row[key] for key in ("bytes", "sha256", "mode")},
                   "complete fixed ordinary callback source differs")
    physical[CALLBACK] = observed
    source.unchanged(root, physical)
    return {
        "schema": "trnm.worker-subreaper-current-pidfd-source-admission.v2",
        "status": "PASS_BASELINE_ARCHIVE_CURRENT_CALLBACK_ADMISSION",
        "baseline": contract["baseline"], "source_physical": physical,
        "archive": source.identity(raw),
        "members": {name: source.identity(body) for name, body in members.items()},
        "public_symbols": list(GROUP[9]), "callback": source.identity(callback(adapter)),
        "historical_carrier_guard_executed_as_current": False,
        "ordinary_pidfd_carrier_qualified": False,
    }
