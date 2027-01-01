#!/usr/bin/env python3
"""Exact public twenty-graph predecessor and finite Oracle metadata relation.

This data relationship grants no native or public qualification. Source and
current Git admission are performed by the separate current reader.
"""
from __future__ import annotations
import copy
import hashlib
import itertools
import json
import lzma

FEATURE = "oracle-observed-outcome-candidate"
ORACLE = "local:crates/trnm-oracle@0.1.0"
SHA2 = "registry+https://github.com/rust-lang/crates.io-index#sha2@0.10.9"
SELF = "scripts/ci/hia_oracle_observed_relation_v1.py"
GRAPH = "scripts/ci/hia_current_cargo_graph_v48_oracle_observed_v1.py"
RUNNER = "scripts/ci/run_oracle_observed_metadata_v1.py"
TESTS = "scripts/ci/test_hia_oracle_observed_graph_v1.py"
RELATION = "config/pon/hia-oracle-observed-graph-v1.json"
ARCHIVE = "hia/qualification/oracle-observed-graph-v1/retained-twenty-graphs.json.xz"
IMPLEMENTATION_PATHS = (SELF, GRAPH, RUNNER, TESTS, RELATION, ARCHIVE)
RELATION_PIN = {"bytes": 241724, "sha256": "662b880b9a72ab14a1c93e2b3e5a08acd6650e4646ee6b086d5480f6057e1e05"}
V63 = {"bytes": 584217, "sha256": "5bca1364f9ddf0d1f96920e93734edc3c7c4981cd4d6aa5b152d32d424a4ac9b"}
V64 = {"bytes": 4980, "sha256": "b3f74b2db6119bc3eee9a819aa2927bf9e6e91cfc0b256a1727c19fe775af1bd"}
FIELD_COUNTS = {"documents": 34, "targets": 484, "readmes": 24, "extra": 146}
ROLES = ("verify", "dispatch", "payment", "settlement")
PAIRS = frozenset({"default"} | {
    "native-" + "-".join(combo)
    for count in range(1, 5) for combo in itertools.combinations(ROLES, count)
})
FOUR = frozenset(family + "_" + mode for family in ("workspace", "fuzz")
                 for mode in ("default", "all"))
TWENTY = FOUR | frozenset("generation/" + label for label in PAIRS)


def need(condition, message):
    if not condition:
        raise ValueError("Oracle observed transition: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode()


def strict_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "duplicate JSON field")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError("non-finite JSON constant: " + value)

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)


def bound_json(raw, pin, label):
    need(identity(raw) == {key: pin[key] for key in ("bytes", "sha256")},
         "complete input identity differs: " + label)
    return strict_json(raw)


def one(rows, key, value, label):
    selected = [row for row in rows if row.get(key) == value]
    need(len(selected) == 1, "exactly one " + label + " is required")
    return selected[0]


def expected_current_graph(before, family, mode):
    need(family in ("workspace", "fuzz") and mode in ("default", "all"),
         "unbound graph family or mode")
    expected = copy.deepcopy(before)
    if family == "fuzz":
        need(not any(row.get("id") == ORACLE or row.get("name") == "trnm-oracle"
                     for row in expected["packages"]),
             "fuzz graph unexpectedly contains Oracle")
        return expected
    package = one(expected["packages"], "id", ORACLE, "Oracle package")
    need(package["name"] == "trnm-oracle" and FEATURE not in package["features"],
         "retained Oracle declaration differs")
    package["features"][FEATURE] = ["dep:sha2"]
    node = one(expected["resolve"]["nodes"], "id", ORACLE, "Oracle node")
    need(FEATURE not in node["features"], "retained Oracle already selects new feature")
    if mode == "all":
        node["features"].append(FEATURE)
        node["features"].sort()
    return expected


def expected_explicit_graph(before):
    expected = copy.deepcopy(before)
    package = one(expected["packages"], "id", ORACLE, "Oracle package")
    need(package["name"] == "trnm-oracle"
         and package["features"].get(FEATURE) == ["dep:sha2"],
         "current Oracle declaration differs")
    node = one(expected["resolve"]["nodes"], "id", ORACLE, "Oracle node")
    need(node["features"] == [], "original generation selects unexpected Oracle feature")
    dependency = one(node["deps"], "pkg", SHA2, "Oracle sha2 dependency")
    need(dependency["name"] == "sha2"
         and dependency["dep_kinds"] == [{"kind": None, "target": None}]
         and node["dependencies"].count(SHA2) == 1,
         "original Oracle sha2 normal dependency differs")
    dependency["dep_kinds"].append({"kind": "build", "target": None})
    dependency["dep_kinds"].sort(key=canonical)
    node["deps"].sort(key=canonical)
    node["features"] = [FEATURE]
    return expected


def merge_fields(fields):
    result = {}
    for entries in fields.values():
        for name, row in entries.items():
            need(name not in result or result[name] == row, "source fields disagree: " + name)
            result[name] = copy.deepcopy(row)
    return result

def load_relation(raw):
    doc = bound_json(raw, RELATION_PIN, "complete reviewed Oracle relation")
    need(doc["schema"] == "trnm.oracle-observed-complete-graph-source-relation.v1"
         and doc["retained_v63"] == V63 and doc["retained_v64"] == V64
         and doc["retained_twenty_archive"]["path"] == ARCHIVE
         and set(doc["retained_graph_identities"]) == TWENTY
         and set(doc["current_graph_identities"]) == TWENTY
         and set(doc["explicit_oracle_graph_identities"]) == PAIRS
         and len(doc["oracle_existing_changes"]) == 15
         and len(doc["oracle_additions"]) == 16
         and len(doc["public_m14_changes"]) == 2
         and doc["source_entry_count"] == 704
         and doc["retained_unchanged_entries"] == 671
         and doc["current_source_commit"] is None
         and doc["native_execution_qualified"] is False
         and doc["public_current_qualified"] is False
         and doc["production_activation"] is False
         and doc["actual_current_metadata_required"] is True,
         "complete finite relation domain or scope differs")
    return doc


def read_retained_graphs(raw, doc):
    pin = doc["retained_twenty_archive"]
    need(identity(raw) == {key: pin[key] for key in ("bytes", "sha256")},
         "complete old twenty-graph archive differs")
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    payload = decoder.decompress(raw, max_length=(32 << 20) + 1)
    need(len(payload) <= 32 << 20 and decoder.eof and decoder.unused_data == b""
         and identity(payload) == pin["payload"],
         "complete old twenty-graph payload differs or exceeds its bound")
    graphs = strict_json(payload)
    need(set(graphs) == TWENTY and canonical(graphs) == payload,
         "complete old twenty-graph roster or canonical bytes differ")
    for key, graph in graphs.items():
        need(identity(canonical(graph)) == doc["retained_graph_identities"][key],
             "complete old graph differs: " + key)
    return graphs


def expected_graphs(old, doc):
    need(set(old) == TWENTY, "complete old twenty-graph roster differs")
    result = {}
    for key in sorted(TWENTY):
        need(identity(canonical(old[key])) == doc["retained_graph_identities"][key],
             "complete graph predecessor differs: " + key)
        family, mode = (key.split("_") if key in FOUR else ("workspace", "default"))
        result[key] = expected_current_graph(old[key], family, mode)
        need(identity(canonical(result[key])) == doc["current_graph_identities"][key],
             "complete finite graph successor differs: " + key)
    return result


def expected_explicit_graphs(current, doc):
    need(set(current) == TWENTY, "complete current twenty-graph roster differs")
    result = {}
    for label in sorted(PAIRS):
        key = "generation/" + label
        need(identity(canonical(current[key])) == doc["current_graph_identities"][key],
             "complete explicit-feature predecessor differs: " + label)
        result[label] = expected_explicit_graph(current[key])
        need(identity(canonical(result[label])) == doc["explicit_oracle_graph_identities"][label],
             "complete explicit-feature successor differs: " + label)
    return result


def compare_normalized(actual, expected, key):
    need(key in expected and canonical(actual) == canonical(expected[key]),
         "complete actual metadata graph differs: " + key)
    return identity(canonical(actual))


def source_maps(v64_maps, doc):
    need(set(v64_maps) == set(FIELD_COUNTS)
         and {field: len(rows) for field, rows in v64_maps.items()} == FIELD_COUNTS,
         "complete V64 source field roster differs")
    original = merge_fields(v64_maps)
    need(len(original) == 688, "complete V64 source roster differs")
    changes, additions = doc["oracle_existing_changes"], doc["oracle_additions"]
    m14 = doc["public_m14_changes"]
    need(len(changes) == 15 and len(additions) == 16 and len(m14) == 2
         and set(changes) <= set(original) and not set(additions) & set(original)
         and not set(changes) & set(m14), "finite source change roster differs")
    result = copy.deepcopy(v64_maps)
    for name, row in m14.items():
        need(original[name] == row["after"] and row["field"] == "extra"
             and result["extra"][name] == row["after"],
             "genuine V64 M14 successor must already be admitted: " + name)
    for name, row in changes.items():
        fields = sorted(field for field, rows in result.items() if name in rows)
        need(fields == sorted(row["fields"]) and original[name] == row["before"],
             "exact Oracle source predecessor differs: " + name)
        for field in fields:
            result[field][name] = copy.deepcopy(row["after"])
    result["oracle_observed_additions"] = copy.deepcopy(additions)
    combined = merge_fields(result)
    need(len(combined) == 704
         and {name for name in original if original[name] != combined[name]} == set(changes)
         and canonical(result) == canonical(doc["source_fields"]),
         "complete composed 704 source fields differ")
    return result
