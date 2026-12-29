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
from . import source_history as history

ROOT = core.ROOT
PREFIX = "hia/platform/worker_subreaper_merged_profile_source_v1/"
SELF = PREFIX + "publish.py"
OWN = (SELF, PREFIX + "README.md", "hia/tests/test_worker_subreaper_merged_profile_source.py")
EPOCH_SOURCES = (*core.EPOCH_SOURCES, *OWN, PREFIX + "__init__.py",
                 PREFIX + "arm.py", PREFIX + "node.py")
SCHEMA = "trnm.worker-subreaper-merged-profile-native-source-envelope.v1"
SCOPE = {**core.SCOPE, "complete_child_list_source_closure_bound": True,
         "complete_merged_caller_source_closure_bound": True,
         "complete_subreaper_source_closure_bound": True,
         "subreaper_runtime_execution_claimed": False,
         "proc_children_arm_implementation_qualified": False}
BASELINE_MODULES, BASELINE_COUNTS = core.BASELINE_MODULES, core.BASELINE_COUNTS
MAX_FILE_BYTES = core.MAX_FILE_BYTES
legacy, proc = core.legacy, core.proc
need, identity, encoded, exact_json = history.need, history.identity, history.encoded, history.exact_json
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
def fresh(output, root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root):
    roots = history.independent_roots(root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root)
    target = Path(output)
    need(target.is_absolute() and target.resolve(strict=False) == target
         and all(not target.is_relative_to(source) and not source.is_relative_to(target)
                 for source in roots), "fresh output must be outside all six source roots")
    return core.fresh(target, roots[0], roots[1])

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


def extra_names(root, selected):
    return set(core.extra_names(root, selected)) | set(EPOCH_SOURCES) | set(history.source_names(root))


def admission(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, self_name, loaded):
    root = history.canonical_root(root)
    need(root == ROOT and Path(__file__).resolve() == root / SELF
         and read(root, SELF)[0] == LOADED and read(root, self_name)[0] == loaded
         and Path(core.__file__).resolve() == root / core.SELF
         and read(root, core.SELF)[0] == core.LOADED,
         "publisher and unchanged shared primitives must execute their actual current sources")
    view = history.prepare_view(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root)
    need(view["file_projection_performed"] is False
         and view["source_contract"]["committed_source_verified"] is True,
         "actual committed child-list/Profile sources and genuine C1 baseline required")
    return view


def envelope(group, carrier, reference, sources, group_sources, native_files, dependencies, publisher):
    value = core.envelope(group, carrier, reference, sources, group_sources,
                          native_files, dependencies, publisher)
    value["schema"] = SCHEMA
    value["source_transition"] = {"path": history.CONTRACT, **history.CONTRACT_IDENTITY}
    value["scope"] = copy.deepcopy(SCOPE)
    return value


def snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root):
    view = admission(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, SELF, LOADED)
    root = Path(root)
    baseline = baseline_snapshot("worker", baseline_root)
    selected = current_inputs(root)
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

def verify_existing(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root):
    view, baseline, captured, extra = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root)
    root = Path(root)
    observed = capture(root, baseline["verification"]["outputs"])
    expected = render_files(baseline, captured, extra)
    need(all(raw == expected[name] and row["mode"] == baseline["captured"][name][1]["mode"]
             for name, (raw, row) in observed.items()), "current Worker envelope or typed binding differs")
    committed_files(root, head, observed)
    unchanged(root, captured); unchanged(root, observed); baseline_unchanged(baseline)
    history.verify_view(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, view)
    return {"sources": identities(portable(captured)),
            "source_modes": {name: row["mode"] for name, row in portable(captured).items()},
            "outputs": identities(portable(observed)),
            "output_modes": {name: row["mode"] for name, row in portable(observed).items()},
            "native_archive_count": 18, "file_count": 56, "source_epoch": history.CONTRACT_IDENTITY,
            "ordinary_worker_execution_claimed": False, "whole_chain_native": False,
            "native_execution_repeated_by_this_verifier": False,
            "committed_sources_verified": True, "committed_outputs_verified": True}

def build(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, output, compiler, toolchain, *, workers=2, install=False):
    root = history.canonical_root(root); baseline_root = history.canonical_root(baseline_root)
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "actual native Linux x86_64 production required")
    need(type(workers) is int and 1 <= workers <= 4, "one to four genuine native workers required")
    output = fresh(output, root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root)
    report = {"schema": "trnm.worker-subreaper-merged-profile-current-worker-publication.v1", "status": "FAIL",
              "installed": False, "whole_chain_native": False, "ordinary_worker_execution_claimed": False,
              "current_native_emission_claimed": False, "production_activation": False}
    try:
        view, baseline, captured, extra = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root)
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
        history.verify_view(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, view)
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
        history.verify_view(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, view)
        report.update(status="EIGHTEEN_GENUINE_C1_ARCHIVES_CURRENT_MERGED_CHILDREN_PROFILE_SOURCES_BOUND",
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
    for name in ("root", "baseline-root", "source-parent-root", "incoming-root", "publication-parent-root", "subreaper-root", "output", "compiler", "toolchain-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    value = build(args.root, args.head, args.baseline_root, args.source_parent_root, args.incoming_root, args.publication_parent_root, args.subreaper_root, args.output, args.compiler,
                  args.toolchain_root, workers=args.workers, install=args.install)
    print(json.dumps({"status": value["status"], "files": value["complete_file_count"],
                      "sources": value["source_count"], "installed": value["installed"]}))



if __name__ == "__main__":
    main()
