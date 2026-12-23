#!/usr/bin/env python3
"""Additive source admission for three V14/V8 profiles over unchanged V49 inputs.

V49 is called through its public parameterized API for retained source and
input checks. No old native gate is executed here and no old module globals,
catalog, receipt, source tree or comparison counts are rewritten.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

if __package__:
    from . import hia_current_profile_v49 as retained
else:
    import hia_current_profile_v49 as retained

ROOT = Path(__file__).resolve().parents[2]
HELPER = "scripts/ci/hia_current_profile_v50.py"
CATALOG = "scripts/ci/hia_current_profiles_v50.json"
RELATIONS = "scripts/ci/hia_current_profile_adapters_v50.json"
WORKFLOW_HELPER = "scripts/ci/hia_current_workflow_v50.py"
WORKFLOW = ".github/workflows/hia-current-profiles-v50.yml"
CONTROL = "scripts/ci/test_hia_current_profiles_v50.py"
BASE_HEAD = "f4a7f19c0fe3eab148d354886053b6a859b33e2b"
BASE_WORKFLOW = ".github/workflows/hia-current-profiles-v42.yml"
BASE_WORKFLOW_IDENTITY = {"bytes": 169455,
    "sha256": "318728287d17c15f55178842b9cecb4ac66f2bdf1ddca4fbccc7dde889b84d39"}
RETAINED_ROUTE_ROSTER_IDENTITY = {'bytes': 4544, 'sha256': '0416cf02e4a326aef21a41f8adc4bbd289d491d613a59a7baa2551ca6da1685b'}
INPUT_SCHEMA = retained.INPUT_SCHEMA
GRAPH_SCHEMA = retained.GRAPH_SCHEMA
COMMON_SOURCES = (HELPER, CATALOG, RELATIONS, WORKFLOW_HELPER, WORKFLOW, CONTROL)
PROFILE_SPECS = {
    "worker-current-v12": {
        "retained_driver": "scripts/ci/run_worker_current_graph_v13.py",
        "current_driver": "scripts/ci/run_worker_current_graph_v14.py",
        "current_schema": "trnm.worker-current-v49-public-ci.v14",
        "family": "worker"},
    "worker-current-v42": {
        "retained_driver": "scripts/ci/run_current_profile_v49_worker_current_v13.py",
        "current_driver": "scripts/ci/run_current_profile_v49_worker_current_v14.py",
        "current_schema": "trnm.hia-current-profile.worker-current-v42.v14",
        "family": "worker"},
    "release-unsigned-current-v6": {
        "retained_driver": "scripts/ci/run_current_profile_v49_release_unsigned_current_v7.py",
        "current_driver": "scripts/ci/hia_release_unsigned_current_v8.py",
        "current_schema": "trnm.release-unsigned-current-graph.v8",
        "family": "release"},
}
FAMILY_FILES = {
    "worker": tuple("hia/platform/worker_ingress_current_graph_v14/" + name for name in (
        "contract.py", "graph.py", "package.py", "qualify.py", "worker.py",
        "checkout.py", "source_bridge.py", "source_roles.py", "source_migration.json",
        "test_names.json", "legacy_payload.json.xz", "README.md")) + (
            "scripts/ci/run_worker_current_graph_v14.py",
            "scripts/ci/run_current_profile_v49_worker_current_v14.py",
            "scripts/ci/test_worker_current_graph_v14.py"),
    "release": tuple("hia/platform/release_unsigned_current_graph_v8/" + name for name in (
        "contract.py", "current.py", "source_policy.json", "README.md")) + (
            "scripts/ci/hia_release_unsigned_current_v8.py",
            "scripts/ci/hia_release_unsigned_legacy_reference_v8.py",
            "scripts/ci/test_hia_release_unsigned_current_v8.py"),
}
JOB_PROFILES = {
    "v50-current-release-unsigned-current-graph-v4": {
        "retained_job": "current-release-unsigned-current-graph-v4",
        "profile": "release-unsigned-current-v6"},
    "v50-complete-worker-current-graph-v10": {
        "retained_job": "complete-worker-current-graph-v10", "profile": "worker-current-v42"},
    "v50-complete-release-unsigned-v2": {
        "retained_job": "complete-release-unsigned-v2", "profile": "release-unsigned-current-v6"},
    "v50-complete-worker-current-v41": {
        "retained_job": "complete-worker-current-v41", "profile": "worker-current-v12"},
    "v50-current-release-unsigned-current-graph-v5": {
        "retained_job": "current-release-unsigned-current-graph-v5",
        "profile": "release-unsigned-current-v6"},
}
require = retained.require
identity = retained.identity
regular = retained.regular


def catalogue(root=ROOT):
    value = json.loads(regular(root, CATALOG)[0])
    relations = json.loads(regular(root, RELATIONS)[0])
    frozen = relations.get("retained_routes") if type(relations) is dict else None
    require(type(frozen) is dict and frozen, "V50 retained source roster is missing")
    require(identity(json.dumps(frozen, sort_keys=True, separators=(",", ":")).encode())
            == RETAINED_ROUTE_ROSTER_IDENTITY, "V50 retained route identities or full roster changed")
    require(type(value) is dict and set(value) == {
                "schema", "baseline_head", "retained_workflow", "profiles", "jobs",
                "current_qualification_claimed", "historical_execution_qualifies_current"}
            and value["schema"] == "trnm.hia-current-profile-source-routing.v50"
            and value["baseline_head"] == BASE_HEAD
            and value["retained_workflow"] == {"path": BASE_WORKFLOW, **BASE_WORKFLOW_IDENTITY}
            and value["current_qualification_claimed"] is False
            and value["historical_execution_qualifies_current"] is False
            and value["jobs"] == JOB_PROFILES
            and type(value["profiles"]) is dict and set(value["profiles"]) == set(PROFILE_SPECS),
            "V50 needs exactly the reviewed three profiles and five separate obligations")
    for profile, expected in PROFILE_SPECS.items():
        spec = value["profiles"][profile]
        require(type(spec) is dict and set(spec) == {
                    "retained_driver", "current_driver", "current_schema", "current_workflow",
                    "require_original_native_profile_and_commands", "extra_source_files"}
                and all(spec[key] == expected[key] for key in (
                    "retained_driver", "current_driver", "current_schema"))
                and spec["current_workflow"] == WORKFLOW
                and spec["require_original_native_profile_and_commands"] is True,
                "A V50 profile changed its driver, schema or retained obligations")
        required = sorted(set(retained.source_files(profile, root))
                          | set(COMMON_SOURCES) | set(frozen)
                          | set(FAMILY_FILES[expected["family"]]))
        require(type(spec["extra_source_files"]) is list
                and spec["extra_source_files"] == required,
                "V50 source coverage omitted, duplicated or added an undeclared source")
    return value


def source_files(profile, root=ROOT):
    require(profile in PROFILE_SPECS, "Unknown V50 profile")
    return tuple(catalogue(root)["profiles"][profile]["extra_source_files"])


def transform(raw, relation):
    """Replay a complete, explicitly reversible UTF-8 source delta."""
    require(type(relation) is dict and set(relation) == {
                "retained_driver", "retained_identity", "current_driver", "current_identity", "edits"}
            and identity(raw) == relation["retained_identity"]
            and type(relation["edits"]) is list and relation["edits"],
            "V50 delta needs the exact retained source and complete edit list")
    text = raw.decode("utf-8")
    for edit in relation["edits"]:
        require(type(edit) is dict and set(edit) == {"old", "new", "occurrences"}
                and type(edit["old"]) is str and edit["old"]
                and type(edit["new"]) is str and edit["new"]
                and type(edit["occurrences"]) is int and edit["occurrences"] == 1
                and edit["old"] != edit["new"] and text.count(edit["old"]) == 1,
                "V50 delta is incomplete, ambiguous or not an exact single edit")
        text = text.replace(edit["old"], edit["new"], 1)
    result = text.encode("utf-8")
    require(identity(result) == relation["current_identity"], "V50 delta did not reproduce current bytes")
    for edit in reversed(relation["edits"]):
        require(text.count(edit["new"]) == 1, "V50 source delta has no unique inverse")
        text = text.replace(edit["new"], edit["old"], 1)
    require(text.encode("utf-8") == raw, "V50 source delta did not restore retained bytes")
    return result


def source_relation(profile, root=ROOT):
    require(profile in PROFILE_SPECS, "Unknown V50 profile")
    catalog = catalogue(root)
    expected = PROFILE_SPECS[profile]
    document = json.loads(regular(root, RELATIONS)[0])
    require(type(document) is dict and set(document) == {
                "schema", "baseline_head", "profiles", "components", "retained_routes",
                "historical_qualification_transferred", "historical_readers_modified"}
            and document["schema"] == "trnm.hia-current-profile-adapter-relations.v50"
            and document["baseline_head"] == BASE_HEAD
            and document["historical_qualification_transferred"] is False
            and document["historical_readers_modified"] is False
            and set(document["profiles"]) == set(PROFILE_SPECS),
            "V50 source relations cannot replace historical authority or omit a profile")
    frozen = document["retained_routes"]
    require(type(frozen) is dict and {retained.HELPER, retained.CATALOG, retained.RELATIONS,
                BASE_WORKFLOW, "scripts/ci/hia_current_workflow_v42.py",
                "scripts/ci/test_worker_current_graph_v13.py",
                "scripts/ci/test_hia_release_unsigned_current_v7.py"} <= set(frozen),
            "V50 must separately retain the original routing and tests")
    for name, pinned in frozen.items():
        require(identity(regular(root, name)[0]) == pinned, "Retained V49 route changed: " + name)
    require(identity(regular(root, BASE_WORKFLOW)[0]) == BASE_WORKFLOW_IDENTITY,
            "The complete retained workflow source changed")
    previous = retained.source_relation(profile, root)
    relation = document["profiles"][profile]
    require(type(relation) is dict and set(relation) == {
                "retained_driver", "retained_identity", "current_driver", "current_identity",
                "edits", "current_schema"}
            and relation["retained_driver"] == previous["current_driver"] == expected["retained_driver"]
            and relation["retained_identity"] == previous["current_identity"]
            and relation["current_driver"] == expected["current_driver"]
            and relation["current_schema"] == expected["current_schema"],
            "V50 must extend the full unchanged V13/V7 driver, not an older projected base")
    delta = {key: item for key, item in relation.items() if key != "current_schema"}
    require(transform(regular(root, relation["retained_driver"])[0], delta)
                == regular(root, relation["current_driver"])[0],
            "The V50 driver differs from its complete declared delta")
    members = set(FAMILY_FILES[expected["family"]])
    all_members = set().union(*(set(names) for names in FAMILY_FILES.values()))
    require(type(document["components"]) is dict
            and set(document["components"]) == all_members,
            "Every V14/V8 implementation and control needs an explicit identity")
    for name in members:
        require(identity(regular(root, name)[0]) == document["components"][name],
                "V50 component differs from its reviewed bytes: " + name)
    require(members | set(COMMON_SOURCES) <= set(catalog["profiles"][profile]["extra_source_files"]),
            "V50 component or its own admission source escaped the interval")
    return relation


def _actual_context(root, expected_head):
    root = Path(root).resolve(strict=True)
    require(root == ROOT and Path(__file__).absolute() == root / HELPER
            and Path(retained.__file__).resolve(strict=True) == root / retained.HELPER
            and type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head),
            "V50 admission belongs to another actual source or invalid commit")
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    head = subprocess.check_output(["/usr/bin/git", "--no-replace-objects", "rev-parse", "HEAD"],
                                   cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)
    require(head == (expected_head + "\n").encode(), "V50 needs the actual checked-out triggering HEAD")
    return root


def capture_sources(profile, root, expected_head):
    """Capture real committed source identities; this makes no execution claim."""
    root = _actual_context(root, expected_head)
    require(profile in PROFILE_SPECS, "Unknown V50 profile")
    control_before = {name: retained.tracked(root, expected_head, name) for name in COMMON_SOURCES}
    names = source_files(profile, root)
    before = {name: retained.tracked(root, expected_head, name) for name in names}
    require(all(before[name] == raw for name, raw in control_before.items()),
            "V50 controls changed while deriving their complete source roster")
    source_relation(profile, root)
    after = {name: retained.tracked(root, expected_head, name) for name in names}
    require(before == after, "V50 source changed during exact source admission")
    _actual_context(root, expected_head)
    return {name: identity(raw) for name, raw in before.items()}


def load_inputs(profile, receipt, root, expected_head):
    """Use the unchanged V49 reader, enclosed by independent V50 source checks."""
    before = capture_sources(profile, root, expected_head)
    prepared, env = retained.load_inputs(profile, receipt, root, expected_head)
    after = capture_sources(profile, root, expected_head)
    require(before == after, "V50 source interval changed while loading genuine V49 inputs")
    return prepared, env
