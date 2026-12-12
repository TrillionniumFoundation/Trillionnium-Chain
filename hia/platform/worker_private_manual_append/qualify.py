"""Complete native/manual Rust comparison and owned-client qualification."""
from pathlib import Path
import json
import os
import shutil
import struct
import subprocess
import time
from hia.platform.worker_journal_append import fixtures
from hia.tests.native_support import NativeModule
from . import cases
from .build import HERE, build, sources, identity, save
from .contract import require, digest
from .original import compile_original
from .observe import (CHILD_SECONDS, compile_client, pair, capture_files,
                      compare_files, verify_pair, verify_files)
from .concurrency import shared_mutex_pair, named_race_pair

NAMED_CASES = (("replace", cases.domain(6)), ("unlink", cases.standard(2)),
               ("early-unlink", cases.domain(2)))


def qualify_policy(directory):
    from .case_roster import policy_cases
    from .readback import POLICY_SCHEMA
    directory = Path(directory)
    directory.mkdir()
    rows = []
    with NativeModule(HERE / "policy.hepta", backend="selfhost", byte_exports=("f0",)) as native:
        for specification in policy_cases():
            line = bytes.fromhex(specification["line"])
            request = bytes.fromhex(specification["state"])
            expected = specification["expected"]
            arguments = [line, b"unchanged-output-canary", request]
            observed = native.call("f0", arguments, timeout=60).require_returned()
            require((observed.abi_status, observed.value, observed.arguments) == (0, expected, arguments),
                    "Actual genuine HIA policy mismatch: " + specification["name"])
            rows.append({**specification, "value": observed.value, "all_arguments_unchanged": True,
                         "observation": {"status": observed.status, "returncode": observed.returncode,
                             "abi_status": observed.abi_status,
                             "arguments": [value.hex() for value in observed.arguments],
                             "stderr": observed.stderr, "timeout_seconds": 60,
                             "artifact_sha256": native.artifact_sha256}})
        save(directory / "build.json", native.receipt)
        save(directory / "core.json", native.document)
        shutil.copy2(native.library, directory / "policy.so")
    save(directory / "cases.json", {"schema": POLICY_SCHEMA, "status": "PASS", "cases": rows,
         "build": identity(directory / "build.json"), "core": identity(directory / "core.json"),
         "artifact": identity(directory / "policy.so"),
         "actual_native_hia_executed": True, "original_transaction_compared_by_this_unit": False})
    return len(rows)


def consumer_pair(caller, original, native, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    observations = {}
    for role, library in (("original", original), ("native", native)):
        target = directory / role
        (target / "fs").mkdir(parents=True)
        capture_files(target, "before")
        inputs = {str(p): identity(p) for p in (Path(caller), Path(library))}
        argv = [str(caller), str(library), role, str(target / "fs")]
        start = time.monotonic()
        try:
            process = subprocess.run(argv, capture_output=True, timeout=CHILD_SECONDS,
                                     env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, close_fds=True)
            code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
        except subprocess.TimeoutExpired as error:
            code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
        (target / "stdout.raw").write_bytes(stdout)
        (target / "stderr.raw").write_bytes(stderr)
        capture_files(target, "after")
        receipt = {"argv": argv, "inputs": inputs, "exit_code": code, "timed_out": timed_out,
                   "timeout_seconds": CHILD_SECONDS, "seconds": time.monotonic() - start,
                   "stdout": identity(target / "stdout.raw"), "stderr": identity(target / "stderr.raw")}
        save(target / "observation.json", receipt)
        require(code == 0 and not timed_out and not stderr, "Ordinary private shared-context client failed")
        require(all(identity(p) == value for p, value in inputs.items()), "Ordinary private client input changed")
        observations[role] = stdout
    require(observations["native"] == observations["original"], "Complete original/native reusable client output differs")
    from .case_roster import consumer_codes
    expected = consumer_codes()
    require([int(row.split(b" ", 1)[0]) for row in observations["native"].splitlines()] == expected,
            "Complete shared-context recovery call sequence differs")
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    result = {"status": "PASS", "calls_per_role": len(expected), "complete_outputs_compared": True,
              "complete_before_after_bytes_compared": True, "same_singleton_reused_after_errors": True}
    save(directory / "comparison.json", result)
    return result


def _verify_observations(output):
    output = Path(output)
    proof = json.loads((output / "qualification.json").read_bytes())
    require(proof["source_inputs"] == proof["source_after"] == sources(),
            "Source interval differs from the actual private qualification")
    native_proof = json.loads((output / "native/build.json").read_bytes())
    require(identity(output / "native/owner.so") == native_proof["artifact"], "Actual native owner changed")
    from .build import inspect_product
    inspect_product(output / "native/owner.so", (output / "native/file/owner.elf").read_bytes(),
                    output / "native/policy.o")
    from .original import fixture
    original_proof = json.loads((output / "original/original-build.json").read_bytes())
    require(identity(output / "original/private-manual-reference.so") == original_proof["artifact"]
            and (output / "original/reference.rs").read_bytes() == fixture()[0],
            "Unchanged complete original private function or artifact differs")
    for name, value in original_proof["dependency_build"]["retained_dependency_inputs"].items():
        require(identity(output / "original/dependencies" / name)["sha256"] == value,
                "Pinned original private dependency changed")
    rows = []
    catalog = {"ordinary": cases.ordinary(proof["runtime_euid"]), "faults": cases.faults(),
               "capacity": cases.capacity()}
    for group, specifications in catalog.items():
        require(len(proof[group]) == len(specifications), "Complete source-owned case roster changed")
        for specification in specifications:
            directory = output / group / specification["name"]
            require(json.loads((directory / "case.json").read_bytes()) == specification,
                    "Source-owned private case differs")
            rows.append(verify_pair(directory))
    for kind, status in NAMED_CASES:
        directory = output / "named-inode" / kind
        row = verify_pair(directory)
        require(json.loads((directory / "case.json").read_bytes())["expect"] == status,
                "Source-owned named-inode outcome changed")
        for role in ("original", "native"):
            target = directory / role
            receipt = json.loads((target / "observation.json").read_bytes())
            controls = receipt["controls"]
            expected = b"old\n" if kind == "early-unlink" else b"old\nnew\n"
            require(identity(target / "held-inode.raw") == controls["held_inode_bytes"]
                    and (target / "held-inode.raw").read_bytes() == expected,
                    "Complete retained inode observation changed")
            require(controls["retained_links_after_action"] == (1 if kind == "replace" else 0),
                    "Actual named-inode link count changed")
            if kind == "early-unlink":
                require(controls["phase"] == "before-file-metadata" and "kernel_window" not in controls,
                        "Early-unlink privacy control no longer precedes metadata")
            else:
                window = controls["kernel_window"]
                trace = json.loads((target / "kernel-window.json").read_bytes())
                require(identity(target / "kernel-window.json") == window["trace"]
                        and controls["phase"] == "after-successful-file-sync"
                        and trace["registers_or_memory_modified"] is False
                        and trace["syscall_results_replaced"] is False
                        and trace["metadata"] == window["actual_file_metadata"]
                        and trace["file_sync"] == window["actual_file_sync"]
                        and trace["file_sync"]["syscall"] == 74 and trace["file_sync"]["return"] == 0
                        and controls["named_action_monotonic"] > trace["file_sync"]["observed_monotonic"]
                        and trace["metadata"]
                        and all(event["observed_monotonic"] < trace["file_sync"]["observed_monotonic"]
                                for event in trace["metadata"]),
                        "Actual metadata/sync/named-action interleaving changed")
        rows.append(row)
    for name in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"):
        directory = output / "consumers" / name
        require((directory / "original/stdout.raw").read_bytes() == (directory / "native/stdout.raw").read_bytes(),
                "Retained complete reusable consumer output differs")
        for label in ("before", "after"):
            compare_files(directory / "original", directory / "native", label)
        for role in ("original", "native"):
            receipt = json.loads((directory / role / "observation.json").read_bytes())
            require(receipt["exit_code"] == 0 and not receipt["timed_out"]
                    and receipt["timeout_seconds"] == CHILD_SECONDS, "Reusable client outcome/deadline changed")
            for stream in ("stdout", "stderr"):
                require(identity(directory / role / (stream + ".raw")) == receipt[stream],
                        "Complete reusable consumer stream changed")
    for label in ("before", "blocked", "after"):
        compare_files(output / "shared-mutex/original", output / "shared-mutex/native", label)
    for role in ("original", "native"):
        target = output / "shared-mutex" / role
        receipt = json.loads((target / "observation.json").read_bytes())
        require(receipt["exit_code"] == 0 and receipt["failure"] is None
                and receipt["timeout_seconds"] == CHILD_SECONDS
                and receipt["controls"]["parent_created_before_shared_mutex"]
                and receipt["controls"]["second_file_not_opened_while_first_mutex_held"],
                "Shared singleton interleaving observation differs")
        for stream in ("stdout", "stderr"):
            require(identity(target / (stream + ".raw")) == receipt[stream], "Shared mutex stream changed")
    result = {"status": "PASS", "comparison_pairs": len(rows), "consumer_pairs": 4,
              "shared_mutex_pairs": 1, "complete_file_contents_rechecked": True,
              "native_code_executed_by_readback": False}
    return result



def verify(output):
    from .readback import READBACK_SCHEMA, source_digest, validate
    contract = validate(output)
    observations = _verify_observations(output)
    require(source_digest(sources()) == contract["source_inputs_sha256"],
            "Source changed while reading complete private observations")
    result = {"schema": READBACK_SCHEMA, **observations, "contract": contract,
              "automatic_submission_implemented": False, "whole_worker_native": False,
              "production_activation": False, "historical_evidence_requalified": False}
    save(Path(output) / "verification.json", result)
    return result


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    native, native_proof = build(output / "native")
    original, original_proof = compile_original(output / "original")
    kernel_cases = qualify_policy(output / "policy")
    clients = output / "clients"
    clients.mkdir()
    caller = clients / "caller"
    compile_client(HERE / "qualification/caller.c", caller)
    results = {}
    for group, specifications in (("ordinary", cases.ordinary()), ("faults", cases.faults()),
                                   ("capacity", cases.capacity())):
        (output / group).mkdir()
        results[group] = [pair(caller, original, native, specification, output / group / specification["name"])
                          for specification in specifications]
    (output / "named-inode").mkdir()
    races = []
    for kind, status in NAMED_CASES:
        specification = fixtures.case("named-" + kind, b"new", b"old\n", race=kind, expect=status)
        races.append(named_race_pair(caller, original, native, specification, output / "named-inode" / kind))
    thread_client = clients / "thread-client"
    compile_client(HERE / "qualification/thread_client.c", thread_client, threads=True)
    shared_mutex = shared_mutex_pair(thread_client, original, native, output / "shared-mutex")
    consumers = {}
    for language, prefix in (("c", "c11"), ("c++", "cpp17")):
        for optimization in ("O0", "O2"):
            name = prefix + "-" + optimization
            consumer = clients / name
            compile_client(HERE / "qualification/reuse_client.c", consumer,
                           language=language, optimization=optimization)
            consumers[name] = consumer_pair(consumer, original, native, output / "consumers" / name)
    after = sources()
    save(output / "source-after.json", after)
    require(before == after, "Complete private qualification source interval changed")
    proof = {"schema": "trnm.worker-private-manual-qualification.v2", "status": "PASS",
             "source_inputs": before, "source_after": after, "runtime_euid": os.geteuid(),
             "native": native_proof, "original": original_proof, "policy_cases": kernel_cases,
             **results, "named_inode": races, "shared_mutex": shared_mutex, "consumers": consumers,
             "complete_original_function_executed": True, "complete_file_contents_retained": True,
             "genuine_hia_domain_decisions": True, "one_shared_owner_context": True,
             "actual_capacity_bytes": 67108864, "record_count_cap": None,
             "child_timeout_seconds": CHILD_SECONDS, "runtime_host_business_proxy": False,
             "automatic_submission_implemented": False, "whole_worker_native": False,
             "allocator_panic_unwind_equivalence": False, "latency_parity_qualified": False,
             "production_activation": False}
    save(output / "qualification.json", proof)
    verify(output)
    return proof
