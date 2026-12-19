"""Fresh complete original operations against the typed Rust-to-native bridge."""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import time

from . import original, qualify as q, static_build
from .build import ROOT, HERE, identity, require, save, sources
from hia.platform.worker_journal_log_append.cases import filesystem_cases

BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src/ack_append.rs"
ADAPTER = ROOT / "trillionnium/crates/trnm-worker-agent/src/native_ack_append.rs"
DIAGNOSTIC = ROOT / "trillionnium/crates/trnm-worker-agent/src/native_ack_json_error.rs"


def run(argv, directory, *, env=None, timeout=60):
    directory.mkdir(parents=True, exist_ok=False)
    argv = list(map(str, argv))
    started = time.monotonic()
    try:
        result = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True, timeout=timeout)
        code, stdout, stderr, timed_out = result.returncode, result.stdout, result.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    save(directory / "command.json", {"argv": argv, "cwd": str(ROOT), "exit_code": code,
         "timed_out": timed_out, "timeout_seconds": timeout, "seconds": time.monotonic() - started,
         "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw")})
    require(code == 0 and not timed_out, "Rust bridge command failed: " + repr(argv))
    return stdout, stderr


def rust_source():
    complete, *_ = original.fixture()
    invocation = b"append_ack(&path,rec.task_id,&rec.status,rec.commit_tx_hash.clone(),"
    require(complete.count(invocation) == 1, "Original observer call is ambiguous")
    native = complete.replace(invocation, b"native_ack_append::" + invocation)
    # Keep the exact original classifier and its real Serde/Utf8Error downcasts.
    main = (ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs").read_bytes()
    patterns = [
        rb"(?ms)^pub\(crate\) struct TaskExecutionLock \{.*?^\}\n",
        rb"(?ms)^impl Drop for TaskExecutionLock \{.*?^\}\n",
        rb"(?ms)^fn task_lock_path\(.*?^\}\n",
        rb"(?ms)^pub\(crate\) fn try_acquire_task_lock\(.*?^\}\n",
    ]
    locks = []
    for pattern in patterns:
        matched = re.findall(pattern, main)
        require(len(matched) == 1, "Retained outer lock source is ambiguous")
        locks.append(matched[0])
    source = native + b"\nuse std::fs;\n" + b"\n".join(locks)
    source += (f'\n#[path = {json.dumps(str(ADAPTER))}]\nmod native_ack_append;\n'
               f'#[cfg(test)]\n#[path = {json.dumps(str(HERE / "rust_bridge_tests.rs"))}]\nmod bridge_tests;\n').encode()
    return source


def source_inputs():
    result = sources()
    result.update({p.relative_to(ROOT).as_posix(): identity(p) for p in (BOUNDARY, ADAPTER, DIAGNOSTIC)})
    return result


def qualify(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    before = source_inputs()
    save(output / "source-before.json", before)
    for name in before:
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    static = static_build.package(output / "static")
    fixture = q.compile_fixture(output / "clock-observer")
    reference, proof = original.compile_original(output / "original", fixture)
    compiler = Path(proof["append_original"]["tools"]["rustc"]["path"])
    libraries = output / "original/append/dependency-target/debug/deps"
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        rows = list(libraries.glob("lib" + name + "-*.rlib"))
        require(len(rows) == 1, "Locked Rust bridge dependency is ambiguous: " + name)
        externs += ["--extern", name + "=" + str(rows[0])]
    wrapper = output / "boundary-lib.rs"
    wrapper.write_text('#![deny(unsafe_op_in_unsafe_fn)]\n#[path = ' + json.dumps(str(BOUNDARY)) + ']\npub mod ack_append;\n')
    library = output / "libtrnm_worker_task_state_boundary.rlib"
    command = [compiler, "--edition=2021", "--crate-name=trnm_worker_task_state_boundary", "--crate-type=rlib",
               "-Dwarnings", "-Copt-level=2", wrapper, "-o", library]
    stdout, stderr = run(command, output / "boundary-compile")
    require(not stdout and not stderr, "Typed Rust boundary emitted compiler diagnostics")
    source = rust_source()
    (output / "native-reference.rs").write_bytes(source)
    journal = ROOT / "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
    held_lock = re.findall(rb"(?ms)^pub\(crate\) fn try_lock_path\(.*?^\}\n", journal.read_bytes())
    require(len(held_lock) == 1, "Retained outer lock journal helper is ambiguous")
    # The original Ack-only fixture does not need try_lock_path. The separate
    # held-guard tests do: append that exact original declaration only to this
    # candidate observer's module, leaving the original oracle untouched.
    (output / "original-held-lock-helper.rs").write_bytes(held_lock[0])
    (output / "worker_journal.rs").write_bytes(
        (output / "original/worker_journal.rs").read_bytes() + b"\n" + held_lock[0])
    archive = output / "static/libtrnm_worker_ack_append_hia.a"
    script = output / "static/ack_append_sections.ld"
    common = [compiler, "--edition=2021", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
              output / "native-reference.rs", "-L", "dependency=" + str(libraries), *externs,
              "--extern", "trnm_worker_task_state_boundary=" + str(library),
              "-L", "native=" + str(archive.parent), "-l", "static=trnm_worker_ack_append_hia",
              "-L", "native=" + str(fixture.parent), "-l", "dylib=trnm_clock_fixture",
              "-C", "link-arg=-Wl,-T," + str(script),
              "-C", "link-arg=-Wl,-z,noexecstack,-z,relro,-z,now",
              "-C", "link-arg=-Wl,-rpath," + str(fixture.parent)]
    binary = output / "native-rust-observer"
    stdout, stderr = run([*common, "-o", binary], output / "native-compile")
    require(not stdout and not stderr, "Native Rust observer emitted compiler diagnostics")
    objects = {name: output / "static/objects" / name for name, _ in static_build.MEMBERS}
    text = static_build.inspect_text(binary.read_bytes(), objects)
    save(output / "native-linked-text.json", text)
    records = [q.pair(reference, binary, q.fixtures.case("ordinary"), output / "ordinary", q.ordinary())]
    for specification in filesystem_cases():
        records.append(q.pair(reference, binary, specification, output / "filesystem" / specification["name"],
                              [q.request(q.packet())]))
    for size in ((64 << 20) - 1, 64 << 20, (64 << 20) + 1):
        specification = q.fixtures.case("encoded-" + str(size), expect_status=0 if size < (64 << 20) else (3 << 32) | 8)
        records.append(q.pair(reference, binary, specification, output / "capacity" / str(size),
                              [q.request(q.full_record(size))]))
    for error in (5, 13, 22):
        specification = q.fixtures.case("errno-" + str(error), path=b"fresh/ack")
        records.append(q.pair(reference, binary, specification, output / "clock-recovery" / str(error),
            [q.request(q.packet(), mode=2, error=error), q.request(q.packet())]))
    tests = output / "rust-bridge-tests"
    stdout, stderr = run([*common, "--test", "-o", tests], output / "test-compile")
    require(not stdout and not stderr, "Rust bridge test compiler emitted diagnostics")
    test_files = output / "test-files"
    test_files.mkdir()
    stdout, _ = run([tests, "--test-threads=1", "--nocapture"], output / "tests",
                    env={**os.environ, "TRNM_ACK_BRIDGE_TEST_ROOT": str(test_files)})
    require(b"0 failed" in stdout and all(name in stdout for name in (
        b"ordinary_io_errors_keep_original_type_errno_and_text",
        b"reader_utf8_errors_keep_the_original_standard_error_type",
        b"json_errors_keep_original_serde_type_fields_and_context",
        b"real_clock_failures_preserve_panic_payload_and_unwind_original_lock",
        b"invalid_clock_nanoseconds_preserve_the_original_panic_payload")),
        "Incomplete Rust bridge test selection")
    require(rust_source() == source, "Rust observer source changed")
    after = source_inputs()
    save(output / "source-after.json", after)
    require(after == before, "Rust Ack bridge source changed during qualification")
    result = {"schema": "trnm.worker-ack-rust-bridge-observations.v1", "status": "PASS",
              "source_inputs": before, "sources_unchanged": True, "static_consumers": static["archive"],
              "original": proof["artifact"], "native": identity(binary), "pairs": records,
              "native_linked_text": text, "original_error_classifier_unchanged": True,
              "whole_worker_native": False, "production_activation": False,
              "serde_json_error_type_equivalence": True, "panic_source_location_equivalence": False,
              "allocation_failure_equivalence": False, "actual_flush_call_wired": False}
    save(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({"status": result["status"], "pairs": len(result["pairs"]),
                      "output": str(Path(args.output).resolve())}, sort_keys=True))
