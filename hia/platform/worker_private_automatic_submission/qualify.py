"""Full unchanged Rust/native automatic transactions and the shared manual owner."""
from pathlib import Path
import json
import lzma
import os
import shutil
import struct
import subprocess
import time
from hia.platform.worker_journal_append import fixtures
from hia.tests.native_support import NativeModule
from . import cases, contract
from .build import HERE, build, sources, identity, save, KERNELS
from .original import compile_original, fixture_source
from .observe import (CHILD_SECONDS, ENVIRONMENT, compile_client, pair, execute, capture_files,
                      compare_files, verify_pair, verify_files, parse_reply)
from .concurrency import named_cases, mutation_cases, inode_pair, mixed_mutex_pair


def qualify_policy(directory):
    directory = Path(directory); directory.mkdir()
    def state(operation, initial=0):
        raw = bytearray(96); struct.pack_into("<Q", raw, 0, operation); struct.pack_into("<Q", raw, 40, initial)
        return bytes(raw)
    frame = contract.request(7, cases.WORKER, cases.RESULT, cases.PROPOSED)
    with_history = bytearray(frame); struct.pack_into("<Q", with_history, 40, 1)
    checks = [("empty-history-admission", frame, state(0), 0, None),
              ("nonempty-history-request", bytes(with_history), state(0), 100, None),
              ("short-frame", frame[:47], state(0), 100, None),
              ("short-state", frame, state(0)[:95], 100, None),
              ("unknown-operation", frame, state(99), 100, None)]
    for size in (0, cases.MAX_BYTES - 1, cases.MAX_BYTES, cases.MAX_BYTES + 1, (1 << 64) - 1):
        checks.append(("initial-capacity-" + str(size), b"", state(1, size), 0 if size <= cases.MAX_BYTES else 4, None))
    vectors = [(b"", None), (bytes(range(128)), None), ("中文🙂é\U0010ffff".encode(), None),
        (b"\xc2\x80", None), (b"\xe0\xa0\x80", None), (b"\xed\x9f\xbf", None),
        (b"\xf0\x90\x80\x80", None), (b"\xf4\x8f\xbf\xbf", None),
        (b"x\xff", (1, 1)), (b"x\x80", (1, 1)), (b"x\xc0\x80", (1, 1)),
        (b"x\xe0\x80\x80", (1, 1)), (b"x\xed\xa0\x80", (1, 1)),
        (b"x\xf4\x90\x80\x80", (1, 1)), (b"x\xc2", (1, 0)),
        (b"x\xe2\x82", (1, 0)), (b"x\xf0\x90\x80", (1, 0)),
        (b"x\xe2(\xa1", (1, 1)), (b"x\xe2\x82(", (1, 2)),
        (b"x\xf0\x90\x80(", (1, 3)), (b"prefix\xf0(\x80\x80", (6, 1))]
    for i, (raw, diagnostic) in enumerate(vectors):
        checks.append(("utf8-diagnostic-" + str(i), raw, state(2), int(diagnostic is not None), diagnostic))
    observations, artifacts = {}, {}
    for backend in ("direct", "selfhost"):
        rows = []
        with NativeModule(HERE / "policy.hepta", backend=backend, byte_exports=("f0",)) as native:
            for name, raw, request, expected, diagnostic in checks:
                output = b"\xa7" * 33
                arguments = [raw, output, request]
                observed = native.call("f0", arguments, timeout=60).require_returned()
                wanted = output if diagnostic is None else struct.pack("<2Q", *diagnostic) + output[16:]
                contract.require((observed.abi_status, observed.value, observed.arguments) ==
                    (0, expected, [raw, wanted, request]), "Actual automatic HIA policy differs: " + name)
                rows.append({"name": name, "raw": raw.hex(), "state": request.hex(), "expected": expected,
                             "value": observed.value, "output": observed.arguments[1].hex(),
                             "borrowed_inputs_and_output_suffix_preserved": True})
            args = [b"\xff", b"\xa7" * 15, state(2)]
            observed = native.call("f0", args, timeout=60).require_returned()
            contract.require((observed.abi_status, observed.value, observed.arguments) == (0, 100, args),
                             "Short diagnostic output refusal changed caller allocations")
            rows.append({"name": "short-output", "value": 100, "all_arguments_unchanged": True})
            save(directory / (backend + "-build.json"), native.receipt)
            shutil.copy2(native.library, directory / (backend + ".so"))
            artifacts[backend] = identity(directory / (backend + ".so"))
        observations[backend] = rows
    contract.require(observations["direct"] == observations["selfhost"], "Actual native policy backends differ")
    save(directory / "cases.json", {"status": "PASS", "observations": observations, "artifacts": artifacts,
         "actual_native_hia_executed": True, "whole_original_transaction_compared_by_this_unit": False})
    return len(observations["selfhost"])


def consumer_pair(caller, original, native, directory):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    outputs = {}
    for role, library in (("original", original), ("native", native)):
        target = directory / role; (target / "fs").mkdir(parents=True)
        capture_files(target, "before")
        inputs = {str(p): identity(p) for p in (Path(caller), Path(library))}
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
        contract.require(code == 0 and not timed_out and not stderr, "Ordinary combined private owner client failed: " + str(target))
        contract.require(all(identity(p) == value for p, value in inputs.items()), "Combined private client input changed")
        outputs[role] = stdout
    contract.require(outputs["native"] == outputs["original"] and len(outputs["native"].splitlines()) == 18,
                     "Complete shared manual/automatic reusable client output differs")
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    proof = {"status": "PASS", "calls_per_role": 18, "complete_outputs_compared": True,
             "complete_before_after_bytes_compared": True, "one_context_reused_across_both_apis": True}
    save(directory / "comparison.json", proof)
    return proof


def native_clock_refusal(caller, native, directory):
    directory = Path(directory); directory.mkdir()
    specification = cases.specimen("clock-os-refusal", expect=(6 << 32) | 5, clock_calls=1, clock_mode=2)
    save(directory / "case.json", specification)
    path, _ = fixtures.prepare(directory / "fs", specification)
    (directory / "path.raw").write_bytes(path)
    (directory / "request.raw").write_bytes(fixtures.materialize(specification["line"]))
    _, reply, _, after = execute(caller, native, "native", directory, specification)
    result = reply["result"]
    contract.require(reply["header"][1] == (6 << 32) | 5 and result[2:5] == [15, 6, 5]
            and reply["header"][7] == 1 and result[7] == 0 and result[12:15] == [1, 0, 0]
            and result[26] == (6 << 32) | 5 and result[29:31] == [0, 0]
            and reply["salt"] == bytes(64).hex()
            and all(row.get("bytes", 0) == 0 for row in after["entries"].values()),
            "Clock OS refusal was converted into a successful zero timestamp or append")
    proof = {"status": "PASS", "explicit_clock_error_preserved": True, "ordinary_original_Result_parity_claimed": False,
             "original_clock_panic_unwind_equivalence": False, "native_result": result}
    save(directory / "comparison.json", proof)
    return proof


def qualify(output):
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    before = sources(); save(output / "source-before.json", before)
    native, native_proof = build(output / "native")
    original, original_proof = compile_original(output / "original")
    policy_cases = qualify_policy(output / "policy")
    clients = output / "clients"; clients.mkdir()
    caller = clients / "caller"; compile_client(HERE / "qualification/caller.c", caller)
    results = {}
    for group, rows in (("ordinary", cases.ordinary()), ("faults", cases.faults()), ("capacity", cases.capacity())):
        (output / group).mkdir()
        results[group] = [pair(caller, original, native, row, output / group / row["name"]) for row in rows]
    for group, rows in (("named-inode", named_cases()), ("metadata-mutation", mutation_cases())):
        (output / group).mkdir()
        results[group] = [inode_pair(caller, original, native, row, output / group / row["name"]) for row in rows]
    thread = clients / "thread-client"; compile_client(HERE / "qualification/thread_client.c", thread, threads=True)
    mutex = {name: mixed_mutex_pair(thread, original, native, output / "shared-mutex" / name, first)
             for name, first in (("manual-first", False), ("automatic-first", True))}
    consumers = {}
    for language, prefix in (("c", "c11"), ("c++", "cpp17")):
        for optimization in ("O0", "O2"):
            name = prefix + "-" + optimization; consumer = clients / name
            compile_client(HERE / "qualification/reuse_client.c", consumer, language=language, optimization=optimization)
            consumers[name] = consumer_pair(consumer, original, native, output / "consumers" / name)
    clock_refusal = native_clock_refusal(caller, native, output / "clock-refusal")
    after = sources(); save(output / "source-after.json", after)
    contract.require(before == after, "Complete automatic qualification source interval changed")
    proof = {"schema": "trnm.worker-private-automatic-qualification.v1", "status": "PASS",
             "source_inputs": before, "source_after": after, "runtime_euid": os.geteuid(),
             "native": native_proof, "original": original_proof, "policy_cases": policy_cases,
             **results, "shared_mutex": mutex, "consumers": consumers, "clock_refusal": clock_refusal,
             "complete_original_function_executed": True, "complete_file_contents_retained": True,
             "genuine_hia_business_decisions": True, "one_manual_automatic_context_and_statx_cache": True,
             "actual_capacity_bytes": cases.MAX_BYTES, "record_count_cap": None,
             "child_timeout_seconds": CHILD_SECONDS, "runtime_host_business_proxy": False,
             "clock_fixture_linked_into_runtime_owner": False, "whole_worker_native": False,
             "allocator_panic_unwind_poisoning_equivalence": False, "latency_parity_qualified": False,
             "production_activation": False}
    save(output / "qualification.json", proof)
    verify(output)
    return proof


def verify(output):
    output = Path(output)
    proof = json.loads((output / "qualification.json").read_bytes())
    contract.require(proof["source_inputs"] == proof["source_after"] == sources()
            and json.loads((output / "source-before.json").read_bytes()) == proof["source_inputs"]
            and json.loads((output / "source-after.json").read_bytes()) == proof["source_after"],
            "Complete automatic retained source interval differs")
    native_proof = json.loads((output / "native/build.json").read_bytes())
    contract.require(native_proof == proof["native"] and identity(output / "native/owner.so") == native_proof["artifact"],
                     "Actual native automatic artifact or build receipt changed")
    objects = {"wpm_policy_hia": output / "native/manual/policy.o",
               "wnow_millis_hia": output / "native/clock/conversion.o"}
    objects.update({entry: output / "native" / (name + ".o") for name, (_, entry) in KERNELS.items()})
    contract.require(contract.inspect_product(output / "native/owner.so", objects,
                     (output / "native/manual/file/owner.elf").read_bytes()) == native_proof["inspection"],
                     "Final complete native code composition changed")
    for family in ("objects", "platform"):
        contract.require(all(identity(name) == value for name, value in native_proof["link"][family].items()),
                         "Retained native link input changed")
    original = json.loads((output / "original/original-build.json").read_bytes())
    contract.require(original == proof["original"]
            and identity(output / "original/private-automatic-reference.so") == original["artifact"]
            and (output / "original/reference.rs").read_bytes() == fixture_source()[0],
            "Complete unchanged original artifact or source changed")
    rows = []
    catalogs = {"ordinary": cases.ordinary(proof["runtime_euid"]), "faults": cases.faults(),
                "capacity": cases.capacity(), "named-inode": named_cases(), "metadata-mutation": mutation_cases()}
    for group, specifications in catalogs.items():
        contract.require(len(proof[group]) == len(specifications), "Source-owned automatic case roster changed")
        for specification, comparison in zip(specifications, proof[group]):
            directory = output / group / specification["name"]
            contract.require(json.loads((directory / "case.json").read_bytes()) == specification
                    and json.loads((directory / "comparison.json").read_bytes()) == comparison,
                    "Complete retained automatic case or comparison changed")
            rows.append(verify_pair(directory))
            if group not in ("named-inode", "metadata-mutation"):
                continue
            for role in ("original", "native"):
                target = directory / role
                receipt = json.loads((target / "observation.json").read_bytes())
                controls = receipt["controls"]
                contract.require(receipt["failure"] is None, "Retained actual inode observation failed")
                retained = target / "held-inode.xz"
                contract.require(identity(retained) == {key: controls["held_inode"][key] for key in ("bytes", "sha256")},
                                 "Complete retained inode container changed")
                count = 0
                with lzma.open(retained, "rb") as stream:
                    for block in iter(lambda: stream.read(1 << 20), b""):
                        count += len(block)
                contract.require(count == controls["held_inode"]["raw_bytes"], "Complete retained inode extent changed")
                if specification["race"] == "early-unlink":
                    contract.require(controls["phase"] == "before-file-metadata"
                            and controls["retained_links_after_action"] == 0 and "kernel_window" not in controls,
                            "Early unlink no longer precedes privacy metadata")
                else:
                    window = controls["kernel_window"]
                    trace = json.loads((target / "kernel-window.json").read_bytes())
                    contract.require(identity(target / "kernel-window.json") == window["trace"]
                            and trace["registers_or_memory_modified"] is False
                            and trace["syscall_results_replaced"] is False and trace["metadata"],
                            "Actual owned syscall observation source or identity changed")
                    event = trace["file_sync"] if controls["phase"] == "after-successful-file-sync" else trace["selected_event"]
                    contract.require(event["return"] == 0 and controls["action_monotonic"] > event["observed_monotonic"],
                                     "Owned fixture action no longer follows the real selected syscall")
            with lzma.open(directory / "original/held-inode.xz", "rb") as left, lzma.open(directory / "native/held-inode.xz", "rb") as right:
                while True:
                    a, b = left.read(1 << 20), right.read(1 << 20)
                    contract.require(a == b, "Complete original/native held-inode readback differs")
                    if not a:
                        break
    verify_clients(output, proof)
    result = {"status": "PASS", "comparison_pairs": len(rows), "consumer_pairs": 4, "mixed_mutex_pairs": 2,
              "complete_file_contents_rechecked": True, "native_code_executed_by_readback": False}
    save(output / "verification.json", result)
    return result


def verify_clients(output, proof):
    policy = json.loads((output / "policy/cases.json").read_bytes())
    contract.require(policy["observations"]["direct"] == policy["observations"]["selfhost"]
            and len(policy["observations"]["selfhost"]) == proof["policy_cases"]
            and all(identity(output / "policy" / (backend + ".so")) == value
                    for backend, value in policy["artifacts"].items()), "Actual native HIA policy evidence changed")
    refusal = output / "clock-refusal"
    receipt = json.loads((refusal / "observation.json").read_bytes())
    contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"]
            and receipt["timeout_seconds"] == CHILD_SECONDS
            and all(identity(p) == value for p, value in receipt["inputs"].items()),
            "Explicit native clock-refusal evidence changed")
    for name in ("stdout", "stderr", "before", "after"):
        file = refusal / (name + (".raw" if name in ("stdout", "stderr") else ".json"))
        contract.require(identity(file) == receipt[name], "Explicit clock refusal complete observation changed")
    for label in ("before", "after"):
        verify_files(refusal, label)
    reply = parse_reply((refusal / "stdout.raw").read_bytes())
    contract.require(reply == json.loads((refusal / "reply.json").read_bytes())
            and reply["result"] == proof["clock_refusal"]["native_result"]
            and json.loads((refusal / "comparison.json").read_bytes()) == proof["clock_refusal"],
            "Explicit native clock refusal readback differs")
    for name, first in (("manual-first", False), ("automatic-first", True)):
        directory = output / "shared-mutex" / name
        contract.require(json.loads((directory / "comparison.json").read_bytes()) == proof["shared_mutex"][name]
                         and proof["shared_mutex"][name]["first_automatic"] == first,
                         "Mixed API synchronization case changed")
        for label in ("before", "blocked", "after"):
            compare_files(directory / "original", directory / "native", label)
        for role in ("original", "native"):
            target = directory / role; receipt = json.loads((target / "observation.json").read_bytes())
            contract.require(receipt["exit_code"] == 0 and receipt["failure"] is None
                    and receipt["timeout_seconds"] == CHILD_SECONDS
                    and receipt["controls"]["parent_created_before_mutex"]
                    and receipt["controls"]["second_file_not_opened"], "Mixed API lock readback differs")
            for stream in ("stdout", "stderr"):
                contract.require(identity(target / (stream + ".raw")) == receipt[stream], "Mixed API complete stream changed")
            contract.require(all(identity(p) == value for p, value in receipt["inputs"].items()), "Mixed API input changed")
    for name in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"):
        directory = output / "consumers" / name
        contract.require(json.loads((directory / "comparison.json").read_bytes()) == proof["consumers"][name]
                and (directory / "original/stdout.raw").read_bytes() == (directory / "native/stdout.raw").read_bytes(),
                "Complete reusable combined consumer output changed")
        for label in ("before", "after"):
            compare_files(directory / "original", directory / "native", label)
        for role in ("original", "native"):
            target = directory / role; receipt = json.loads((target / "observation.json").read_bytes())
            contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"]
                    and receipt["timeout_seconds"] == CHILD_SECONDS, "Reusable combined consumer deadline changed")
            for stream in ("stdout", "stderr"):
                contract.require(identity(target / (stream + ".raw")) == receipt[stream], "Combined consumer stream changed")
            contract.require(all(identity(p) == value for p, value in receipt["inputs"].items()), "Consumer input changed")
