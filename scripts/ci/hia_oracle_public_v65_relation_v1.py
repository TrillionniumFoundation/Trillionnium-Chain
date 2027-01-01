"""Exact public V65 plus Oracle relation; actual execution is separately required."""
from __future__ import annotations
import ast
import copy
import gzip
import hashlib
import io
import json
import re
from pathlib import PurePosixPath
import hia_oracle_observed_relation_v1 as oracle

SELF = "scripts/ci/hia_oracle_public_v65_relation_v1.py"
GRAPH = "scripts/ci/hia_current_cargo_graph_v65_oracle_observed_v1.py"
RUNNER = "scripts/ci/run_oracle_public_v65_metadata_v1.py"
TESTS = "scripts/ci/test_hia_oracle_public_v65_relation_v1.py"
RELATION = "config/pon/hia-oracle-public-v65-source-v1.json"
IMPLEMENTATION_PATHS = (SELF, GRAPH, RUNNER, TESTS, RELATION)
RELATION_PIN = None  # Filled from the reviewed, actually materialized final source.
PUBLIC_HEAD = "577cb34d07a5c4a74e44796ec018f27ef3d93d3d"
PUBLIC_TREE = "03a9a49a89426fc1c19d723d7f2961c003a3d8cf"
ORACLE_HEAD = "22ce71516a619a8b3def82798e1fea294c1565a2"
R4_HEAD = "b5ec1c68d741de977fe712aeab737c87a4583f8e"
PUBLIC_AUTHORITY = "config/pon/hia-current-cargo-graph-v65.json"
PUBLIC_AUTHORITY_PIN = {"bytes":808200,"sha256":"07ab10d1afe45851b172d26d1523c65e953fc045946125bbace50cae7813ab86"}
PUBLIC_ARCHIVE = "hia/qualification/current-cargo-graph-v65/normalized-graphs.json.gz"
PUBLIC_ARCHIVE_PIN = {"bytes":523477,"sha256":"a8d32f523643ea44a9b82f04d7e45048efc5f8ef142de2b861fc9ba3af5805fa"}
PUBLIC_PAYLOAD_PIN = {"bytes":6007806,"sha256":"bb461c97faf3be3efbb4600fa8b7152a53a431d3250bbe30646cff03a0024821"}
PUBLIC_SOURCE_COUNTS = {"documents":34,"targets":484,"readmes":24,"extra":299}
PUBLIC_FEATURES = {
    "trnm-mempool": ("hia-mempool-typed-metadata-native", ["dep:sha2"]),
    "trnm-worker-agent": ("worker-subreaper-candidate", []),
}
REGISTRY = "config/hia-migration-additions-v2.json"
COMPONENTS = "hia/components.json"
BUILDERS = frozenset("hia/platform/oracle_" + family + "_callable_v1/static_build.py"
                     for family in ("snapshot_guards", "deviation"))
ORACLE_MANIFESTS = frozenset("trillionnium/crates/trnm-oracle/native/oracle_" + family + "_selfhost.manifest"
                            for family in ("id", "policy", "snapshot_guards", "deviation", "observed_outcome"))
NATIVE_REBINDINGS = frozenset((
    "trillionnium/crates/trnm-mempool/native/current_source_v2_delta.manifest",
    "trillionnium/crates/trnm-mempool/native/current_source_v2.manifest",
    "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs",
    "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json",
    "trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.manifest",
))
WORKER_MODULE = "hia.platform.worker_subreaper_current_v3.publish"
WORKER_ROUTE = "hia/tools/qualify.py"
WORKER_ADDITIONS = frozenset((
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
))
SCOPE = {
    "metadata_execution_qualified": False,
    "historical_native_qualifies_current": False,
    "native_execution_qualified": False,
    "production_activation": False,
}
FOUR, PAIRS, TWENTY = oracle.FOUR, oracle.PAIRS, oracle.TWENTY
FEATURE = oracle.FEATURE
need, identity, canonical, strict_json = oracle.need, oracle.identity, oracle.canonical, oracle.strict_json
compare_normalized = oracle.compare_normalized
FROZEN_ORACLE = {
    "config/pon/hia-oracle-observed-graph-v1.json": {
        "bytes": 241724,
        "git_blob": "b629aac8fe3aed26b2c05a28ab7025882b4f4cda",
        "mode": "100644",
        "sha256": "662b880b9a72ab14a1c93e2b3e5a08acd6650e4646ee6b086d5480f6057e1e05"
    },
    "hia/qualification/oracle-observed-graph-v1/retained-twenty-graphs.json.xz": {
        "bytes": 65380,
        "git_blob": "b4f7b9e45a1722ea11b9bb073cb4397ca01e65f9",
        "mode": "100644",
        "sha256": "8a3103978d3699fbbe388ed971c2115b9c49506510fd31a8cbabd33e66a1e13e"
    },
    "scripts/ci/hia_current_cargo_graph_v48_oracle_observed_v1.py": {
        "bytes": 18800,
        "git_blob": "b3ecc3a240ab7dd1c98497426f20160c4c9b72de",
        "mode": "100644",
        "sha256": "8bfedbe8c289f93176036d5ba043403ecfcceee0760e560a9d080ce12b90734b"
    },
    "scripts/ci/hia_oracle_observed_relation_v1.py": {
        "bytes": 10286,
        "git_blob": "fc0586be7e87704f34d933bb6404ea231a11acbc",
        "mode": "100644",
        "sha256": "27594f64a92c565ca981ccbd01dbab309c0cf59a35d7e33889de74723c9a33a8"
    },
    "scripts/ci/run_oracle_observed_metadata_v1.py": {
        "bytes": 26269,
        "git_blob": "503b8de5d2acddec40379c436ae355c4f5d77d98",
        "mode": "100644",
        "sha256": "a0cbab32257622cafcf84b9762b5ab4bc885fc6a1718383bff59277a51437c78"
    },
    "scripts/ci/test_hia_oracle_observed_graph_v1.py": {
        "bytes": 24500,
        "git_blob": "40ee70f286b135ace514f945ab90eefd34bde2a3",
        "mode": "100644",
        "sha256": "dba4f0d48bcdf0ebe40a5854ffcda1b193283624e7b5ff9192d115d9b27d0fb3"
    }
}


def source_identity(raw):
    return {**identity(raw), "git_blob": hashlib.sha1(
        b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()}


def relative(name):
    need(type(name) is str and name and not name.startswith("/")
         and PurePosixPath(name).as_posix() == name and ".." not in PurePosixPath(name).parts
         and not any(ch in name for ch in "\0\r\n\\"), "noncanonical source path")
    return name


def flatten(fields):
    need(type(fields) is dict and fields, "explicit source fields required")
    result = {}
    for label, rows in fields.items():
        need(type(label) is str and type(rows) is dict, "source fields are malformed")
        for name, row in rows.items():
            relative(name)
            need(name not in result, "duplicate source across fields: " + name)
            need(type(row) is dict and set(row) == {"bytes", "sha256", "git_blob"}
                 and type(row["bytes"]) is int and row["bytes"] >= 0
                 and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None
                 and re.fullmatch(r"[0-9a-f]{40}", row["git_blob"]) is not None,
                 "complete source identity required: " + name)
            result[name] = row
    return result


def public_inputs(authority_raw, archive_raw):
    need(identity(authority_raw) == PUBLIC_AUTHORITY_PIN, "whole original V65 authority differs")
    need(identity(archive_raw) == PUBLIC_ARCHIVE_PIN, "whole original V65 archive differs")
    authority = strict_json(authority_raw)
    need(authority["source_counts"] == PUBLIC_SOURCE_COUNTS
         and len(flatten(authority["source_maps"]["current"])) == 841,
         "complete original V65 source domain differs")
    with gzip.GzipFile(fileobj=io.BytesIO(archive_raw), mode="rb") as stream:
        payload = stream.read(PUBLIC_PAYLOAD_PIN["bytes"] + 1)
    need(identity(payload) == PUBLIC_PAYLOAD_PIN, "whole original V65 graph payload differs")
    graphs = strict_json(payload)
    need(set(graphs) == {period + "_" + key for period in ("old", "current") for key in FOUR},
         "eight actual original V65 graph keys differ")
    return authority, graphs


def add_public_features(before, family, mode):
    need(family in ("workspace", "fuzz") and mode in ("default", "all"),
         "unbound public graph family or mode")
    expected = copy.deepcopy(before)
    selected = PUBLIC_FEATURES if family == "workspace" else {"trnm-mempool": PUBLIC_FEATURES["trnm-mempool"]}
    for name, (feature, definition) in selected.items():
        package = oracle.one([row for row in expected["packages"] if row["source"] is None],
                             "name", name, "public package")
        need(feature not in package["features"], "public feature already exists in predecessor")
        package["features"][feature] = copy.deepcopy(definition)
        if family == "workspace" and mode == "all":
            node = oracle.one(expected["resolve"]["nodes"], "id", package["id"], "public node")
            need(feature not in node["features"], "public feature already selected in predecessor")
            node["features"] = sorted([*node["features"], feature])
    return expected


def expected_graphs(old, oracle_doc, public_graphs):
    oracle.expected_graphs(old, oracle_doc)
    for key in FOUR:
        family, mode = key.split("_")
        need(canonical(old[key]) == canonical(public_graphs["old_" + key]),
             "complete Oracle and public retained predecessor differs: " + key)
        need(canonical(add_public_features(old[key], family, mode))
             == canonical(public_graphs["current_" + key]),
             "complete genuine V65 feature transition differs: " + key)
    result = {}
    for key in sorted(TWENTY):
        family, mode = key.split("_") if key in FOUR else ("workspace", "default")
        public = add_public_features(old[key], family, mode)
        result[key] = oracle.expected_current_graph(public, family, mode)
        alternate = add_public_features(oracle.expected_current_graph(old[key], family, mode), family, mode)
        need(canonical(result[key]) == canonical(alternate),
             "public and Oracle feature transformations do not preserve each other: " + key)
    return result


def expected_explicit_graphs(current):
    need(set(current) == TWENTY, "complete current twenty-graph roster differs")
    return {label: oracle.expected_explicit_graph(current["generation/" + label])
            for label in sorted(PAIRS)}


def merged_registry(public_raw, oracle_before_raw, oracle_after_raw):
    public, before, after = map(strict_json, (public_raw, oracle_before_raw, oracle_after_raw))
    need(set(public) == set(before) == set(after)
         and all(after[key] == before[key] for key in before if key != "native_foundations"),
         "Oracle registry changes outside foundation additions")
    old, new = before["native_foundations"], after["native_foundations"]
    need(type(old) is list and new[:len(old)] == old and len(new) == len(old) + 1,
         "exact single Oracle foundation addition required")
    ids = [row["id"] for row in public["native_foundations"]]
    need(len(ids) == len(set(ids)) and new[-1]["id"] == "oracle/observed-outcome-callable-v1"
         and new[-1]["id"] not in ids and new[-1]["node_integration_complete"] is False
         and new[-1]["retirement_accepted"] is False
         and public["whole_chain_native"] is False and public["production_activation"] is False,
         "registry identity, duplicate or qualification flags differ")
    result = copy.deepcopy(public)
    result["native_foundations"].append(copy.deepcopy(new[-1]))
    return result


def load_relation(raw):
    need(type(RELATION_PIN) is dict and set(RELATION_PIN) == {"bytes", "sha256"},
         "actual final source relation has not been frozen")
    need(identity(raw) == RELATION_PIN, "complete reviewed V65/Oracle source relation differs")
    doc = strict_json(raw)
    need(type(doc) is dict and set(doc) == {
        "schema", "public_head", "public_tree", "oracle_head", "scope",
        "current_source_maps", "current_source_modes", "source_counts",
        "production_source_count", "overrides", "native_successor",
        "current_graph_identities", "explicit_graph_identities"},
        "complete V65/Oracle relation fields differ")
    need(doc["schema"] == "trnm.oracle-public-v65-source-relation.v1"
         and doc["public_head"] == PUBLIC_HEAD and doc["public_tree"] == PUBLIC_TREE
         and doc["oracle_head"] == ORACLE_HEAD and doc["scope"] == SCOPE
         and type(doc["current_graph_identities"]) is dict
         and set(doc["current_graph_identities"]) == TWENTY
         and type(doc["explicit_graph_identities"]) is dict
         and set(doc["explicit_graph_identities"]) == PAIRS,
         "source anchors, metadata roster or qualification scope differs")
    return doc


def validate_source_maps(doc, public, original_oracle):
    need(public["source_counts"] == PUBLIC_SOURCE_COUNTS,
         "original public source counts differ")
    maps = copy.deepcopy(public["source_maps"]["current"])
    original = flatten(maps)
    need(len(original) == 841, "whole original public source domain differs")
    modes = copy.deepcopy(public["source_modes"]["current"])
    need(set(modes) == set(original)
         and all(type(mode) is int and mode in (0o644, 0o755) for mode in modes.values()),
         "whole original public source mode map differs")
    changes, additions = original_oracle["oracle_existing_changes"], original_oracle["oracle_additions"]
    need(len(changes) == 15 and len(additions) == 16 and REGISTRY in changes
         and not set(additions) & set(original), "original Oracle finite source domain differs")
    for name, row in changes.items():
        need(name in original, "original Oracle predecessor is outside public domain: " + name)
        fields = [field for field, records in maps.items() if name in records]
        need(fields == row["fields"] or sorted(fields) == sorted(row["fields"]),
             "original Oracle source field differs: " + name)
        if name == REGISTRY:
            continue
        need(original[name] == row["before"], "genuine public/Oracle source predecessor differs: " + name)
        for field in fields:
            maps[field][name] = copy.deepcopy(row["after"])
        modes[name] = 0o644
    maps["oracle_observed_additions"] = copy.deepcopy(additions)
    modes.update({name: 0o644 for name in additions})
    before_overrides = flatten(maps)
    overrides = doc["overrides"]
    need(type(overrides) is dict and {REGISTRY, *BUILDERS, WORKER_ROUTE} <= set(overrides)
         and set(overrides) <= {REGISTRY, *BUILDERS, WORKER_ROUTE, *ORACLE_MANIFESTS, *NATIVE_REBINDINGS},
         "source override roster exceeds exact registry/builders/publications domain")
    for name, row in overrides.items():
        relative(name)
        need(name in before_overrides and type(row) is dict
             and set(row) == {"kind", "before", "after"}
             and row["before"] == before_overrides[name]
             and row["after"] != row["before"],
             "unchanged, absent or unbound source override: " + name)
        flatten({"override": {name: row["after"]}})
        expected_kind = ("registry" if name == REGISTRY else
                         "worker_route" if name == WORKER_ROUTE else
                         "builder_migration_pin" if name in BUILDERS else
                         "oracle_publication" if name in ORACLE_MANIFESTS else
                         "mempool_publication" if "trnm-mempool/" in name else
                         "worker_pidfd_publication" if "/worker_pidfd_" in name else
                         "subreaper_publication")
        need(row["kind"] == expected_kind, "source override role differs: " + name)
        fields = [field for field, records in maps.items() if name in records]
        need(len(fields) == 1, "source override is duplicated across fields")
        maps[fields[0]][name] = copy.deepcopy(row["after"])
        modes[name] = 0o644
    successor = doc["native_successor"]
    need(type(successor) is dict and set(successor) == {"module", "new_sources", "roster", "outputs"}
         and successor["module"] == WORKER_MODULE, "explicit native successor module differs")
    new_sources = successor["new_sources"]
    need(type(new_sources) is dict and set(new_sources) == WORKER_ADDITIONS and len(new_sources) == 15
         and not set(new_sources) & set(flatten(maps)), "exact fifteen native successor sources differ")
    for name in new_sources:
        relative(name)
        allowed = (name.startswith("hia/platform/worker_subreaper_current_v3/")
                   or ((name.startswith("hia/tests/") or name.startswith("hia/tools/"))
                       and "worker_subreaper" in PurePosixPath(name).name
                       and "_v3" in PurePosixPath(name).name and name.endswith(".py")))
        need(allowed, "new native successor source is outside reviewed namespace: " + name)
    flatten({"native": new_sources})
    maps["worker_subreaper_current_additions"] = copy.deepcopy(new_sources)
    modes.update({name: 0o644 for name in new_sources})
    combined = flatten(maps)
    roster = successor["roster"]
    retained_roster = public["native_input_roster"]["worker_subreaper_current_v2"]
    need(type(roster) is list and roster == sorted(set(roster))
         and set(retained_roster) | set(new_sources) == set(roster) and len(roster) == 117
         and set(roster) <= set(combined)
         and successor["outputs"] == public["native_input_roster"]["worker_subreaper_publications"],
         "complete native successor input/publication roster differs")
    need(doc["current_source_maps"] == maps and doc["current_source_modes"] == modes
         and doc["source_counts"] == {field: len(records) for field, records in maps.items()}
         and type(doc["production_source_count"]) is int
         and doc["production_source_count"] == len(combined) == 857 + len(new_sources),
         "complete final source domain/mode map differs")
    return maps, modes


def validate_expected_graph_identities(doc, current, explicit):
    need(set(current) == TWENTY and set(explicit) == PAIRS,
         "complete expected metadata domain differs")
    need(doc["current_graph_identities"] == {key: identity(canonical(value)) for key, value in current.items()}
         and doc["explicit_graph_identities"] == {key: identity(canonical(value)) for key, value in explicit.items()},
         "complete final normalized graph identities differ")


def worker_route_successor(before):
    old, new = b"worker_subreaper_current_route_v2", b"worker_subreaper_current_route_v3"
    need(type(before) is bytes and before.count(old) == 1 and new not in before,
         "exact public Worker route preimage required")
    imports = []
    for node in ast.walk(ast.parse(before, filename=WORKER_ROUTE)):
        if isinstance(node, ast.Import):
            imports.extend(row.name for row in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.extend((node.module + "." + row.name) if node.module else row.name
                           for row in node.names)
    need(sum(name == "hia.tools.worker_subreaper_current_route_v2"
             or name.startswith("hia.tools.worker_subreaper_current_route_v2.")
             for name in imports) == 1, "public Worker route must be one exact Python import")
    result = before.replace(old, new)
    need(result.count(new) == 1 and result.replace(new, old) == before,
         "complete Worker route inverse differs")
    return result
