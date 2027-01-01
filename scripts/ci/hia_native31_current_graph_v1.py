#!/usr/bin/env python3
"""Bind the unchanged native31 execution domain to complete current source.

The complete V65 Oracle reader still performs its real cold public admission,
all current native product readers, exact committed source capture, and full
local Git interval.  This module defines a separate native31 input namespace.
Full per-host receipts remain evidence; the explicitly defined content binding
is used only when independently joining different hosts at the same commit.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import re
import stat
from typing import TYPE_CHECKING

import hia_current_cargo_graph_v65_oracle_complete_v2 as complete
import hia_current_cargo_graph_v48_v64 as historical
# These unchanged modules load the original non-hia-prefixed runtime helpers at
# every entry, before the original complete reader captures its loaded modules.
import run_generation_current_consumers_v48_v64 as _retained_runtime
import join_generation_current_consumers_v48_v64 as _retained_join

if TYPE_CHECKING:
    # Literal imports make the original complete reader's existing static
    # closure include every new entry and original dynamically selected reader.
    import hia_native31_current_inputs_v1
    import hia_native31_current_compat_v1
    import hia_native31_current_scope_v1
    import hia_native31_current_run_v1
    import hia_native31_current_join_v1
    import hia_native31_current_retained_controls_v1
    import hia_native31_current_test_support_v1
    import hia_native31_current_scope_controls_v1
    import hia_native31_current_input_controls_v1
    import hia_native31_current_consumer_controls_v1
    import hia_native31_current_join_controls_v1
    import hia_native31_current_controls_v1
    import hia_native31_current_binding_controls_v1
    import hia.platform.auth_delta_candidate.run_signed_h1
    import hia.platform.generation_bulk_consumer_v37.build_static
    import hia.platform.generation_recovery_digests_v47.build_static
    import hia.platform.generation_recovery_digests_v47.qualify
    import hia.platform.generation_recovery_digests_v47.readback
    import hia.platform.generation_streaming_bulk_fold_v34.qualify_static
    import hia.platform.generation_streaming_dispatch_v40.qualify
    import hia.platform.generation_streaming_payment_v41.qualify
    import hia.platform.generation_streaming_prepare_v32.qualify_state
    import hia.platform.generation_streaming_reobserve_v43.qualify
    import hia.platform.generation_streaming_settlement_v42.qualify
    import hia.platform.generation_streaming_verify_v39.readback
    import hia.platform.generation_witness_constructor_v17.link_readback
    import hia.platform.generation_witness_native_stack_v27.readback
SELF = "scripts/ci/hia_native31_current_graph_v1.py"
SCHEMA = "trnm.native31-complete-current-producer-graph.v1"
METADATA_SCHEMA = "trnm.native31-complete-current-default-metadata.v1"
INPUT_SCHEMA = "trnm.native31-complete-current-exact-inputs.v1"
BINDING_SCHEMA = "trnm.native31-complete-current-cross-host-binding.v1"
COMPLETE_READER = "scripts/ci/hia_current_cargo_graph_v65_oracle_complete_v2.py"
COMPLETE_READER_PIN = {"bytes": 26855, "sha256": "0f862bce70a9506b75882c66ddd1f50ba95fb11767c1b511fa5cb5c729c31e9a"}
NAMESPACE_PYTHON = (
    'scripts/ci/hia_native31_current_graph_v1.py',
    'scripts/ci/hia_native31_current_inputs_v1.py',
    'scripts/ci/hia_native31_current_compat_v1.py',
    'scripts/ci/hia_native31_current_scope_v1.py',
    'scripts/ci/hia_native31_current_run_v1.py',
    'scripts/ci/hia_native31_current_join_v1.py',
    'scripts/ci/hia_native31_current_retained_controls_v1.py',
    'scripts/ci/hia_native31_current_test_support_v1.py',
    'scripts/ci/hia_native31_current_scope_controls_v1.py',
    'scripts/ci/hia_native31_current_input_controls_v1.py',
    'scripts/ci/hia_native31_current_consumer_controls_v1.py',
    'scripts/ci/hia_native31_current_join_controls_v1.py',
    'scripts/ci/hia_native31_current_controls_v1.py',
    'scripts/ci/hia_native31_current_binding_controls_v1.py',
)
NAMESPACE_RESOURCES = (
    ".github/workflows/hia-native31-complete-current-v1.yml",
    "scripts/ci/hia_native31_current_v1/README.md",
)
NAMESPACE_SOURCES = (*NAMESPACE_PYTHON, *NAMESPACE_RESOURCES)
RUNTIME_SOURCE_PINS = {
    "scripts/ci/run_generation_current_consumers_v48_v64.py": {
        "bytes": 68996, "sha256": "f5ff94c30a1e7d04310cc554b09d85330bf3002e7cfa23628af36fb0163ee53d"},
    "scripts/ci/join_generation_current_consumers_v48_v64.py": {
        "bytes": 49191, "sha256": "974ea4739d0cabdd93abab43e271bda951c0564574fcf2e702532a513e7bd0a7"},
    "scripts/ci/run_generation_streaming_prepare_v32.py": {
        "bytes": 61524, "sha256": "b71fac45e94ebd53398f3b40db9689a41bd65946995a802cd3b2afbc0136c935"},
}
DYNAMIC_READER_SOURCES = (
    'hia/platform/auth_delta_candidate/run_signed_h1.py',
    'hia/platform/generation_bulk_consumer_v37/build_static.py',
    'hia/platform/generation_recovery_digests_v47/build_static.py',
    'hia/platform/generation_recovery_digests_v47/qualify.py',
    'hia/platform/generation_recovery_digests_v47/readback.py',
    'hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py',
    'hia/platform/generation_streaming_dispatch_v40/qualify.py',
    'hia/platform/generation_streaming_payment_v41/qualify.py',
    'hia/platform/generation_streaming_prepare_v32/qualify_state.py',
    'hia/platform/generation_streaming_reobserve_v43/qualify.py',
    'hia/platform/generation_streaming_settlement_v42/qualify.py',
    'hia/platform/generation_streaming_verify_v39/readback.py',
    'hia/platform/generation_witness_constructor_v17/link_readback.py',
    'hia/platform/generation_witness_native_stack_v27/readback.py',
)

BASE_COMMIT = historical.BASE_COMMIT
WORKSPACE, LOCK = historical.WORKSPACE, historical.LOCK
NODE, M12, BOUNDARY = historical.NODE, historical.M12, historical.BOUNDARY
PACKAGE, BULK = historical.PACKAGE, historical.BULK
WORKER_FEATURE, ORACLE_FEATURE = historical.WORKER_FEATURE, historical.ORACLE_FEATURE
FEATURE, DISPATCH, PAYMENT = historical.FEATURE, historical.DISPATCH, historical.PAYMENT
FEATURE_DELTAS = historical.FEATURE_DELTAS
retained_v39_authority = historical.retained_v39_authority
retained_v40_authority = historical.retained_v40_authority
retained_v41_authority = historical.retained_v41_authority
require_unique_metadata_entries = historical.require_unique_metadata_entries
observed = historical.observed
identity, canonical = complete.identity, complete.canonical

COMPLETE_FIELDS = frozenset((
    "schema", "producer_head", "producer_tree", "source_maps", "source_modes",
    "production_source_count", "implementation_source_paths", "complete_source_count",
    "complete_source_capture", "retained_projection_source_count",
    "retained_projection_is_current_source", "complete_current_git",
    "complete_current_git_entries", "historical_source_binding",
    "original_public_v65_admission", "current_source_transformations", "current_native_readers",
    "relation", "current_graph_identities", "explicit_oracle_graph_identities",
    "current_graph_summaries", "actual_current_metadata_required",
    "historical_native_qualifies_current", "metadata_execution_qualified",
    "native_execution_qualified", "production_activation",
))
GRAPH_FIELDS = frozenset((
    "schema", "producer_head", "producer_tree", "workspace_members", "registry_packages",
    "baseline_commit", "baseline_document_identities_sha256", "current_graph_summaries",
    "complete_current_admission", "namespace_sources", "namespace_git_entries",
    "cross_host_binding", "historical_execution_qualifies_current",
    "native_execution_qualified", "production_activation",
))
PUBLIC_FIELDS = frozenset((
    "public_head", "public_tree", "original_reader", "original_binding",
    "complete_public_git", "public_current_source_count",
    "complete_original_cold_admission_performed", "historical_native_qualifies_current",
    "metadata_execution_qualified", "native_execution_qualified", "production_activation",
))
GIT_FIELDS = frozenset(("head", "tree", "streams", "index", "index_bytes"))
GIT_STREAMS = frozenset(("head", "tree", "stage", "flags", "refs", "symbolic_head"))
FALSE_FIELDS = ("historical_native_qualifies_current", "metadata_execution_qualified",
                "native_execution_qualified", "production_activation")


def require(condition, message):
    if not condition:
        raise ValueError("Current V48 Cargo graph: complete native31: " + message)


def exact(actual, expected, message):
    require(canonical(actual) == canonical(expected), message)


def digest(value, size=64):
    require(type(value) is str and re.fullmatch("[0-9a-f]{" + str(size) + "}", value),
            "noncanonical digest")
    return value


def pin(value, *, source=False):
    fields = {"bytes", "sha256", "git_blob"} if source else {"bytes", "sha256"}
    require(type(value) is dict and set(value) == fields
            and type(value["bytes"]) is int and value["bytes"] >= 0,
            "complete exact identity fields required")
    digest(value["sha256"])
    if source:
        digest(value["git_blob"], 40)
    return copy.deepcopy(value)


def relative(name):
    require(type(name) is str and name and "\\" not in name and "\0" not in name
            and not name.startswith("/") and all(part not in ("", ".", "..")
                                                 for part in name.split("/")),
            "noncanonical source name")
    return name


def physical_row(row, *, source=False, path=False):
    fields = {"bytes", "sha256", "physical"}
    if source:
        fields.add("identity")
    if path:
        fields.add("path")
    require(type(row) is dict and set(row) == fields,
            "complete physical row fields differ")
    pin({key: row[key] for key in ("bytes", "sha256")})
    values = row["physical"]
    require(type(values) in (list, tuple) and len(values) == 9
            and all(type(value) is int and value >= 0 for value in values)
            and stat.S_ISREG(values[2]) and values[3] == 1 and values[4] == row["bytes"],
            "complete nine-field regular-file identity differs")
    mode = stat.S_IMODE(values[2])
    if source:
        require(mode in (0o644, 0o755), "source has an unadmitted full mode")
    if source:
        pin(row["identity"], source=True)
        require({key: row["identity"][key] for key in ("bytes", "sha256")}
                == {key: row[key] for key in ("bytes", "sha256")},
                "physical and source identities disagree")
    if path:
        p = row["path"]
        require(type(p) is str and p.startswith("/") and "\0" not in p
                and ".." not in Path(p).parts and str(Path(p)) == p,
                "recorded local index path is not canonical")
    return mode


def local_git(value, head, tree):
    """Validate the entire local record without equating different hosts' inodes."""
    require(type(value) is dict and set(value) == GIT_FIELDS
            and value["head"] == head and value["tree"] == tree
            and type(value["streams"]) is dict and set(value["streams"]) == GIT_STREAMS,
            "complete local Git record differs")
    digest(head, 40); digest(tree, 40)
    for row in value["streams"].values():
        pin(row)
    physical_row(value["index"], path=True)
    pin(value["index_bytes"])
    require(value["index_bytes"] == {key: value["index"][key] for key in ("bytes", "sha256")},
            "index content and physical observation disagree")
    require(value["streams"]["head"] == identity((head + "\n").encode())
            and value["streams"]["tree"] == identity((tree + "\n").encode()),
            "actual Git head/tree streams disagree")
    return {"head": head, "tree": tree}


def source_domain(rows, entries):
    """Keep every byte identity, Git blob and full mode from a complete capture."""
    require(type(rows) is dict and rows and type(entries) is dict and set(rows) == set(entries),
            "complete source and committed-entry rosters differ")
    result = {}
    for name, row in rows.items():
        relative(name)
        mode = physical_row(row, source=True)
        expected = ["100" + format(mode, "03o"), "blob", row["identity"]["git_blob"]]
        require(type(entries[name]) in (list, tuple) and list(entries[name]) == expected,
                "complete source is not the recorded committed blob/mode: " + name)
        result[name] = {**copy.deepcopy(row["identity"]), "mode": mode}
    return result


def finite_static_domain(value, current_sources):
    """Bind all 35 nested observations to this host before forming portable rows."""
    transformations = value["current_source_transformations"]
    require(type(transformations) is dict and set(transformations) == {
        "worker_route", "registry", "builders", "finite_static_epoch",
        "retained_route_projection_is_current_source"}
        and transformations["retained_route_projection_is_current_source"] is False,
        "complete current finite transformation fields differ")
    rows = transformations["finite_static_epoch"]
    declared = complete.complete.STATIC_FILES
    require(type(rows) is dict and len(declared) == 35 and set(rows) == set(declared),
            "complete finite static source roster differs")
    result = {}
    for name, row in rows.items():
        relative(name)
        physical_row(row)
        require(name in current_sources, "finite static source escaped complete capture: " + name)
        captured = value["complete_source_capture"][name]
        exact(row, {key: captured[key] for key in ("bytes", "sha256", "physical")},
              "finite static observation differs from this host's complete source capture: " + name)
        exact(current_sources[name], declared[name]["after"],
              "finite static bytes, Git blob or full mode differ: " + name)
        result[name] = copy.deepcopy(current_sources[name])
    return result


def complete_content_binding(value):
    """Explicit cross-host comparison; the complete unmodified receipt is retained."""
    require(type(value) is dict and set(value) == COMPLETE_FIELDS
            and value["schema"] == complete.SCHEMA,
            "another or incomplete original current source receipt")
    require(all(value[name] is False for name in FALSE_FIELDS)
            and value["retained_projection_is_current_source"] is False
            and value["retained_projection_source_count"] == 872
            and type(value["retained_projection_source_count"]) is int
            and value["actual_current_metadata_required"] is True,
            "source admission cannot promote historical, metadata or native qualification")
    current_sources = source_domain(value["complete_source_capture"], value["complete_current_git_entries"])
    require(type(value["complete_source_count"]) is int
            and value["complete_source_count"] == len(current_sources),
            "complete current source denominator differs")
    maps, modes = value["source_maps"], value["source_modes"]
    require(type(maps) is dict and maps and type(modes) is dict,
            "complete production maps or modes are absent")
    flat = {}
    for group, rows in maps.items():
        require(type(group) is str and type(rows) is dict, "invalid production group")
        for name, row in rows.items():
            relative(name); pin(row, source=True)
            require(name not in flat or flat[name] == row, "overlapping production identities differ")
            flat[name] = row
    require(set(flat) == set(modes) and type(value["production_source_count"]) is int
            and value["production_source_count"] == len(flat), "production source denominator differs")
    for name, row in flat.items():
        require(name in current_sources and type(modes[name]) is int
                and current_sources[name] == {**row, "mode": modes[name]},
                "production source escaped the complete current capture: " + name)
    public = value["original_public_v65_admission"]
    require(type(public) is dict and set(public) == PUBLIC_FIELDS
            and public["public_head"] == complete.relation.PUBLIC_HEAD
            and public["public_tree"] == complete.relation.PUBLIC_TREE
            and public["original_reader"] == COMPLETE_PUBLIC_READER_PIN
            and public["public_current_source_count"] == 841
            and type(public["public_current_source_count"]) is int
            and public["complete_original_cold_admission_performed"] is True
            and all(public[name] is False for name in FALSE_FIELDS),
            "real complete public admission is absent or changed")
    pin(public["original_binding"])
    public_git = local_git(public["complete_public_git"], public["public_head"], public["public_tree"])
    current_git = local_git(value["complete_current_git"], value["producer_head"], value["producer_tree"])
    static_sources = finite_static_domain(value, current_sources)
    result = copy.deepcopy(value)
    result["complete_source_capture"] = current_sources
    result["current_source_transformations"]["finite_static_epoch"] = static_sources
    result["complete_current_git"] = current_git
    result["complete_current_git_entries"] = {name: list(row) for name, row in value["complete_current_git_entries"].items()}
    # original_binding hashes the original public file's host-specific physical
    # rows.  Its exact raw identity stays in every host receipt and is checked
    # within that host's full interval; it is not a cross-host content digest.
    result["original_public_v65_admission"] = {
        key: copy.deepcopy(item) for key, item in public.items()
        if key not in ("original_binding", "complete_public_git")}
    result["original_public_v65_admission"]["complete_public_git"] = public_git
    return result


COMPLETE_PUBLIC_READER_PIN = {"bytes": 37942, "sha256": "9aab3d7ef720cc6e488b8894b6a2bf76de3c7ee0eaa659ffd3cc181e127b0526"}


def checked_namespace(root, head):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(complete.__file__).resolve(strict=True) == root / COMPLETE_READER
            and identity(complete.read(root / COMPLETE_READER)[0]) == COMPLETE_READER_PIN,
            "new or original complete graph reader has a foreign origin or bytes")
    modules = (_retained_runtime, _retained_join, _retained_runtime.shared)
    for name, module in zip(RUNTIME_SOURCE_PINS, modules):
        require(Path(module.__file__).resolve(strict=True) == root / name
                and identity(complete.read(root / name)[0]) == RUNTIME_SOURCE_PINS[name],
                "unchanged original runtime helper origin or bytes differ")
    names = set(NAMESPACE_SOURCES)
    require(len(names) == len(NAMESPACE_SOURCES) and SELF in names,
            "new namespace source roster is not explicit and unique")
    captured = complete.capture_sources(root, names)
    entries = complete.bind_sources(root, head, captured)
    require(all(stat.S_IMODE(row["physical"][2]) == 0o644 for row in captured.values()),
            "new namespace source full mode differs")
    return captured, entries


def old_documents(root):
    # This remains the real unchanged authority.  It is used only for the
    # original baseline and original negative document semantics.
    document = historical._reviewed_document(root)
    return document, document["source_maps"]["old"]["documents"]


def admit(root, expected_head=None):
    root = Path(root).resolve(strict=True)
    if expected_head is None:
        expected_head = complete.git(root, "rev-parse", "HEAD").decode().strip()
    before_git = complete.git_snapshot(root, expected_head)
    before, entries = checked_namespace(root, expected_head)
    current = complete.admit(root, expected_head)
    content = complete_content_binding(current)
    required_python = set(NAMESPACE_PYTHON) | set(RUNTIME_SOURCE_PINS) | set(DYNAMIC_READER_SOURCES)
    require(required_python <= set(current["complete_source_capture"]),
            "new entry or original runtime reader escaped the original complete Python closure")
    for name in NAMESPACE_PYTHON:
        exact(before[name], current["complete_source_capture"][name],
              "namespace and complete current physical observations differ")
    _, baseline = old_documents(root)
    summaries = current["current_graph_summaries"]
    normal = summaries["workspace_default"]
    require((normal["workspace_members"], normal["packages"], normal["active_registry_packages"],
             normal["local_targets"]) == (30, 187, 157, 481)
            and summaries["workspace_all"]["active_registry_packages"] == 162,
            "complete current normalized graph denominators differ")
    after, after_entries = checked_namespace(root, expected_head)
    exact(after, before, "new namespace full physical interval changed")
    exact(after_entries, entries, "new namespace committed source interval changed")
    exact(complete.git_snapshot(root, expected_head), before_git, "new namespace complete local Git interval changed")
    binding = {"schema": BINDING_SCHEMA, "current": content,
               "namespace_sources": source_domain(before, entries)}
    return {
        "schema": SCHEMA, "producer_head": expected_head, "producer_tree": before_git["tree"],
        "workspace_members": 30, "registry_packages": 162,
        "baseline_commit": BASE_COMMIT,
        "baseline_document_identities_sha256": hashlib.sha256(canonical(baseline)).hexdigest(),
        "current_graph_summaries": copy.deepcopy(summaries),
        "complete_current_admission": current, "namespace_sources": before,
        "namespace_git_entries": entries, "cross_host_binding": binding,
        "historical_execution_qualifies_current": False,
        "native_execution_qualified": False, "production_activation": False,
    }


def graph_binding(graph):
    require(type(graph) is dict and set(graph) == GRAPH_FIELDS and graph["schema"] == SCHEMA,
            "another producer graph or incomplete current native31 graph")
    require(type(graph["workspace_members"]) is int and graph["workspace_members"] == 30
            and type(graph["registry_packages"]) is int and graph["registry_packages"] == 162
            and graph["baseline_commit"] == BASE_COMMIT
            and all(graph[name] is False for name in
                    ("historical_execution_qualifies_current", "native_execution_qualified", "production_activation")),
            "current graph scope or qualification flags differ")
    digest(graph["baseline_document_identities_sha256"])
    current = graph["complete_current_admission"]
    domain = complete_content_binding(current)
    require(graph["producer_head"] == current["producer_head"]
            and graph["producer_tree"] == current["producer_tree"]
            and graph["current_graph_summaries"] == current["current_graph_summaries"],
            "current native31 header and complete original receipt disagree")
    namespace = source_domain(graph["namespace_sources"], graph["namespace_git_entries"])
    require(set(namespace) == set(NAMESPACE_SOURCES), "new namespace source roster differs")
    required_python = set(NAMESPACE_PYTHON) | set(RUNTIME_SOURCE_PINS) | set(DYNAMIC_READER_SOURCES)
    require(required_python <= set(current["complete_source_capture"]),
            "entry or runtime source is missing from the complete original closure")
    for name in NAMESPACE_PYTHON:
        exact(graph["namespace_sources"][name], current["complete_source_capture"][name],
              "namespace source and complete original physical observations disagree")
    for name, expected in RUNTIME_SOURCE_PINS.items():
        row = current["complete_source_capture"][name]
        exact({key: row[key] for key in ("bytes", "sha256")}, expected,
              "original frozen runtime bytes differ in complete capture")
    expected = {"schema": BINDING_SCHEMA, "current": domain, "namespace_sources": namespace}
    exact(graph["cross_host_binding"], expected, "cross-host binding is not derived from the complete raw receipts")
    return expected


def require_same_content(left, right):
    exact(graph_binding(left), graph_binding(right), "current hosts have different complete committed source domains")


def read_regular(root, name):
    relative(name)
    return complete.read(Path(root) / name)[0]


def validate_normalized_default(root, graph, metadata, workspace, cargo_home):
    """Independently normalize recorded actual metadata without rewriting roots."""
    root = Path(root).resolve(strict=True)
    workspace, cargo_home = Path(workspace), Path(cargo_home)
    require(workspace.is_absolute() and cargo_home.is_absolute()
            and ".." not in workspace.parts and ".." not in cargo_home.parts,
            "recorded metadata roots are not canonical absolute paths")
    binding = graph_binding(graph)
    legacy = complete.backends(root)
    require_unique_metadata_entries(metadata)
    doc = complete.relation.load_relation(complete.read(root / complete.relation.RELATION)[0])
    _, _, _, expected, explicit = complete.original_graphs(root)
    complete.relation.validate_expected_graph_identities(doc, expected, explicit)
    normalized = legacy.observed.core.v49.normalize(metadata, workspace, cargo_home)
    normal_pin = complete.relation.compare_normalized(normalized, expected, "workspace_default")
    # Retain both real complete source/cold-authority replays.  The portable
    # binding is not sufficient admission; graph itself is this host's capture.
    exact(graph, admit(root, graph["producer_head"]), "metadata belongs to another complete local source capture")
    exact(graph, admit(root, graph["producer_head"]), "complete local source and original authority interval changed")
    summary = legacy.observed.summary(normalized)
    exact(summary, graph["current_graph_summaries"]["workspace_default"], "complete default summary differs")
    return {
        "schema": METADATA_SCHEMA, "workspace_root": str(workspace), "cargo_home": str(cargo_home),
        "producer_head": graph["producer_head"], "complete_source_binding": identity(canonical(binding)),
        "packages": summary["packages"], "workspace_members": summary["workspace_members"],
        "active_registry_packages": summary["active_registry_packages"], "local_targets": summary["local_targets"],
        "normalized_graph": normal_pin, "local_resolved_features": summary["local_resolved_features"],
        "native_feature_default_enabled": False, "complete_thirty_six_qualified": False,
        "historical_execution_qualifies_current": False, "native_execution_qualified": False,
    }


def validate_metadata(root, graph, metadata, cargo_home):
    return validate_normalized_default(root, graph, metadata, Path(root).resolve(strict=True) / "trillionnium", cargo_home)


def validate_documents(baseline, candidate, root=None):
    root = Path(__file__).resolve().parents[2] if root is None else Path(root).resolve(strict=True)
    old_doc, old = old_documents(root)
    require(type(baseline) is dict and set(baseline) == set(old)
            and {name: complete.source_identity(raw) for name, raw in baseline.items()} == old,
            "genuine V62 manifest/lock roster differs")
    doc = complete.relation.load_relation(complete.read(root / complete.relation.RELATION)[0])
    public, _, oracle_doc, expected, explicit = complete.original_graphs(root)
    maps, _ = complete.relation.validate_source_maps(doc, public, oracle_doc)
    complete.relation.validate_expected_graph_identities(doc, expected, explicit)
    current = maps["documents"]
    require(type(candidate) is dict and set(candidate) == set(current), "manifest was added or removed")
    require({name: complete.source_identity(raw) for name, raw in candidate.items()} == current,
            "reviewed current manifest/lock bytes changed")
    # The old strict three-manifest transition receives its genuine old bytes,
    # never current bytes projected to masquerade as that old source epoch.
    public_root = complete.public_root(root)
    old_current_pins = old_doc["source_maps"]["current"]["documents"]
    old_current = {name: read_regular(public_root, name) for name in old_current_pins}
    require({name: complete.source_identity(body) for name, body in old_current.items()} == old_current_pins,
            "genuine retained current document bytes differ")
    retained_transition = observed.manifest_transition(baseline, old_current)
    exact(retained_transition, old_doc["manifest_transition"], "original retained manifest transition differs")
    changes = {name: {"retained": old_current_pins[name], "current": current[name]}
               for name in current if current[name] != old_current_pins[name]}
    verified_old, _ = observed.authority(root)
    exact(verified_old, old_doc, "complete original document authority interval changed")
    current_admission = admit(root)
    exact(current_admission["complete_current_admission"]["source_maps"]["documents"], current,
          "current complete document source admission differs")
    return {"workspace_members": 30, "registry_packages": 162,
            "retained_feature_declarations": retained_transition,
            "retained_transition_qualifies_current": False,
            "current_document_changes_from_retained": changes,
            "retained_generation_feature_definitions_unchanged": True,
            "complete_current_document_identities": copy.deepcopy(current),
            "runtime_equivalence_claimed": False,
            "baseline_document_identities_sha256": hashlib.sha256(canonical(old)).hexdigest()}
