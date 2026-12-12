"""Fresh complete original file-to-accepted-set and membership observer."""
from pathlib import Path
import json
import os
import re
from hia.platform.worker_journal_ack_lookup.build import ROOT, identity, require, save
from hia.platform.worker_journal_typed_read import original as typed_original
from hia.platform.worker_journal_ingress_decode import original as ingress_original
from hia.platform.worker_journal_typed_read import verification as typed_verification
from hia.platform.worker_journal_next_task.dependency_profile import profile as dependency_profile, require_current_locks

HERE = Path(__file__).resolve().parent
MAIN_SHA256 = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"


def source():
    main = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
    require(identity(main)["sha256"] == MAIN_SHA256, "Original Worker source changed")
    raw = main.read_bytes()
    functions = {}
    for name in ("load_ack_records", "load_acked", "is_task_acked"):
        found = re.findall(rb"(?ms)^(?:pub\(crate\) )?fn " + name.encode() + rb"\(.*?^\}\n", raw)
        require(len(found) == 1, "Ambiguous original Worker operation: " + name)
        functions[name] = found[0]
    typed_driver, journal, types, declarations = typed_original.fixture_source()
    failure = re.findall(rb"(?ms)^fn failure\(.*?^\}\n", typed_driver)
    require(len(failure) == 1, "Original observation error transport is ambiguous")
    driver = (HERE / "rust_reference.rs").read_bytes()
    for marker, replacement in ((b"/* ORIGINAL_TYPES */", types),
                                (b"/* ORIGINAL_FUNCTIONS */", b"\n".join(functions.values())),
                                (b"/* OBSERVATIONAL_FAILURE */", failure[0])):
        require(driver.count(marker) == 1, "Original observer source marker differs")
        driver = driver.replace(marker, replacement)
    return driver, journal, functions, declarations


def compile_original(output):
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    current_profile = require_current_locks(ROOT)
    before = source()
    driver, journal, functions, declarations = before
    (out / "reference.rs").write_bytes(driver)
    (out / "worker_journal.rs").write_bytes(journal)
    # This builds and pins the original complete read<T> and its exact locked
    # Serde/rustix dependency graph; that observer is retained but not executed.
    _, typed_proof = typed_original.compile_original(out / "typed-original")
    graph = out / "typed-original/locked-graph/dependency-target/debug/deps"
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        found = list(graph.glob("lib" + name + "-*.rlib"))
        require(len(found) == 1, "Ambiguous original locked library: " + name)
        externs += ["--extern", name + "=" + str(found[0])]
    rustc = Path(typed_proof["locked_graph"]["tools"]["rustc"]["path"])
    executable = out / "ack-lookup-reference"
    argv = [rustc, "--edition=2021", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
            out / "reference.rs", "-L", "dependency=" + str(graph), *externs, "-o", executable]
    stdout, stderr, command = ingress_original.run(out, "compile-lookup", argv, cwd=ROOT,
        env={**os.environ, "RUSTC": str(rustc)}, timeout=60)
    require(not stdout and not stderr, "Original file-to-set observer compilation differs")
    require(source() == before, "Original source changed during compilation")
    require(require_current_locks(ROOT) == current_profile, "Current lookup dependency profile changed")
    proof = {"schema": "trnm.original-worker-journal-ack-lookup.v2", "status": "PASS",
             "dependency_profile": current_profile,
             "source_main_sha256": MAIN_SHA256, "driver": identity(out / "reference.rs"),
             "journal": identity(out / "worker_journal.rs"), "typed_original": typed_proof,
             "original_function_bytes": {name: len(raw) for name, raw in functions.items()},
             "unchanged_operations": list(functions), "journal_declarations": declarations,
             "compiler_command": command, "artifact": identity(executable),
             "preceding_read_boundary": "complete original filesystem reader",
             "original_hashset_iteration_order_claimed": False}
    save(out / "original-build.json", proof)
    save(out / "original-readback.json", verify_original(out))
    return executable, proof


def verify_original(directory, *, override=None):
    """Admit this current reference's retained inputs without executing a product."""
    directory = Path(directory)
    proof = json.loads((directory / "original-build.json").read_bytes()) if override is None else override
    require(proof.get("schema") == "trnm.original-worker-journal-ack-lookup.v2"
            and proof.get("dependency_profile") == require_current_locks(ROOT) == dependency_profile(),
            "Current original lookup identity/profile differs")
    driver, journal, functions, declarations = source()
    require(proof["status"] == "PASS" and proof["source_main_sha256"] == MAIN_SHA256
            and proof["original_function_bytes"] == {name: len(raw) for name, raw in functions.items()}
            and proof["unchanged_operations"] == list(functions)
            and proof["journal_declarations"] == declarations
            and proof["preceding_read_boundary"] == "complete original filesystem reader"
            and proof["original_hashset_iteration_order_claimed"] is False,
            "Current original lookup operation/scope differs")
    require((directory / "reference.rs").read_bytes() == driver
            and (directory / "worker_journal.rs").read_bytes() == journal
            and identity(directory / "reference.rs") == proof["driver"]
            and identity(directory / "worker_journal.rs") == proof["journal"],
            "Current original lookup source differs")
    typed = typed_verification.verify_original(directory / "typed-original", ROOT)
    require(typed_verification.same_record(typed, proof["typed_original"]),
            "Current original typed dependency differs")
    tool = typed["locked_graph"]["tools"]["rustc"]
    rustc = Path(tool["path"])
    require(identity(rustc) == {key: tool[key] for key in ("bytes", "sha256")},
            "Current original lookup compiler bytes changed")
    graph = directory / "typed-original/locked-graph/dependency-target/debug/deps"
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        selected = list(graph.glob("lib" + name + "-*.rlib"))
        require(len(selected) == 1, "Ambiguous current lookup library: " + name)
        externs += ["--extern", name + "=" + str(selected[0])]
    executable = directory / "ack-lookup-reference"
    expected = [rustc, "--edition=2021", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
                directory / "reference.rs", "-L", "dependency=" + str(graph), *externs, "-o", executable]
    command = json.loads((directory / "compile-lookup.command.json").read_bytes())
    require(typed_verification.same_record(command, proof["compiler_command"])
            and command["argv"] == list(map(str, expected))
            and type(proof["compiler_command"]["exit_code"]) is int
            and type(command["exit_code"]) is int and command["exit_code"] == 0
            and command["timed_out"] is False and command["timeout_seconds"] == 60,
            "Current original lookup compiler command differs")
    for stream in ("stdout", "stderr"):
        path = directory / ("compile-lookup." + stream + ".raw")
        require(identity(path) == command[stream] and not path.read_bytes(),
                "Current original lookup compiler stream differs")
    require(identity(executable) == proof["artifact"], "Current original lookup artifact differs")
    return {"schema": "trnm.worker-ack-lookup-original-readback.v1", "status": "PASS",
            "original_build": identity(directory / "original-build.json"),
            "dependency_profile": dependency_profile(), "semantic_qualification": False}
