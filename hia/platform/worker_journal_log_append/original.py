"""Compile unchanged active log append functions and their full original I/O."""
from pathlib import Path
import re
from hia.platform.worker_journal_append import original as append_original
from hia.platform.worker_journal_log_encode import original as log_original
from .build import HERE, ROOT, identity, require, save


def fixture():
    raw = log_original.MAIN.read_bytes()
    declarations = log_original.extract_declarations(raw)
    callsites = log_original.serialization_callsites(raw)
    wrapper = re.findall(rb"(?ms)^fn append_json_line\(.*?^\}\n", raw)
    require(len(wrapper) == 1, "Ambiguous complete original append_json_line")
    selected = ("WorkerEvent", "ProgressRecord")
    types = b"\n".join(declarations[name] for name in selected)
    calls = wrapper[0] + b"\n" + b"\n".join(callsites[name] for name in selected)
    original_driver = (append_original.HERE / "rust_reference.rs").read_bytes()
    classifier = original_driver[original_driver.index(b"fn json_reason("):
                                 original_driver.index(b"fn bad_protocol(")]
    source = (HERE / "rust_reference.rs").read_bytes()
    for marker, replacement in ((b"include_original_worker_types!();", types),
                                (b"include_original_append_calls!();", calls),
                                (b"include_original_error_classifier!();", classifier)):
        require(source.count(marker) == 1, "Ambiguous original log append source insertion")
        source = source.replace(marker, replacement)
    return source, types, calls, classifier


def compile_original(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    _, append_proof = append_original.compile_original(output / "append")
    source, types, calls, classifier = fixture()
    for name, raw in (("reference.rs", source), ("original-types.rs", types),
                      ("original-calls.rs", calls), ("original-classifier.rs", classifier)):
        (output / name).write_bytes(raw)
    (output / "worker_journal.rs").write_bytes((output / "append/worker_journal.rs").read_bytes())
    libraries = output / "append/dependency-target/debug/deps"
    compiler = Path(append_proof["tools"]["rustc"]["path"])
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        selected = list(libraries.glob("lib" + name + "-*.rlib"))
        require(len(selected) == 1, "Ambiguous complete original library: " + name)
        externs += ["--extern", name + "=" + str(selected[0])]
    target = output / "log-append-reference"
    argv = [compiler, "--edition=2021", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
            output / "reference.rs", "-L", "dependency=" + str(libraries), *externs, "-o", target]
    command, stdout, stderr = append_original.execute(argv, output, "compile", timeout=60)
    require(command["exit_code"] == 0 and not command["timed_out"] and not stdout and not stderr,
            "Complete original event/progress append build failed")
    require(fixture() == (source, types, calls, classifier), "Original append source changed")
    require(identity(compiler) == {key: append_proof["tools"]["rustc"][key]
                                  for key in ("bytes", "sha256")}, "Exact Rust compiler changed")
    proof = {"schema": "trnm.original-worker-log-append.v1", "status": "PASS",
             "complete_main_sha256": log_original.MAIN_SHA256, "append_original": append_proof,
             "unchanged_functions": ["append_event", "append_progress", "append_json_line",
                                     *append_original.DECLARATIONS],
             "declarations": {name: identity(output / name) for name in
                              ("original-types.rs", "original-calls.rs", "original-classifier.rs", "worker_journal.rs")},
             "compiler_command": command, "artifact": identity(target),
             "complete_original_functions_compiled": True, "private_submission_implemented": False,
             "clock_dependent_ack_implemented": False, "whole_worker_native": False}
    save(output / "original-build.json", proof)
    return target, proof
