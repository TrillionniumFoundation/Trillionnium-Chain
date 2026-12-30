"""Bind six genuinely rebuilt C1 Node archives to the complete Profile epoch.

The native receipts remain genuine C1 receipts. Current physical callers and
all upstream publications are bound separately by a new source envelope.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import os
import platform
import sys
import traceback

from . import publish as core
from . import arm as arm_epoch
from . import subreaper as subreaper_epoch
from hia.platform.node_integrated_source_v4 import publish as retained
from hia.platform.mempool_durable_node_v1 import publish as durable

ROOT = core.ROOT
PREFIX = "hia/platform/worker_followup_main_profile_source_v1/"
SELF = PREFIX + "node.py"
OWN = (SELF, PREFIX + "README.md", "hia/tests/test_worker_followup_main_profile_source.py", "hia/tests/test_subreaper_merged_rust_binding.py", "hia/tests/test_worker_followup_main_publications.py")
LOADED = Path(__file__).read_bytes()
OUTPUTS = retained.NODE_OUTPUTS
GROUPS = retained.prior.GROUPS
need, encoded, identity = core.need, core.encoded, core.identity


def current_dependencies(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    worker = core.verify_existing(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    arm = arm_epoch.verify_existing(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    need(worker["native_archive_count"] == 18 and worker["file_count"] == 56
         and arm["carrier_count"] == 9 and arm["file_count"] == 30,
         "complete current eighteen x64 and nine ARM publications required")
    selected = core.current_inputs_v3(core.context_arguments(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root))
    selected["durable"] = core.current_publication(
        durable, root, tuple(durable.NATIVE + name for name in durable.OUTPUTS))
    subreaper = subreaper_epoch.verify_existing(
        root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    captured = core.capture(root, set(subreaper["sources"]) | set(subreaper["outputs"]))
    portable = core.portable(captured)
    for field, modes in (("sources", "source_modes"), ("outputs", "output_modes")):
        expected = {name: {**row, "mode": subreaper[modes][name]}
                    for name, row in subreaper[field].items()}
        need(core.encoded({name: portable[name] for name in expected}) == core.encoded(expected),
             "complete current subreaper publication changed before Node capture")
    selected["subreaper"] = {"sources": subreaper["sources"],
                             "outputs": subreaper["outputs"], "captured": captured}
    return worker, arm, selected


def snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = Path(root)
    need(Path(__file__).resolve() == root / SELF, "Node epoch publisher loaded outside current root")
    view = core.admission(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, SELF, LOADED, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    baseline = core.baseline_snapshot("node", baseline_root)
    worker, arm, selected = current_dependencies(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    names = set(baseline["verification"]["sources"]) | set(OWN) | core.extra_names(root, selected)
    for publication in (worker, arm):
        names.update(publication["sources"]); names.update(publication["outputs"])
    names = core.closed_names(root, names, (*OUTPUTS, *retained.TCP_OUTPUTS))
    captured = core.capture(root, names)
    core.committed_files(root, head, captured)
    rows = core.portable(captured)
    for publication in (worker, arm):
        for field in ("sources", "outputs"):
            need(core.identities({name: rows[name] for name in publication[field]}) == publication[field],
                 "current upstream publication changed during Node capture")
    for publication in selected.values():
        need(all(captured[name] == value for name, value in publication["captured"].items()),
             "current ordinary caller changed during Node capture")
    need(set(retained.PIPE_OUTPUTS) <= set(captured)
         and set(retained.PIPE_INPUTS) <= set(captured)
         and not set(retained.PIPE_INPUTS).intersection((*OUTPUTS, *retained.TCP_OUTPUTS)),
         "complete current upstream pipe relation required")
    return view, baseline, captured


def rust_binding(group, raw, archive_hex, sources):
    """Preserve the existing Rust constant interface without rewriting C1 receipts."""
    need(group in {row[0] for row in GROUPS}, "one exact Node archive group required")
    archive = bytes.fromhex(archive_hex.decode("ascii"))
    values = (
        ("MANIFEST", identity(raw)), ("ARCHIVE", identity(archive)),
        ("ARCHIVE_HEX", identity(archive_hex)),
    )
    lines = [
        "// Generated by " + SELF + ".",
        "// Native ABI and machine bytes are C1; SOURCES bind the physical current epoch.",
    ]
    for name, row in values:
        lines.append("pub const " + name + "_BYTES: usize = " + str(row["bytes"]) + ";")
        lines.extend(("pub const " + name + "_SHA256: &str =",
                      '    "' + row["sha256"] + '";'))
    lines.extend(('pub const COMPILER_SHA256: &str =',
                  '    "' + retained.prior.COMPILER_ID["sha256"] + '";'))
    if group == "initialization":
        lines.append('pub const TOOLCHAIN_COMMIT: &str = "' + retained.TOOLCHAIN_COMMIT + '";')
    lines.append("pub const SOURCES: &[(&str, usize, &str)] = &[")
    for name, row in sorted(sources.items()):
        core.relative(name); core.pin_shape(row)
        lines.extend(("    (", "        " + json.dumps(name) + ",",
                      "        " + str(row["bytes"]) + ",",
                      '        "' + row["sha256"] + '",', "    ),"))
    return ("\n".join([*lines, "];", ""])).encode()


def render_files(baseline, captured):
    sources = core.portable(captured)
    need(set(baseline["verification"]["outputs"]) == set(OUTPUTS),
         "complete original eighteen-file Node publication required")
    files = {}
    for group, unused_module, stem, unused_validator in GROUPS:
        manifest = retained.prior.NATIVE + stem + "_selfhost.manifest.json"
        archive = retained.prior.NATIVE + stem + "_selfhost.hex"
        binding = retained.prior.NATIVE + stem + "_binding.rs"
        raw_hex = baseline["captured"][archive][0]
        native = {archive: {**identity(raw_hex), "mode": baseline["captured"][archive][1]["mode"]}}
        value = core.envelope("node", group, core.manifest_reference(baseline, manifest),
                              sources, sources, native, {}, {"path": SELF, **sources[SELF]})
        raw = encoded(value)
        files[manifest] = raw
        files[archive] = raw_hex
        files[binding] = rust_binding(group, raw, raw_hex, sources)
    need(set(files) == set(OUTPUTS), "complete six-archive Node envelope roster required")
    return files


def rust_binding_v2(group, raw, archive_hex, sources):
    """Emit the current canonical Rust format while retaining the v1 serializer."""
    previous = rust_binding(group, raw, archive_hex, sources)
    digest = identity(bytes.fromhex(archive_hex.decode("ascii")))["sha256"]
    old = ('pub const ARCHIVE_SHA256: &str =\n    "' + digest + '";').encode("ascii")
    current = ('pub const ARCHIVE_SHA256: &str = "' + digest + '";').encode("ascii")
    need(previous.count(old) == 1,
         "exact retained archive SHA256 constant required before canonical formatting")
    return previous.replace(old, current, 1)

def render_files_v2(baseline, captured):
    """Generate the full current publication with canonical typed Rust bindings."""
    files = render_files(baseline, captured)
    sources = core.portable(captured)
    for group, unused_module, stem, unused_validator in GROUPS:
        manifest = retained.prior.NATIVE + stem + "_selfhost.manifest.json"
        archive = retained.prior.NATIVE + stem + "_selfhost.hex"
        binding = retained.prior.NATIVE + stem + "_binding.rs"
        files[binding] = rust_binding_v2(group, files[manifest], files[archive], sources)
    return files


def verify_existing(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = Path(root)
    view, baseline, captured = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    observed = core.capture(root, OUTPUTS)
    expected = render_files_v2(baseline, captured)
    need(all(raw == expected[name] and row["mode"] == baseline["captured"][name][1]["mode"]
             for name, (raw, row) in observed.items()),
         "current Node source envelope, complete archive or typed binding differs")
    core.committed_files(root, head, observed)
    core.unchanged(root, captured); core.unchanged(root, observed)
    core.baseline_unchanged(baseline)
    core.history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    return {
        "sources": core.identities(core.portable(captured)),
        "source_modes": {name: row["mode"] for name, row in core.portable(captured).items()},
        "outputs": core.identities(core.portable(observed)),
        "output_modes": {name: row["mode"] for name, row in core.portable(observed).items()},
        "native_archive_count": 6, "native_member_count": 49, "file_count": 18,
        "source_epoch": core.history.CONTRACT_IDENTITY,
        "ordinary_node_execution_claimed": False, "whole_chain_native": False,
        "native_execution_repeated_by_this_verifier": False,
        "committed_sources_verified": True, "committed_outputs_verified": True,
    }


def build(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, compiler, output, *, install=False, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = core.history.canonical(root); baseline_root = core.history.canonical(baseline_root)
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "actual native Linux x86_64 Node production required")
    output = core.fresh(output, root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    report = {
        "schema": "trnm.worker-followup-main-profile-node.publication.v1", "status": "FAIL", "installed": False,
        "ordinary_node_execution_claimed": False, "whole_node_qualified": False,
        "whole_chain_native": False, "production_activation": False,
        "current_native_emission_claimed": False,
    }
    try:
        view, baseline, captured = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        previous = core.capture(root, OUTPUTS)
        compiler = Path(compiler).resolve(strict=True)
        compiler_raw, compiler_row = core.read(compiler.parent, compiler.name)
        need(identity(compiler_raw) == retained.prior.COMPILER_ID, "sealed Node compiler differs")
        core.put(output, "source-contract.json", encoded(view))
        core.put(output, "current-inputs.json", encoded({name: row for name, (_, row) in captured.items()}))
        core.put(output, "baseline-inputs.json",
                 encoded({name: row for name, (_, row) in baseline["captured"].items()}))
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
        environment.pop("PYTHONPATH", None); environment.pop("PYTHONHOME", None)
        native = output / "genuine-c1-native"
        program = (
            "import pathlib,sys; sys.path.insert(0,sys.argv[1]); "
            "from hia.platform.node_integrated_source_v4 import publish as p; "
            "assert pathlib.Path(p.__file__).resolve()==pathlib.Path(sys.argv[1])/"
            "'hia/platform/node_integrated_source_v4/publish.py'; "
            "p.build(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),install=False)"
        )
        command, unused = core.command(output, "genuine-c1-node",
            [sys.executable, "-I", "-B", "-c", program, baseline_root, compiler, native],
            cwd=baseline_root, environment=environment)
        native_raw, unused = core.read(native, "result.json")
        result = core.canonical_json(native_raw)
        need(result["status"] == "EMITTED_AND_VALIDATED" and result["installed"] is False
             and set(result["generated"]) == set(OUTPUTS)
             and set(result["archives"]) == {row[0] for row in GROUPS}
             and sum(row["member_count"] for row in result["archives"].values()) == 49
             and all(row["retained_archive_byte_equal"] is True for row in result["archives"].values()),
             "all six actual original C1 producers and all 49 members required")
        produced = {name: core.read(native / "publication", Path(name).name) for name in OUTPUTS}
        need(core.identities(core.portable(produced)) == result["generated"],
             "actual original native publication readback differs")
        actual_sources = core.canonical_json(core.read(native, "source-map.json")[0])
        need(same_sources(actual_sources, baseline["verification"]["sources"]),
             "actual original Node production source closure differs from genuine C1")
        for group, unused_module, stem, unused_validator in GROUPS:
            archive_name = retained.prior.NATIVE + stem + "_selfhost.hex"
            need(produced[archive_name][0] == baseline["captured"][archive_name][0],
                 "actual newly emitted Node archive differs from the C1 machine bytes")
            raw_archive, unused = core.read(native / group, "libtrnm_" + stem + "_hia.a")
            need(raw_archive == bytes.fromhex(produced[archive_name][0].decode("ascii"))
                 and identity(raw_archive) == result["archives"][group]["archive"],
                 "actual complete native archive readback differs")
        core.baseline_unchanged(baseline); core.unchanged(root, captured); core.unchanged(root, previous)
        core.history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        need(core.read(compiler.parent, compiler.name) == (compiler_raw, compiler_row),
             "Node compiler changed during genuine native production")
        files = render_files_v2(baseline, captured)
        for name, raw in files.items():
            core.put(output / "publication", name, raw, previous[name][1]["mode"])
        if install:
            verified = core.install_files(root, files, previous, captured,
                                          lambda: core._candidate_readback(root, files, baseline, captured))
            need(verified["outputs"] == {name: identity(raw) for name, raw in files.items()},
                 "final complete Node envelope installation verification differs")
        core.unchanged(root, captured); core.baseline_unchanged(baseline)
        core.history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        report.update(
            status="SIX_GENUINE_C1_ARCHIVES_CURRENT_FOUR_FOLLOWUPS_PROFILE_SOURCES_BOUND", installed=install,
            native_archive_count=6, native_member_count=49, complete_file_count=18,
            source_count=len(captured), source_map=core.portable(captured),
            files={name: identity(raw) for name, raw in sorted(files.items())},
            source_interval_unchanged=True, baseline_interval_unchanged=True,
            committed_sources_verified=True, committed_outputs_verified=False,
            genuine_c1_native_production={"path": str(native / "result.json"), **identity(native_raw)},
            command=command, actual_native_metadata_retained_external=True,
            published_native_manifest_origin="actual committed C1",
            source_epoch=core.history.CONTRACT_IDENTITY,
        )
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        core.put(output, "result.json", encoded(report))


def same_sources(left, right):
    return core.same_value(left, right)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "baseline-root", "source-parent-root", "incoming-root", "publication-parent-root", "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root", "compiler", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.root, args.head, args.baseline_root, args.source_parent_root, args.incoming_root, args.publication_parent_root, args.subreaper_root, args.compiler, args.output, install=args.install, bounded_root=args.bounded_root, arm_child_root=args.arm_child_root, subreaper_parent_root=args.subreaper_parent_root, node_parent_root=args.node_parent_root, predecessor_root=args.predecessor_root)
    print(json.dumps({"status": result["status"], "files": result["complete_file_count"],
                      "sources": result["source_count"], "installed": result["installed"]}))


if __name__ == "__main__":
    main()
