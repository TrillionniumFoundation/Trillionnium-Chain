"""Compile complete original Ack functions with the ordinary real system clock."""
from pathlib import Path
import shutil

from hia.platform.worker_journal_ack_append import original as previous
from hia.platform.worker_journal_append import original as append_original
from hia.platform.worker_journal_ack_append_v2.build import HERE, identity, save, contract


def fixture():
    # Reuse only source extraction. The old clock fixture is never linked or run.
    _, declaration, calls, decoder, classifier = previous.fixture()
    source = (HERE / "rust_reference.rs").read_bytes()
    for marker, value in ((b"include_original_ack_type!();", declaration),
                          (b"include_original_ack_calls!();", calls),
                          (b"include_observer_decode!();", decoder),
                          (b"include_original_error_classifier!();", classifier)):
        contract.require(source.count(marker) == 1, "Ordinary Ack original insertion is ambiguous")
        source = source.replace(marker, value)
    contract.require(b"trnm_clock_fixture" not in source and b"unsafe extern" not in source,
                     "Clock observer entered the real-clock original source")
    return source, declaration, calls, decoder, classifier


def compile_original(output):
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    _, append = append_original.compile_original(out / "append")
    pieces = fixture()
    names = ("reference.rs", "AckRecord.rs", "original-calls.rs", "observer-decode.rs", "original-classifier.rs")
    for name, value in zip(names, pieces, strict=True):
        (out / name).write_bytes(value)
    shutil.copy2(out / "append/worker_journal.rs", out / "worker_journal.rs")
    libraries = out / "append/dependency-target/debug/deps"
    compiler = Path(append["tools"]["rustc"]["path"])
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        selected = list(libraries.glob("lib" + name + "-*.rlib"))
        contract.require(len(selected) == 1, "Ambiguous retained original dependency: " + name)
        externs.extend(("--extern", name + "=" + str(selected[0])))
    target = out / "ack-original"
    command, stdout, stderr = append_original.execute([compiler, "--edition=2021", "-Dwarnings",
        "--check-cfg=cfg(worker_task_state_hia)", out / "reference.rs", "-L", "dependency=" + str(libraries),
        *externs, "-o", target], out, "compile", timeout=120)
    contract.require(command["exit_code"] == 0 and not command["timed_out"] and not stdout and not stderr,
                     "Complete ordinary original Ack build failed")
    contract.require(fixture() == pieces, "Original Ack extraction changed during compilation")
    proof = {"schema": "trnm.original-worker-ack-append-real-clock.v2", "status": "PASS",
             "append_original": append, "complete_main_sha256": previous.ack_original.MAIN_SHA256,
             "declarations": {name: identity(out / name) for name in (*names, "worker_journal.rs")},
             "compiler_command": command, "artifact": identity(target),
             "complete_original_functions_compiled": True, "original_body_instrumented": False,
             "unchanged_functions": ["append_ack", "now_ms", "append_json_line", *append_original.DECLARATIONS],
             "ordinary_real_clock": True, "qualification_clock_override": False,
             "failure_clock_unwind_qualified": False, "whole_worker_native": False}
    save(out / "original-build.json", proof)
    return target, proof
