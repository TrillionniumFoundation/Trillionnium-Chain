"""Qualify the complete v2 automatic operation, diagnostics and owner lifetime.

The unchanged complete Rust function remains the semantic and filesystem oracle.
The existing observer checks native v2 transport and release, then normalizes only
its version fields to reuse the frozen v1 comparison. Owned diagnostic payloads
are retained separately and checked against the independently qualified pure v2
entry. The lifetime client never reparses or rereads the source journal.
"""
from pathlib import Path
import argparse
import json
import lzma
import os
import shutil
import struct
import subprocess
import time

from hia.platform.worker_journal_append import fixtures
from hia.platform.worker_private_automatic_submission import cases, contract
from hia.platform.worker_private_automatic_submission import build as automatic_build
from hia.platform.worker_private_manual_submission import build as manual_build
from hia.platform.worker_private_automatic_submission.original import compile_original, fixture_source
from hia.platform.worker_private_automatic_submission.observe import (
    compile_client, pair, verify_pair, compare_files, verify_files, parse_reply,
    CHILD_SECONDS, ENVIRONMENT,
)
from hia.platform.worker_private_automatic_submission.qualify import consumer_pair, native_clock_refusal
from hia.platform.worker_private_automatic_submission.concurrency import (
    named_cases, mutation_cases, inode_pair, mixed_mutex_pair,
)
from .build_owner import HERE, build, sources, identity, save, inspect_product
from .owner_observer import write as write_observer
from .qualify_replay import load_native, native_call


def extra_cases():
    unrelated = b'[0,99,"",null,"","","","",""]\n'
    histories = [
        ("first-error-before-later", b"{}\nnull\n"),
        ("second-row-empty-string", unrelated + b'""\r\n'),
        ("third-row-unexpected", unrelated * 2 + b'"\\u0000\\n\\t\\ud83d\\ude42"\r\n'),
    ]
    for width in (4097, 65537, (1 << 20) + 37):
        histories.append(("wide-unexpected-" + str(width), b'"' + b"x" * width + b'"\n'))
        histories.append(("wide-position-" + str(width), b" " * width + b"null\n"))
    return [cases.specimen("owned-" + name, history, expect=cases.domain(9))
            for name, history in histories]


def inspect_capture(directory, specification, pure):
    directory = Path(directory)
    capture = directory / "native/owned-diagnostic.raw"
    expected_diagnostic = specification["expect"] == cases.domain(9)
    contract.require(capture.exists() == expected_diagnostic,
                     "Owned diagnostic presence differs: " + specification["name"])
    if not expected_diagnostic:
        return None
    raw = capture.read_bytes()
    contract.require(len(raw) >= 640, "Truncated owned diagnostic capture")
    words = struct.unpack_from("<40Q", raw)
    diagnostic = raw[320:]
    contract.require(words[:2] == (int.from_bytes(b"WPAUTO02", "little"), 2)
                     and words[3:5] == (3, 9) and words[34] == 8
                     and words[35] != 0 and words[35] % 4096 == 0
                     and words[36] >= words[37] == len(diagnostic)
                     and words[38] == int.from_bytes(b"WADOWN02", "little") and words[39] == 0
                     and words[12] == 1 and words[7] == 0,
                     "Invalid v2 owner/cleanup diagnostic capture")
    history = fixtures.materialize(specification["history"])
    request = bytearray(fixtures.materialize(specification["line"]))
    struct.pack_into("<Q", request, 40, len(history))
    status, expected, guards = native_call(pure, bytes(request) + history)
    contract.require(status == 8 and expected == diagnostic
                     and words[36] == len(history) + 320,
                     "Owned same-invocation diagnostic differs from pure v2")
    return {"status": "PASS", "name": specification["name"], "capture": identity(capture),
            "diagnostic_sha256": contract.digest(diagnostic), "bytes": len(diagnostic),
            "all_published_bytes_compared": True, "pure_call_guards": guards,
            "same_invocation_transport_checked": True,
            "independent_semantic_oracle_by_this_comparison": False}


def ownership_client(source, target, language, optimization):
    # compile_client already retains the actual compiler/fixture process receipts.
    return compile_client(source, target, language=language, optimization=optimization)


def run_lifetime(client, library, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    fs = directory / "fs"; fs.mkdir()
    inputs = {str(path): identity(path) for path in (client, library, HERE / "ownership_client.c",
                                                   HERE / "worker_private_automatic_submission_v2.h")}
    argv = [str(client), str(library), str(fs)]
    started = time.monotonic()
    try:
        process = subprocess.run(argv, capture_output=True, timeout=CHILD_SECONDS, env=ENVIRONMENT)
        code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    (directory / "stdout.raw").write_bytes(stdout); (directory / "stderr.raw").write_bytes(stderr)
    receipt = {"argv": argv, "inputs": inputs, "exit_code": code, "timed_out": timed_out,
               "timeout_seconds": CHILD_SECONDS, "seconds": time.monotonic() - started,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw")}
    save(directory / "observation.json", receipt)
    contract.require(code == 0 and not stderr and not timed_out, "v2 ownership client failed: " + str(directory))
    contract.require(all(identity(path) == value for path, value in inputs.items()), "Ownership inputs changed")
    result = json.loads(stdout)
    contract.require(result["status"] == "PASS" and all(value is True for key, value in result.items()
                                                     if key != "status"), "Ownership case refused")
    save(directory / "comparison.json", result)
    return result


def qualify(output):
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    before = sources(); save(output / "source-before.json", before)
    native, native_proof = build(output / "native")
    original, original_proof = compile_original(output / "original")
    clients = output / "clients"; clients.mkdir()
    source = write_observer(clients)
    caller = clients / "caller"; compile_client(source, caller)
    transport = {str(path): identity(path) for path in
                 (clients / "caller_common.h", clients / "caller.c", clients / "reuse_client.c",
                  clients / "thread_client.c")}
    pure_library, pure = load_native(output / "native/diagnostic/replay-v2.so",
                                    native_proof["diagnostic_dependency"]["artifact"])
    results, diagnostics = {}, []
    for group, rows in (("ordinary", cases.ordinary()), ("faults", cases.faults()),
                        ("capacity", cases.capacity()), ("owned-diagnostics", extra_cases())):
        (output / group).mkdir()
        results[group] = []
        for specification in rows:
            target = output / group / specification["name"]
            results[group].append(pair(caller, original, native, specification, target))
            observed = inspect_capture(target, specification, pure)
            if observed is not None:
                diagnostics.append(observed)
        print(json.dumps({"group": group, "status": "PASS", "cases": len(rows)}), flush=True)
    for group, rows in (("named-inode", named_cases()), ("metadata-mutation", mutation_cases())):
        (output / group).mkdir()
        results[group] = [inode_pair(caller, original, native, specification,
                                    output / group / specification["name"]) for specification in rows]
    thread = clients / "thread-client"
    compile_client(clients / "thread_client.c", thread, threads=True)
    mutex = {name: mixed_mutex_pair(thread, original, native, output / "shared-mutex" / name, first)
             for name, first in (("manual-first", False), ("automatic-first", True))}
    consumers, lifetime = {}, {}
    for language, prefix in (("c", "c11"), ("c++", "cpp17")):
        for optimization in ("O0", "O2"):
            name = prefix + "-" + optimization
            consumer = clients / ("reuse-" + name)
            compile_client(clients / "reuse_client.c", consumer, language=language, optimization=optimization)
            consumers[name] = consumer_pair(consumer, original, native, output / "consumers" / name)
            client = clients / ("ownership-" + name)
            ownership_client(HERE / "ownership_client.c", client, language, optimization)
            lifetime[name] = run_lifetime(client, native, output / "lifetime" / name)
    clock_refusal = native_clock_refusal(caller, native, output / "clock-refusal")
    contract.require(pure_library is not None and all(identity(path) == value for path, value in transport.items()),
                     "Test-only observer transport changed")
    after = sources(); save(output / "source-after.json", after)
    contract.require(before == after, "Complete v2 owner source interval changed")
    proof = {
        "schema": "trnm.worker-private-automatic-owner-qualification.v2", "status": "PASS",
        "source_inputs": before, "source_after": after, "runtime_euid": os.geteuid(),
        "native": native_proof, "original": original_proof, "observer_transport": transport,
        **results, "diagnostics": diagnostics, "shared_mutex": mutex,
        "consumers": consumers, "lifetime": lifetime, "clock_refusal": clock_refusal,
        "complete_original_function_executed": True, "complete_file_contents_retained": True,
        "complete_outer_error_messages_compared": True,
        "test_only_transport_version_normalization": True,
        "genuine_hia_business_decisions": True, "same_invocation_owned_diagnostic": True,
        "one_manual_automatic_context_and_statx_cache": True,
        "actual_capacity_bytes": cases.MAX_BYTES, "record_count_cap": None,
        "child_timeout_seconds": CHILD_SECONDS, "runtime_host_business_proxy": False,
        "owned_diagnostic_reparsed_by_runtime": False,
        "serde_typed_error_proved_by_this_owner_qualification": False,
        "allocator_panic_unwind_poisoning_equivalence": False,
        "whole_worker_native": False, "production_dispatch_changed": False,
        "production_activation": False, "latency_parity_qualified": False,
    }
    save(output / "qualification.json", proof)
    verify(output)
    return proof


def verify(output):
    output = Path(output)
    proof = json.loads((output / "qualification.json").read_bytes())
    contract.require(proof["source_inputs"] == proof["source_after"] == sources()
                     and json.loads((output / "source-before.json").read_bytes()) == proof["source_inputs"]
                     and json.loads((output / "source-after.json").read_bytes()) == proof["source_after"],
                     "Retained v2 source interval differs")
    native = json.loads((output / "native/build.json").read_bytes())
    contract.require(native == proof["native"] and identity(output / "native/owner.so") == native["artifact"],
                     "Retained v2 owner artifact/build changed")
    genuine = {"wpm_policy_hia": output / "native/v1/automatic/manual/policy.o",
               "wnow_millis_hia": output / "native/v1/automatic/clock/conversion.o",
               "wpav2_replay_hia": output / "native/diagnostic/replay-original.o"}
    genuine.update({entry: output / "native/v1/automatic" / (name + ".o")
                    for name, (_, entry) in automatic_build.KERNELS.items()})
    genuine.update({entry: output / "native/v1" / (name + ".o")
                    for name, (_, entry) in manual_build.KERNELS.items()})
    contract.require(inspect_product(output / "native/owner.so", genuine,
                     (output / "native/v1/automatic/manual/file/owner.elf").read_bytes()) == native["inspection"],
                     "Retained v2 owner complete linked text changed")
    for family in ("objects", "platform"):
        contract.require(all(identity(path) == value for path, value in native["link"][family].items()),
                         "Retained native link input changed")
    original = json.loads((output / "original/original-build.json").read_bytes())
    contract.require(original == proof["original"]
                     and identity(output / "original/private-automatic-reference.so") == original["artifact"]
                     and (output / "original/reference.rs").read_bytes() == fixture_source()[0],
                     "Retained unchanged full original changed")
    catalogs = {"ordinary": cases.ordinary(proof["runtime_euid"]), "faults": cases.faults(),
                "capacity": cases.capacity(), "owned-diagnostics": extra_cases(),
                "named-inode": named_cases(), "metadata-mutation": mutation_cases()}
    verified = []
    for group, specifications in catalogs.items():
        contract.require(len(specifications) == len(proof[group]), "v2 case roster changed")
        for specification, comparison in zip(specifications, proof[group]):
            directory = output / group / specification["name"]
            contract.require(json.loads((directory / "case.json").read_bytes()) == specification
                             and json.loads((directory / "comparison.json").read_bytes()) == comparison,
                             "Retained v2 case or comparison changed")
            verified.append(verify_pair(directory))
            if group in ("named-inode", "metadata-mutation"):
                verify_inode_controls(directory, specification)
    for diagnostic in proof["diagnostics"]:
        candidates = list(output.glob("*/" + diagnostic["name"] + "/native/owned-diagnostic.raw"))
        contract.require(len(candidates) == 1 and identity(candidates[0]) == diagnostic["capture"],
                         "Retained owned diagnostic changed")
        raw = candidates[0].read_bytes()[320:]
        contract.require(len(raw) == diagnostic["bytes"] and contract.digest(raw) == diagnostic["diagnostic_sha256"],
                         "Retained diagnostic extent changed")
    contract.require(all(identity(path) == value for path, value in proof["observer_transport"].items()),
                     "Retained test-only ABI observer changed")
    for name, expected in proof["lifetime"].items():
        directory = output / "lifetime" / name
        receipt = json.loads((directory / "observation.json").read_bytes())
        contract.require(receipt["exit_code"] == 0 and receipt["timed_out"] is False
                         and identity(directory / "stdout.raw") == receipt["stdout"]
                         and identity(directory / "stderr.raw") == receipt["stderr"]
                         and (directory / "stderr.raw").read_bytes() == b""
                         and json.loads((directory / "stdout.raw").read_bytes()) == expected
                         and all(identity(path) == value for path, value in receipt["inputs"].items()),
                         "Retained lifetime process changed")
    verify_clients(output, proof)
    result = {"status": "PASS", "cases": len(verified), "diagnostics": len(proof["diagnostics"]),
              "complete_file_contents_rechecked": True, "all_linked_hia_text_rechecked": True,
              "native_code_executed_by_readback": False}
    save(output / "verification.json", result)
    return result


def verify_inode_controls(directory, specification):
    for role in ("original", "native"):
        target = directory / role
        receipt = json.loads((target / "observation.json").read_bytes())
        controls = receipt["controls"]
        contract.require(receipt["failure"] is None, "Retained owned inode observation failed")
        retained = target / "held-inode.xz"
        contract.require(identity(retained) == {key: controls["held_inode"][key] for key in ("bytes", "sha256")},
                         "Retained held inode container changed")
        count = 0
        with lzma.open(retained, "rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                count += len(block)
        contract.require(count == controls["held_inode"]["raw_bytes"], "Retained held inode extent changed")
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
                             "Actual owned syscall observation identity changed")
            event = trace["file_sync"] if controls["phase"] == "after-successful-file-sync" else trace["selected_event"]
            contract.require(event["return"] == 0 and controls["action_monotonic"] > event["observed_monotonic"],
                             "Owned action no longer follows the real syscall")
    with lzma.open(directory / "original/held-inode.xz", "rb") as left, \
            lzma.open(directory / "native/held-inode.xz", "rb") as right:
        while True:
            a, b = left.read(1 << 20), right.read(1 << 20)
            contract.require(a == b, "Complete original/native held inode readback differs")
            if not a:
                break


def verify_clients(output, proof):
    refusal = output / "clock-refusal"
    receipt = json.loads((refusal / "observation.json").read_bytes())
    contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"]
                     and receipt["timeout_seconds"] == CHILD_SECONDS
                     and all(identity(path) == value for path, value in receipt["inputs"].items()),
                     "Explicit native clock-refusal evidence changed")
    for name in ("stdout", "stderr", "before", "after"):
        path = refusal / (name + (".raw" if name in ("stdout", "stderr") else ".json"))
        contract.require(identity(path) == receipt[name], "Clock-refusal observation changed")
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
            target = directory / role
            receipt = json.loads((target / "observation.json").read_bytes())
            contract.require(receipt["exit_code"] == 0 and receipt["failure"] is None
                             and receipt["timeout_seconds"] == CHILD_SECONDS
                             and receipt["controls"]["parent_created_before_mutex"]
                             and receipt["controls"]["second_file_not_opened"], "Mixed API lock readback differs")
            for stream in ("stdout", "stderr"):
                contract.require(identity(target / (stream + ".raw")) == receipt[stream], "Mixed API stream changed")
            contract.require(all(identity(path) == value for path, value in receipt["inputs"].items()),
                             "Mixed API input changed")
    for name in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"):
        directory = output / "consumers" / name
        contract.require(json.loads((directory / "comparison.json").read_bytes()) == proof["consumers"][name]
                         and (directory / "original/stdout.raw").read_bytes() ==
                             (directory / "native/stdout.raw").read_bytes(),
                         "Complete reusable consumer output changed")
        for label in ("before", "after"):
            compare_files(directory / "original", directory / "native", label)
        for role in ("original", "native"):
            target = directory / role
            receipt = json.loads((target / "observation.json").read_bytes())
            contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"]
                             and receipt["timeout_seconds"] == CHILD_SECONDS, "Consumer deadline changed")
            for stream in ("stdout", "stderr"):
                contract.require(identity(target / (stream + ".raw")) == receipt[stream], "Consumer stream changed")
            contract.require(all(identity(path) == value for path, value in receipt["inputs"].items()),
                             "Consumer input changed")



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    proof = verify(args.output) if args.verify else qualify(args.output)
    print(json.dumps({"status": proof["status"]}, sort_keys=True))
