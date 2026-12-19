"""Complete original/native typed manual calls and one shared private owner."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import time
from hia.platform.worker_journal_append import fixtures
from hia.platform.worker_private_automatic_submission import build as automatic_build
from . import cases, contract
from .build import HERE, build, sources, identity, save, KERNELS
from .original import compile_original, fixture_source
from .observe import (CHILD_SECONDS, ENVIRONMENT, compile_client, pair, execute, capture_files,
                      compare_files, verify_pair, verify_files, parse_reply)
from .concurrency import CASES as MUTEX_CASES, mutex_pair, verify_mutex
from .value_qualification import qualify_values, verify_values


def consumer_pair(caller, original, native, directory):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    outputs = {}
    for role, library in (("original", original), ("native", native)):
        target = directory / role; (target / "fs").mkdir(parents=True)
        capture_files(target, "before")
        inputs = {str(path): identity(path) for path in (Path(caller), Path(library))}
        argv = [str(caller), str(library), role, str(target / "fs")]
        start = time.monotonic()
        try:
            process = subprocess.run(argv, capture_output=True, timeout=CHILD_SECONDS, env=ENVIRONMENT, close_fds=True)
            code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
        except subprocess.TimeoutExpired as error:
            code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
        (target / "stdout.raw").write_bytes(stdout); (target / "stderr.raw").write_bytes(stderr)
        capture_files(target, "after")
        save(target / "observation.json", {"argv": argv, "inputs": inputs, "exit_code": code,
             "timed_out": timed_out, "timeout_seconds": CHILD_SECONDS, "seconds": time.monotonic() - start,
             "stdout": identity(target / "stdout.raw"), "stderr": identity(target / "stderr.raw")})
        contract.require(code == 0 and not timed_out and not stderr, "Reusable complete typed client failed: " + str(target))
        contract.require(all(identity(path) == value for path, value in inputs.items()), "Reusable typed input changed")
        outputs[role] = stdout
    contract.require(outputs["native"] == outputs["original"] and len(outputs["native"].splitlines()) == 24,
                     "Complete shared typed/raw/automatic reusable client output differs")
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    proof = {"status": "PASS", "calls_per_role": 24, "complete_outputs_compared": True,
             "complete_before_after_bytes_compared": True, "one_context_reused_across_three_apis": True}
    save(directory / "comparison.json", proof)
    return proof


def native_clock_refusal(caller, native, directory):
    directory = Path(directory); directory.mkdir()
    specification = cases.specimen("clock-os-refusal", expect=(6 << 32) | 5, clock_calls=1, clock_mode=2)
    save(directory / "case.json", specification)
    path, _ = fixtures.prepare(directory / "fs", specification)
    (directory / "path.raw").write_bytes(path); (directory / "request.raw").write_bytes(cases.arguments(specification))
    reply = execute(caller, native, "native", directory, specification)
    result = reply["result"]
    before, after = (verify_files(directory, label) for label in ("before", "after"))
    contract.require(reply["header"][1] == (6 << 32) | 5 and result[2:4] == [3, (6 << 32) | 5]
            and reply["header"][7] == 1 and result[4] > 0 and result[5] > 0 and result[6:8] == [0, 0]
            and result[8:11] == [int.from_bytes(b"WWCLKR01", "little"), 1, (6 << 32) | 5]
            and result[11:] == [0] * 21 and before["entries"] == after["entries"],
            "Typed clock error was converted into successful timestamp, serialization or file append")
    proof = {"status": "PASS", "explicit_clock_error_preserved": True, "both_template_outputs_present": True,
             "ordinary_original_Result_parity_claimed": False, "original_clock_panic_unwind_equivalence": False,
             "native_result": result}
    save(directory / "comparison.json", proof)
    return proof


def qualify(output):
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    before = sources(); save(output / "source-before.json", before)
    native, native_proof = build(output / "native")
    original, original_proof = compile_original(output / "original")
    values = qualify_values(output / "values")
    clients = output / "clients"; clients.mkdir()
    caller = clients / "caller"; compile_client(HERE / "qualification/caller.c", caller)
    results = {}
    for group, rows in (("ordinary", cases.ordinary()), ("private-frames", cases.private_frames()),
                        ("faults", cases.faults()), ("capacity", cases.capacity())):
        (output / group).mkdir()
        results[group] = [pair(caller, original, native, row, output / group / row["name"]) for row in rows]
    thread = clients / "thread-client"; compile_client(HERE / "qualification/thread_client.c", thread, threads=True)
    mutex = {name: mutex_pair(thread, original, native, output / "shared-mutex" / name, first, second)
             for name, first, second in MUTEX_CASES}
    consumers = {}
    for language, prefix in (("c", "c11"), ("c++", "cpp17")):
        for optimization in ("O0", "O2"):
            name = prefix + "-" + optimization; consumer = clients / name
            compile_client(HERE / "qualification/reuse_client.c", consumer, language, optimization)
            consumers[name] = consumer_pair(consumer, original, native, output / "consumers" / name)
    clock_refusal = native_clock_refusal(caller, native, output / "clock-refusal")
    after = sources(); save(output / "source-after.json", after)
    contract.require(before == after, "Complete typed manual qualification source interval changed")
    proof = {"schema": "trnm.worker-private-manual-submission-qualification.v1", "status": "PASS",
             "source_inputs": before, "source_after": after, "runtime_euid": os.geteuid(),
             "native": native_proof, "original": original_proof, "values": values,
             **results, "shared_mutex": mutex, "consumers": consumers, "clock_refusal": clock_refusal,
             "complete_original_function_executed": True, "complete_file_contents_retained": True,
             "genuine_hia_business_decisions": True, "one_context_and_statx_cache_for_three_apis": True,
             "manual_utf8_values_preserved_without_automatic_domain_validation": True,
             "both_templates_before_clock_before_serialization_before_append": True,
             "actual_capacity_bytes": cases.MAX_BYTES, "record_count_cap": None,
             "child_timeout_seconds": CHILD_SECONDS, "runtime_host_business_proxy": False,
             "clock_fixture_linked_into_runtime_owner": False, "whole_worker_native": False,
             "allocator_panic_unwind_poisoning_equivalence": False, "latency_parity_qualified": False,
             "production_activation": False}
    save(output / "qualification.json", proof)
    verify(output)
    return proof


def verify(output):
    output = Path(output); proof = json.loads((output / "qualification.json").read_bytes())
    contract.require(proof["source_inputs"] == proof["source_after"] == sources()
            and json.loads((output / "source-before.json").read_bytes()) == proof["source_inputs"]
            and json.loads((output / "source-after.json").read_bytes()) == proof["source_after"],
            "Complete typed manual retained source interval differs")
    native_proof = json.loads((output / "native/build.json").read_bytes())
    contract.require(native_proof == proof["native"] and identity(output / "native/owner.so") == native_proof["artifact"],
                     "Actual native typed artifact or build receipt changed")
    objects = {"wpm_policy_hia": output / "native/automatic/manual/policy.o",
               "wnow_millis_hia": output / "native/automatic/clock/conversion.o"}
    objects.update({entry: output / "native/automatic" / (name + ".o")
                    for name, (_, entry) in automatic_build.KERNELS.items()})
    objects.update({entry: output / "native" / (name + ".o") for name, (_, entry) in KERNELS.items()})
    contract.require(contract.inspect_product(output / "native/owner.so", objects,
                     (output / "native/automatic/manual/file/owner.elf").read_bytes()) == native_proof["inspection"],
                     "Final complete typed native composition changed")
    for family in ("objects", "platform"):
        contract.require(all(identity(name) == value for name, value in native_proof["link"][family].items()),
                         "Retained typed native link input changed")
    original = json.loads((output / "original/original-build.json").read_bytes())
    contract.require(original == proof["original"]
            and identity(output / "original/private-manual-submission-reference.so") == original["artifact"]
            and (output / "original/reference.rs").read_bytes() == fixture_source()[0],
            "Complete unchanged original typed source or artifact changed")
    verify_values(output / "values", proof["values"])
    rows = []
    catalogs = {"ordinary": cases.ordinary(proof["runtime_euid"]), "private-frames": cases.private_frames(),
                "faults": cases.faults(), "capacity": cases.capacity()}
    for group, specifications in catalogs.items():
        contract.require(len(proof[group]) == len(specifications), "Source-owned typed case roster changed")
        for specification, comparison in zip(specifications, proof[group]):
            directory = output / group / specification["name"]
            contract.require(json.loads((directory / "case.json").read_bytes()) == specification
                    and json.loads((directory / "comparison.json").read_bytes()) == comparison,
                    "Complete retained typed case or comparison changed")
            rows.append(verify_pair(directory))
    for name, first, second in MUTEX_CASES:
        verify_mutex(output / "shared-mutex" / name, proof["shared_mutex"][name], first, second)
    verify_clients(output, proof)
    result = {"status": "PASS", "comparison_pairs": len(rows), "consumer_pairs": 4, "mixed_mutex_pairs": 5,
              "complete_file_contents_rechecked": True, "native_code_executed_by_readback": False}
    save(output / "verification.json", result)
    return result


def verify_clients(output, proof):
    refusal = output / "clock-refusal"; receipt = json.loads((refusal / "observation.json").read_bytes())
    contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"] and receipt["timeout_seconds"] == CHILD_SECONDS
            and all(identity(path) == value for path, value in receipt["inputs"].items()), "Typed clock-refusal evidence changed")
    for name in ("stdout", "stderr", "before", "after"):
        file = refusal / (name + (".raw" if name in ("stdout", "stderr") else ".json"))
        contract.require(identity(file) == receipt[name], "Typed clock refusal complete observation changed")
    for label in ("before", "after"):
        verify_files(refusal, label)
    reply = parse_reply((refusal / "stdout.raw").read_bytes())
    contract.require(reply == json.loads((refusal / "reply.json").read_bytes())
            and reply["result"] == proof["clock_refusal"]["native_result"]
            and json.loads((refusal / "comparison.json").read_bytes()) == proof["clock_refusal"],
            "Explicit typed clock refusal readback differs")
    for name in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"):
        directory = output / "consumers" / name
        contract.require(json.loads((directory / "comparison.json").read_bytes()) == proof["consumers"][name]
                and (directory / "original/stdout.raw").read_bytes() == (directory / "native/stdout.raw").read_bytes()
                and len((directory / "native/stdout.raw").read_bytes().splitlines()) == 24,
                "Complete reusable typed consumer output changed")
        for label in ("before", "after"):
            compare_files(directory / "original", directory / "native", label)
        for role in ("original", "native"):
            target = directory / role; receipt = json.loads((target / "observation.json").read_bytes())
            contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"]
                    and receipt["timeout_seconds"] == CHILD_SECONDS, "Reusable typed consumer deadline changed")
            for stream in ("stdout", "stderr"):
                contract.require(identity(target / (stream + ".raw")) == receipt[stream], "Typed consumer stream changed")
            contract.require(all(identity(path) == value for path, value in receipt["inputs"].items()), "Typed consumer input changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--readback", action="store_true")
    args = parser.parse_args()
    result = verify(args.output) if args.readback else qualify(args.output)
    print(json.dumps({"status": result["status"], "output": str(Path(args.output).resolve())}))
