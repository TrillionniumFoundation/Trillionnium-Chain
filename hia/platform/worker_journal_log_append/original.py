"""Compile unchanged active log append functions and their full original I/O."""
from pathlib import Path
import json
import re
from hia.platform.worker_journal_append import original as append_original
from hia.platform.worker_journal_append import verification as append_verification
from hia.platform.worker_journal_log_encode import original as log_original
from .build import HERE, ROOT, identity, require, save


def fixture(source_root=ROOT):
    source_root = Path(source_root)
    raw = (source_root / log_original.MAIN.relative_to(ROOT)).read_bytes()
    declarations = log_original.extract_declarations(raw)
    callsites = log_original.serialization_callsites(raw)
    wrapper = re.findall(rb"(?ms)^fn append_json_line\(.*?^\}\n", raw)
    require(len(wrapper) == 1, "Ambiguous complete original append_json_line")
    selected = ("WorkerEvent", "ProgressRecord")
    types = b"\n".join(declarations[name] for name in selected)
    calls = wrapper[0] + b"\n" + b"\n".join(callsites[name] for name in selected)
    original_driver = (source_root / append_original.HERE.relative_to(ROOT) / "rust_reference.rs").read_bytes()
    classifier = original_driver[original_driver.index(b"fn json_reason("):
                                 original_driver.index(b"fn bad_protocol(")]
    source = (source_root / HERE.relative_to(ROOT) / "rust_reference.rs").read_bytes()
    for marker, replacement in ((b"include_original_worker_types!();", types),
                                (b"include_original_append_calls!();", calls),
                                (b"include_original_error_classifier!();", classifier)):
        require(source.count(marker) == 1, "Ambiguous original log append source insertion")
        source = source.replace(marker, replacement)
    return source, types, calls, classifier


def compile_original(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    profile = append_original.current_graph.require_current_locks(ROOT)
    _, append_proof = append_original.compile_original(output / "append")
    require(append_verification.original_build(output / "append", ROOT) == append_proof,
            "Actual nested current append original readback differs")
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
    require(append_original.current_graph.require_current_locks(ROOT) == profile,
            "Current original log append dependency profile changed")
    proof = {"schema": "trnm.original-worker-log-append.v2", "status": "PASS",
             "dependency_profile": profile,
             "complete_main_sha256": log_original.MAIN_SHA256, "append_original": append_proof,
             "unchanged_functions": ["append_event", "append_progress", "append_json_line",
                                     *append_original.DECLARATIONS],
             "declarations": {name: identity(output / name) for name in
                              ("original-types.rs", "original-calls.rs", "original-classifier.rs", "worker_journal.rs")},
             "compiler_command": command, "artifact": identity(target),
             "complete_original_functions_compiled": True, "private_submission_implemented": False,
             "clock_dependent_ack_implemented": False, "whole_worker_native": False}
    save(output / "original-build.json", proof)
    verify_original(output, ROOT)
    return target, proof


def verify_original(output, source_root=ROOT, *, override=None):
    output, source_root = Path(output), Path(source_root)
    proof = json.loads((output / "original-build.json").read_bytes()) if override is None else override
    require(proof.get("schema") == "trnm.original-worker-log-append.v2" and proof.get("status") == "PASS",
            "Current log append original namespace required")
    require(proof.get("dependency_profile") == append_original.current_graph.require_current_locks(source_root),
            "Current log append original dependency profile differs")
    nested = append_verification.original_build(output / "append", source_root)
    require(json.dumps(proof["append_original"], sort_keys=True, allow_nan=False)
            == json.dumps(nested, sort_keys=True, allow_nan=False), "Actual nested original receipt differs")
    source, types, calls, classifier = fixture(source_root)
    expected = {"reference.rs": source, "original-types.rs": types, "original-calls.rs": calls,
                "original-classifier.rs": classifier,
                "worker_journal.rs": (output / "append/worker_journal.rs").read_bytes()}
    require(proof["complete_main_sha256"] == log_original.MAIN_SHA256
            and proof["unchanged_functions"] == ["append_event", "append_progress", "append_json_line",
                                                  *append_original.DECLARATIONS],
            "Exact active log append declaration roster differs")
    for name, raw in expected.items():
        require((output / name).read_bytes() == raw, "Retained exact log append source differs: " + name)
    require(proof["declarations"] == {name: identity(output / name) for name in expected if name != "reference.rs"},
            "Retained log append declarations differ")
    compiler = Path(nested["tools"]["rustc"]["path"])
    libraries = output / "append/dependency-target/debug/deps"
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        selected = list(libraries.glob("lib" + name + "-*.rlib"))
        require(len(selected) == 1, "Ambiguous retained original library: " + name)
        relative = selected[0].relative_to(output / "append").as_posix()
        require(relative in nested["rlibs"] and identity(selected[0]) == nested["rlibs"][relative],
                "Unbound retained original library: " + name)
        externs += ["--extern", name + "=" + str(selected[0])]
    target = output / "log-append-reference"
    argv = [compiler, "--edition=2021", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
            output / "reference.rs", "-L", "dependency=" + str(libraries), *externs, "-o", target]
    command = json.loads((output / "compile.command.json").read_bytes())
    require(json.dumps(proof["compiler_command"], sort_keys=True, allow_nan=False)
            == json.dumps(command, sort_keys=True, allow_nan=False)
            and command["argv"] == list(map(str, argv)) and command["cwd"] == str(ROOT)
            and type(command["exit_code"]) is int and command["exit_code"] == 0
            and command["timed_out"] is False and type(command["timeout_seconds"]) is int
            and command["timeout_seconds"] == 60, "Retained original compiler command differs")
    for stream in ("stdin", "stdout", "stderr"):
        raw = (output / ("compile." + stream + ".raw")).read_bytes()
        require(not raw and append_original.digest(raw) == command[stream + "_sha256"],
                "Retained original compiler stream differs")
    require(identity(compiler) == {key: nested["tools"]["rustc"][key] for key in ("bytes", "sha256")}
            and identity(target) == proof["artifact"], "Actual original compiler/artifact differs")
    require(proof["complete_original_functions_compiled"] is True
            and all(proof[field] is False for field in
                    ("private_submission_implemented", "clock_dependent_ack_implemented", "whole_worker_native")),
            "Original log append scope expanded")
    return proof
