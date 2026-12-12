"""Fresh exact Rust 1.95 oracle for the complete active private manual path."""
from pathlib import Path
import re
from hia.platform.worker_journal_file import original as file_original
from .build import ROOT, HERE, identity, save
from .contract import ORIGINAL_SHA256, digest, require

ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs"


def fixture():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, "Complete active commit_salt.rs source changed")
    driver = (HERE / "rust_reference.rs").read_bytes()
    declarations = {}
    patterns = {
        "MAX_LOG_BYTES": rb"(?m)^const MAX_LOG_BYTES:[^\n]*\n",
        "LOCAL_OWNER": rb"(?m)^static LOCAL_OWNER:[^\n]*\n",
        "append_private_manual_submission":
            rb"(?ms)^pub\(crate\) fn append_private_manual_submission\(.*?^\}\n",
    }
    for name, pattern in patterns.items():
        matches = re.findall(pattern, raw)
        marker = ("include_original_" + name + "!();").encode()
        require(len(matches) == 1 and driver.count(marker) == 1,
                "Ambiguous complete original private declaration: " + name)
        declarations[name] = matches[0]
        driver = driver.replace(marker, matches[0])
    return driver, declarations


def compile_original(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    # This performs the existing strict environment guard, exact compiler checks,
    # freshly built anyhow/rustix locked dependency closure and unchanged-source fences.
    _, dependency_proof = file_original.compile_original(output / "dependencies")
    source, declarations = fixture()
    (output / "reference.rs").write_bytes(source)
    (output / "original-commit_salt.rs").write_bytes(ORIGINAL.read_bytes())
    libraries = output / "dependencies/dependency-target/debug/deps"
    compiler = Path(dependency_proof["tools"]["rustc"]["path"])
    externs = []
    for name in ("anyhow", "rustix"):
        candidates = list(libraries.glob("lib" + name + "-*.rlib"))
        require(len(candidates) == 1, "Ambiguous exact private oracle dependency: " + name)
        externs += ["--extern", name + "=" + str(candidates[0])]
    target = output / "private-manual-reference.so"
    argv = [compiler, "--edition=2021", "-Dwarnings", "--crate-type=cdylib", output / "reference.rs",
            "-L", "dependency=" + str(libraries), *externs, "-o", target]
    command, stdout, stderr = file_original.execute(argv, output, "compile", timeout=60)
    require(command["exit_code"] == 0 and not command["timed_out"] and not stdout and not stderr,
            "Unchanged complete private manual original failed to compile")
    require(fixture() == (source, declarations), "Original private source changed during compilation")
    require(identity(compiler) == {k: dependency_proof["tools"]["rustc"][k] for k in ("bytes", "sha256")},
            "Exact original Rust compiler changed")
    closure = dependency_proof["retained_dependency_inputs"]
    require(all(identity(output / "dependencies" / name)["sha256"] == value
                for name, value in closure.items()), "Original locked input changed")
    proof = {"schema": "trnm.original-worker-private-manual.v1", "status": "PASS",
             "complete_source_sha256": ORIGINAL_SHA256, "dependency_build": dependency_proof,
             "driver": identity(output / "reference.rs"),
             "unchanged_declarations": {name: {"bytes": len(raw), "sha256": digest(raw)}
                                        for name, raw in declarations.items()},
             "compiler_command": command, "artifact": identity(target),
             "complete_original_function_compiled": True, "shared_original_static_owner": True,
             "original_body_instrumented": False, "whole_worker_native": False}
    save(output / "original-build.json", proof)
    return target, proof
