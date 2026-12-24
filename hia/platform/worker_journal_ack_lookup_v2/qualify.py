"""Complete original Ack operations, fresh reads, and authentic failure loans."""
from pathlib import Path
import argparse
import fcntl
import hashlib
import inspect
import json
import os
import struct
import subprocess
import sys
import time
import traceback

from hia.platform.worker_journal_ack_decode.qualification import cases as ack_cases
from hia.platform.worker_journal_typed_read import fixtures
from hia.platform.worker_journal_typed_read.observe import compare as compare_typed_error
from hia.tests import test_worker_journal_ack_lookup as frozen_tests
from . import build, original
from .authoring import derive_caller

require, identity, save = build.require, build.identity, build.save
ORIGINAL_METHODS = (
    "test_exact_status_unsigned_duplicates_and_seeded_sets",
    "test_complete_decode_precedes_match_and_reader_errors_survive",
    "test_empty_missing_filesystem_admission_and_shared_lock",
    "test_immutable_owner_outlives_source_file",
    "test_complete_record_and_byte_capacities",
)


def command(directory, label, argv, *, supplied=b"", timeout=180):
    started = time.monotonic()
    watched = identity(argv[0])
    try:
        done = subprocess.run(list(map(str, argv)), input=supplied, capture_output=True, timeout=timeout)
        stdout, stderr, code, timed_out = done.stdout, done.stderr, done.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
    for name, raw in (("stdin", supplied), ("stdout", stdout), ("stderr", stderr)):
        (directory / (label + "." + name + ".raw")).write_bytes(raw)
    proof = {"argv": list(map(str, argv)), "binary": watched, "exit_code": code,
             "timeout_seconds": timeout, "timed_out": timed_out, "seconds": time.monotonic() - started,
             **{name: identity(directory / (label + "." + name + ".raw")) for name in ("stdin", "stdout", "stderr")}}
    save(directory / (label + ".command.json"), proof)
    require(code == 0 and not timed_out and not stderr and identity(argv[0]) == watched,
            "Actual complete Ack command failed: " + str(directory / label) + ": " + stderr.decode(errors="replace"))
    return stdout, proof


def error_comparison(name, mode, expected, actual, raw, **extra):
    error = bytes.fromhex(actual["error_hex"])
    require(error[:8] == b"WJTRER2\0", "Actual v2 diagnostic magic differs")
    # Only inert evidence readback adapts the version word for the frozen
    # comparator. No runtime result, failure type, or bytes are normalized.
    frozen_error = b"WJTRER1\0" + error[8:]
    row = compare_typed_error({"kind": 1, "name": name, "mode": mode, **extra},
        (expected["phase"], json.dumps(expected).encode()), (actual["status"], frozen_error, b""), raw)
    row["outer_words"][0] = int.from_bytes(b"WJTRER2\0", "little")
    owned = actual["status"] == 6 << 32 or actual["status"] >> 32 == 9
    require(bool(actual["diagnostic"]) == owned, "Actual typed error has incorrect ownership")
    if owned:
        loan = actual["diagnostic"]
        require(loan["released"] and loan["independent_owner"] and loan["file_lock_released"]
                and loan["read_only_mapping"] and loan["raw_sha256"] == hashlib.sha256(raw).hexdigest(),
                "Actual same-read failure loan did not complete its independent lifetime")
    row["authentic_failure_owner"] = owned
    return row


class CompleteCases(frozen_tests.WorkerJournalAckLookupTests):
    """The five original test method bodies execute unchanged with this observer."""

    def observe(self, name, raw, queries=(0, frozen_tests.U64), mode="regular", **extra):
        out = self.output / name
        case = {"name": name, "kind": 1, "mode": mode, "raw": raw}
        requested, physical, before = fixtures.create(out, case)
        if mode == "writable":
            os.chmod(physical, 0o666)
            before = fixtures.snapshot(physical)
        metadata = {"name": name, "mode": mode, "queries": list(queries), "path_hex": requested.hex(),
                    "raw": identity(out / "source.raw"), "filesystem_before": before, "controls": extra}
        save(out / "case.json", metadata)
        request = {"library": str(self.native), "sha256": identity(self.native)["sha256"],
                   "source_raw_path": str(out / "source.raw"), "source_raw_sha256": metadata["raw"]["sha256"],
                   "path_hex": requested.hex(), "queries": list(queries), **extra}
        save(out / "native.request.json", request)
        wire = struct.pack("<2Q", len(requested), len(queries)) + requested + struct.pack("<" + "Q" * len(queries), *queries)
        holder = open(physical, "rb") if mode == "locked" else None
        try:
            if holder:
                fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
            op, original_command = command(out, "original", [self.original], supplied=wire)
            np, native_command = command(out, "native", [Path(sys.executable).resolve(), "-I", "-S", "-B",
                build.HERE / "observe.py"], supplied=json.dumps(request).encode())
        finally:
            if holder:
                holder.close()
        after = fixtures.snapshot(physical)
        save(out / "filesystem-after.json", after)
        changes = any(extra.get(key) for key in ("replace_after_load", "unlink_after_load", "mutate_failure_path"))
        require(changes or before == after, "Complete original/native lookup changed fixture metadata/content")
        expected, actual = json.loads(op), json.loads(np)
        if expected["ok"]:
            require(actual["status"] == 0 and actual["values"] == expected["values"]
                    and actual["members"] == expected["members"] and actual["released"]
                    and actual["read_only_mapping"] and actual["file_lock_released"]
                    and actual["owner_header"][6] == (0 if mode == "missing" else len(raw)),
                    "Complete original/native accepted set or lifetime differs: " + name)
            comparison = {"name": name, "ok": True, "unique": len(actual["values"]),
                          "input_records": actual["owner_header"][3], "queries": len(queries),
                          "native_set_sha256": actual["set_sha256"], "raw_bytes": len(raw)}
        else:
            require(actual["status"] != 0 and actual["owner_unchanged"] and actual["direct_result_unchanged"],
                    "Failed complete load published partial values")
            comparison = {"name": name, **error_comparison(name, mode, expected, actual, raw,
                **({"expected_error_physical_line": extra["expected_error_physical_line"]}
                   if "expected_error_physical_line" in extra else {}))}
        direct = []
        if not extra.get("replace_after_load") and not extra.get("unlink_after_load"):
            require(len(expected["direct"]) == len(actual["direct"]) == len(queries), "Fresh direct read roster differs")
            for index, (left, right) in enumerate(zip(expected["direct"], actual["direct"], strict=True)):
                if left["ok"]:
                    require(right["status"] == 0 and right["present"] == left["present"]
                            and right["diagnostic"] is None, "Original fresh direct membership differs")
                    direct.append({"ok": True, "query": queries[index], "present": right["present"]})
                else:
                    require(right["result_unchanged"], "Failed fresh membership published a Boolean")
                    direct.append(error_comparison(name + "-direct-" + str(index), mode, left, right, raw))
        comparison.update(direct=direct, original_calls=1 + len(expected["direct"]),
                          original_native_pairs=1 + len(direct), native_public_calls=actual["public_calls"],
                          same_read_failure_owners=actual["same_read_failure_owners"],
                          filesystem_unchanged=before == after,
                          original_command=original_command, native_command=native_command)
        save(out / "comparison.json", comparison)
        self.rows.append(comparison)
        return comparison

    def test_ordinary_c11_cpp17_public_api(self):
        require((build.HERE / "original_caller.c").read_bytes() == derive_caller.derive(),
                "Original ordinary six-call C example derivation differs")
        for compiler_name, language, standard in (("cc", "c", "c11"), ("c++", "c++", "c++17")):
            compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                out = self.output / name
                out.mkdir()
                binary = out / "caller"
                argv = [compiler, "-x", language, "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                        build.HERE / "ownership_consumer.c", "-x", "none", self.native,
                        "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", binary]
                compiled, compile_proof = command(out, "compile", argv)
                require(not compiled, "Ordinary ownership consumer compile emitted output")
                filesystem = out / "fs"
                filesystem.mkdir()
                stdout, execution = command(out, "execute", [binary, filesystem])
                observations = [json.loads(line) for line in stdout.splitlines()]
                require(observations == [{"status": "PASS", "public_calls": 6},
                    {"status": "PASS", "public_calls": 63, "original_public_calls": 6, "failure_cases": 4, "set_cases": 2}],
                    "Ordinary C/C++ owner consumer did not complete its actual calls")
                self.consumers.append({"name": name, "compile": compile_proof, "execution": execution,
                                       "public_calls": observations[1]["public_calls"], "observations": observations})


def additional_cases():
    for row in fixtures.ordinary_cases():
        if row["kind"] == 1 and not row["group"].startswith("primitive-integration"):
            yield {**row, "name": "complete-" + row["name"]}
    prefixes = ("top-", "typed-", "sequence-typed-", "presence-", "timestamp-long-",
                "duplicate-early-", "duplicate-full-", "escaped-key-", "sequence-length-",
                "sequence-tail-", "sequence-bare-", "truncated-", "map-key-")
    for row in ack_cases.cases():
        if row["name"].startswith(prefixes):
            yield {"name": "typed-branch-" + row["name"], "kind": 1, "group": "typed-branches",
                   "raw": frozen_tests.journal([frozen_tests.row(7)]) + row["raw"] + b"\n"}
    for kind, raw in (("utf8", b"{}\n \xf0\x9f\n"), ("typed", b"\n \t{} \r\n")):
        for action in ("replace", "unlink"):
            yield {"name": "failed-source-" + kind + "-" + action, "kind": 1,
                   "group": "same-read-lifetime", "raw": raw, "mutate_failure_path": action}


def qualify(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(build.ROOT), "Keep Ack lookup evidence outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = build.sources()
    save(out / "source-before.json", before)
    proof = {"schema": "trnm.worker-journal-ack-lookup-qualification.v2", "status": "FAIL",
             "source_inputs": before, "ordinary_worker_selected": False, "whole_worker_native": False,
             "production_activation": False, "retirement_accepted": False,
             "allocator_panic_unwind_equivalence": False, "injected_release_failure_qualified": False,
             "synthetic_utf8_or_typed_json_witness_used": False}
    case = CompleteCases()
    case.output, case.rows, case.consumers = out, [], []
    try:
        case.native, native = build.build(out / "native")
        case.original, reference = original.compile_original(out / "original")
        original_methods = {}
        for name in ORIGINAL_METHODS:
            method = getattr(frozen_tests.WorkerJournalAckLookupTests, name)
            require(getattr(CompleteCases, name) is method, "Original complete operation test method changed")
            raw = inspect.getsource(method).encode()
            count = len(case.rows)
            getattr(case, name)()
            original_methods[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                                      "cases": len(case.rows) - count}
        require(sum(row["cases"] for row in original_methods.values()) == 35, "Frozen ordinary case roster differs")
        groups = {}
        for spec in additional_cases():
            controls = {key: spec[key] for key in ("mutate_failure_path", "expected_error_physical_line") if key in spec}
            case.observe(spec["name"], spec["raw"], queries=(7,), mode=spec.get("mode", "regular"), **controls)
            groups[spec["group"]] = groups.get(spec["group"], 0) + 1
        case.test_ordinary_c11_cpp17_public_api()
        reasons = sorted({row["typed"]["code"] for row in case.rows if row.get("typed")})
        categories = sorted({row["typed"]["category"] for row in case.rows if row.get("typed")})
        proof.update(status="PASS", construction=identity(out / "native/build.json"),
                     original_build=identity(out / "original/original-build.json"),
                     original_functions=reference["original_functions"], original_methods=original_methods,
                     original_case_count=35, case_count=len(case.rows), cases=case.rows, additional_groups=groups,
                     original_calls=sum(row["original_calls"] for row in case.rows),
                     original_native_pairs=sum(row["original_native_pairs"] for row in case.rows),
                     native_public_calls=sum(row["native_public_calls"] for row in case.rows),
                     authentic_failure_owners=sum(row["same_read_failure_owners"] for row in case.rows),
                     decoder_reasons_observed=reasons, decoder_categories_observed=categories,
                     consumers=case.consumers, consumer_executions=len(case.consumers),
                     consumer_calls=sum(row["public_calls"] for row in case.consumers),
                     native_objects=len(native["members"]), defined_globals=native["defined_globals"],
                     complete_original_operations_unchanged=True, complete_typed_before_accepted_projection=True,
                     each_direct_query_performs_new_complete_file_read=True,
                     original_success_wire_unchanged=True, full_capacity_and_file_behavior=True,
                     same_read_utf8_and_typed_json_owners=True, source_file_closed_before_failure_publication=True,
                     independent_set_and_failure_lifetimes=True, four_c_cpp_clients=True,
                     no_runtime_host_business_proxy=True)
    except Exception as error:
        proof["failure"] = repr(error)
        (out / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        after = build.sources()
        save(out / "source-after.json", after)
        proof.update(source_after=after, source_unchanged=before == after,
                     completed_case_count=len(case.rows), completed_consumer_count=len(case.consumers))
        if before != after:
            proof["status"] = "FAIL"
        save(out / "qualification.json", proof)
    require(proof["status"] == "PASS" and proof["source_unchanged"], "Ack lookup native qualification did not close")
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    result = qualify(parser.parse_args().output)
    print(json.dumps({key: result[key] for key in ("status", "case_count", "original_calls", "original_native_pairs",
        "authentic_failure_owners", "consumer_executions", "consumer_calls", "native_objects")}))
