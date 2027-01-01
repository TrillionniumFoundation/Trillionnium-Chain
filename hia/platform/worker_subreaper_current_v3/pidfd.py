"""Admit the original pidfd archive through its full current producer reader.

Every original input is checked against the retained finite source relation.
The sole added business source is the exact composed components registry.
Manifest and generated binding must pass the unchanged current carrier reader;
the complete machine archive and ordinary callback remain exact original bytes.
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
    relationship = source.verify(root)
    contract = source.load_contract(root)
    current = relationship["current_registry_epoch"]["pidfd"]
    physical = dict(current["source_physical"])
    encoded = (root / OUTPUTS[1]).read_bytes()
    raw, members = archive(encoded)
    source.require(current["original_archive_unchanged"] is True
                   and current["full_current_reader"]["archive"] == source.identity(raw)
                   and current["full_current_reader"]["members"]
                   == {name: source.identity(body) for name, body in members.items()}
                   and current["full_current_reader"]["public_symbols"] == list(GROUP[9]),
                   "complete original archive/current carrier relation differs")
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
        "schema": "trnm.worker-subreaper-current-pidfd-source-admission.v3",
        "status": "PASS_BASELINE_ARCHIVE_CURRENT_CALLBACK_ADMISSION",
        "baseline": contract["baseline"], "source_physical": physical,
        "current_registry_epoch": relationship["current_registry_epoch"],
        "current_carrier": current["full_current_reader"],
        "archive": source.identity(raw),
        "members": {name: source.identity(body) for name, body in members.items()},
        "public_symbols": list(GROUP[9]), "callback": source.identity(callback(adapter)),
        "historical_carrier_guard_executed_as_current": False,
        "ordinary_pidfd_carrier_qualified": False,
    }
