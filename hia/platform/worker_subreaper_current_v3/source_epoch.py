"""One exact registry transition and the original current pidfd reader.

The final registry relation is bound only after its actual composed commit
exists. The old current-v2 source contract and native programs stay intact.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from hia.platform.worker_subreaper_current_v2 import source_contract as retained
from hia.platform.worker_subreaper_consumer_v1 import provenance

REGISTRY = "hia/components.json"
CONTRACT = "hia/platform/worker_subreaper_current_v3/source-epoch.json"
# Replaced by the exact actual composed-source renderer, never by a caller.
CONTRACT_PIN = (1229, '4029cf62f8cfd37cc60c8c1732eb188f9cb4074838ef2ba8f1c5387373eaab9d')
SCHEMA = "trnm.worker-subreaper-current-source-epoch.v3"
SCOPE = {
    "historical_guards_changed": False,
    "native_qualified": False,
    "ordinary_dispatch_qualified": False,
    "whole_chain_native": False,
}


def blob_identity(raw):
    retained.require(type(raw) is bytes, "complete source bytes required")
    return {**retained.identity(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
            "mode": 0o644}


def check_identity(value):
    retained.require(type(value) is dict and set(value) == {"bytes", "sha256", "git_blob", "mode"}
                     and type(value["bytes"]) is int and 0 < value["bytes"] <= 16 << 20
                     and type(value["mode"]) is int and value["mode"] == 0o644
                     and type(value["sha256"]) is str
                     and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None
                     and type(value["git_blob"]) is str
                     and re.fullmatch(r"[0-9a-f]{40}", value["git_blob"]) is not None,
                     "complete typed registry identity required")


def transition(prior, rule):
    retained.require(type(rule) is dict and set(rule) == {"path", "before", "after", "patches"}
                     and rule["path"] == REGISTRY,
                     "only the exact components source transition is admitted")
    check_identity(rule["before"])
    check_identity(rule["after"])
    retained.require(blob_identity(prior) == rule["before"]
                     and rule["before"] != rule["after"],
                     "complete registry preimage or distinct successor differs")
    patches = rule["patches"]
    retained.require(type(patches) is list and bool(patches),
                     "explicit finite registry edits required")
    after = prior
    for pair in patches:
        retained.require(type(pair) is list and len(pair) == 2
                         and all(type(item) is str and item for item in pair),
                         "two nonempty literal registry fragments required")
        old, new = (item.encode() for item in pair)
        retained.require(old != new and after.count(old) == 1,
                         "ambiguous registry transition preimage")
        after = after.replace(old, new, 1)
    retained.require(blob_identity(after) == rule["after"],
                     "complete registry successor differs")
    restored = after
    for pair in reversed(patches):
        old, new = (item.encode() for item in pair)
        retained.require(restored.count(new) == 1, "ambiguous inverse registry transition")
        restored = restored.replace(new, old, 1)
    retained.require(restored == prior and blob_identity(restored) == rule["before"],
                     "complete inverse registry relationship differs")
    return after


def load(root):
    retained.require(type(CONTRACT_PIN) is tuple and len(CONTRACT_PIN) == 2
                     and type(CONTRACT_PIN[0]) is int and CONTRACT_PIN[0] > 0
                     and type(CONTRACT_PIN[1]) is str
                     and re.fullmatch(r"[0-9a-f]{64}", CONTRACT_PIN[1]) is not None,
                     "actual composed registry epoch has not been bound")
    path = Path(root) / CONTRACT
    before = provenance.pin(path)
    raw = path.read_bytes()
    retained.require(before["mode"] == 0o644
                     and retained.identity(raw) == {"bytes": CONTRACT_PIN[0], "sha256": CONTRACT_PIN[1]}
                     and {key: before[key] for key in ("bytes", "sha256")} == retained.identity(raw)
                     and provenance.pin(path) == before,
                     "complete registry epoch or physical interval differs")
    value = json.loads(raw, object_pairs_hook=retained.unique_pairs)
    retained.require(type(value) is dict and set(value) == {"schema", "baseline", "registry", "scope"}
                     and value["schema"] == SCHEMA and type(value["scope"]) is dict
                     and set(value["scope"]) == set(SCOPE)
                     and all(type(value["scope"][name]) is bool and value["scope"][name] is False
                             for name in SCOPE)
                     and json.dumps(value, sort_keys=True, indent=2).encode() + b"\n" == raw,
                     "complete canonical registry epoch fields differ")
    row = value["baseline"]
    retained.require(type(row) is dict and set(row) == {"commit", "tree"}
                     and all(type(item) is str and re.fullmatch(r"[0-9a-f]{40}", item) is not None
                             for item in row.values()),
                     "actual composed baseline commit and tree required")
    return value


def current_pidfd(root, expected):
    from hia.platform.worker_proc_children_consumer_v1 import coexist

    group = next(row for row in coexist.GROUPS if row[0] == "pidfd")
    producer = coexist.producer(group, root)
    outputs = coexist.output_names(group)
    retained.require(len(producer.REQUIRED) == 16 and group[5] == 16
                     and set(producer.REQUIRED) <= set(expected)
                     and set(outputs) <= set(expected),
                     "complete original pidfd input/output domain required")
    names = tuple(sorted(set(producer.REQUIRED) | set(outputs)))
    before = {name: provenance.pin(root / name) for name in names}
    for name in producer.REQUIRED:
        body, mode = expected[name]
        retained.require({key: before[name][key] for key in ("bytes", "sha256")}
                         == retained.identity(body) and before[name]["mode"] == mode,
                         "undeclared current pidfd producer input: " + name)
    # This is the original full current reader, including all manifest fields,
    # compiler, exact archive/members/ABI, commands and derived Rust binding.
    proof = coexist.verify_carrier(group, root)
    payloads = {}
    for name in outputs:
        body = (root / name).read_bytes()
        retained.require({**retained.identity(body), "mode": before[name]["mode"]}
                         == proof["outputs"][name]
                         and before[name]["mode"] == 0o644
                         and {key: before[name][key] for key in ("bytes", "sha256")}
                         == retained.identity(body),
                         "complete actual pidfd output differs: " + name)
        payloads[name] = (body, 0o644)
    retained.require(payloads[outputs[1]] == expected[outputs[1]],
                     "original complete pidfd archive bytes changed")
    retained.require(proof["sources"] == {
        name: {key: before[name][key] for key in ("bytes", "sha256", "mode")}
        for name in producer.REQUIRED}, "original pidfd reader source capture differs")
    retained.unchanged(root, before)
    return payloads, {"reader": "hia.platform.worker_proc_children_consumer_v1.coexist.verify_carrier",
                      "full_current_reader": proof, "source_physical": before,
                      "original_archive_unchanged": True,
                      "ordinary_pidfd_carrier_qualified": False}


def apply(root, expected):
    root = retained.canonical_root(root)
    head = retained.git(root, "rev-parse", "HEAD").decode().strip()
    epoch = load(root)
    baseline = epoch["baseline"]
    retained.require(retained.git(root, "rev-parse", baseline["commit"] + "^{tree}")
                     .decode().strip() == baseline["tree"],
                     "actual composed baseline tree differs")
    commit = retained.git(root, "cat-file", "commit", baseline["commit"])
    retained.require(hashlib.sha1(b"commit " + str(len(commit)).encode() + b"\0" + commit)
                     .hexdigest() == baseline["commit"],
                     "actual composed baseline commit body differs")
    retained.git(root, "merge-base", "--is-ancestor", retained.BASE, baseline["commit"])
    retained.git(root, "merge-base", "--is-ancestor", baseline["commit"], "HEAD")
    retained.require(len(expected) == 81 and REGISTRY in expected
                     and expected[REGISTRY][1] == 0o644,
                     "complete retained finite source domain differs")
    selected = transition(expected[REGISTRY][0], epoch["registry"])
    actual, oid, mode = retained.committed_blob(root, baseline["commit"], REGISTRY)
    retained.require(actual == selected and mode == 0o644
                     and oid == epoch["registry"]["after"]["git_blob"],
                     "registry successor is not the actual composed committed source")
    current = dict(expected)
    current[REGISTRY] = (selected, 0o644)
    outputs, carrier = current_pidfd(root, current)
    current.update(outputs)
    retained.require(retained.git(root, "rev-parse", "HEAD").decode().strip() == head,
                     "actual composed source HEAD changed")
    return current, {
        "schema": SCHEMA, "status": "PASS_EXACT_REGISTRY_AND_ORIGINAL_CURRENT_PIDFD_READER",
        "baseline": baseline, "registry": epoch["registry"],
        "business_source_changes": [REGISTRY],
        "derived_pidfd_publications": sorted(name for name in outputs
                                             if outputs[name] != expected[name]),
        "pidfd": carrier, "scope": SCOPE,
    }
