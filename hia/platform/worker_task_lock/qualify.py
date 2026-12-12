"""Complete original/native TaskExecutionLock filesystem and owner qualification."""
from pathlib import Path
import argparse
import copy
import json
import os
import subprocess
import sys
import time
from .build import ROOT, HERE, build, identity, save, sources, inspect_product
from .contract import require, ORIGINAL_SHA256
from .cases import CASES
from .original import compile_original, fixture
from .observe import comparable, comparable_tree, tree
from . import value_qualification

CHILD_SECONDS = 30
MUTATIONS = ("missing-case", "correlated-unlock-lie", "source-lie", "missing-drop",
             "missing-consumer", "whole-worker-claim", "artifact-lie")


def execute(argv, directory, *, env=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    try:
        run = subprocess.run(list(map(str, argv)), cwd=ROOT, env=env,
                             capture_output=True, timeout=CHILD_SECONDS)
        stdout, stderr, code, timeout = run.stdout, run.stderr, run.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timeout = error.stdout or b"", error.stderr or b"", None, True
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    receipt = {"argv": list(map(str, argv)), "cwd": str(ROOT), "exit_code": code,
               "timed_out": timeout, "timeout_seconds": CHILD_SECONDS,
               "elapsed_seconds": time.monotonic() - start,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw")}
    save(directory / "command.json", receipt)
    require(code == 0 and not timeout and not stderr,
            "Ordinary task-lock command failed: " + " ".join(map(str, argv)) + "\n" + stderr.decode(errors="replace"))
    return stdout


def consumer(directory, native, original):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    records = []
    for compiler_name, language, standard in (("cc", "c11", "c11"), ("c++", "c++17", "c++17")):
        compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
        for optimization in ("-O0", "-O2"):
            name = language.replace("+", "p") + optimization
            executable = directory / name
            command = [compiler, "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                       HERE / "qualification/reuse_client.c", "-ldl", "-o", executable]
            output = execute(command, directory / (name + "-compile"))
            require(not output, "Reusable consumer compiler emitted unexpected stdout")
            roles = {}
            for role, library in (("original", original), ("native", native)):
                private = directory / (name + "-" + role + "-fs")
                private.mkdir()
                stdout = execute([executable, library, role, private], directory / (name + "-" + role))
                roles[role] = json.loads(stdout)
            require(roles["original"] == roles["native"], "Independent ordinary C/C++ consumers disagree")
            records.append({"name": name, "language": language, "optimization": optimization,
                            "compiler": {"path": str(compiler), **identity(compiler)},
                            "executable": identity(executable), **roles})
    save(directory / "result.json", records)
    return records


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    native, native_proof = build(output / "native")
    original, original_proof = compile_original(output / "original")
    values = value_qualification.qualify(output / "path-values", original)
    consumers = consumer(output / "consumers", native, original)
    records = []
    for case in CASES:
        case_directory = output / "cases" / case["name"]
        case_directory.mkdir(parents=True)
        roles = {}
        for role, artifact in (("original", original), ("native", native)):
            private = case_directory / (role + "-fs")
            private.mkdir()
            stdout = execute([sys.executable, "-B", "-m", "hia.platform.worker_task_lock.observe",
                              "--backend", role, "--artifact", artifact, "--directory", private,
                              "--case", case["name"]], case_directory / role)
            roles[role] = json.loads(stdout)
        require(comparable(roles["original"]) == comparable(roles["native"]),
                "Complete original/native task behavior differs: " + case["name"])
        records.append({"name": case["name"], **roles, "same_original_result": True})
    after = sources()
    save(output / "source-after.json", after)
    require(before == after, "Task-lock qualification source changed during execution")
    proof = {"schema": "trnm.worker-task-lock-qualification.v1", "status": "PASS",
             "source_inputs": before, "source_after": after,
             "native": native_proof, "original": original_proof,
             "path_values": {"cases": len(values["cases"]), "result": identity(output / "path-values/result.json")},
             "consumers": consumers, "cases": records,
             "complete_task_lock_functions_compared": True, "whole_worker_native": False,
             "platform_isa_boundary": True, "runtime_host_business_proxy": False,
             "allocator_panic_unwind_equivalence": False, "production_activation": False,
             "fault_injection": False, "exploit_reproduction": False}
    save(output / "report.json", proof)
    validate(output)
    refused = []
    for name in MUTATIONS:
        changed = copy.deepcopy(proof)
        if name == "missing-case":
            changed["cases"].pop()
        elif name == "correlated-unlock-lie":
            for role in ("original", "native"):
                changed["cases"][0][role]["lifetime"]["retained_dup_explicit_unlock"] = False
        elif name == "source-lie":
            first = next(iter(changed["source_inputs"]))
            changed["source_inputs"][first]["sha256"] = "0" * 64
            changed["source_after"][first]["sha256"] = "0" * 64
        elif name == "missing-drop":
            changed["original"]["unchanged_declarations"].pop("TaskExecutionLock_Drop")
        elif name == "missing-consumer":
            changed["consumers"].pop()
        elif name == "whole-worker-claim":
            changed["whole_worker_native"] = True
        elif name == "artifact-lie":
            changed["native"]["artifact"]["sha256"] = "0" * 64
        try:
            validate(output, claim=changed)
        except (ValueError, KeyError, IndexError, TypeError):
            refused.append(name)
        else:
            raise ValueError("Task-lock readback admitted incomplete/correlated evidence: " + name)
    require(refused == list(MUTATIONS), "Incomplete task-lock readback controls")
    save(output / "readback-controls.json", {"status": "PASS", "refused": refused,
                                            "baseline_unchanged": json.loads((output / "report.json").read_text()) == proof})
    save(output / "readback.json", validate(output))
    return proof


def read_command(directory):
    directory = Path(directory)
    receipt = json.loads((directory / "command.json").read_text())
    require(receipt["exit_code"] == 0 and receipt["timed_out"] is False
            and receipt["timeout_seconds"] == CHILD_SECONDS,
            "Retained ordinary operation did not finish successfully")
    require(identity(directory / "stdout.raw") == receipt["stdout"]
            and identity(directory / "stderr.raw") == receipt["stderr"]
            and not (directory / "stderr.raw").read_bytes(), "Retained ordinary streams changed")
    return (directory / "stdout.raw").read_bytes()


def validate(output, *, claim=None):
    output = Path(output)
    proof = json.loads((output / "report.json").read_text()) if claim is None else claim
    require(proof["schema"] == "trnm.worker-task-lock-qualification.v1" and proof["status"] == "PASS",
            "Task-lock report schema/status differs")
    require(proof["complete_task_lock_functions_compared"] is True and proof["platform_isa_boundary"] is True,
            "Task-lock ownership boundary differs")
    for key in ("whole_worker_native", "runtime_host_business_proxy", "allocator_panic_unwind_equivalence",
                "production_activation", "fault_injection", "exploit_reproduction"):
        require(proof[key] is False, "Unsupported task-lock claim: " + key)
    expected_sources = sources()
    require(proof["source_inputs"] == proof["source_after"] == expected_sources,
            "Exact task-lock qualification source differs")
    require(json.loads((output / "source-before.json").read_text()) == expected_sources
            and json.loads((output / "source-after.json").read_text()) == expected_sources,
            "Retained source manifests differ")
    for name, value in expected_sources.items():
        require(identity(output / "native/source" / name) == value, "Retained task-lock source changed: " + name)
    native = json.loads((output / "native/build.json").read_text())
    require(proof["native"] == native and identity(output / "native/owner.so") == native["artifact"],
            "Native build identity differs")
    require(inspect_product(output / "native/owner.so", (output / "native/lock/owner.elf").read_bytes(),
                            output / "native/path.o") == native["inspection"], "Native HIA or embedded lock image changed")
    original = json.loads((output / "original/original-build.json").read_text())
    require(proof["original"] == original and original["complete_source_sha256"] == ORIGINAL_SHA256
            and original["original_drop_unchanged"] is True
            and identity(output / "original/task-lock-reference.so") == original["artifact"],
            "Complete original TaskExecutionLock identity differs")
    source, declarations = fixture()
    require((output / "original/reference.rs").read_bytes() == source
            and set(original["unchanged_declarations"]) == set(declarations),
            "Original task Drop/path/acquisition/helper declaration missing")
    require(identity(output / "path-values/result.json") == proof["path_values"]["result"],
            "Retained path-value report changed")
    values = json.loads((output / "path-values/result.json").read_text())
    require(value_qualification.validate(output / "path-values", values)["cases"] == proof["path_values"]["cases"],
            "Path-value corpus incomplete")
    require(values["original_artifact"] == original["artifact"], "Path oracle is not the complete original build")
    require(len(proof["cases"]) == len(CASES), "Missing complete ordinary filesystem case")
    for spec, record in zip(CASES, proof["cases"], strict=True):
        require(record["name"] == spec["name"] and record["same_original_result"] is True,
                "Ordinary scenario order or result changed")
        directory = output / "cases" / spec["name"]
        for role in ("original", "native"):
            actual = json.loads(read_command(directory / role))
            require(record[role] == actual and actual["case"] == spec
                    and actual["artifact"] == proof[role]["artifact"] and actual["status"] == "PASS",
                    "Ordinary retained execution disagrees with claimed result")
            require(tree(directory / (role + "-fs")) == actual["after"], "Actual retained filesystem changed")
            require(actual["operations"][0]["status"] == spec["expected"], "Original operation status differs")
            if spec["expected"] == 0:
                require(len(actual["operations"]) == 5 and len(actual["snapshots"]) == 2
                        and all(actual["lifetime"].values()) and len(actual["lifetime"]) == 6,
                        "Explicit unlock/live ownership qualification is incomplete")
                require(all(row.get("actual_fd_closed") is True for row in actual["operations"]
                            if row["action"] == "release"), "Owned descriptor remained live")
                if role == "native":
                    require(all(row["native_owner_maps_after"] == [] for row in actual["operations"]
                                if row["action"] == "release"), "Released owner allocation remained mapped")
            else:
                require(len(actual["operations"]) == 1 and actual["snapshots"] == [] and actual["lifetime"] == {},
                        "Refused operation published a live owner")
        require(comparable(record["native"]) == comparable(record["original"]), "Complete ordinary pair differs")
    consumers = json.loads((output / "consumers/result.json").read_text())
    require(proof["consumers"] == consumers and len(consumers) == 4,
            "Independent C11/C++17 optimizer consumer corpus incomplete")
    require([(row["language"], row["optimization"]) for row in consumers]
            == [(language, optimization) for language in ("c11", "c++17") for optimization in ("-O0", "-O2")],
            "Independent consumer roster differs")
    for row in consumers:
        name = row["name"]
        require(identity(output / "consumers" / name) == row["executable"], "Reusable consumer artifact changed")
        require(not read_command(output / "consumers" / (name + "-compile")), "Consumer compile stdout differs")
        for role in ("original", "native"):
            actual = json.loads(read_command(output / "consumers" / (name + "-" + role)))
            require(actual == row[role] and actual["status"] == "PASS" and actual["repeated_owners"] == 32
                    and all(value is True for key, value in actual.items() if key not in ("status", "repeated_owners")),
                    "Reusable consumer ownership proof differs")
        require(row["original"] == row["native"], "Reusable complete original/native result differs")
    return {"schema": "trnm.worker-task-lock-readback.v1", "status": "PASS",
            "filesystem_cases": len(CASES), "path_values": proof["path_values"]["cases"],
            "consumers": 4, "source_files": len(expected_sources), "whole_worker_native": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--readback", action="store_true")
    args = parser.parse_args()
    result = validate(args.output) if args.readback else qualify(args.output)
    print(json.dumps({"status": result["status"], "output": args.output}))
