"""Fresh unchanged TaskExecutionLock and complete journal-helper Rust oracle."""
from pathlib import Path
import re
from hia.platform.worker_journal_lock import original as lock_original
from .build import ROOT, HERE, identity, save
from .contract import ORIGINAL_SHA256, digest, require

ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
DECLARATIONS = ("TaskExecutionLock", "TaskExecutionLock_Drop", "task_lock_path", "try_acquire_task_lock")
JOURNAL_DECLARATIONS = ("parent", "open_regular", "try_lock", "check_named_file", "try_lock_path")


def fixture():
    main = ORIGINAL.read_bytes()
    journal = lock_original.ORIGINAL.read_bytes()
    require(digest(main) == ORIGINAL_SHA256, "Complete active Worker main.rs changed")
    require(digest(journal) == lock_original.ORIGINAL_SHA256, "Complete active journal source changed")
    driver = (HERE / "rust_reference.rs").read_bytes()
    declarations = {}
    patterns = {
        "TaskExecutionLock": rb"(?ms)^pub\(crate\) struct TaskExecutionLock \{.*?^\}\n",
        "TaskExecutionLock_Drop": rb"(?ms)^impl Drop for TaskExecutionLock \{.*?^\}\n",
        "task_lock_path": rb"(?ms)^fn task_lock_path\(.*?^\}\n",
        "try_acquire_task_lock": rb"(?ms)^pub\(crate\) fn try_acquire_task_lock\(.*?^\}\n",
    }
    for name, pattern in patterns.items():
        found = re.findall(pattern, main)
        marker = ("include_original_" + name + "!();").encode()
        require(len(found) == 1 and driver.count(marker) == 1, "Ambiguous complete original task declaration: " + name)
        declarations[name] = found[0]
        driver = driver.replace(marker, found[0])
    for name in JOURNAL_DECLARATIONS:
        found = re.findall(rb"(?ms)^(?:pub\(crate\) )?fn " + name.encode() + rb"\(.*?^\}\n", journal)
        marker = ("include_journal_" + name + "!();").encode()
        require(len(found) == 1 and driver.count(marker) == 1, "Ambiguous complete original journal declaration: " + name)
        declarations["worker_journal::" + name] = found[0]
        driver = driver.replace(marker, found[0])
    return driver, declarations


def compile_original(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    # Reuse the existing exact Rust1.95, std::path sources and freshly built
    # retained locked dependency closure. No original body is instrumented.
    _, dependencies = lock_original.compile_original(output / "dependencies")
    source, declarations = fixture()
    (output / "reference.rs").write_bytes(source)
    (output / "original-main.rs").write_bytes(ORIGINAL.read_bytes())
    (output / "original-worker_journal.rs").write_bytes(lock_original.ORIGINAL.read_bytes())
    libraries = output / "dependencies/dependency-target/debug/deps"
    compiler = Path(dependencies["tools"]["rustc"]["path"])
    externs = []
    for name in ("anyhow", "rustix"):
        candidates = list(libraries.glob("lib" + name + "-*.rlib"))
        require(len(candidates) == 1, "Ambiguous exact task oracle dependency: " + name)
        externs += ["--extern", name + "=" + str(candidates[0])]
    target = output / "task-lock-reference.so"
    argv = [compiler, "--edition=2021", "-Dwarnings", "--crate-type=cdylib", output / "reference.rs",
            "-L", "dependency=" + str(libraries), *externs, "-o", target]
    command, stdout, stderr = lock_original.execute(argv, output, "compile", timeout=60)
    require(command["exit_code"] == 0 and not command["timed_out"] and not stdout and not stderr,
            "Complete unchanged original TaskExecutionLock failed to compile")
    require(fixture() == (source, declarations), "Original task source changed during compilation")
    require(identity(compiler) == {k: dependencies["tools"]["rustc"][k] for k in ("bytes", "sha256")},
            "Exact original Rust compiler changed")
    require(all(identity(output / "dependencies" / name)["sha256"] == value
                for name, value in dependencies["retained_dependency_inputs"].items()),
            "Original locked dependency input changed")
    proof = {"schema": "trnm.original-worker-task-lock.v1", "status": "PASS",
             "complete_source_sha256": ORIGINAL_SHA256,
             "journal_source_sha256": lock_original.ORIGINAL_SHA256,
             "dependency_build": dependencies, "driver": identity(output / "reference.rs"),
             "unchanged_declarations": {name: {"bytes": len(raw), "sha256": digest(raw)}
                                        for name, raw in declarations.items()},
             "compiler_command": command, "artifact": identity(target),
             "complete_original_functions_compiled": True, "original_drop_unchanged": True,
             "original_body_instrumented": False, "whole_worker_native": False}
    save(output / "original-build.json", proof)
    return target, proof
