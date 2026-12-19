"""Separate current Cargo admission around unchanged native Worker obligations."""
from pathlib import Path
import sys

from hia.platform.worker_ingress_graph_v10 import contract as legacy
from hia.platform.worker_ingress_consumer_v9 import transform
from . import graph as cargo_graph
from . import relations

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_current_graph_v42/"
OWN_FILES = tuple(OWN + name for name in
                  ("__init__.py", "contract.py", "graph.py", "relations.py", "package.py",
                   "worker.py", "qualify.py", "README.md")) + (
                       "scripts/ci/test_hia_worker_current_graph_v42.py",)
SCHEMA = "trnm.worker-current-v42-graph-source-pair-qualification.v42"
PACKAGE_SCHEMA = "trnm.worker-current-v42-graph-package.v42"
DONOR, SHARED = legacy.DONOR, legacy.SHARED
original, retained, graph = legacy.original, legacy.retained, legacy.graph
require, identity, read, read_source, save = (
    legacy.require, legacy.identity, legacy.read, legacy.read_source, legacy.save)
COUNTS, SUITES, ROLES = legacy.COUNTS, legacy.SUITES, legacy.ROLES
DEADLINES, RUST_NEEDED = legacy.DEADLINES, legacy.RUST_NEEDED
native_roster, additions = legacy.native_roster, legacy.additions
donor_snapshot, frozen_inputs = legacy.donor_snapshot, legacy.frozen_inputs
graph_relation, graph_core = legacy.graph_relation, legacy.graph_core
core_source_names = legacy.core_source_names
inspect_donor_consumer, exact_tools = legacy.inspect_donor_consumer, legacy.exact_tools


def capture(root, role):
    root = Path(root).resolve(strict=True)
    require(ROOT == legacy.ROOT and Path(relations.__file__).resolve(strict=True)
            == ROOT / OWN / "relations.py", "Current Worker modules belong to another source")
    result = legacy.capture(root, role)
    relations.verify_sources(root)
    names = (*OWN_FILES, *cargo_graph.AUTHORITY_FILES)
    require(all(name in result["sources"] for name in names),
            "Complete current Worker admission is not committed")
    result["retained_v10_qualifier_sources"] = result["qualifier_sources"]
    result["qualifier_sources"] = {name: result["sources"][name] for name in names}
    return result


def reference_admission(root, donor):
    root = Path(root).resolve(strict=True)
    result = legacy.reference_admission(root, donor)
    actual = capture(root, "reference")
    require(all(actual[key] == result["current_snapshot"][key]
                for key in ("context", "sources", "git_bindings")),
            "Current Cargo admission changed the actual source snapshot")
    result["current_snapshot"] = actual
    result["schema"] = SCHEMA
    result["current_v42_producer_graph"] = cargo_graph.admit_reference(root, module_root=ROOT)
    return result


def package_sources(admission, core):
    sources = legacy.package_sources(admission, core)
    snapshot = admission["current_snapshot"]
    names = set(sources) | set(OWN_FILES) | set(cargo_graph.AUTHORITY_FILES) | set(
        admission["current_v42_producer_graph"]["producer_manifests"])
    require(435 <= len(names) <= 8192 and all(name in snapshot["sources"] for name in names),
            "Complete current Worker input roster is not committed or exceeds the ABI")
    for name in names:
        graph.canonical(name)
    require(names & set(transform.preview(ROOT)) == set(transform.ORIGINALS),
            "Current admission changed the seven-original source overlap")
    return {name: snapshot["sources"][name] for name in sorted(names)}


def effective_admission(root, role, donor):
    require(role in COUNTS, "Unknown current Worker phase role")
    if role == "candidate":
        return candidate_admission(root, donor)
    result = reference_admission(root, donor)
    return {key: value for key, value in result.items()
            if key not in ("current_snapshot", "donor_snapshot")}


def current_metadata(root, role, admission, metadata, cargo, env, commands):
    return cargo_graph.begin(root, role, admission, metadata, cargo, env, commands,
                             sys.modules[__name__])


def close_metadata(root, role, report):
    return cargo_graph.close(root, role, report, sys.modules[__name__])


def compare(reference, candidate, added):
    for role, phase in (("reference", reference), ("candidate", candidate)):
        report = phase.get("current_v42_metadata")
        require(type(report) is dict and report.get("schema") == cargo_graph.SCHEMA
                and report.get("role") == role and report.get("through_end_verified") is True
                and type(report.get("workspace_members")) is int and report["workspace_members"] == 29
                and cargo_graph.same_json(report.get("actual_phase_context"), phase.get("actual_context"))
                and report.get("candidate_metadata_relabelled_as_default") is False,
                "The actual current Worker metadata/source interval did not close")
        require((report["selected_comparison"] is None) == (role == "reference"),
                "Actual default and selected Worker roles are mixed")
    observed = legacy.compare(reference, candidate, added)
    observed["current_v42_metadata_intervals_verified"] = True
    return observed


def candidate_admission(root, donor):
    root, donor = Path(root).resolve(strict=True), Path(donor).resolve(strict=True)
    current, historical = capture(root, "candidate"), donor_snapshot(donor)
    frozen = original.reference_admission(donor)
    name = transform.ARTIFACT_ROOT + "manifest.json"
    data = graph.read(root / name)
    require(data["schema"] == PACKAGE_SCHEMA and data["profile"] == transform.PROFILE_VALUE
            and data["feature"] == transform.FEATURE,
            "The current-graph candidate package identity differs")
    require(data["producer"]["head"]
            == original.snapshot.git(root, "show", "-s", "--format=%P", "HEAD").decode().strip(),
            "Candidate is not a genuine direct child of its package producer")
    require(data["donor"] == historical["context"]
            and data["frozen_private_admission"] == frozen
            and data["original_private_binding_replaced"] is False,
            "Candidate changed the frozen donor source admission")
    require(len(data["candidate_sources"]) == transform.SOURCE_COUNT
            and set(data["overwritten_reference_sources"]) == set(transform.ORIGINALS)
            and set(data["archives"]) == set(data["scripts"]) == set(ROLES),
            "Candidate source/artifact roster changed")
    selected = {key: read(root, key) for key in data["candidate_sources"]}
    restored = transform.inverse(selected, root)
    require(set(restored) == set(transform.ORIGINALS) and len(restored) == 7,
            "The unchanged transform did not recover exactly seven originals")
    for key, raw in restored.items():
        require(identity(raw) == data["sources"][key]
                == data["overwritten_reference_sources"][key]
                == historical["sources"][key], "Candidate inverse differs: " + key)
    effective = {**data["sources"], **data["candidate_sources"]}
    for key, wanted in effective.items():
        graph.canonical(key)
        require(current["sources"].get(key) == wanted and identity(read(root, key)) == wanted,
                "An actual candidate source drifted: " + key)
    inputs = frozen_inputs(root, donor, current, historical, restored=restored)
    require(inputs["historical_sources"] == data["historical_sources"]
            and inputs["donor_source_catalogue"] == data["donor_source_catalogue"],
            "The separately retained historical input map or actual getter changed")
    relation = graph_relation(root, donor, current, historical)
    require(relation == data["graph_relation"], "The actual candidate graph relation differs")
    expected_names = (set(inputs["actual_sources"]) | set(legacy.OWN_FILES) | set(OWN_FILES)
                      | {SHARED} | set(core_source_names(data["graph_core"]))
                      | set(cargo_graph.AUTHORITY_FILES)
                      | set(data["current_v42_producer_graph"]["producer_manifests"]))
    require(set(data["sources"]) == expected_names,
            "Candidate changed the complete selected input roster")
    for entry in data["graph_core"]["entries"].values():
        for key, wanted in entry["inputs"].items():
            require(current["sources"].get(key) == wanted and data["sources"].get(key) == wanted,
                    "Candidate changed an original-parser input")
    producer = Path(data["producer"]["root"]).resolve(strict=True)
    cargo_graph.require_producer(producer, data["producer"])
    admitted = cargo_graph.admit_reference(producer, module_root=ROOT)
    require(cargo_graph.same_json(admitted, data["current_v42_producer_graph"]),
            "Candidate package changed its actual V42 producer graph")
    cargo_graph.document_pair(producer, root, admitted,
                              transform.preview(producer)[cargo_graph.MANIFEST])
    roster = native_roster(data["native"])
    return {"schema": SCHEMA, "role": "candidate", "actual_context": current["context"],
            "current_v42_producer": data["producer"], "current_v42_producer_graph": admitted,
            "donor_context": historical["context"], "sources": effective,
            "source_count": len(effective), "graph_relation": relation,
            "manifest": identity(read(root, name)), "native_roster": roster,
            "artifacts": {key: identity(read(root, key)) for key in transform.ARTIFACT_NAMES},
            "recovered_original_count": len(restored), "complete_inverse_verified": True,
            "original_private_manifest_unchanged": True,
            "graph_core_admission_owned_by_outer_gate": True,
            "current_bytes_are_inverse_projection": False}
