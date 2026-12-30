"""Bind the complete child-list caller to the current Profile native groups.

Native production executes the frozen genuine C1 producers. The new source
relation additionally binds the actual committed child-list caller and its
finite migration registry; it does not edit the preceding source contracts.
"""
from __future__ import annotations
import argparse
import copy
import json
import os
from pathlib import Path
import platform
import sys
import traceback

from hia.platform.executor_profile_source_v1 import publish as core
from hia.platform.worker_proc_children_consumer_v1 import publish as children
from hia.platform.worker_bounded_read_consumer_v1 import publish as bounded
from hia.platform.worker_proc_children_aarch64_main_v1 import publish as arm_child
from hia.platform.worker_task_directory_aarch64_main_v1 import publish as task_directory_arm
from hia.platform.worker_task_directory_main_v1 import publish as task_directory
from hia.platform.worker_task_directory_main_v1 import coexist as task_directory_coexist
from . import source_history as history

ROOT = core.ROOT
PREFIX = "hia/platform/worker_followup_main_profile_source_v1/"
SELF = PREFIX + "publish.py"
OWN = (SELF, PREFIX + "README.md", "hia/tests/test_worker_followup_main_profile_source.py",
       "hia/tests/test_worker_followup_main_publications.py")
EPOCH_SOURCES = (*core.EPOCH_SOURCES, *OWN, PREFIX + "__init__.py",
                 PREFIX + "arm.py", PREFIX + "node.py",
                 PREFIX + "subreaper.py", PREFIX + "qualify_subreaper.py")
SCHEMA = "trnm.worker-followup-main-profile-native-source-envelope.v1"
SCOPE = {**core.SCOPE, "complete_child_list_source_closure_bound": True,
         "complete_merged_caller_source_closure_bound": True,
         "complete_subreaper_source_closure_bound": True,
         "complete_four_followup_source_composition_bound": True,
         "complete_current_bounded_read_publication_bound": True,
         "complete_current_aarch64_child_publication_bound": True,
         "subreaper_runtime_execution_claimed": False,
         "proc_children_arm_implementation_qualified": False}
BASELINE_MODULES, BASELINE_COUNTS = core.BASELINE_MODULES, core.BASELINE_COUNTS
MAX_FILE_BYTES = core.MAX_FILE_BYTES
legacy, proc = core.legacy, core.proc
need, identity, encoded, exact_json = history.need, history.identity, history.encoded, history.exact_json
MAIN_PUBLICATION_OUTPUTS = {'aarch64_child': ('trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_aarch64_combined_direct.hex'), 'task_directory_arm': ('trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_aarch64_current_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_child_aarch64_current_binding.rs'), 'task_directory': ('trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_task_directory_binding.rs'), 'children': ('trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest')}
MAIN_PUBLICATION_READERS = {'aarch64_child': 'hia/platform/worker_proc_children_aarch64_main_v1/publish.py', 'task_directory_arm': 'hia/platform/worker_task_directory_aarch64_main_v1/publish.py', 'task_directory': 'hia/platform/worker_task_directory_main_v1/publish.py', 'children': 'hia/platform/worker_task_directory_main_v1/coexist.py'}
LOADED = Path(__file__).read_bytes()

relative = core.relative
file_state = core.file_state
read = core.read
pin_shape = core.pin_shape
portable = core.portable
identities = core.identities
capture = core.capture
unchanged = core.unchanged
canonical_json = core.canonical_json
same_value = core.same_value
put = core.put
def fresh(output, root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    roots = history.independent_roots(root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    target = Path(output)
    need(target.is_absolute() and target.resolve(strict=False) == target
         and all(not target.is_relative_to(source) and not source.is_relative_to(target)
                 for source in roots.values()), "fresh output must be outside all eleven source roots")
    return core.fresh(target, roots["current"], roots["baseline"])

BRANCH_KEYS = ("bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root")


def context_arguments(root, head, baseline_root, source_parent_root, incoming_root,
                      publication_parent_root, subreaper_root, *, bounded_root,
                      arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    roots = history.independent_roots(
        root, baseline_root, source_parent_root, incoming_root, publication_parent_root,
        subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root,
        subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    need(type(head) is str and len(head) == 40 and all(c in "0123456789abcdef" for c in head),
         "literal current committed HEAD required")
    return (roots["current"], head, *(roots[k] for k in history.HISTORICAL_ORDER),
            *(roots[k] for k in history.ROLE_ORDER))


def context_keywords(context):
    need(type(context) is tuple and len(context) == 12,
         "current head and eleven explicit source roots required")
    need(type(context[1]) is str and len(context[1]) == 40
         and all(c in "0123456789abcdef" for c in context[1]),
         "literal context HEAD required")
    paths = (context[0], *context[2:])
    need(all(isinstance(p, Path) and p.is_absolute() for p in paths)
         and len(set(paths)) == 11
         and all(not a.is_relative_to(b) and not b.is_relative_to(a)
                 for i, a in enumerate(paths) for b in paths[i + 1:]),
         "complete independent canonical root context required")
    return dict(zip(BRANCH_KEYS, context[7:]))


def context_call(function, context, *args, **kwargs):
    selected = context_keywords(context)
    need(not set(selected).intersection(kwargs), "branch roots cannot be overridden")
    return function(*context[:7], *args, **selected, **kwargs)


def context_output(output, context):
    return fresh(output, context[0], *context[2:7], **context_keywords(context))


def record_contract(record):
    need(type(record) is dict and set(record) == {"view", "actual_source_contract_observation"},
         "complete current and historical source observation required")
    view, actual = record["view"], record["actual_source_contract_observation"]
    need(type(view) is dict and set(view) == {
        "schema", "source_contract", "historical_root", "file_projection_performed"}
        and view["schema"] == history.VIEW_SCHEMA
        and view["file_projection_performed"] is False
        and encoded(history.contract_binding(actual)) == encoded(view["source_contract"]),
        "stable source binding differs from the complete actual observation")
    value = view["source_contract"]
    need(type(value) is dict and value["committed_source_verified"] is True
         and value["all_four_source_ancestors_verified"] is True
         and value["genuine_predecessor_verified"] is True
         and value["actual_main_ancestor_verified"] is True
         and value["genuine_task_directory_ancestor_verified"] is True
         and value["file_projection_performed"] is False
         and encoded(value["transition_identity"]) == encoded(history.CONTRACT_IDENTITY),
         "complete genuine combined source admission required")
    return value


def revalidate(context, record):
    return context_call(history.verify_record, context, record=record)


def ordinary_relationship(context, record, captured):
    value = record_contract(record)
    need(value["root"] == str(context[0]) and value["expected_head"] == context[1],
         "ordinary admission belongs to a different current source")
    prior = value["genuine_D_source_contract"]
    need(prior["expected_head"] == history.ANCHORS["D"]["commit"]
         and prior["source_tree"] == history.ANCHORS["D"]["tree"]
         and prior["committed_source_verified"] is True
         and prior["file_projection_performed"] is False,
         "actual unchanged D contract observation required")
    ordinary = prior["ordinary_source_relation"]
    need(type(ordinary) is dict and set(ordinary) == {
        "base_commit", "base_tree", "current", "default_operation_bodies_unchanged",
        "original_deadline_placement_unchanged", "ordinary_runtime_qualified"}
        and ordinary["base_commit"] == "92bb1ffc7bae2567ec53fc2da89fb618e920a473"
        and ordinary["base_tree"] == "e80f77025317dffda2c9063089aa94f8569b5d76"
        and ordinary["default_operation_bodies_unchanged"] is True
        and ordinary["original_deadline_placement_unchanged"] is True
        and ordinary["ordinary_runtime_qualified"] is False
        and set(ordinary["current"]) == set(history.CALLERS),
        "complete unchanged D ordinary-source obligation required")
    current = portable({name: captured[name] for name in history.CALLERS})
    need(encoded(current) == encoded({name: value["current_sources"][name]
                                     for name in history.CALLERS}),
         "ordinary caller capture differs from the exact combined source relation")
    return {"schema": "trnm.worker-followup-main-ordinary-source.v1",
            "current_root": str(context[0]), "current_head": context[1],
            "current": current, "source_transition": history.CONTRACT_IDENTITY,
            "genuine_D_ordinary_relation": copy.deepcopy(ordinary),
            "genuine_D_commit": history.ANCHORS["D"]["commit"],
            "genuine_D_tree": history.ANCHORS["D"]["tree"],
            "full_three_caller_inverse_verified": True,
            "old_D_physical_guard_executed_on_current": False,
            "ordinary_runtime_qualified": False}

command = core.command
baseline_snapshot = core.baseline_snapshot
baseline_unchanged = core.baseline_unchanged
committed_files = core.committed_files
_candidate_readback = core._candidate_readback
closed_names = core.closed_names
manifest_reference = core.manifest_reference
manifest_constants = core.manifest_constants
header = core.header
install_files = core.install_files
worker_layout = core.worker_layout


def current_source_modes(module_name, result, rows):
    """Add only the ordinary child-list reader's exact integer-mode protocol."""
    if module_name != children.__name__:
        return core.current_source_modes(module_name, result, rows)
    need(module_name == "hia.platform.worker_proc_children_consumer_v1.publish",
         "exact ordinary child-list publication module required")
    modes = result.get("source_modes")
    need(type(modes) is dict and set(modes) == set(result["sources"]),
         "complete exact child-list publication mode map required")
    for name, value in modes.items():
        physical = rows[name]["mode"]
        need(type(physical) is int and 0 <= physical <= 0o777
             and type(value) is int and value == physical,
             "child-list publication integer source mode differs")


def current_publication(module, root, output_names):
    if module is not children:
        return core.current_publication(module, root, output_names)
    root = Path(root)
    expected = tuple(children.NATIVE + name for name in children.OUTPUTS)
    need(Path(module.__file__).resolve() == root / (children.PREFIX + "publish.py")
         and tuple(output_names) == expected and len(set(expected)) == 2,
         "exact current child-list reader and two output paths required")
    result = module.verify_existing(root)
    need(type(result) is dict and type(result.get("sources")) is dict and result["sources"]
         and type(result.get("outputs")) is dict and set(result["outputs"]) == set(expected),
         "complete child-list sources and two outputs required")
    captured = capture(root, set(result["sources"]) | set(expected))
    rows = portable(captured)
    need(identities({name: rows[name] for name in result["sources"]}) == result["sources"],
         "current child-list source changed during capture")
    need(identities({name: rows[name] for name in expected}) == result["outputs"]
         and all(type(rows[name]["mode"]) is int and rows[name]["mode"] == 0o644
                 for name in expected), "current child-list output bytes or modes differ")
    current_source_modes(module.__name__, result, rows)
    unchanged(root, captured)
    return {"sources": result["sources"], "outputs": result["outputs"], "captured": captured}

def current_inputs(root):
    selected = core.current_inputs(root)
    selected["children"] = current_publication(
        children, root, tuple(children.NATIVE + name for name in children.OUTPUTS))
    return selected



def _integer_modes(modes, names, rows, label):
    need(type(modes) is dict and set(modes) == set(names),
         "complete " + label + " integer mode map required")
    for name, value in modes.items():
        need(type(value) is int and 0 <= value <= 0o777
             and type(rows[name]["mode"]) is int and value == rows[name]["mode"],
             label + " integer mode differs: " + name)


def additional_publication_rows(role, result, head, rows):
    """Validate the two exact upstream protocols without changing old readers."""
    need(role in ("bounded_read", "aarch64_child") and type(result) is dict,
         "exact T or S publication role required")
    module = bounded if role == "bounded_read" else arm_child
    names, outputs = tuple(module.SOURCES), tuple(module.OUTPUTS)
    need(len(names) == (36 if role == "bounded_read" else history.CURRENT_SOURCE_COUNT)
         and len(set(names)) == len(names) and len(outputs) == len(set(outputs)) == 2
         and not set(names).intersection(outputs) and set(rows) == set(names) | set(outputs),
         "complete actual T/S source and output denominator required")
    for row in rows.values():
        pin_shape(row)
    actual_sources = identities({name: rows[name] for name in names})
    actual_outputs = identities({name: rows[name] for name in outputs})
    need(type(result.get("outputs")) is dict
         and encoded(result["outputs"]) == encoded(actual_outputs)
         and all(type(rows[name]["mode"]) is int and rows[name]["mode"] == 0o644 for name in outputs),
         "complete current T/S output bytes or modes differ")
    if role == "bounded_read":
        need(set(result) == {"source", "archive", "outputs"}
             and encoded(result["archive"]) == encoded(bounded.ARCHIVE),
             "complete bounded-reader source/archive result required")
        source = result["source"]
        need(type(source) is dict and set(source) == {"head", "tree", "index", "flags", "sources"}
             and source["head"] == head and type(source["sources"]) is dict
             and set(source["sources"]) == set(rows),
             "bounded-reader actual committed source domain differs")
        need(encoded({name: {key: source["sources"][name][key] for key in ("bytes", "sha256")}
                      for name in names}) == encoded(actual_sources)
             and encoded({name: {key: source["sources"][name][key] for key in ("bytes", "sha256")}
                          for name in outputs}) == encoded(actual_outputs),
             "bounded-reader complete captured source/output bytes differ")
        _integer_modes({name: source["sources"][name]["mode"] for name in rows}, rows, rows, "bounded-reader")
        _integer_modes(bounded.SOURCE_MODES, names, rows, "bounded-reader declared source")
    else:
        need(result.get("head") == head
             and result.get("committed_sources_verified") is True
             and result.get("committed_outputs_verified") is True
             and result.get("native_execution_repeated_by_this_verifier") is False
             and result.get("ordinary_worker_execution_claimed") is False
             and type(result.get("sources")) is dict
             and encoded(result["sources"]) == encoded(actual_sources),
             "AArch64 child complete current source and static-readback scope required")
        _integer_modes(result.get("source_modes"), names, rows, "AArch64 child source")
        _integer_modes(result.get("output_modes"), outputs, rows, "AArch64 child output")
        _integer_modes(arm_child.SOURCE_MODES, names, rows, "AArch64 child declared source")
        need(type(result.get("native")) is dict, "complete AArch64 native archive receipt required")
    return {"sources": actual_sources, "outputs": actual_outputs}


def additional_publication(role, context):
    context_keywords(context)
    root, head = context[:2]
    module = bounded if role == "bounded_read" else arm_child
    need(role in ("bounded_read", "aarch64_child")
         and Path(module.__file__).resolve() == root / (module.PREFIX + "publish.py"),
         "actual current additional publication module required")
    need(module.PREFIX == ("hia/platform/worker_bounded_read_consumer_v1/" if role == "bounded_read"
                           else "hia/platform/worker_proc_children_aarch64_main_v1/"),
         "exact additional source namespace required")
    if role == "aarch64_child":
        need(encoded(module.SOURCE_EPOCH) == encoded(history.CONTRACT_IDENTITY)
             and tuple(module.SOURCES) == tuple(sorted(set(history.SOURCE_NAMES) | set(history.OWN))),
             "AArch64 child actual combined source epoch or full roster differs")
    result = (bounded.verify_existing(root, head) if role == "bounded_read"
              else context_call(arm_child.verify_existing, context))
    names = set(module.SOURCES) | set(module.OUTPUTS)
    captured = capture(root, names)
    rows = portable(captured)
    normalized = additional_publication_rows(role, result, head, rows)
    committed_files(root, head, captured)
    raw_hex = captured[module.HEX][0]
    need(len(raw_hex) == module.ARCHIVE["bytes"] * 2
         and all(char in b"0123456789abcdef" for char in raw_hex),
         "complete canonical T/S archive hex required")
    machine = module.inspect_archive(bytes.fromhex(raw_hex.decode("ascii")))
    need(encoded(machine) == encoded(result["archive"] if role == "bounded_read" else result["native"]),
         "complete additional publication machine receipt differs")
    if role == "bounded_read":
        need(encoded(bounded.capture(root, head, True)) == encoded(result["source"]),
             "bounded-reader full physical source/output interval differs")
    unchanged(root, captured)
    return {**normalized, "captured": captured, "verification": result}


def current_inputs_v2(context):
    context_keywords(context)
    selected = current_inputs(context[0])
    need("bounded_read" not in selected and "aarch64_child" not in selected,
         "additional publication roles must be new and exact")
    selected["bounded_read"] = additional_publication("bounded_read", context)
    selected["aarch64_child"] = additional_publication("aarch64_child", context)
    return selected


def extra_names(root, selected):
    return set(core.extra_names(root, selected)) | set(EPOCH_SOURCES) | set(history.source_names(root))


def admission(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, self_name, loaded, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = history.canonical(root)
    need(root == ROOT and Path(__file__).resolve() == root / SELF
         and read(root, SELF)[0] == LOADED and read(root, self_name)[0] == loaded
         and Path(core.__file__).resolve() == root / core.SELF
         and read(root, core.SELF)[0] == core.LOADED,
         "publisher and unchanged shared primitives must execute their actual current sources")
    view = history.prepare_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    need(record_contract(view)["committed_source_verified"] is True,
         "actual committed child-list/Profile sources and genuine C1 baseline required")
    return view


def envelope(group, carrier, reference, sources, group_sources, native_files, dependencies, publisher):
    value = core.envelope(group, carrier, reference, sources, group_sources,
                          native_files, dependencies, publisher)
    value["schema"] = SCHEMA
    value["source_transition"] = {"path": history.CONTRACT, **history.CONTRACT_IDENTITY}
    value["scope"] = copy.deepcopy(SCOPE)
    return value


def snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    view = admission(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, SELF, LOADED, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    root = Path(root)
    baseline = baseline_snapshot("worker", baseline_root)
    selected = current_inputs_v3(context_arguments(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root))
    extra = extra_names(root, selected)
    names = closed_names(root, set(baseline["verification"]["sources"]) | extra,
                         baseline["verification"]["outputs"])
    captured = capture(root, names)
    committed_files(root, head, captured)
    for value in selected.values():
        need(all(captured[name] == row for name, row in value["captured"].items()),
             "current selected caller changed")
    return view, baseline, captured, extra

def render_files(baseline, captured, extra):
    sources = portable(captured)
    files = {name: baseline["captured"][name][0] for name in baseline["verification"]["outputs"]}
    for row in worker_layout(baseline):
        name, binding = row["manifest"], row["binding"]
        before_raw = baseline["captured"][name][0]
        before = canonical_json(before_raw)
        projected = copy.deepcopy(before)
        dependencies = {}
        if row["physical"]:
            selected_names = set(before["source_map"]) | set(extra)
            selected_sources = {path: sources[path] for path in sorted(selected_names)}
            projected["source_map"] = selected_sources
        else:
            selected_sources = sources
            projected["sources"] = identities(selected_sources)
        if row["profile"] == "log_append":
            shared = projected["shared_ack"]
            ack = legacy.retained.CURRENT + "ack_append_source.json"
            shared["manifest"] = identity(files[ack])
            shared["binding_files"] = {leaf: identity(files[legacy.retained.CURRENT + leaf])
                                       for leaf in shared["binding_files"]}
            shared["source_inputs"] = len(sources)
            dependency_names = {ack} | {legacy.retained.CURRENT + leaf for leaf in shared["binding_files"]}
            dependencies = {path: {**identity(files[path]), "mode": 0o644}
                            for path in sorted(dependency_names)}
        native_names = {row["archive"]}
        for key in ("linker_script", "shared_linker_script"):
            item = before.get(key)
            if type(item) is dict and item.get("path") in files:
                native_names.add(item["path"])
        native = {path: {**identity(files[path]), "mode": baseline["captured"][path][1]["mode"]}
                  for path in sorted(native_names)}
        value = envelope("worker", row["carrier"], manifest_reference(baseline, name),
                         selected_sources, sources, native, dependencies,
                         {"path": SELF, **sources[SELF]})
        raw, projection_raw = encoded(value), encoded(projected)
        if row["physical"]:
            typed = legacy.original.physical_binding(baseline["captured"][binding][0],
                                                     before, before_raw, projected, projection_raw)
        else:
            typed = legacy.expected_binding(row["profile"], baseline["captured"][binding][0],
                                            before, before_raw, projected, projection_raw)
        files[name] = raw
        files[binding] = header(manifest_constants(typed, projection_raw, raw), SELF)
    need(set(files) == set(baseline["verification"]["outputs"]), "complete fifty-six-file publication required")
    return files

def verify_existing(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    view, baseline, captured, extra = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    root = Path(root)
    observed = capture(root, baseline["verification"]["outputs"])
    expected = render_files(baseline, captured, extra)
    need(all(raw == expected[name] and row["mode"] == baseline["captured"][name][1]["mode"]
             for name, (raw, row) in observed.items()), "current Worker envelope or typed binding differs")
    committed_files(root, head, observed)
    unchanged(root, captured); unchanged(root, observed); baseline_unchanged(baseline)
    history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    return {"sources": identities(portable(captured)),
            "source_modes": {name: row["mode"] for name, row in portable(captured).items()},
            "outputs": identities(portable(observed)),
            "output_modes": {name: row["mode"] for name, row in portable(observed).items()},
            "native_archive_count": 18, "file_count": 56, "source_epoch": history.CONTRACT_IDENTITY,
            "ordinary_worker_execution_claimed": False, "whole_chain_native": False,
            "native_execution_repeated_by_this_verifier": False,
            "committed_sources_verified": True, "committed_outputs_verified": True}

def build(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, output, compiler, toolchain, *, workers=2, install=False, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = history.canonical(root); baseline_root = history.canonical(baseline_root)
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "actual native Linux x86_64 production required")
    need(type(workers) is int and 1 <= workers <= 4, "one to four genuine native workers required")
    output = fresh(output, root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    report = {"schema": "trnm.worker-followup-main-profile-current-worker-publication.v1", "status": "FAIL",
              "installed": False, "whole_chain_native": False, "ordinary_worker_execution_claimed": False,
              "current_native_emission_claimed": False, "production_activation": False}
    try:
        view, baseline, captured, extra = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        previous = capture(root, baseline["verification"]["outputs"])
        compiler, toolchain = Path(compiler).resolve(strict=True), Path(toolchain).resolve(strict=True)
        compiler_raw, compiler_row = read(compiler.parent, compiler.name)
        need(identity(compiler_raw) == proc.COMPILER, "sealed original native compiler differs")
        put(output, "source-contract.json", encoded(view))
        put(output, "current-inputs.json", encoded({name: row for name, (_, row) in captured.items()}))
        put(output, "baseline-inputs.json", encoded({name: row for name, (_, row) in baseline["captured"].items()}))
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
                           HIA_TOOLCHAIN_ROOT=str(toolchain), HIA_NATIVE_COMPILER=str(compiler),
                           HIA_NATIVE_COMPILER_SHA256=proc.COMPILER["sha256"])
        environment.pop("PYTHONPATH", None); environment.pop("PYTHONHOME", None)
        native = output / "genuine-c1-native"
        program = ("import pathlib,sys; sys.path.insert(0,sys.argv[1]); "
                   "from hia.platform.executor_schedule_source_v1 import publish as p; "
                   "assert pathlib.Path(p.__file__).resolve()==pathlib.Path(sys.argv[1])/"
                   "'hia/platform/executor_schedule_source_v1/publish.py'; "
                   "p.build(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),pathlib.Path(sys.argv[4]),"
                   "workers=int(sys.argv[5]),install=False)")
        row, _ = command(output, "genuine-c1-worker", [sys.executable, "-I", "-B", "-c", program,
                         baseline_root, native, compiler, toolchain, workers],
                         cwd=baseline_root, environment=environment)
        native_raw, _ = read(native, "result.json")
        result = canonical_json(native_raw)
        need(result["status"] == "EIGHTEEN_X64_CARRIERS_EMITTED_EXECUTOR_CLOSURE_BOUND"
             and result["installed"] is False and result["actual_emitted_carriers"] == 18
             and result["source_bytes_and_modes_unchanged"] is True
             and result["native_archives_byte_identical"] is True
             and set(result["files"]) == set(baseline["verification"]["outputs"]),
             "complete actual unchanged C1 eighteen-carrier production required")
        produced = capture(native / "publication", result["files"])
        need(identities(portable(produced)) == result["files"], "actual fresh native product bytes differ")
        for name in produced:
            if name.endswith((".hex", ".ld")):
                need(produced[name][0] == baseline["captured"][name][0],
                     "fresh native machine file differs from the genuine C1 archive")
        baseline_unchanged(baseline); unchanged(root, captured); unchanged(root, previous)
        history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        need(read(compiler.parent, compiler.name) == (compiler_raw, compiler_row),
             "native compiler changed during production")
        files = render_files(baseline, captured, extra)
        for name, raw in files.items():
            put(output / "publication", name, raw, previous[name][1]["mode"])
        if install:
            verified = install_files(root, files, previous, captured,
                                     lambda: _candidate_readback(root, files, baseline, captured))
            need(verified["outputs"] == {name: identity(raw) for name, raw in files.items()},
                 "final transactional Worker verification differs")
        unchanged(root, captured); baseline_unchanged(baseline)
        history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        report.update(status="EIGHTEEN_GENUINE_C1_ARCHIVES_CURRENT_FOUR_FOLLOWUPS_PROFILE_SOURCES_BOUND",
                      installed=install, actual_emitted_carriers=18, complete_file_count=56,
                      source_count=len(captured), source_map=portable(captured),
                      files={name: identity(raw) for name, raw in sorted(files.items())},
                      source_interval_unchanged=True, baseline_interval_unchanged=True,
                      committed_sources_verified=True, committed_outputs_verified=False,
                      genuine_c1_native_production={"path": str(native / "result.json"), **identity(native_raw)},
                      command=row, actual_native_metadata_retained_external=True,
                      published_native_manifest_origin="actual committed C1",
                      source_epoch=history.CONTRACT_IDENTITY)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        put(output, "result.json", encoded(report))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "baseline-root", "source-parent-root", "incoming-root", "publication-parent-root", "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root", "output", "compiler", "toolchain-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    value = build(args.root, args.head, args.baseline_root, args.source_parent_root, args.incoming_root, args.publication_parent_root, args.subreaper_root, args.output, args.compiler,
                  args.toolchain_root, workers=args.workers, install=args.install, bounded_root=args.bounded_root, arm_child_root=args.arm_child_root, subreaper_parent_root=args.subreaper_parent_root, node_parent_root=args.node_parent_root, predecessor_root=args.predecessor_root)
    print(json.dumps({"status": value["status"], "files": value["complete_file_count"],
                      "sources": value["source_count"], "installed": value["installed"]}))




def main_publication_rows(role, result, head, names, outputs, rows):
    """Require a complete typed current-main publication without old K/J guards."""
    need(role in ("aarch64_child", "task_directory_arm", "task_directory", "children")
         and type(result) is dict and type(names) is tuple and type(outputs) is tuple,
         "one exact current-main native publication role required")
    expected_count = {"aarch64_child": 2, "task_directory_arm": 6,
                      "task_directory": 3, "children": 2}[role]
    need(tuple(sorted(set(names))) == names and len(names) == history.CURRENT_SOURCE_COUNT
         and len(outputs) == len(set(outputs)) == expected_count
         and not set(names).intersection(outputs) and set(rows) == set(names) | set(outputs),
         "complete current-main source and output denominators required")
    for row in rows.values():
        pin_shape(row)
    sources = identities({name: rows[name] for name in names})
    produced = identities({name: rows[name] for name in outputs})
    need(result.get("head") == head
         and result.get("committed_sources_verified") is True
         and result.get("committed_outputs_verified") is True
         and result.get("native_execution_repeated_by_this_verifier") is False
         and result.get("ordinary_worker_execution_claimed") is False
         and type(result.get("sources")) is dict
         and encoded(result["sources"]) == encoded(sources)
         and type(result.get("outputs")) is dict
         and encoded(result["outputs"]) == encoded(produced),
         "complete actual main source/output identities and static verifier scope required")
    _integer_modes(result.get("source_modes"), names, rows, role + " source")
    _integer_modes(result.get("output_modes"), outputs, rows, role + " output")
    need(all(rows[name]["mode"] == 0o644 for name in outputs),
         "current-main output modes must be exactly 0644")
    epoch_key = "main_source_epoch" if role == "task_directory_arm" else "source_epoch"
    need(encoded(result.get(epoch_key)) == encoded(history.CONTRACT_IDENTITY),
         "current-main publication belongs to a different source epoch")
    if role == "task_directory_arm":
        need(type(result.get("native_archive_count")) is int
             and result["native_archive_count"] == 2
             and type(result.get("file_count")) is int and result["file_count"] == 6
             and result.get("whole_worker_qualified") is False
             and result.get("production_activation") is False
             and result.get("genuine_task_directory_ancestor_verified") is True
             and type(result.get("source_state")) is dict,
             "complete two-archive K main static receipt required")
    elif role == "task_directory":
        need(type(result.get("native_archive_count")) is int
             and result["native_archive_count"] == 1
             and type(result.get("file_count")) is int and result["file_count"] == 3
             and result.get("whole_worker_qualified") is False
             and result.get("production_activation") is False
             and type(result.get("archive")) is dict
             and type(result.get("source_state")) is dict,
             "complete x64 Task3 main static receipt required")
    else:
        need(type(result.get("native")) is dict,
             "complete current-main child archive receipt required")
        if role == "children":
            need(type(result.get("source_state")) is dict,
                 "complete current-main child source interval required")
    return {"sources": sources, "outputs": produced}

def main_current_publication(role, context):
    context_keywords(context)
    root, head = context[:2]
    need(role in MAIN_PUBLICATION_OUTPUTS, "exact main publication role required")
    module = {"aarch64_child": arm_child, "task_directory_arm": task_directory_arm,
              "task_directory": task_directory, "children": task_directory_coexist}[role]
    expected_path = MAIN_PUBLICATION_READERS[role]
    need(Path(module.__file__).resolve() == root / expected_path,
         "current-main publication reader must use its actual source path")
    names = tuple(history.source_names(root))
    outputs = MAIN_PUBLICATION_OUTPUTS[role]
    need(set(names).isdisjoint(outputs), "current-main fixed sources contain generated outputs")
    result = context_call(module.verify_existing, context)
    captured = capture(root, set(names) | set(outputs))
    rows = portable(captured)
    normalized = main_publication_rows(role, result, head, names, outputs, rows)
    committed_files(root, head, captured)
    if role == "aarch64_child":
        need(tuple(arm_child.SOURCES) == names
             and tuple(arm_child.OUTPUTS) == outputs
             and encoded(arm_child.SOURCE_EPOCH) == encoded(history.CONTRACT_IDENTITY),
             "complete exact current S source and output declarations required")
        _integer_modes(arm_child.SOURCE_MODES, names, rows, "declared current S source")
        raw = captured[arm_child.HEX][0]
        need(len(raw) == arm_child.ARCHIVE["bytes"] * 2
             and all(c in b"0123456789abcdef" for c in raw)
             and encoded(arm_child.inspect_archive(bytes.fromhex(raw.decode("ascii"))))
                 == encoded(result["native"]),
             "complete committed current S native archive differs")
    unchanged(root, captured)
    return {**normalized, "captured": captured, "verification": result}


def current_inputs_v3(context):
    """The complete current main upstream graph, including both directory ABIs."""
    context_keywords(context)
    selected = core.current_inputs(context[0])
    need(set(selected) == {"executor", "proc", "profile"},
         "complete retained Executor/Profile/Proc upstream roles required")
    selected["bounded_read"] = additional_publication("bounded_read", context)
    for role in ("children", "aarch64_child", "task_directory_arm", "task_directory"):
        selected[role] = main_current_publication(role, context)
    need(set(selected) == {"executor", "proc", "profile", "bounded_read",
                           "children", "aarch64_child", "task_directory_arm", "task_directory"},
         "complete current main upstream publication roles required")
    return selected

if __name__ == "__main__":
    main()
