"""Unchanged complete append_ack, now_ms and original journal I/O qualification."""
from pathlib import Path
import re
from hia.platform.worker_journal_append import original as append_original
from hia.platform.worker_journal_ack_encode import original as ack_original
from hia.tests.test_worker_clock import original_source
from .build import HERE, identity, require, save


def fixture():
    raw = ack_original.MAIN.read_bytes()
    _, declaration = ack_original.fixture()
    ack_call = ack_original.serialization_callsite(raw)
    _, clock_body = original_source()
    wrappers = re.findall(rb"(?ms)^fn append_json_line\(.*?^\}\n", raw)
    require(len(wrappers) == 1, "Ambiguous original append wrapper")
    calls = clock_body + b"\n" + wrappers[0] + b"\n" + ack_call
    decoder = (ack_original.HERE / "qualification/oracle.rs").read_bytes()
    decoder = decoder[decoder.index(b"fn decode("):decoder.index(b"fn observe(")]
    classifier = (append_original.HERE / "rust_reference.rs").read_bytes()
    classifier = classifier[classifier.index(b"fn json_reason("):classifier.index(b"fn bad_protocol(")]
    source = (HERE / "rust_reference.rs").read_bytes()
    for marker, value in ((b"include_original_ack_type!();", declaration),
                          (b"include_original_ack_calls!();", calls),
                          (b"include_observer_decode!();", decoder),
                          (b"include_original_error_classifier!();", classifier)):
        require(source.count(marker) == 1, "Ambiguous Ack observer insertion")
        source = source.replace(marker, value)
    return source, declaration, calls, decoder, classifier


def compile_original(output, clock_fixture):
    out = Path(output); out.mkdir(parents=True, exist_ok=False)
    _, append_proof = append_original.compile_original(out / "append")
    pieces = fixture()
    names = ("reference.rs", "AckRecord.rs", "original-calls.rs", "observer-decode.rs", "original-classifier.rs")
    for name, value in zip(names, pieces, strict=True): (out / name).write_bytes(value)
    (out / "worker_journal.rs").write_bytes((out / "append/worker_journal.rs").read_bytes())
    libraries = out / "append/dependency-target/debug/deps"
    compiler = Path(append_proof["tools"]["rustc"]["path"])
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        selected = list(libraries.glob("lib" + name + "-*.rlib"))
        require(len(selected) == 1, "Ambiguous original library: " + name)
        externs += ["--extern", name + "=" + str(selected[0])]
    command, stdout, stderr = append_original.execute([compiler, "--print", "sysroot"], out, "sysroot", timeout=15)
    require(command["exit_code"] == 0 and not stderr, "Original Rust sysroot unavailable")
    stdlib = Path(stdout.decode().strip()) / "lib/rustlib/x86_64-unknown-linux-gnu/lib"
    standard = sorted(stdlib.glob("*.rlib")); require(standard, "Missing actual compiled standard library")
    bound = {str(p): identity(p) for p in [compiler, Path(clock_fixture), *standard]}
    save(out / "clock-inputs-before.json", bound)
    target = out / "ack-append-reference"
    argv = [compiler, "--edition=2021", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
            out / "reference.rs", "-L", "dependency=" + str(libraries), *externs,
            "-L", "native=" + str(Path(clock_fixture).parent), "-l", "dylib=trnm_clock_fixture",
            "-C", "link-arg=-Wl,-rpath," + str(Path(clock_fixture).parent), "-o", target]
    command, stdout, stderr = append_original.execute(argv, out, "compile", timeout=60)
    require(command["exit_code"] == 0 and not command["timed_out"] and not stdout and not stderr,
            "Complete original Ack append build failed")
    require(fixture() == pieces and bound == {n: identity(n) for n in bound}, "Original Ack inputs changed")
    save(out / "clock-inputs-after.json", bound)
    proof = {"schema": "trnm.original-worker-ack-append.v1", "status": "PASS",
             "complete_main_sha256": ack_original.MAIN_SHA256, "append_original": append_proof,
             "unchanged_functions": ["append_ack", "now_ms", "append_json_line", *append_original.DECLARATIONS],
             "declarations": {n: identity(out / n) for n in (*names, "worker_journal.rs")},
             "clock_inputs": bound, "compiler_command": command, "artifact": identity(target),
             "complete_original_functions_compiled": True, "qualification_only_clock_observer": True,
             "panic_is_observed_not_replaced": True, "whole_worker_native": False}
    save(out / "original-build.json", proof)
    return target, proof
