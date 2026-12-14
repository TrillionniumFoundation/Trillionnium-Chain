"""Ordinary real-clock Ack comparison, exact history failures and owned loans."""
from pathlib import Path
import argparse
import json
import lzma
import os
import struct
import time

from hia.platform.build import new_output
from hia.platform.worker_journal_append import fixtures, observe
from hia.platform.worker_journal_append_v2 import qualify as append_qualification
from hia.platform.worker_journal_ack_encode.qualification import cases as dto
from hia.platform.worker_journal_ack_append_v2 import contract
from hia.platform.worker_journal_ack_append_v2.build import HERE, ROOT, build, identity, save, sources
from hia.platform.worker_journal_ack_append_v2.original import compile_original


def cases():
    seen = set()
    for specification in dto.cases(full_domain=False):
        if specification["group"] in ("private-refusal", "capacity"):
            continue
        raw = specification["raw"]
        key = raw[:96] + bytes(16) + raw[112:]
        if key in seen:
            continue
        seen.add(key)
        yield {"name": "dto-" + specification["name"], "record": raw.hex(),
               "path": b"nested/ack".hex(), "kind": "missing", "history": None}
    packet = dto.packet(ts=(1 << 128) - 1, task=(1 << 64) - 1,
                        strings=("accepted", "", "hash", None, "run"))
    for specification in fixtures.cases():
        selected = {key: value for key, value in specification.items()
                    if key in ("path", "kind", "history", "mode", "relative", "hold_lock", "release_after")}
        yield {**selected, "name": "filesystem-" + specification["name"], "record": packet.hex()}


def record_fields(raw):
    words = struct.unpack_from("<32Q", raw)
    strings = []
    for index in range(5):
        offset, count = words[16 + index * 2:18 + index * 2]
        strings.append(raw[256 + offset:256 + offset + count].decode("utf-8") if words[15] >> index & 1 else None)
    return words[14], strings


def execute(binary, specification, directory, mode, *, original):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    requested, physical = fixtures.prepare(directory / "fs", specification)
    record = bytes.fromhex(specification["record"])
    wire = struct.pack("<4Q", mode, len(requested), len(record), 0) + requested + record
    save(directory / "case.json", specification)
    row, stdout, stderr = observe.execute(binary, wire, directory, physical=physical,
        hold_lock=specification.get("hold_lock", False), release_after=specification.get("release_after"))
    contract.require(row["exit_code"] == 0 and not row["timed_out"], "Ordinary Ack call failed: " + specification["name"])
    if original:
        row.update(json.loads(stdout))
        row["diagnostic_owned"] = False
    else:
        contract.require(not stderr and len(stdout) >= 328, "Native Ack did not return its complete observation")
        words = list(struct.unpack_from("<41Q", stdout))
        result = words[2:22]
        contract.require(words[0] == int.from_bytes(b"WJAAN02\0", "little")
                         and len(stdout) == 328 + words[40] and result[0] == contract.MAGIC
                         and result[1] == 3 and result[3] == 0
                         and result[4] == int.from_bytes(b"WWCLKR01", "little") and result[5] == 3
                         and result[6] == 0 and result[10] == 0 and result[11] == 0
                         and words[22] <= result[9] <= words[23]
                         and result[12] == contract.append.MAGIC,
                         "Ack complete phase/clock/append result differs")
        row.update(status=words[1], detail=result[12:], lower_ms=words[22], upper_ms=words[23],
                   native_clock_ms=result[9], encoded_bytes=result[2], native_result=result)
        context, view = words[24:40], stdout[328:]
        owned = words[1] == 6 << 32 or words[1] >> 32 == 9 and result[17] == 2
        row["diagnostic_owned"] = owned
        if owned:
            history = fixtures.materialize(specification["history"])
            kind = 1 if words[1] == 6 << 32 else 2
            contract.require(context[0] == contract.append.CONTEXT_MAGIC and context[1] == kind
                             and context[2] == len(history) and context[3] <= len(history)
                             and context[4] == len(view) and len(view) <= len(history) - context[3]
                             and view == history[context[3]:context[3] + len(view)]
                             and context[5] >= 1 and context[6] == len(history) and context[7] == 67117056
                             and context[8] == words[1] and context[9:] == result[13:],
                             "Ack loan does not own its authentic failed bytes and exact context")
            if kind == 1:
                contract.require(context[3] == 0 and view == history, "Ack UTF-8 view is not the full original raw read")
            else:
                offset = context[3]
                tail = history[offset + len(view):]
                contract.require((offset == 0 or history[offset - 1:offset] == b"\n")
                                 and (tail.startswith(b"\n") or tail.startswith(b"\r\n")),
                                 "Ack JSON view no longer has the original untrimmed line extent")
                view.decode("utf-8", errors="strict")
            with lzma.open(directory / "diagnostic-view.raw.xz", "wb", preset=1) as stream:
                stream.write(view)
        else:
            contract.require(not any(context) and not view, "Ack returned an owner on a different outcome")
        row["diagnostic_context"] = context
        row["diagnostic_view"] = {"bytes": len(view), "sha256": contract.digest(view)}
    if row["status"] == 0:
        task, strings = record_fields(record)
        history = b"" if specification["history"] is None else fixtures.materialize(specification["history"])
        actual = Path(os.fsdecode(physical)).read_bytes()
        contract.require(actual.startswith(history) and actual.endswith(b"\n"), "Ack changed retained history or final LF")
        appended = actual[len(history):-1]
        value = json.loads(appended)
        timestamp = value["ts_unix_ms"]
        contract.require(row["lower_ms"] <= timestamp <= row["upper_ms"]
                         and appended == dto.json_line(ts=timestamp, task=task, strings=strings),
                         "Complete Ack serialized bytes/real-clock bounds differ from the original format")
        if not original:
            contract.require(timestamp == row["native_clock_ms"] and len(appended) == row["encoded_bytes"],
                             "Ack did not write its own actual acquired timestamp/encoded extent")
        logical = os.fsencode(Path(os.fsdecode(physical)).relative_to(directory / "fs"))
        logical = os.path.normpath(logical).hex()
        row["journal_key"], row["timestamp_ms"] = logical, timestamp
        contract.require(logical in row["after"], "Successful Ack journal absent from actual filesystem observation")
    save(directory / "ack-observation.json", row)
    return row


def compare(original, native):
    contract.require(original["status"] == native["status"] and original["detail"][1:] == native["detail"][1:]
                     and original["before"] == native["before"], "Complete original/native Ack failure or initial filesystem differs")
    if original["status"]:
        contract.require(original["after"] == native["after"], "Failed Ack changed a different filesystem observation")
        return
    key = original["journal_key"]
    contract.require(key == native["journal_key"] and set(original["after"]) == set(native["after"]),
                     "Successful Ack filesystem entry roster differs")
    for name, expected in original["after"].items():
        actual = native["after"][name]
        if name == key:
            # Each complete file was already checked against its own actual
            # timestamp and exact original record serialization above.
            expected = {k: v for k, v in expected.items() if k not in ("bytes", "sha256")}
            actual = {k: v for k, v in actual.items() if k not in ("bytes", "sha256")}
        contract.require(expected == actual, "Successful Ack changed another file or metadata field")


def qualify(output):
    out = new_output(Path(output))
    before = sources()
    save(out / "source-before.json", before)
    started = time.monotonic()
    old_umask = os.umask(0o022)
    result = {"schema": "trnm.worker-journal-ack-append-qualification.v2", "status": "FAIL",
              "whole_worker_native": False, "production_activation": False, "retirement_accepted": False,
              "ordinary_worker_selected": False, "fault_clock_or_unwind_qualification": False,
              "four_second_service_budget_qualified": False}
    try:
        _, construction = build(out / "native")
        original, original_proof = compile_original(out / "original")
        driver, driver_proof = append_qualification.compile_c(out / "observer", HERE / "observer.c", out / "native")
        transactions = []
        for specification in cases():
            directory = out / "transactions" / specification["name"]
            expected = execute(original, specification, directory / "original", 1, original=True)
            native_rows = []
            for mode, label in ((1, "packet"), (2, "borrowed")):
                actual = execute(driver, specification, directory / label, mode, original=False)
                compare(expected, actual)
                native_rows.append({"entry": label, "status": actual["status"],
                                    "diagnostic_owned": actual["diagnostic_owned"],
                                    "diagnostic_view": actual["diagnostic_view"]})
            row = {"case": specification["name"], "status": "PASS", "native": native_rows}
            save(directory / "comparison.json", row)
            transactions.append(row)
        consumers = []
        for language in ("c", "c++"):
            for optimization in ("O0", "O2"):
                name = ("c11" if language == "c" else "cpp17") + "-" + optimization
                directory = out / "consumers" / name
                binary, compiled = append_qualification.compile_c(directory, HERE / "ownership_consumer.c", out / "native",
                                                                  language=language, optimization=optimization)
                filesystem = directory / "fs"
                filesystem.mkdir()
                executed, stdout = append_qualification.command(directory / "run", [binary, filesystem],
                    inputs=(binary, out / "native/owner.so", HERE / "ownership_consumer.c"))
                contract.require(stdout == b"ACK_OWNERS_PASS 35\n", "Complete Ack ownership consumer did not finish every call")
                consumers.append({"name": name, "calls": 35, "compile": compiled, "execution": executed})
        result.update(status="PASS", source_inputs=before, construction=identity(out / "native/build.json"),
                      original=original_proof, ordinary_observer=driver_proof, transactions=transactions,
                      original_transaction_cases=len(transactions), original_native_pairs=2 * len(transactions),
                      authentic_failed_byte_pairs=sum(x["diagnostic_owned"] for row in transactions for x in row["native"]),
                      consumers=consumers, consumer_executions=len(consumers), consumer_calls=140,
                      complete_original_ack_functions=True, ordinary_real_clock=True,
                      success_timestamp_comparison="each actual timestamp is bounded by its call and matches its complete original-format written record",
                      failure_status_diagnostics_and_filesystem_compared_exactly=True,
                      clock_override_used=False, synthetic_failure_bytes_used=False, failed_path_reopened=False,
                      file_released_before_failure_transfer=True, independent_immutable_failure_owners=True,
                      failure_loans_survive_path_replacement_and_unlink=True, checked_single_mapping_release=True,
                      allocator_panic_unwind_equivalence=False, concrete_rust_boundary_error_reconstruction_qualified=False)
        contract.require(before == construction["source_inputs"], "Ack build used another source closure")
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        os.umask(old_umask)
        after = sources()
        result.update(source_after=after, source_unchanged=before == after, seconds=time.monotonic() - started)
        if before != after:
            result["status"] = "FAIL"
        save(out / "source-after.json", after)
        save(out / "qualification.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "Complete Ack qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({key: result[key] for key in ("status", "seconds", "original_transaction_cases",
        "original_native_pairs", "authentic_failed_byte_pairs", "consumer_executions", "consumer_calls")}))
