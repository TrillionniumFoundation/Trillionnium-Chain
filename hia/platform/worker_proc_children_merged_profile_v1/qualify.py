"""Run the original complete Worker scope against current Profile source envelopes."""
from __future__ import annotations
import argparse
import json
import hashlib
import os
from pathlib import Path
import sys
import time

from hia.platform.worker_proc_children_consumer_v1 import publish
from hia.platform.worker_proc_children_consumer_v1.qualify import (
    ROOT, FEATURE, ADAPTER_TESTS, CONVERSION_TESTS, need,
    environment, command_runner, compiler_inputs, anyhow_inputs, ordinary_binary,
    loader_controls, profile_refusals, extended_profiles, unittest_complete,
    artifact_identity, cargo_identity, state,
)
from . import coexist

PROFILE_CONTROL_COUNT = 23
HISTORICAL_CONTROLS = (
    "import pathlib,sys,unittest; root=pathlib.Path(sys.argv[1]); "
    "sys.path.insert(0,str(root)); "
    "from hia.platform.worker_proc_children_consumer_v1 import coexist as c; "
    "assert pathlib.Path(c.__file__).resolve()==root/"
    "'hia/platform/worker_proc_children_consumer_v1/coexist.py'; "
    "assert c.ROOT.resolve()==root; "
    "unittest.main(module=None,argv=['unittest','-v',"
    "'hia.tests.test_worker_proc_children_coexist'])"
)

def retain_worker_binary(evidence, output, label, target):
    source = Path(evidence["binary"]["path"])
    need(cargo_identity(source, target) == evidence["binary"],
         "qualified complete ordinary Worker binary changed before retention")
    before = source.lstat()
    destination = output / (label + "-worker.elf")
    digest = hashlib.sha256()
    size = 0
    with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        need(state(os.fstat(stream.fileno())) == state(before), "Worker ELF changed before held read")
        with destination.open("xb") as saved:
            while chunk := stream.read(1 << 20):
                size += len(chunk)
                need(size <= evidence["binary"]["bytes"], "Worker ELF grew during retention")
                digest.update(chunk)
                saved.write(chunk)
            saved.flush()
            os.fsync(saved.fileno())
        need(state(os.fstat(stream.fileno())) == state(before)
             and state(source.lstat()) == state(before), "Worker ELF changed during retention")
    destination.chmod(0o644)
    need(size == evidence["binary"]["bytes"] and digest.hexdigest() == evidence["binary"]["sha256"]
         and cargo_identity(source, target) == evidence["binary"], "retained complete Worker ELF differs")
    saved = artifact_identity(destination)
    need(saved["bytes"] == size and saved["sha256"] == digest.hexdigest(),
         "retained ordinary Worker binary readback differs")
    return saved


def run(root, head, baseline_root, source_parent_root, incoming_root, *, worker_root,
        output, target=None, standalone=True, extended=False):
    need(standalone is True and extended is True,
         "the merged successor preserves standalone and every original composition")
    roots = coexist.qualification_roots(
        root, baseline_root, source_parent_root, incoming_root, worker_root)
    root, baseline_root, source_parent_root, incoming_root, worker_root = roots
    need(root == ROOT, "qualifier must execute the supplied actual current root")
    out, target = coexist.external_paths(output, target, roots)
    out.mkdir(parents=True); env = environment(out, target)
    started = time.monotonic()
    report = {"schema": "trnm.worker-proc-children-merged-profile.qualification.v1", "status": "FAIL",
              "commands": [], "ordinary_worker_proc_children_qualified": False,
              "whole_worker_qualified": False, "production_activation": False,
              "physical_arm64_qualified": False, "cargo_target_directory": env["CARGO_TARGET_DIR"],
              "rust_test_threads": 1}
    command = command_runner(out, report, env)
    try:
        before = publish.verify_existing(); report["source_before"] = before
        coexist_before = coexist.verify_existing(ROOT, head, baseline_root, source_parent_root, incoming_root,
                                                 worker_root=worker_root)
        report["coexist_source_before"] = coexist_before
        report["historical_worker_controls_root"] = str(worker_root)
        report["head"] = head
        report["baseline_root"] = str(baseline_root)
        report["source_parent_root"] = str(source_parent_root)
        report["incoming_root"] = str(incoming_root)
        physical_before = coexist.begin_qualification_interval(
            ROOT, head, baseline_root, source_parent_root, incoming_root,
            worker_root=worker_root, verified=coexist_before)
        before_raw = publish.encoded(physical_before)
        with (out / "physical-before.json").open("xb") as stream:
            stream.write(before_raw)
        report["physical_interval_before"] = {"path": "physical-before.json", **publish.identity(before_raw)}
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        tools, pins, versions = compiler_inputs(env, command)
        report.update(tools_before=pins, versions=versions, compiler_library_path=env["LD_LIBRARY_PATH"])
        cargo_home = Path(env["CARGO_HOME"]).resolve(strict=True)
        anyhow = anyhow_inputs(cargo_home); report["anyhow_before"] = anyhow
        command("publication-controls", [sys.executable, "-B", "-m", "unittest", "-v",
                "hia.tests.test_worker_proc_children_consumer"], timeout=120)
        unittest_complete(out, "publication-controls", 16)
        if extended:
            command("coexist-publication-controls", [sys.executable, "-I", "-B", "-c",
                    HISTORICAL_CONTROLS, str(worker_root)], cwd=worker_root, timeout=120)
            unittest_complete(out, "coexist-publication-controls", 15)
        command("profile-source-controls", [sys.executable, "-B", "-m", "unittest", "-v",
                "hia.tests.test_worker_proc_children_merged_profile"], timeout=120,
                extra={"TRNM_WORKER_CHILDREN_MERGED_PROFILE_HEAD": head,
                       "TRNM_WORKER_CHILDREN_MERGED_PROFILE_BASELINE_ROOT": str(baseline_root),
                       "TRNM_WORKER_CHILDREN_MERGED_PROFILE_WORKER_ROOT": str(worker_root),
                       "TRNM_WORKER_CHILDREN_MERGED_PROFILE_SOURCE_PARENT_ROOT": str(source_parent_root),
                       "TRNM_WORKER_CHILDREN_MERGED_PROFILE_INCOMING_ROOT": str(incoming_root)})
        unittest_complete(out, "profile-source-controls", PROFILE_CONTROL_COUNT)
        if standalone:
            command("retained-callable-native", [sys.executable, "-B", "-m", "unittest", "-v",
                    "hia.tests.test_worker_proc_children_callable"],
                    extra={"TRNM_PROC_CHILDREN_CALLABLE_EVIDENCE": str(out / "standalone")})
            unittest_complete(out, "retained-callable-native", 9)
        archive = bytes.fromhex(publish.read_file(ROOT / publish.NATIVE / publish.HEX).decode())
        code = publish.native.elf_object(publish.archive_member(archive), publish.native.SYMBOL)
        (out / "original-proc.text.bin").write_bytes(code)
        report["ordinary_worker_linkage"] = {}
        for selected in (False, True):
            label = "selected" if selected else "default"
            features = ["--features", FEATURE] if selected else []
            profile = "selfhost" if selected else None
            required = (*ADAPTER_TESTS, *CONVERSION_TESTS) if selected else ADAPTER_TESTS
            command(label + "-tests", [tools["cargo"], "test", "--locked", "--offline", "-p", "trnm-worker-agent",
                    "--all-targets", *features], selected=profile, cwd=ROOT / "trillionnium", required_passed=required)
            command(label + "-clippy", [tools["cargo"], "clippy", "--locked", "--offline", "-p", "trnm-worker-agent",
                    "--all-targets", *features, "--", "-D", "warnings"], selected=profile, cwd=ROOT / "trillionnium")
            evidence, loader = ordinary_binary(out, command, tools["cargo"], env, selected, anyhow, code)
            evidence["retained_binary"] = retain_worker_binary(
                evidence, out, label, Path(env["CARGO_TARGET_DIR"]))
            report["ordinary_worker_linkage"][label] = evidence
            if selected:
                report["actual_loader_controls"] = loader_controls(loader, out / "loader-fixtures", command,
                                                                    before["sources"], Path(env["CARGO_TARGET_DIR"]))
        report["profile_refusals"] = profile_refusals(command, tools["cargo"])
        if extended:
            report["extended_profiles"] = extended_profiles(command, tools["cargo"])
        report["source_after"] = publish.verify_existing()
        report["coexist_source_after"] = coexist.verify_existing(ROOT, head, baseline_root, source_parent_root, incoming_root,
                                                 worker_root=worker_root)
        need(report["coexist_source_after"] == coexist_before, "complete coexist source/output interval changed")
        report["anyhow_after"] = anyhow_inputs(cargo_home)
        report["tools_after"] = {name: artifact_identity(path) for name, path in tools.items()}
        need(report["source_after"] == before and report["anyhow_after"] == anyhow
             and report["tools_after"] == pins, "source, compiler or actual anyhow interval changed")
        for row in report["commands"]:
            for stream in ("stdout", "stderr"):
                record = row[stream]
                need(publish.identity(publish.read_file(out / record["path"])) ==
                     {key: record[key] for key in ("bytes", "sha256")}, "raw command stream readback differs")
        physical_after = coexist.end_qualification_interval(physical_before)
        after_raw = publish.encoded(physical_after)
        with (out / "physical-after.json").open("xb") as stream:
            stream.write(after_raw)
        report["physical_interval_after"] = {"path": "physical-after.json", **publish.identity(after_raw)}
        report["full_command_physical_interval_unchanged"] = True
        if standalone and extended:
            need(len(report["commands"]) == 47, "original forty-four commands and three incoming composition commands required")
        report.update(status="PASS_ORDINARY_WORKER_PROC_CHILDREN_MERGED_PROFILE_NATIVE", ordinary_worker_proc_children_qualified=True,
                      source_unchanged=True, standalone_original_native_requalified=standalone,
                      extended_composition_qualified=extended,
                      original_coexist_controls_scope="genuine W historical worktree",
                      current_profile_source_controls_passed=True)
        return report
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        (out / "report.json").write_bytes(publish.encoded(report))



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--baseline-root", required=True, type=Path)
    parser.add_argument("--source-parent-root", required=True, type=Path)
    parser.add_argument("--incoming-root", required=True, type=Path)
    parser.add_argument("--worker-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--skip-standalone", action="store_true")
    parser.add_argument("--extended", action="store_true")
    args = parser.parse_args()
    report = run(args.root, args.head, args.baseline_root, args.source_parent_root,
                 args.incoming_root, worker_root=args.worker_root, output=args.output,
                 target=args.target_dir, standalone=not args.skip_standalone,
                 extended=args.extended)
    print(json.dumps({"status": report["status"], "commands": len(report["commands"]),
                      "elapsed_seconds": report["elapsed_seconds"],
                      "historical_coexist_controls": report["original_coexist_controls_scope"]}))

if __name__ == "__main__":
    main()
