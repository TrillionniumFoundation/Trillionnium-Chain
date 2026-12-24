"""Run real borrowed Log consumers against the thin/shared native archives."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import traceback

from . import static_build
from .build import HERE, ROOT, identity, require, save
from hia.platform.worker_journal_ack_append import static_build as ack_static

NORMAL_SUMMARY = {
    "kind": "summary", "status": "PASS", "successful_log_appends": 49,
    "mixed_ack_appends": 2, "field_empty_combinations": 24, "unicode_and_nul_placements": 7,
    "invalid_utf8_refusals": 98, "filesystem_errors": 4, "borrowed_overlap_cases": 8,
    "adjacent_result_cases": 4, "abi_refusals": 56, "complete_file_bytes": True,
    "complete_input_preserved": True, "result_canaries": True, "live_lock_released": True,
    "no_runtime_observer": True,
}
ALLOCATION_SUMMARY = {
    "kind": "summary", "status": "PASS", "actual_mmap_enomem_controls": 2,
    "all_96_result_bytes_checked": True, "own_address_space_limit_restored": True,
    "no_filesystem_effect": True,
}


def execute(binary, directory, inputs, *, allocation=False):
    directory.mkdir(parents=True, exist_ok=False)
    filesystem = directory / "fs"
    filesystem.mkdir()
    before = static_build.capture_files(filesystem, directory / "files-before")
    try:
        raw = static_build.command([binary, filesystem, *(["--allocation-errors"] if allocation else [])],
                                   directory / "process", inputs=[binary, *inputs], cwd=filesystem)
    finally:
        after = static_build.capture_files(filesystem, directory / "files-after")
    rows = [json.loads(line) for line in raw.splitlines()]
    require(rows and rows[-1] == (ALLOCATION_SUMMARY if allocation else NORMAL_SUMMARY),
            "Actual borrowed Log complete case summary differs")
    require(sum(row.get("kind") == "summary" for row in rows) == 1,
            "Actual borrowed Log emitted an ambiguous summary")
    operations = [row for row in rows if row.get("kind") == "operation"]
    refusals = [row for row in rows if row.get("kind") == "refusal"]
    controls = [row for row in rows if row.get("kind") == "resource-control"]
    require(len(refusals) == 56 and len({row["case"] for row in refusals}) == 56
            and all(row["status"] == ((4 << 32) | 1)
                    and row["all_input_and_output_bytes_preserved"] for row in refusals),
            "Borrowed Log framing/alias refusal roster differs")
    require(all(row["input_preserved"] and row["result_canaries"]
                and len(row["result"]) in (12, 20) for row in operations),
            "Borrowed Log caller/result observation is incomplete")
    if allocation:
        require(len(operations) == 2 and [row["status"] for row in operations] == [(5 << 32) | 12] * 2
                and all(len(row["result"]) == 12 for row in operations)
                and len(controls) == 2 and [row["record_kind"] for row in controls] == [1, 2]
                and all(row["probe_mmap_errno"] == 12 and row["soft_limit_during"] == 0
                        and row["limits_restored"] is True for row in controls)
                and not before and not after,
                "Actual borrowed Log ENOMEM/limit restoration/filesystem observation differs")
    else:
        require(len(operations) == 153 and len({row["case"] for row in operations}) == 153
                and sum(row["status"] == 0 and len(row["result"]) == 12 for row in operations) == 49
                and sum(row["status"] == 0 and len(row["result"]) == 20 for row in operations) == 2
                and sum(row["status"] == ((10 << 32) | 102) for row in operations) == 98
                and sum(row["status"] == ((9 << 32) | 2) for row in operations) == 2
                and sum(row["status"] == ((3 << 32) | 6) for row in operations) == 2
                and not controls and not before and len(after) == 19,
                "Actual borrowed Log operation or complete file roster differs")
    require(len(rows) == len(operations) + len(refusals) + len(controls) + 1,
            "Unexpected borrowed Log observation record")
    result = {"summary": rows[-1], "operations": len(operations), "refusals": len(refusals),
              "controls": controls, "retained_files": after,
              "raw_stdout": identity(directory / "process/stdout.raw")}
    save(directory / "observation.json", result)
    return result


def qualify(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Borrowed Log output must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    before = static_build.sources()
    save(output / "source-before.json", before)
    records, stage = [], "real-native-static-package"
    try:
        static = static_build.package(output / "static")
        require(static["status"] == "PASS" and len(static["consumers"]) == 4
                and static["retained_ack_consumers"] == 4,
                "All unchanged Ack and v1 Log static consumers are required")
        archive = output / "static/libtrnm_worker_log_append_hia.a"
        ack_archive = output / "static/ack/libtrnm_worker_ack_append_hia.a"
        script = output / "static/ack/ack_append_sections.ld"
        native = output / "static/ack/native"
        log_objects = {name: output / "static/objects" / name for name, _ in static_build.MEMBERS}
        ack_objects = {name: output / "static/ack/objects" / name for name, _ in ack_static.MEMBERS}
        manifest = json.loads((output / "static/log_append_source.json").read_bytes())
        require(manifest["sources"] == before and manifest["archive"] == identity(archive)
                and manifest["members"] == {name: identity(path) for name, path in log_objects.items()}
                and manifest["shared_ack"]["archive"] == identity(ack_archive),
                "Borrowed consumers do not use current actual source-bound archives")
        binding_inputs = [archive, ack_archive, script, HERE / "borrowed_consumer.c",
                          HERE / "worker_journal_log_append.h", ack_static.HERE / "worker_journal_ack_append.h"]
        for compiler_name, standard, language in (("gcc", "c11", "c"), ("g++", "c++17", "c++")):
            compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
            compiler_identity = identity(compiler)
            static_build.command([compiler, "--version"], output / (compiler_name + "-version"), inputs=[compiler])
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                stage = name + "-ordinary"
                binary = output / (name + "-borrowed")
                argv = [compiler, "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-fPIE", "-pie", "-x", language, HERE / "borrowed_consumer.c", "-x", "none",
                        archive, ack_archive, "-Wl,-T," + str(script),
                        "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", binary]
                require(not static_build.command(argv, output / (name + "-compile"),
                                                 inputs=[compiler, *binding_inputs]),
                        "Borrowed Log C/C++ compilation emitted stdout")
                inspection = static_build.inspect_consumer(binary, native, ack_objects, log_objects)
                ordinary = execute(binary, output / (name + "-ordinary"), binding_inputs)
                require(identity(binary) == inspection["artifact"], "Borrowed Log consumer changed during operations")
                stage = name + "-allocation"
                allocation = execute(binary, output / (name + "-allocation"), binding_inputs, allocation=True)
                require(identity(binary) == inspection["artifact"], "Borrowed Log consumer changed during allocation controls")
                records.append({"standard": standard, "optimization": optimization,
                                "compiler": {"path": str(compiler), **compiler_identity},
                                "inspection": inspection, "ordinary": ordinary, "allocation": allocation})
                save(output / "completed-consumers.json", records)
            require(identity(compiler) == compiler_identity, "Borrowed Log compiler changed")
        after = static_build.sources()
        save(output / "source-after.json", after)
        require(before == after, "Borrowed Log source changed during qualification")
        static_build.verify_ack_binding(output / "static/ack")
        result = {
            "schema": "trnm.worker-log-borrowed-static-consumers.v1", "status": "PASS",
            "archive": identity(archive), "manifest": identity(output / "static/log_append_source.json"),
            "shared_ack_archive": identity(ack_archive), "retained_ack_v1_consumers": 4,
            "retained_log_v1_consumers": 4, "borrowed_consumers": records,
            "source_unchanged": True, "original_rust_comparison": False,
            "allocation_failure_equivalence": False, "panic_unwind_equivalence": False,
            "whole_worker_native": False, "production_activation": False,
        }
        save(output / "result.json", result)
        return result
    except Exception as error:
        after = static_build.sources()
        save(output / "source-after.json", after)
        (output / "failure.txt").write_text(traceback.format_exc())
        save(output / "result.json", {
            "schema": "trnm.worker-log-borrowed-static-consumers.v1", "status": "FAIL",
            "stage": stage, "error": repr(error), "completed_consumers": records,
            "source_unchanged": before == after, "unavailable_controls_are_not_passed": True,
        })
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({"status": result["status"], "retained_ack_consumers": 4,
                      "retained_log_consumers": 4, "borrowed_consumers": len(result["borrowed_consumers"]),
                      "allocation_consumers": len(result["borrowed_consumers"]),
                      "output": str(args.output.resolve())}, sort_keys=True))
