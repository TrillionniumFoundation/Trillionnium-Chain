"""Complete original Log operations against the actual borrowed Rust consumer.

Only the original observer's two operation invocations select the native
consumer. Its full types, functions and error classifier remain unchanged.
Private DTO refusals belong to the observer; the C gate covers native framing.
Every file-state comparison retains full bytes, including the capacity cases.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import traceback

from hia.platform.worker_journal_log_append import cases, contract, original
from hia.platform.worker_journal_log_append import qualify as q
from hia.platform.worker_journal_log_append import static_build
from hia.platform.worker_journal_log_append.build import ROOT, identity, require, save
from hia.platform.worker_journal_ack_append import original as ack_original
from hia.platform.worker_journal_ack_append import qualify as ack_q
from hia.platform.worker_journal_ack_append import static_build as ack_static
from hia.platform.worker_journal_ack_append.rust_qualify import run
from hia.platform.worker_journal_write.contract import elf

AGENT = ROOT / "trillionnium/crates/trnm-worker-agent/src"
BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src"
TESTS = Path(__file__).with_name("rust_worker_log_native_bridge.rs")
SCHEMA = "trnm.worker-log-rust-bridge-observations.v1"
BRIDGE_TESTS = {
    "typed_records_keep_all_timestamp_scalar_and_string_bytes",
    "supplied_timestamp_operations_do_not_read_realtime_clock",
    "ordinary_io_errors_keep_original_type_errno_and_text",
    "nul_path_keeps_all_standard_error_observations",
    "reader_utf8_errors_keep_original_standard_error_type",
    "json_errors_keep_original_serde_type_fields_and_context",
}
RETAINED_TESTS = {
    "native_ack_append::error_tests::nul_path_error_preserves_all_original_standard_observations",
    *{"native_ack_append::native_ack_json_error::tests::" + name for name in (
        "all_reachable_history_reasons_preserve_original_serde_and_anyhow_errors",
        "final_possible_history_column_uses_constant_prefix_storage_with_linear_work",
        "generic_public_factory_covers_the_other_four_reasons_without_admitting_them_to_ack",
        "invalid_reasons_categories_phases_and_positions_refuse_before_prefix_reads",
        "virtual_prefix_preserves_real_positions_including_multibyte_input_columns",
    )},
}


def source_inputs():
    result = static_build.sources()
    for path in (
        Path(__file__), TESTS, BOUNDARY / "ack_append.rs", BOUNDARY / "log_append.rs",
        AGENT / "native_ack_append.rs", AGENT / "native_ack_json_error.rs",
        AGENT / "native_log_append.rs",
    ):
        result[path.relative_to(ROOT).as_posix()] = identity(path)
    return dict(sorted(result.items()))


def rust_source():
    source, _, log_calls, classifier = original.fixture()
    for invocation in (b"append_event(&path, &event)", b"append_progress(&path, &progress)"):
        require(source.count(invocation) == 1, "Original Log invocation is ambiguous")
        source = source.replace(invocation, b"native_log_append::" + invocation)
    _, declaration, ack_calls, _, ack_classifier = ack_original.fixture()
    require(classifier == ack_classifier, "Shared original error classifiers differ")
    wrappers = re.findall(rb"(?ms)^fn append_json_line\(.*?^\}\n", log_calls)
    require(len(wrappers) == 1 and ack_calls.count(wrappers[0]) == 1,
            "Original shared append wrapper is ambiguous")
    # Genuine Ack functions satisfy the shared diagnostic module's source
    # bindings and retained tests. No successful substitute function is used.
    source += b"\nuse std::time::{SystemTime, UNIX_EPOCH};\n" + declaration
    source += b"\n" + ack_calls.replace(wrappers[0], b"", 1)
    for name in ("native_ack_append", "native_log_append"):
        source += (f'\n#[path = {json.dumps(str(AGENT / (name + ".rs")))}]\n'
                   f"mod {name};\n").encode()
    source += (
        '\n#[cfg(test)]\nunsafe extern "C" {\n'
        '    fn trnm_clock_fixture_set(mode: u64, seconds: i64, nanos: i64, error: i32);\n'
        '    fn trnm_clock_fixture_calls() -> u64;\n}\n'
        f'\n#[cfg(test)]\n#[path = {json.dumps(str(TESTS))}]\nmod bridge_tests;\n'
    ).encode()
    return source


def inspect_native(path, static_directory, *, clock_fixture=False):
    """Read back all eight objects, the single cache and final protections."""
    raw = path.read_bytes()
    header, sections, symbols, string = elf(raw)
    require(header[1] == 3 and header[9] == 56 and header[10] > 0,
            "Rust Log observer must be a native ELF PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56)
                for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6]
                         and row[2] + row[5] <= len(raw) for row in loads),
            "Rust Log observer has invalid or writable executable loads")
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6]
            and len([row for row in programs if row[0] == 0x6474e552 and row[1] == 4]) == 1,
            "Rust Log observer must retain NX stack and GNU RELRO")
    require({name for name in sections if name.startswith(".wja_read_")}
            == {".wja_read_rx", ".wja_read_rw"}, "Shared reader/cache section roster differs")
    rx, rw = sections[".wja_read_rx"], sections[".wja_read_rw"]
    reader = static_directory / "ack/native/append/reader/owner.elf"
    require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (49152, 4096, 6, 3)
            and rx["address"] % 4096 == 0 and rw["address"] == rx["address"] + 49152
            and rx["data"] + rw["data"] == reader.read_bytes(),
            "Rust Log observer changed the single native reader/cache")
    for section, flags in ((rx, 5), (rw, 6)):
        owners = [row for row in loads if row[3] <= section["address"]
                  and section["address"] + section["bytes"] <= row[3] + row[6]]
        require(len(owners) == 1 and owners[0][1] == flags,
                "Shared reader/cache protection differs")
    entries = [struct.unpack_from("<QQ", sections[".dynamic"]["data"], at)
               for at in range(0, sections[".dynamic"]["bytes"], 16)]
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in entries if tag == 1]
    allowed = {"libc.so.6", "libgcc_s.so.1", "ld-linux-x86-64.so.2"}
    if clock_fixture:
        allowed.add("libtrnm_clock_fixture.so")
    require("libc.so.6" in needed and len(needed) == len(set(needed)) and set(needed) <= allowed,
            "Rust Log observer loaded an undeclared runtime product")
    require(("libtrnm_clock_fixture.so" in needed) == clock_fixture,
            "Clock observation fixture selection differs")
    require(any(tag == 30 and value & 8 for tag, value in entries)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in entries),
            "Native platform imports must bind before invocation")
    native_names = static_build.DEFINITIONS | ack_static.DEFINITIONS
    require(not any(row["name"] in native_names and not row["section"]
                    for row in symbols(".dynsym")), "Native business remained a dynamic import")
    ack_objects = {name: static_directory / "ack/objects" / name for name, _ in ack_static.MEMBERS}
    log_objects = {name: static_directory / "objects" / name for name, _ in static_build.MEMBERS}
    return {"artifact": identity(path), "ack_text": ack_static.inspect_text(raw, ack_objects),
            "log_text": static_build.inspect_thin_text(raw, log_objects),
            "runtime_needed": needed, "one_append_reader_cache": True,
            "complete_native_objects": 8, "rwx": False, "executable_stack": False,
            "qualification_only_clock_fixture": clock_fixture}


def qualify(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Log bridge evidence must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    before = source_inputs()
    save(output / "source-before.json", before)
    for name in before:
        destination = output / "source" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, destination)
    records, stage = [], "static-native-build"
    try:
        static = static_build.package(output / "static")
        stage = "complete-original-build"
        reference, proof = original.compile_original(output / "original")
        compiler = Path(proof["append_original"]["tools"]["rustc"]["path"])
        libraries = output / "original/append/dependency-target/debug/deps"
        externs = []
        for name in ("anyhow", "rustix", "serde", "serde_json"):
            selected = list(libraries.glob("lib" + name + "-*.rlib"))
            require(len(selected) == 1, "Original dependency is ambiguous: " + name)
            externs += ["--extern", name + "=" + str(selected[0])]
        fixture = ack_q.compile_fixture(output / "clock-observer")
        wrapper = output / "boundary-lib.rs"
        wrapper.write_text(
            "#![deny(unsafe_op_in_unsafe_fn)]\n"
            + "".join(f'#[path = {json.dumps(str(BOUNDARY / (name + ".rs")))}]\n'
                      f"pub mod {name};\n" for name in ("ack_append", "log_append"))
        )
        library = output / "libtrnm_worker_task_state_boundary.rlib"
        stage = "typed-boundary-build"
        stdout, stderr = run(
            [compiler, "--edition=2021", "--crate-name=trnm_worker_task_state_boundary",
             "--crate-type=rlib", "-Dwarnings", "-Copt-level=2", wrapper, "-o", library],
            output / "boundary-compile")
        require(not stdout and not stderr, "Typed Log boundary emitted diagnostics")
        source = rust_source()
        (output / "native-reference.rs").write_bytes(source)
        shutil.copy2(output / "original/worker_journal.rs", output / "worker_journal.rs")
        archive = output / "static/libtrnm_worker_log_append_hia.a"
        ack_archive = output / "static/ack/libtrnm_worker_ack_append_hia.a"
        script = output / "static/ack/ack_append_sections.ld"
        held = {str(path): identity(path) for path in
                (compiler, archive, ack_archive, script, fixture, library, *libraries.glob("*.rlib"))}
        save(output / "artifact-inputs-before.json", held)
        common = [
            compiler, "--edition=2021", "-Dwarnings",
            "--check-cfg=cfg(worker_task_state_hia)",
            "--check-cfg=cfg(worker_ack_append_hia)",
            "--check-cfg=cfg(worker_log_append_hia)",
            "--check-cfg=cfg(worker_log_consumer_tests)", "--cfg", "worker_log_append_hia",
            output / "native-reference.rs", "-L", "dependency=" + str(libraries), *externs,
            "--extern", "trnm_worker_task_state_boundary=" + str(library),
            "-L", "native=" + str(archive.parent), "-l", "static=trnm_worker_log_append_hia",
            "-L", "native=" + str(ack_archive.parent), "-l", "static=trnm_worker_ack_append_hia",
            "-C", "link-arg=-Wl,-T," + str(script),
            "-C", "link-arg=-Wl,-z,noexecstack,-z,relro,-z,now",
            # Retain Ack for complete eight-object readback, without executing
            # it or substituting an Ack result for the real Log operation.
            "-C", "link-arg=-Wl,-u,trnm_worker_journal_append_ack_borrowed_v1",
        ]
        binary = output / "native-rust-observer"
        stage = "native-observer-build"
        stdout, stderr = run([*common, "-o", binary], output / "native-compile")
        require(not stdout and not stderr, "Native Rust Log observer emitted diagnostics")
        inspection = inspect_native(binary, output / "static")
        save(output / "native-linked-text.json", inspection)

        def compare(specification, relative, rows=None):
            row = q.pair(reference, binary, specification, output / relative, rows=rows)
            records.append({"directory": relative, **row})
            save(output / "completed-pairs.json", records)
            return row

        stage = "ordinary-original-native-comparison"
        small = cases.records()
        small.insert(1, (1, cases.packet(2)))
        small.insert(3, (2, cases.packet(3)))
        ordinary = compare(q.fixtures.case("ordinary-records-and-recovery"), "ordinary", small)
        require([row[1] for row in ordinary["replies"]] ==
                [contract.ENCODER_REJECT if i in (1, 3) else 0 for i in range(116)],
                "Original persistent record/error recovery differs")
        refusal = compare(q.fixtures.case("private-refusal-before-all-file-effects",
                                          path=b"new/deep/log"),
                          "refusal", cases.invalid_records())
        require(refusal["requests"] == 42 and all(
            row[1] == contract.ENCODER_REJECT and row[3] == 1 and row[4] == 0 and row[5] == 102
            and row[6:] == [0] * 8 for row in refusal["replies"]),
            "Private observer admission result differs")
        require(json.loads((output / "refusal/native/after.json").read_bytes())["entries"] == {},
                "Private observer refusal had filesystem effects")
        for group, specifications in (("filesystem", cases.filesystem_cases()),
                                       ("capacity", cases.capacity_cases())):
            stage = group + "-original-native-comparison"
            (output / group).mkdir()
            for specification in specifications:
                compare(specification, group + "/" + specification["name"])
        require(len(records) == 54, "Complete original Log comparison roster differs")
        stage = "typed-error-and-clock-tests"
        tests = output / "rust-bridge-tests"
        test_command = [
            *common, "--test", "-L", "native=" + str(fixture.parent),
            "-l", "dylib=trnm_clock_fixture", "-C", "link-arg=-Wl,-rpath," + str(fixture.parent),
            "-o", tests,
        ]
        stdout, stderr = run(test_command, output / "test-compile")
        require(not stdout and not stderr, "Log bridge test compiler emitted diagnostics")
        test_inspection = inspect_native(tests, output / "static", clock_fixture=True)
        save(output / "test-linked-text.json", test_inspection)
        listed, stderr = run([tests, "--list", "--format=terse"], output / "test-list")
        require(not stderr, "Log bridge test listing emitted diagnostics")
        roster = {line.removesuffix(": test") for line in listed.decode().splitlines()
                  if line.endswith(": test")}
        require(roster == RETAINED_TESTS | {"bridge_tests::" + name for name in BRIDGE_TESTS},
                "Component test roster differs from the declared projection")
        test_files = output / "test-files"
        test_files.mkdir()
        stdout, stderr = run([tests, "--test-threads=1", "--nocapture"], output / "tests",
            env={**os.environ, "TRNM_LOG_BRIDGE_TEST_ROOT": str(test_files)})
        # The retained maximum-column test writes its measured linear work
        # to stderr. Admit exactly that existing observation, not arbitrary
        # diagnostics, while preserving the original raw stream and all tests.
        require(re.fullmatch(rb"synthetic diagnostic bytes=67108863 elapsed_us=[0-9]+ "
                             rb"\(linear work; no prefix allocation\)\n", stderr) is not None
                and b"0 failed" in stdout
                and all((name + " ... ok").encode() in stdout for name in roster),
                "Complete Log bridge test execution differs")
        require(rust_source() == source, "Original/native observer source changed")
        require(held == {name: identity(name) for name in held}, "Rust bridge artifacts changed")
        save(output / "artifact-inputs-after.json", held)
        after = source_inputs()
        save(output / "source-after.json", after)
        require(before == after, "Log bridge source changed during qualification")
        result = {
            "schema": SCHEMA, "status": "PASS", "source_inputs": before,
            "source_unchanged": True, "static_consumers": static, "original": proof["artifact"],
            "native": identity(binary), "pairs": records, "comparison_groups": len(records),
            "ordinary_requests": ordinary["requests"], "private_observer_refusals": refusal["requests"],
            "filesystem_pairs": len(cases.filesystem_cases()), "capacity_pairs": len(cases.capacity_cases()),
            "original_error_classifier_unchanged": True, "complete_before_after_files_compared": True,
            "complete_file_contents_retained": True, "native_linked_text": inspection,
            "test_linked_text": test_inspection, "component_test_roster": sorted(roster),
            "supplied_timestamp_does_not_read_realtime_clock": True,
            "serde_json_error_type_equivalence": True, "allocation_failure_equivalence": False,
            "panic_source_location_equivalence": False, "actual_flush_call_wired": False,
            "whole_worker_native": False, "production_activation": False,
        }
        save(output / "result.json", result)
        return result
    except Exception as error:
        after = source_inputs()
        save(output / "source-after.json", after)
        (output / "failure.txt").write_text(traceback.format_exc())
        save(output / "result.json", {
            "schema": SCHEMA, "status": "FAIL", "stage": stage, "error": repr(error),
            "completed_pairs": records, "source_unchanged": before == after,
            "whole_worker_native": False, "production_activation": False,
        })
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({"status": result["status"], "pairs": len(result["pairs"]),
                      "component_tests": len(result["component_test_roster"]),
                      "output": str(args.output.resolve())}, sort_keys=True))


if __name__ == "__main__":
    main()
