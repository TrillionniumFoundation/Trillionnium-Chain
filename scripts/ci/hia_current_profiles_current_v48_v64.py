#!/usr/bin/env python3
"""Current V48/V64 admission for retained profiles; no historical receipt projection."""
from __future__ import annotations
import ast
import json
from pathlib import Path
import re
import stat
if __package__:
    from . import hia_current_profile_v42 as previous
    from . import hia_current_graph_compat_current_v48_v64 as compat
else:
    import hia_current_profile_v42 as previous
    import hia_current_graph_compat_current_v48_v64 as compat

ROOT = Path(__file__).resolve().parents[2]
HELPER = "scripts/ci/hia_current_profiles_current_v48_v64.py"
RELATIONS = "scripts/ci/hia_current_profile_adapters_current_v48_v64.json"
CATALOG = previous.CATALOG
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v64"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
FROZEN = {
    previous.HELPER: {"bytes": 21984, "sha256": "75228031e5b26e9b2dbda20df97ea621f57627a93328c6d5cd44c27be71d1726"},
    previous.CATALOG: {"bytes": 35790, "sha256": "6134cc2c9231b88a6b4c1b208f30191525a4dbf91514e373d6e2ef158561ad19"},
    previous.RELATIONS: {"bytes": 179323, "sha256": "4c584560942cf545252fe00af69c541d2a0556ed423c8005a2ae6a291114248a"},
}
SEPARATE_PUBLIC_PROFILE = {'driver': 'scripts/ci/run_current_profile_v48_v64_generation_physical_result_v23.py', 'helper': 'scripts/ci/hia_current_profile_v48_v64.py', 'id': 'generation-physical-result-v23', 'native_execution_qualification_transferred': False, 'public_source_commit': '9d2d48489b19cb81eade8cedb33831691bf895b9', 'relations': 'scripts/ci/hia_current_profile_adapters_v48_v64.json', 'source_relation_preserved': True, 'workflow': '.github/workflows/hia-current-profile-physical-result-v48-v64.yml'}
FROZEN_PUBLIC = {'scripts/ci/hia_current_profile_v48_v64.py': {'bytes': 20319, 'sha256': 'b19ba808ca0a8f837ce0cbbacceb1b88b612b9a2197a9d0e139ce6e39983b8b8'}, 'scripts/ci/hia_current_profile_adapters_v48_v64.json': {'bytes': 10878, 'sha256': 'eac7c37eeb8d9170e8b4c1a493b9b763fa569eb6153d8238c90ad4772f3e6d63'}, 'scripts/ci/run_current_profile_v48_v64_generation_physical_result_v23.py': {'bytes': 13011, 'sha256': '55ac1dbe9ddcb26a6d0adc9cbb4df021c21bedf5a555e3f7fe60dc5cb6f4e119'}, '.github/workflows/hia-current-profile-physical-result-v48-v64.yml': {'bytes': 9762, 'sha256': '7b8a8b7c73339c7b5e6ee8e6d38142034f655fb117817edebed68dc0e95730e9'}, 'scripts/ci/test_hia_current_profile_v48_v64.py': {'bytes': 17135, 'sha256': '4d529abdc3822c8eb56c72486f4e4d9d38709ab636f7cdaf03621fb39a9ac87d'}, '.github/workflows/generation-current-consumers-v48-v64.yml': {'bytes': 17993, 'sha256': '9227072d4b452fbf66c2e202804cbc31a09b0eb2790d872b865beb38b2e1f152'}}
COMMON_SOURCES = (
    HELPER, RELATIONS, "scripts/ci/hia_current_profiles_workflow_current_v48_v64.py",
    "scripts/ci/test_hia_current_profiles_current_v48_v64.py",
    "scripts/ci/test_hia_current_profile_retained_controls_v48_v64.py",
    "scripts/ci/hia_current_graph_compat_current_v48_v64.py",
    "scripts/ci/hia_exact_ci_inputs_current_v48_v64.py",
    "scripts/ci/hia_current_cargo_graph_v48_v64.py",
    "scripts/ci/hia_exact_ci_graph_v63.py",
    "scripts/ci/hia_current_execution_scope_current_v48_v64.py",
    "config/pon/hia-current-cargo-graph-v63.json",
    "scripts/ci/hia_current_source_successor_v64.py",
    "config/pon/hia-current-source-successor-v64.json",
    "scripts/ci/test_hia_current_source_successor_v64.py",
    "scripts/ci/test_hia_current_cargo_graph_v48_v64.py",
    "scripts/ci/test_hia_exact_ci_inputs_current_v48_v64.py",
    ".github/workflows/hia-current-profiles-v48-v64.yml",
    *FROZEN_PUBLIC,
)
require, identity, regular, tracked = previous.require, previous.identity, previous.regular, previous.tracked

def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "Duplicate current profile relation key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("Nonfinite current profile relation value: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)

def verify_previous(root):
    root = Path(root).resolve(strict=True)
    require(Path(previous.__file__).resolve(strict=True) == root / previous.HELPER
            and Path(compat.__file__).resolve(strict=True) == root / COMMON_SOURCES[5],
            "Current profile authorities belong to another producer")
    for name, expected in FROZEN.items():
        require(identity(regular(root, name)[0]) == expected, "Frozen profile source changed: " + name)
    for name, expected in FROZEN_PUBLIC.items():
        raw, mode = regular(root, name)
        require(identity(raw) == expected and stat.S_IMODE(mode) == 0o644,
                "The separately published V23/current-31 source changed: " + name)

def transform(raw, relation):
    actual = previous.transform(raw, relation)
    text = actual.decode("utf-8")
    for change in reversed(relation["edits"]):
        require(text.count(change["new"]) == change["occurrences"],
                "Ambiguous current profile inverse")
        text = text.replace(change["new"], change["old"])
    require(text.encode("utf-8") == raw, "Current profile relation does not restore complete retained bytes")
    return actual

def reviewed_relations(root=ROOT, require_complete=False):
    verify_previous(root)
    catalog = strict_json(regular(root, CATALOG)[0])
    value = strict_json(regular(root, RELATIONS)[0])
    require(type(value) is dict and set(value) == {
                "schema", "historical_execution_qualifies_current", "receipt_projection_used",
                "complete_profile_roster", "pending_profile_ids", "profiles", "components",
                "separate_public_profile"}
            and value["schema"] == "trnm.hia-current-profile-adapter-relations.current-v48-v64"
            and value["historical_execution_qualifies_current"] is False
            and value["receipt_projection_used"] is False,
            "A separately reviewed current profile relation is required")
    profiles, pending, components = value["profiles"], value["pending_profile_ids"], value["components"]
    require(type(profiles) is dict and type(pending) is list and type(components) is dict
            and all(type(p) is str for p in pending) and len(set(pending)) == len(pending),
            "Invalid current profile source roster")
    require(value["separate_public_profile"] == SEPARATE_PUBLIC_PROFILE,
            "The complete separately published V23 source relation changed")
    complete = set(catalog["profiles"]) - {"current-consumers-v42"}
    require(len(complete) == 25 and SEPARATE_PUBLIC_PROFILE["id"] in complete,
            "The complete retained 25-profile denominator changed")
    expected = complete - {SEPARATE_PUBLIC_PROFILE["id"]}
    require(len(expected) == 24 and not (set(profiles) & set(pending))
            and set(profiles) | set(pending) == expected
            and type(value["complete_profile_roster"]) is bool
            and value["complete_profile_roster"] == (not pending),
            "The complete retained profile denominator changed")
    require(not require_complete or not pending, "Current profile source relations remain pending")
    used_components = set()
    for name, row in profiles.items():
        require(type(row) is dict
                and row.get("retained_driver") == catalog["profiles"][name]["current_driver"]
                and type(row.get("current_driver")) is str
                and row["current_driver"].startswith("scripts/ci/")
                and row["current_driver"].endswith(".py")
                and row["current_driver"] != row["retained_driver"]
                and type(row.get("current_schema")) is str and row["current_schema"].endswith(".v48-v64")
                and row.get("historical_execution_qualifies_current") is False
                and row.get("receipt_projection_used") is False
                and type(row.get("component_relations")) is list
                and type(row.get("extra_source_files")) is list,
                "A current profile changes its retained source or receipt domain")
        require(all(type(n) is str for n in row["component_relations"])
                and len(set(row["component_relations"])) == len(row["component_relations"]),
                "Current component relation roster differs")
        used_components.update(row["component_relations"])
    require(used_components == set(components), "Missing or unreferenced component source relation")
    return value

def source_files(profile, root=ROOT):
    value = reviewed_relations(root)
    require(profile in value["profiles"], "Current profile source relation remains pending")
    row = value["profiles"][profile]
    component_paths = tuple(path for name in row["component_relations"]
        for path in (name, value["components"][name]["retained_driver"]))
    return tuple(dict.fromkeys((*previous.source_files(profile, root), *COMMON_SOURCES,
        row["current_driver"], *component_paths, *row["extra_source_files"])))

def source_relation(profile, root=ROOT):
    value = reviewed_relations(root)
    require(profile in value["profiles"], "Current profile source relation remains pending")
    row = value["profiles"][profile]
    retained = previous.source_relation(profile, root)
    require(row["retained_identity"] == retained["current_identity"],
            "Current profile changed its frozen predecessor identity")
    for relation in (row, *(value["components"][name] for name in row["component_relations"])):
        raw = regular(root, relation["retained_driver"])[0]
        actual = regular(root, relation["current_driver"])[0]
        require(actual == transform(raw, relation), "Actual current profile source differs from its exact relation")
    constants = {n.value for n in ast.walk(ast.parse(regular(root, row["current_driver"])[0]))
                 if isinstance(n, ast.Constant) and type(n.value) is str}
    require(row["current_schema"] in constants, "The current driver does not declare its separate result namespace")
    return row

def admit_pair(prepared):
    require(type(prepared) is dict and prepared.get("schema") == INPUT_SCHEMA
            and type(prepared.get("workspace_members")) is int and prepared["workspace_members"] == 30
            and type(prepared.get("producer_graph")) is dict
            and type(prepared.get("producer_metadata")) is dict,
            "Current profiles require actual current V48/V64 input and metadata receipts")
    graph, metadata = prepared["producer_graph"], prepared["producer_metadata"]
    require(graph.get("schema") == GRAPH_SCHEMA
            and type(graph.get("workspace_members")) is int and graph["workspace_members"] == 30
            and type(graph.get("registry_packages")) is int and graph["registry_packages"] == 162,
            "Current profiles require the complete V48/V64 graph roster")
    for key, count in {"workspace_members": 30, "active_registry_packages": 157,
                       "packages": 187, "local_targets": 481}.items():
        require(type(metadata.get(key)) is int and metadata[key] == count,
                "Current metadata has a missing, coerced or incorrect count: " + key)
    compat.input_profile(prepared)
    compat.metadata_profile(graph, metadata)
    return prepared

def load_inputs(profile, receipt, root, expected_head):
    root = Path(root).resolve(strict=True)
    require(root == ROOT and Path(__file__).resolve(strict=True) == root / HELPER
            and type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head),
            "Current profile admission belongs to another source")
    source_relation(profile, root)
    captured = {name: tracked(root, expected_head, name) for name in source_files(profile, root)}
    reader = compat.load_reader(root, expected_head)
    prepared, env = reader.load_inputs(receipt, root, expected_head)
    admit_pair(prepared)
    require(not any(value for name, value in env.items()
                    if re.match(r"TRNM_V[0-9]+_GRAPH_TEST_", name)),
            "A current native profile cannot consume a synthetic graph control")
    require(captured == {name: tracked(root, expected_head, name) for name in captured},
            "Current native profile source changed while loading actual inputs")
    return prepared, env
