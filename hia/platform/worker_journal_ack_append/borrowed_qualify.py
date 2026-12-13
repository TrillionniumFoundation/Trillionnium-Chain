"""Actual C/C++ borrowed-Ack consumers and clock-before-allocation controls.

Normal products link the genuine source-bound static archive and libc.
Separate qualification executables use the existing clock fixture and lower
only their own RLIMIT_AS, then restore it exactly. No ptrace, kernel policy
changes, business proxy, or unavailable-control PASS exists.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import time
import traceback

from . import static_build
from .build import HERE, ROOT, identity, require, save, sources
from hia.platform.worker_journal_write.contract import elf

CONSUMER = HERE / "borrowed_consumer.c"
FIXTURE = ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c"
NORMAL_SUMMARY = {
    "kind": "summary", "status": "PASS", "successful_appends": 94,
    "option_combinations": 81, "unicode_and_nul_placements": 5,
    "invalid_utf8_refusals": 70, "filesystem_errors": 2,
    "borrowed_overlap_cases": 4, "adjacent_result_cases": 2, "abi_refusals": 53,
    "complete_file_bytes": True, "complete_input_preserved": True,
    "result_canaries": True, "live_lock_released": True, "no_runtime_observer": True,
}
FAULT_SUMMARY = {
    "kind": "summary", "status": "PASS", "qualification_clock_fixture": True,
    "actual_mmap_enomem_controls": 2, "clock_failure_precedes_allocation": True,
    "valid_clock_reaches_allocation_failure": True, "all_160_result_bytes_checked": True,
    "own_address_space_limit_restored": True, "no_filesystem_effect": True,
}


def command(argv, directory, *, inputs, cwd=ROOT, timeout=60):
    """Retain exact commands, raw streams, source intervals and artifacts."""
    directory.mkdir(parents=True, exist_ok=False)
    arguments = list(map(str, argv))
    watched = {str(Path(path).resolve(strict=True)): identity(path) for path in inputs}
    before = sources()
    save(directory / "source-before.json", before)
    started = time.monotonic()
    try:
        result = subprocess.run(arguments, cwd=cwd, capture_output=True, timeout=timeout)
        stdout, stderr, code, timed_out = result.stdout, result.stderr, result.returncode, False
        launch_error = None
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
        launch_error = None
    except OSError as error:
        stdout, stderr, code, timed_out = b"", b"", None, False
        launch_error = repr(error)
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = sources()
    save(directory / "source-after.json", after)
    artifact_after = {name: identity(name) for name in watched}
    receipt = {
        "argv": arguments, "cwd": str(cwd), "exit_code": code, "timed_out": timed_out,
        "launch_error": launch_error, "timeout_seconds": timeout,
        "seconds": time.monotonic() - started, "inputs_before": watched,
        "inputs_after": artifact_after, "source_unchanged": before == after,
        "stdout": identity(directory / "stdout.raw"),
        "stderr": identity(directory / "stderr.raw"),
    }
    save(directory / "command.json", receipt)
    require(before == after and watched == artifact_after, "Borrowed command source or input artifact changed")
    require(code == 0 and not timed_out and not stderr,
            "Actual borrowed command failed: " + str(directory))
    return stdout


def capture_files(directory, destination):
    """Capture complete owned bytes with byte-safe names; never follow links."""
    destination.mkdir(parents=True, exist_ok=False)
    records = {}
    for index, path in enumerate(sorted(directory.iterdir(), key=lambda item: os.fsencode(item.name))):
        metadata = path.lstat()
        require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1,
                "Unexpected object in the bounded borrowed fixture directory")
        target = destination / (str(index) + ".raw")
        shutil.copyfile(path, target)
        require(identity(path) == identity(target), "Borrowed file capture changed complete bytes")
        records[os.fsencode(path.name).hex()] = {
            "mode": stat.S_IMODE(metadata.st_mode), "uid": metadata.st_uid,
            "nlink": metadata.st_nlink, "capture": target.name, **identity(target),
        }
    save(destination / "files.json", records)
    return records


def execute(binary, directory, inputs, *, fault=False):
    directory.mkdir(parents=True, exist_ok=False)
    filesystem = directory / "fs"
    filesystem.mkdir()
    before = capture_files(filesystem, directory / "files-before")
    try:
        raw = command([binary, filesystem, *(["--clock-allocation"] if fault else [])],
                      directory / "process", inputs=[binary, *inputs], cwd=filesystem)
    finally:
        after = capture_files(filesystem, directory / "files-after")
    rows = [json.loads(line) for line in raw.splitlines()]
    require(rows and rows[-1] == (FAULT_SUMMARY if fault else NORMAL_SUMMARY),
            "Borrowed consumer did not report the complete exact case roster")
    require(sum(row.get("kind") == "summary" for row in rows) == 1,
            "Borrowed consumer emitted an ambiguous summary")
    operations = [row for row in rows if row.get("kind") == "operation"]
    refusals = [row for row in rows if row.get("kind") == "refusal"]
    require(len(refusals) == 53 and len({row["case"] for row in refusals}) == 53
            and all(row["status"] == ((4 << 32) | 1)
                    and row["all_input_and_output_bytes_preserved"] is True for row in refusals),
            "Borrowed ABI refusal observations differ")
    require(all(len(row["result"]) == 20 and row["input_preserved"] is True
                and row["result_canaries"] is True for row in operations),
            "Borrowed result/input observation is incomplete")
    controls = [row for row in rows if row.get("kind") == "resource-control"]
    if fault:
        require(len(operations) == 2 and [row["status"] for row in operations]
                == [(6 << 32) | 5, (5 << 32) | 12]
                and len(controls) == 2 and [row["clock_success"] for row in controls] == [False, True]
                and all(row["clock_calls"] == 1 and row["probe_mmap_errno"] == 12
                        and row["soft_limit_during"] == 0 and row["limits_restored"] is True for row in controls)
                and not before and not after,
                "Actual clock/mmap order or restored owned limit was not observed")
    else:
        require(len(operations) == 166 and len({row["case"] for row in operations}) == 166
                and sum(row["status"] == 0 for row in operations) == 94
                and sum(row["status"] == ((10 << 32) | 102) for row in operations) == 70
                and sum(row["status"] == ((9 << 32) | 2) for row in operations) == 1
                and sum(row["status"] == ((3 << 32) | 6) for row in operations) == 1
                and not controls and not before and len(after) == 11,
                "Actual borrowed file/error operation roster differs")
    require(len(rows) == len(operations) + len(refusals) + len(controls) + 1,
            "Unrecognized borrowed observation record")
    observation = {"summary": rows[-1], "operations": len(operations), "refusals": len(refusals),
                   "controls": controls, "retained_files": after,
                   "raw_stdout": identity(directory / "process/stdout.raw")}
    save(directory / "observation.json", observation)
    return observation


def inspect_fixture_consumer(path, native, objects, fixture):
    """Check the separate observer without relaxing the normal product guard."""
    raw = path.read_bytes()
    header, sections, symbols, string = elf(raw)
    require(header[1] == 3 and header[9] == 56 and header[10] > 0,
            "Clock fixture consumer is not an ordinary PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * header[9])
                for i in range(header[10])]
    require(all(row[1] in (4, 5, 6) for row in programs if row[0] == 1)
            and [row[1] for row in programs if row[0] == 0x6474e551] == [6]
            and [row[1] for row in programs if row[0] == 0x6474e552] == [4],
            "Clock fixture consumer memory permissions differ")
    rx, rw = sections[".wja_read_rx"], sections[".wja_read_rw"]
    require(rx["bytes"] == 49152 and rx["flags"] == 6 and rx["address"] % 4096 == 0
            and rw["bytes"] == 4096 and rw["flags"] == 3
            and rw["address"] == rx["address"] + rx["bytes"]
            and rx["data"] + rw["data"] == (native / "append/reader/owner.elf").read_bytes(),
            "Clock fixture changed the exact native reader image/cache")
    for section, flags in ((rx, 5), (rw, 6)):
        matching = [row for row in programs if row[0] == 1
                    and row[3] <= section["address"]
                    and section["address"] + section["bytes"] <= row[3] + row[6]]
        require(len(matching) == 1 and matching[0][1] == flags,
                "Clock fixture reader mapping is not exactly RX/RW")
    for name in static_build.DEFINITIONS:
        static_build.unique_symbol(symbols(".symtab"), name)
    dynamic = sections[".dynamic"]["data"]
    entries = [struct.unpack_from("<QQ", dynamic, i) for i in range(0, len(dynamic), 16)]
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in entries if tag == 1]
    require(sorted(needed) == ["libc.so.6", fixture.name]
            and not any(tag == 22 for tag, _ in entries)
            and any(tag == 30 and value & 8 for tag, value in entries)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in entries),
            "Clock qualification loaded an undeclared product or changed binding policy")
    paths = [string(sections[".dynstr"]["data"], value) for tag, value in entries if tag in (15, 29)]
    require(paths == [str(fixture.parent)], "Clock fixture search path is not the owned qualified directory")
    imports = sorted({row["name"] for row in symbols(".dynsym") if row["name"] and not row["section"]})
    permitted = {"trnm_clock_fixture_set", "trnm_clock_fixture_calls"}
    require(all(name in imports for name in (*static_build.RUNTIME_IMPORTS, *permitted))
            and not any(name in static_build.DEFINITIONS
                        or (name.startswith("trnm_") and name not in permitted) for name in imports),
            "Native borrowed business operation became a runtime import")
    return {"artifact": identity(path), "needed": needed, "qualification_fixture": identity(fixture),
            "native_text": static_build.inspect_text(raw, objects),
            "append_projection": static_build.append_shared.verify_linked_projection(
                raw, (native / "append-shared/owner.o").read_bytes()),
            "exact_reader_image": True, "rwx": False, "executable_stack": False, "relro": True,
            "production_product": False}


def qualify(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Qualification output must be outside the source tree")
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    require(not any(os.environ.get(name) for name in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")),
            "Borrowed qualification requires an uninjected runtime environment")
    records, stage = [], "native-static-package"
    try:
        # This producer still runs all four original-v1 consumers.
        static = static_build.package(output / "static")
        require(static["status"] == "PASS" and len(static["consumers"]) == 4,
                "Retained original-v1 static consumer gate was not complete")
        archive = output / "static/libtrnm_worker_ack_append_hia.a"
        script = output / "static/ack_append_sections.ld"
        native = output / "static/native"
        objects = {name: output / "static/objects" / name for name, _ in static_build.MEMBERS}
        manifest = json.loads((output / "static/ack_append_source.json").read_bytes())
        require(manifest["sources"] == before and manifest["archive"] == identity(archive)
                and manifest["members"] == {name: identity(path) for name, path in objects.items()},
                "Borrowed qualification does not use the actual current-source archive")
        stage = "clock-fixture-build"
        fixture_directory = output / "clock-fixture"
        fixture_directory.mkdir()
        fixture = fixture_directory / "libtrnm_clock_fixture.so"
        gcc = Path("/usr/bin/gcc").resolve(strict=True)
        raw = command([gcc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
                       "-fPIC", "-shared", FIXTURE, "-Wl,-z,noexecstack,-z,relro,-z,now",
                       "-Wl,-soname," + fixture.name, "-o", fixture],
                      output / "clock-fixture-compile", inputs=[gcc, FIXTURE])
        require(not raw, "Clock fixture compilation emitted unexpected stdout")
        binding_inputs = [archive, script, CONSUMER, HERE / "worker_journal_ack_append.h"]
        for compiler_name, standard, language in (("gcc", "c11", "c"), ("g++", "c++17", "c++")):
            compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
            compiler_identity = identity(compiler)
            command([compiler, "--version"], output / (compiler_name + "-version"), inputs=[compiler])
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                stage = name + "-ordinary"
                binary = output / (name + "-borrowed")
                common = [compiler, "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror",
                          "-pedantic", "-fPIE", "-pie", "-x", language, CONSUMER, "-x", "none", archive,
                          "-Wl,-T," + str(script), "-Wl,-z,noexecstack,-z,relro,-z,now"]
                raw = command([*common, "-o", binary], output / (name + "-compile"),
                              inputs=[compiler, *binding_inputs])
                require(not raw, "Borrowed ordinary compilation emitted unexpected stdout")
                inspection = static_build.inspect_consumer(binary, native, objects)
                observation = execute(binary, output / (name + "-ordinary"), binding_inputs)
                require(identity(binary) == inspection["artifact"], "Ordinary borrowed artifact changed during calls")
                stage = name + "-clock-order"
                controlled = output / (name + "-clock-consumer")
                raw = command([*common, "-DTRNM_BORROWED_CLOCK_FIXTURE=1",
                               "-L", fixture_directory, "-ltrnm_clock_fixture",
                               "-Wl,-rpath," + str(fixture_directory), "-o", controlled],
                              output / (name + "-clock-compile"), inputs=[compiler, *binding_inputs, fixture])
                require(not raw, "Borrowed clock-control compilation emitted unexpected stdout")
                controlled_inspection = inspect_fixture_consumer(controlled, native, objects, fixture)
                clock_order = execute(controlled, output / (name + "-clock-order"),
                                      [*binding_inputs, fixture], fault=True)
                require(identity(controlled) == controlled_inspection["artifact"],
                        "Clock-control borrowed artifact changed during calls")
                records.append({"standard": standard, "optimization": optimization,
                                "compiler": {"path": str(compiler), **compiler_identity},
                                "ordinary_elf": inspection, "ordinary": observation,
                                "clock_fixture_elf": controlled_inspection, "clock_order": clock_order})
                save(output / "completed-consumers.json", records)
            require(identity(compiler) == compiler_identity, "Borrowed C/C++ compiler changed")
        after = sources()
        save(output / "source-after.json", after)
        require(before == after, "Borrowed qualification source changed during execution")
        result = {
            "schema": "trnm.worker-ack-borrowed-static-consumers.v1", "status": "PASS",
            "archive": identity(archive), "manifest": identity(output / "static/ack_append_source.json"),
            "retained_v1_consumers": 4, "borrowed_consumers": records,
            "source_unchanged": True, "original_rust_comparison": False,
            "allocation_failure_equivalence": False, "panic_unwind_equivalence": False,
            "whole_worker_native": False, "production_activation": False,
        }
        save(output / "result.json", result)
        return result
    except Exception as error:
        after = sources()
        save(output / "source-after.json", after)
        (output / "failure.txt").write_text(traceback.format_exc())
        save(output / "result.json", {
            "schema": "trnm.worker-ack-borrowed-static-consumers.v1", "status": "FAIL",
            "stage": stage, "error": repr(error), "completed_consumers": records,
            "source_unchanged": before == after, "unavailable_controls_are_not_passed": True,
        })
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({"status": result["status"], "retained_v1_consumers": 4,
                      "borrowed_consumers": len(result["borrowed_consumers"]),
                      "clock_order_consumers": len(result["borrowed_consumers"]),
                      "output": str(args.output.resolve())}, sort_keys=True))
