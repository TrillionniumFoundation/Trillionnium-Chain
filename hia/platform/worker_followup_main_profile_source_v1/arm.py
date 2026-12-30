"""Complete nine-carrier ARM source envelopes for the Profile epoch.

All nine carriers receive a new envelope. Original native receipts and C1
machine bytes remain intact; no preserved-six shortcut is used.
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

from . import publish as core
from hia.platform.executor_schedule_arm_source_v1 import publish as retained
from hia.platform.executor_profile_arm_source_v1 import native_components

ROOT = core.ROOT
PREFIX = "hia/platform/worker_followup_main_profile_source_v1/"
SELF = PREFIX + "arm.py"
OWN = (SELF, native_components.SELF, PREFIX + "README.md",
       "hia/tests/test_worker_followup_main_profile_source.py",
       "hia/tests/test_worker_proc_children_merged_arm_sources.py",
       "hia/tests/test_worker_followup_main_publications.py")
LOADED = Path(__file__).read_bytes()
ARM = retained.arm
OUTPUTS = ARM.OUTPUTS
need, encoded, identity = core.need, core.encoded, core.identity


def snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = Path(root)
    need(Path(__file__).resolve() == root / SELF, "ARM epoch publisher loaded outside current root")
    view = core.admission(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, SELF, LOADED, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    baseline = core.baseline_snapshot("arm", baseline_root)
    need(set(baseline["verification"]["outputs"]) == set(OUTPUTS), "complete genuine C1 ARM roster required")
    selected = core.current_inputs_v3(core.context_arguments(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root))
    extra = core.extra_names(root, selected) | set(OWN)
    extra = set(core.closed_names(root, extra, OUTPUTS))
    names = core.closed_names(root, set(baseline["verification"]["sources"]) | extra, OUTPUTS)
    captured = core.capture(root, names)
    core.committed_files(root, head, captured)
    for publication in selected.values():
        need(all(captured[name] == row for name, row in publication["captured"].items()),
             "current caller changed during complete ARM source capture")
    need(not any(name.startswith(ARM.NODE_NATIVE) for name in captured),
         "Node publication cannot be an ARM production input")
    return view, baseline, captured, extra


def render_files(baseline, captured, extra):
    group_sources = core.portable(captured)
    files = {name: baseline["captured"][name][0] for name in OUTPUTS}
    seen = set()
    for carrier in ARM.ORDER:
        prefix, manifest_leaf, archive_leaf, binding_leaf, *scripts = ARM.PROFILES[carrier]
        manifest = prefix + manifest_leaf
        before_raw = baseline["captured"][manifest][0]
        before = core.canonical_json(before_raw)
        projected = copy.deepcopy(before)
        source_names = set(before["sources"]) | set(extra)
        sources, dependencies, projected_sources = {}, {}, {}
        for name in sorted(source_names):
            core.relative(name)
            if name in OUTPUTS:
                need(name in seen, "generated ARM input must precede its actual consumer")
                body, mode = files[name], baseline["captured"][name][1]["mode"]
                row = {**identity(body), "mode": mode}
                dependencies[name] = row
            else:
                need(name in captured, "uncaptured current ARM source")
                body, record = captured[name]; mode = record["mode"]
                row = group_sources[name]
            sources[name] = row
            projected_sources[name] = ARM.source_row(carrier, body, mode)
        projected["sources"] = projected_sources
        if carrier == "log":
            ack_prefix, ack_leaf, unused_archive, unused_binding, *unused_scripts = ARM.PROFILES["ack"]
            ack_name = ack_prefix + ack_leaf
            ack_before = core.canonical_json(baseline["captured"][ack_name][0])
            projected["shared_ack"].update(
                manifest=identity(files[ack_name]), archive=ack_before["archive"],
                reader=ack_before["reader"], linker_script=ack_before["linker_script"])
            dependencies[ack_name] = {**identity(files[ack_name]), "mode": 0o644}
        native_names = {prefix + archive_leaf, *(prefix + name for name in scripts)}
        native = {name: {**identity(files[name]), "mode": baseline["captured"][name][1]["mode"]}
                  for name in sorted(native_names)}
        value = core.envelope(
            "arm", carrier, core.manifest_reference(baseline, manifest), sources, group_sources,
            native, dependencies, {"path": SELF, **group_sources[SELF]})
        raw, projection_raw = encoded(value), encoded(projected)
        typed = ARM.typed(carrier, projected, projection_raw, files)
        files[manifest] = raw
        files[prefix + binding_leaf] = core.header(core.manifest_constants(typed, projection_raw, raw), SELF)
        seen.update(prefix + leaf for leaf in ARM.PROFILES[carrier][1:])
    need(set(files) == set(OUTPUTS) and len(files) == 30 and len(ARM.ORDER) == 9,
         "complete nine-carrier thirty-file ARM publication required")
    for name in files:
        if name.endswith((".hex", ".ld")):
            need(files[name] == baseline["captured"][name][0], "current ARM machine bytes changed")
    return files


def verify_existing(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = Path(root)
    view, baseline, captured, extra = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    observed = core.capture(root, OUTPUTS)
    expected = render_files(baseline, captured, extra)
    need(all(raw == expected[name] and row["mode"] == baseline["captured"][name][1]["mode"] == 0o644
             for name, (raw, row) in observed.items()),
         "current ARM envelope, generated dependency, archive or typed binding differs")
    core.committed_files(root, head, observed)
    core.unchanged(root, captured); core.unchanged(root, observed); core.baseline_unchanged(baseline)
    core.history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    return {
        "sources": core.identities(core.portable(captured)),
        "source_modes": {name: row["mode"] for name, row in core.portable(captured).items()},
        "outputs": core.identities(core.portable(observed)),
        "output_modes": {name: row["mode"] for name, row in core.portable(observed).items()},
        "carrier_count": 9, "file_count": 30, "regenerated_source_envelopes": list(ARM.ORDER),
        "preserved_old_source_envelopes": 0, "source_epoch": core.history.CONTRACT_IDENTITY,
        "ordinary_current_arm_worker_executed": False,
        "proc_children_arm_implementation_qualified": False,
        "profile_aarch64_implementation_qualified": False, "whole_chain_native": False,
        "native_execution_repeated_by_this_verifier": False,
        "committed_sources_verified": True, "committed_outputs_verified": True,
    }


def build(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, output, compiler, rust_bin, platform_object, journal_image,
          *, workers=2, install=False, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    root = core.history.canonical(root); baseline_root = core.history.canonical(baseline_root)
    need(platform.system() == "Linux" and platform.machine() == "aarch64",
         "actual native Linux AArch64 production required")
    need(type(workers) is int and workers in (1, 2), "one or two original native ARM workers required")
    output = core.fresh(output, root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    report = {
        "schema": "trnm.worker-followup-main-profile-current-arm-publication.v1", "status": "FAIL", "installed": False,
        "ordinary_current_arm_worker_executed": False, "profile_aarch64_implementation_qualified": False,
        "proc_children_arm_implementation_qualified": False,
        "whole_chain_native": False, "production_activation": False, "current_native_emission_claimed": False,
    }
    try:
        view, baseline, captured, extra = snapshot(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        previous = core.capture(root, OUTPUTS)
        compiler, rust_bin, platform_object, journal_image = (
            Path(path).resolve(strict=True) for path in (compiler, rust_bin, platform_object, journal_image))
        platform_before = core.read(platform_object.parent, platform_object.name)
        journal_before = core.read(journal_image.parent, journal_image.name)
        need(identity(platform_before[0]) == ARM.task_owner.PLATFORM
             and identity(journal_before[0]) == ARM.task_owner.JOURNAL,
             "exact genuine Task platform and journal fixtures required")
        core.put(output, "source-contract.json", encoded(view))
        core.put(output, "current-inputs.json", encoded({name: row for name, (_, row) in captured.items()}))
        core.put(output, "baseline-inputs.json",
                 encoded({name: row for name, (_, row) in baseline["captured"].items()}))
        environment = dict(os.environ, PATH=str(rust_bin) + ":/usr/bin:/bin",
                           PYTHONDONTWRITEBYTECODE="1", LC_ALL="C", CARGO_BUILD_JOBS="2",
                           CARGO_NET_OFFLINE="true")
        environment.pop("PYTHONPATH", None); environment.pop("PYTHONHOME", None)
        native = output / "genuine-c1-native-components"
        helper = root / native_components.SELF
        need(Path(native_components.__file__).resolve() == helper
             and core.read(root, native_components.SELF)[0] == native_components.LOADED
             and native_components.SELF in captured, "complete committed direct-component helper required")
        command, unused = core.command(output, "genuine-c1-nine-components",
            [sys.executable, "-I", "-B", "-S", helper, "--baseline-root", baseline_root,
             "--output", native, "--compiler", compiler, "--rust-bin", rust_bin,
             "--platform-object", platform_object, "--journal-image", journal_image, "--workers", workers],
            cwd=baseline_root, environment=environment, timeout=14400)
        native_raw, unused = core.read(native, "result.json")
        result = core.canonical_json(native_raw)
        machine_names = native_components.native_roster(ARM)
        need(result["schema"] == native_components.SCHEMA
             and result["status"] == "NINE_ORIGINAL_ARM_COMPONENTS_EXECUTED_WITH_COMPLETE_C1_SOURCE_UNION"
             and result["installed"] is False and type(result["actual_emitted_carriers"]) is int
             and result["actual_emitted_carriers"] == 9 and type(result["native_file_count"]) is int
             and result["native_file_count"] == 12 and result["source_interval_unchanged"] is True
             and result["baseline_interval_unchanged"] is True
             and result["complete_prior_source_union_preserved"] is True
             and result["original_producers_or_readers_changed"] is False
             and result["historical_manifest_projection_performed"] is False
             and result["legacy_full_seven_publisher_executed"] is False
             and result["legacy_full_nine_publisher_executed"] is False
             and result["native_archive_bytes_unchanged"] is True
             and result["baseline_commit"] == core.history.HISTORICAL_ROOTS["baseline"]["commit"]
             and result["baseline_tree"] == core.history.HISTORICAL_ROOTS["baseline"]["tree"]
             and set(result["native_files"]) == machine_names,
             "all nine original native components and the complete separate C1 source union required")
        produced = core.capture(native / "native-files", machine_names)
        need(core.same_value(core.identities(core.portable(produced)), result["native_files"])
             and all(row["mode"] == 0o644 for unused, row in produced.values()),
             "complete twelve-file native component production readback differs")
        for name, (body, unused) in produced.items():
            need(body == baseline["captured"][name][0],
                 "fresh original native component file differs from genuine C1")
        core.baseline_unchanged(baseline); core.unchanged(root, captured); core.unchanged(root, previous)
        core.history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        need(core.read(platform_object.parent, platform_object.name) == platform_before
             and core.read(journal_image.parent, journal_image.name) == journal_before,
             "Task native fixtures changed during actual production")
        files = render_files(baseline, captured, extra)
        for name, raw in files.items():
            core.put(output / "publication", name, raw, 0o644)
        if install:
            verified = core.install_files(root, files, previous, captured,
                                          lambda: core._candidate_readback(root, files, baseline, captured))
            need(verified["outputs"] == {name: identity(raw) for name, raw in files.items()},
                 "complete current nine-carrier transactional verification differs")
        core.unchanged(root, captured); core.baseline_unchanged(baseline)
        core.history.verify_record(root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, record=view, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
        report.update(
            status="NINE_GENUINE_NATIVE_ARM_ARCHIVES_CURRENT_FOUR_FOLLOWUPS_PROFILE_SOURCES_BOUND", installed=install,
            actual_emitted_carriers=9, complete_file_count=30, source_count=len(captured),
            source_map=core.portable(captured), source_interval_unchanged=True, baseline_interval_unchanged=True,
            committed_sources_verified=True, committed_outputs_verified=False,
            files={name: identity(raw) for name, raw in sorted(files.items())},
            genuine_c1_native_production={"path": str(native / "result.json"), **identity(native_raw)},
            command=command, actual_native_metadata_retained_external=True,
            published_native_manifest_origin="actual committed C1",
            actual_native_emission_source=result["actual_emission_source"],
            actual_native_emission_view=result["actual_emission_view"],
            actual_native_emission_head=result["actual_emission_head"],
            native_component_production_schema=native_components.SCHEMA,
            old_full_seven_or_nine_publication_claimed=False,
            source_epoch=core.history.CONTRACT_IDENTITY,
        )
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        core.put(output, "result.json", encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "baseline-root", "source-parent-root", "incoming-root", "publication-parent-root", "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root", "output", "compiler", "rust-bin", "platform-object", "journal-image"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.root, args.head, args.baseline_root, args.source_parent_root, args.incoming_root, args.publication_parent_root, args.subreaper_root, args.output, args.compiler,
                   args.rust_bin, args.platform_object, args.journal_image,
                   workers=args.workers, install=args.install, bounded_root=args.bounded_root, arm_child_root=args.arm_child_root, subreaper_parent_root=args.subreaper_parent_root, node_parent_root=args.node_parent_root, predecessor_root=args.predecessor_root)
    print(json.dumps({"status": result["status"], "files": result["complete_file_count"],
                      "sources": result["source_count"], "installed": result["installed"]}))


if __name__ == "__main__":
    main()
