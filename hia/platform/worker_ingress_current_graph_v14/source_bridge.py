"""Exact, reversible source migration after the unchanged genuine V9 transform.

This module never changes an imported original, substitutes a legacy ROOT, or
accepts arbitrary new Worker code. Every byte on both sides is versioned. The
native construction remains in the genuine donor and is qualified separately.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from hia.platform.worker_private_consumer_source_v2.contract import read_source
from hia.platform.worker_ingress_consumer_v9 import transform

HERE = Path(__file__).resolve().parent
PINS = {
    "legacy_payload.json.xz": (103156, "aa8a59fdd5061a02ede603da2cb4d080a6fb09444a75cd0e504f7f3d08028b20"),
    "source_migration.json": (510526, "bdacabeb5b4c09f39d7507bab9dc170b459d670e88a6d53021f003822e1a5efa"),
    "test_names.json": (148692, "e7f21c48070c5ae0070efed0f015ac078c859362331d32af43234f1ef631b21b"),
}
PREFIXES = ("trillionnium/crates/trnm-worker-agent/", "trillionnium/crates/trnm-types/")

# This selected module has its own complete current-source relation. Its task-ID
# implementation and tests cannot be inherited from the historical journal.
JOURNAL_CURRENT = "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
JOURNAL_SELECTED = "trillionnium/crates/trnm-worker-agent/src/worker_journal_cas_v2.rs"
JOURNAL_RETAINED_NATIVE_EDITS = (
    (b"use serde::{de::DeserializeOwned, Serialize};\n",
     b"use serde::de::DeserializeOwned;\n"
     b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
     b"use serde::Serialize;\n"),
    (b"fn encode<T: Serialize>(records: &[T]) -> Result<Vec<u8>> {\n",
     b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
     b"fn encode<T: Serialize>(records: &[T]) -> Result<Vec<u8>> {\n"),
    (b"pub(crate) fn replace<T: Serialize>(\n",
     b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
     b"pub(crate) fn replace<T: Serialize>(\n"),
)
# The selected test build still uses the retained Rust replacement as an oracle.
# Its private write helper must have the same cfg as its only caller.
JOURNAL_NATIVE_EDITS = JOURNAL_RETAINED_NATIVE_EDITS + (
    (b"fn atomic_write(path: &Path, bytes: &[u8]) -> Result<()> {\n",
     b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
     b"fn atomic_write(path: &Path, bytes: &[u8]) -> Result<()> {\n"),
)


def require(condition, message):
    if not condition:
        raise ValueError("V14 exact source migration: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def same(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False)


def document(name):
    require(name in PINS, "unknown frozen migration document")
    raw = read_source(HERE, name)
    size, digest = PINS[name]
    require(identity(raw) == {"bytes": size, "sha256": digest}, "migration document changed: " + name)
    return json.loads(raw)


def entry_binding(historical, current):
    """Bind both complete Git rosters, including all unchanged source/tests."""
    require(type(historical) is dict and type(current) is dict, "missing actual Git entries")
    require(all(type(name) is str for name in (*historical, *current)), "nonstring Git path")
    pins = document("source_migration.json")["worker_types_entries"]
    for role, entries in (("donor", historical), ("current", current)):
        actual = {name: row for name, row in entries.items() if name.startswith(PREFIXES)}
        require(same(actual, pins[role]), "complete " + role + " Worker/types roster differs")
    return {"donor": pins["donor"], "current": pins["current"]}


def source_binding(root, role):
    require(role in ("donor", "current"), "unknown source role")
    expected = document("source_migration.json")["worker_types_sources"][role]
    actual = {name: identity(read_source(Path(root), name)) for name in expected}
    require(same(actual, expected), "complete " + role + " Worker/types source bytes differ")
    return actual


def splice(raw, edits, *, inverse=False):
    """Apply ordered exact-offset edits. No fuzzy context, omitted bytes or merge."""
    require(type(raw) is bytes and type(edits) is list, "invalid edit inputs")
    source, target = ("after", "before") if inverse else ("before", "after")
    cursor, output = 0, []
    for edit in edits:
        require(type(edit) is dict and set(edit) == {
            "before_offset", "after_offset", "before", "after"}, "invalid edit fields")
        offset = edit[source + "_offset"]
        require(type(offset) is int and cursor <= offset <= len(raw), "unordered or invalid edit offset")
        require(type(edit[source]) is str and type(edit[target]) is str, "nontext edit")
        before, after = edit[source].encode(), edit[target].encode()
        require(raw[offset:offset + len(before)] == before, "exact edit source bytes differ")
        output.extend((raw[cursor:offset], after))
        cursor = offset + len(before)
    output.append(raw[cursor:])
    return b"".join(output)


def payload_binding(payload, side):
    require(type(payload) is dict and all(type(n) is str and type(v) is bytes
            for n, v in payload.items()), "invalid selected payload")
    expected = document("source_migration.json")[side + "_candidate_sources"]
    require(same({n: identity(v) for n, v in payload.items()}, expected),
            "complete " + side + " selected payload differs")
    return expected


def bind_current_journal(selected, producer):
    """Require the whole selected journal to preserve the actual current file.

    The three retained native ingress cfg edits and the matching private-helper
    cfg are the only changes. Every task-ID helper, both task-state branches and
    all original tests remain bound to the complete actual current file.
    """
    pins = document("source_migration.json")
    current = read_source(Path(producer), JOURNAL_CURRENT)
    require(identity(current) == pins["worker_types_sources"]["current"][JOURNAL_CURRENT],
            "actual current journal source differs")
    derived = current
    for before, after in JOURNAL_NATIVE_EDITS:
        require(derived.count(before) == 1, "ambiguous current journal native cfg edit")
        derived = derived.replace(before, after, 1)
    restored = derived
    for before, after in reversed(JOURNAL_NATIVE_EDITS):
        require(restored.count(after) == 1, "ambiguous selected journal native cfg inverse")
        restored = restored.replace(after, before, 1)
    require(restored == current, "selected journal native cfg inverse differs from current")
    require(identity(derived) == pins["current_candidate_sources"][JOURNAL_SELECTED],
            "selected journal identity does not preserve complete current source")
    require(type(selected) is dict and selected.get(JOURNAL_SELECTED) == derived,
            "selected journal differs from complete current source plus native cfg edits")
    return {"schema": "trnm.worker-current-journal-native-cfg-binding.v1",
            "current": identity(current), "selected": identity(derived),
            "whole_current_source_preserved": True, "native_execution_qualified": False}


def current_originals(legacy_payload, donor, producer):
    """Run the retained inverse on donor bytes, then the explicit original delta."""
    pins = document("source_migration.json")
    payload_binding(legacy_payload, "legacy")
    old = transform.inverse(legacy_payload, Path(donor))
    require(set(old) == set(pins["originals"]) == set(transform.ORIGINALS),
            "retained seven-original inverse roster changed")
    restored = {}
    for name, raw in old.items():
        require(raw == read_source(Path(donor), name)
                and identity(raw) == pins["worker_types_sources"]["donor"][name],
                "actual donor original changed: " + name)
        migrated = splice(raw, pins["original_edits"][name])
        require(splice(migrated, pins["original_edits"][name], inverse=True) == raw,
                "original delta is not reversible: " + name)
        require(migrated == read_source(Path(producer), name)
                and identity(migrated) == pins["worker_types_sources"]["current"][name],
                "recovered current producer differs: " + name)
        restored[name] = migrated
    return restored


def migrate(legacy_payload, donor, producer):
    pins = document("source_migration.json")
    source_binding(producer, "current")
    current_originals(legacy_payload, donor, producer)
    selected = {name: splice(raw, pins["selected_edits"].get(name, []))
                for name, raw in legacy_payload.items()}
    payload_binding(selected, "current")
    bind_current_journal(selected, producer)
    recovered = {name: splice(raw, pins["selected_edits"].get(name, []), inverse=True)
                 for name, raw in selected.items()}
    require(recovered == legacy_payload, "complete selected migration is not reversible")
    return selected


def inverse(selected, donor, producer):
    pins = document("source_migration.json")
    payload_binding(selected, "current")
    bind_current_journal(selected, producer)
    old = {name: splice(raw, pins["selected_edits"].get(name, []), inverse=True)
           for name, raw in selected.items()}
    payload_binding(old, "legacy")
    return current_originals(old, donor, producer)


def package_relation(current, historical):
    pins = document("source_migration.json")
    require(same(current, pins["current_candidate_sources"])
            and same(historical, pins["legacy_candidate_sources"]),
            "fresh donor/current package identities do not match the explicit migration")
    return True


def required_roster(role, suite):
    data = document("test_names.json")
    require(role in data["required"] and suite in data["required"][role], "unknown test role/suite")
    return data["required"][role][suite]


def require_roster(roster, role, suite):
    require(type(roster) is list and all(type(name) is str for name in roster)
            and roster == sorted(set(roster)) and roster == required_roster(role, suite),
            "actual complete test-name roster differs: " + role + "/" + suite)
    return True
