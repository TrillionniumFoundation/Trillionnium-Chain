"""Full original Log transactions, capacity precedence and shared failed reads."""
from pathlib import Path
import argparse
import json
import lzma
import os
import struct
import time

from hia.platform.build import new_output
from hia.platform.worker_journal_append import fixtures, observe
from hia.platform.worker_journal_append_v2 import qualify as commands
from hia.platform.worker_journal_log_append import cases, contract as old_contract
from hia.platform.worker_journal_log_append import qualify as retained
from hia.platform.worker_journal_log_append.original import compile_original
from hia.platform.worker_journal_log_append_v2 import contract
from hia.platform.worker_journal_log_append_v2.build import HERE, ROOT, build, identity, save, sources


def native_replies(raw, specification, directory):
    rows, at = [], 0
    while at < len(raw):
        contract.require(len(raw) - at >= 248, "Log owner observation is incomplete")
        words = list(struct.unpack_from("<31Q", raw, at))
        length = words[30]
        contract.require(words[0] == contract.NORMAL_MAGIC and words[2] == contract.MAGIC
                         and length <= len(raw) - at - 248, "Log owner response tag/extent differs")
        view = raw[at + 248:at + 248 + length]
        at += 248 + length
        status, result, context = words[1], words[2:14], words[14:30]
        owned = status == 6 << 32 or status >> 32 == 9 and result[9] == 2
        if owned:
            history = fixtures.materialize(specification["history"])
            kind = 1 if status == 6 << 32 else 2
            contract.require(context[0] == contract.append.CONTEXT_MAGIC and context[1] == kind
                             and context[2] == len(history) and context[3] <= len(history)
                             and context[4] == length and length <= len(history) - context[3]
                             and history[context[3]:context[3] + length] == view
                             and context[5] >= 1 and context[6] == len(history) and context[7] == 67117056
                             and context[8] == status and context[9:] == result[5:],
                             "Log owner does not retain its actual failed raw bytes/context")
            if kind == 1:
                contract.require(context[3] == 0 and view == history, "Log UTF-8 loan is not the whole actual failed read")
            else:
                offset = context[3]
                tail = history[offset + length:]
                contract.require(length > 0 and (offset == 0 or history[offset - 1:offset] == b"\n")
                                 and (tail.startswith(b"\n") or tail.startswith(b"\r\n")),
                                 "Log JSON view differs from the untrimmed original line")
                view.decode("utf-8", errors="strict")
            with lzma.open(directory / ("diagnostic-" + str(len(rows)) + ".raw.xz"), "wb", preset=1) as stream:
                stream.write(view)
        else:
            contract.require(not any(context) and not view, "Log returned a diagnostic owner for another outcome")
        # Only the declared version identities differ. Status, phase, encoded
        # length, encoder result and every ordinary append scalar stay exact.
        comparable = words[:14]
        comparable[0] = old_contract.NORMAL_MAGIC
        comparable[2] = old_contract.MAGIC
        if result[1] == 2:
            contract.require(result[4] == contract.append.MAGIC, "Log did not enter the actual append-v2 owner")
            comparable[6] = int.from_bytes(b"WJAPP01\0", "little")
        rows.append({"response": comparable, "diagnostic_owned": owned, "context": context,
                     "view": {"bytes": length, "sha256": contract.digest(view)}})
    return rows


def execute(binary, specification, directory, selected, mode, *, original=False):
    directory.mkdir(parents=True, exist_ok=False)
    requested, physical = fixtures.prepare(directory / "fs", specification)
    retained.capture_files(directory, "retained-before")
    wire = b"".join(struct.pack("<4Q", kind, len(requested), len(raw), mode) + requested + raw
                    for kind, raw in selected)
    process, stdout, stderr = observe.execute(binary, wire, directory, physical=physical,
        hold_lock=specification.get("hold_lock", False), release_after=specification.get("release_after"))
    captured = retained.capture_files(directory, "retained-after")
    contract.require(process["exit_code"] == 0 and not process["timed_out"],
                     "Original/native Log operation did not return: " + specification["name"])
    if original:
        contract.require(len(stdout) == len(selected) * old_contract.RESPONSE.size,
                         "Original complete Log response count differs")
        rows = [{"response": list(old_contract.RESPONSE.unpack_from(stdout, at)), "diagnostic_owned": False}
                for at in range(0, len(stdout), old_contract.RESPONSE.size)]
    else:
        contract.require(not stderr, "Native ordinary Log observer wrote stderr")
        rows = native_replies(stdout, specification, directory)
    contract.require(len(rows) == len(selected) and all(row["response"][0] == old_contract.NORMAL_MAGIC
                     and row["response"][2] == old_contract.MAGIC for row in rows), "Log complete response roster differs")
    if "expect_status" in specification:
        contract.require(all(row["response"][1] == specification["expect_status"] for row in rows),
                         "Log independent expected status differs")
    if specification.get("hold_lock"):
        contract.require(process["seconds"] >= 0.45, "Log original advisory deadline did not wait")
    if specification.get("expect_empty_created"):
        key = bytes.fromhex(specification["path"]).hex()
        actual = process["after"].get(key, {})
        contract.require(actual.get("type") == "file" and actual["bytes"] == 0,
                         "Log serialized capacity check moved before original empty-file creation")
    # Preserve every complete file byte before removing only large live owned
    # fixture copies. Each comparison verifies both lossless retained streams.
    removed = []
    for name, metadata in captured["entries"].items():
        if metadata["type"] == "file" and metadata["bytes"] > (1 << 20):
            path = directory / "fs" / os.fsdecode(bytes.fromhex(name))
            path.unlink()
            removed.append(name)
    if removed:
        save(directory / "post-capture-cleanup.json", {"removed_owned_large_files": removed,
             "complete_before_and_after_captures_retained": True})
    result = {"process": process, "responses": rows}
    save(directory / "log-observation.json", result)
    return result


def pair(original, native, specification, directory, *, selected=None, borrowed=True):
    directory.mkdir(parents=True, exist_ok=False)
    save(directory / "case.json", specification)
    if selected is None:
        kind = specification["record_kind"]
        raw = (cases.full_record(kind, specification["encoded_bytes"], escape=specification.get("escape", False))
               if "encoded_bytes" in specification else cases.packet(kind, (1 << 128) - 1, cases.U64))
        selected = [(kind, raw)]
    expected = execute(original, specification, directory / "original", selected, 0, original=True)
    observations = []
    entries = [("packet", 0)] + ([("borrowed", 1)] if borrowed else [])
    for label, mode in entries:
        actual = execute(native, specification, directory / label, selected, mode)
        contract.require([row["response"] for row in expected["responses"]]
                         == [row["response"] for row in actual["responses"]],
                         "Complete original/native Log status or scalar observation differs: " + specification["name"])
        for capture in ("retained-before", "retained-after"):
            retained.compare_files(directory / "original", directory / label, capture)
        observations.append({"entry": label, "calls": len(selected),
                             "authentic_failure_loans": sum(row["diagnostic_owned"] for row in actual["responses"])})
    result = {"status": "PASS", "name": specification["name"], "native": observations,
              "original_calls": len(selected), "native_pairs": sum(row["calls"] for row in observations),
              "authentic_failed_byte_pairs": sum(row["authentic_failure_loans"] for row in observations),
              "only_declared_version_tags_differ": True, "complete_before_after_file_bytes_compared": True}
    save(directory / "comparison.json", result)
    return result


def qualify(output):
    out = new_output(Path(output))
    before = sources()
    save(out / "source-before.json", before)
    started, old_umask = time.monotonic(), os.umask(0o022)
    result = {"schema": "trnm.worker-journal-log-append-qualification.v2", "status": "FAIL",
              "whole_worker_native": False, "ordinary_worker_selected": False,
              "production_activation": False, "retirement_accepted": False,
              "fault_clock_or_unwind_qualification": False, "four_second_service_budget_qualified": False}
    try:
        _, construction = build(out / "native")
        original, original_proof = compile_original(out / "original")
        driver, driver_proof = commands.compile_c(out / "observer", HERE / "observer.c", out / "native")
        records = cases.records()
        transactions = [pair(original, driver, fixtures.case("complete-valid-records"), out / "records", selected=records)]
        interleaved = records[:1] + [(1, cases.packet(3))] + records[1:-1] + [(2, cases.packet(3))] + records[-1:]
        transactions.append(pair(original, driver, fixtures.case("persistent-recovery"), out / "recovery",
                                 selected=interleaved, borrowed=False))
        transactions.append(pair(original, driver, fixtures.case("private-refusal-before-effects", path=b"new/deep/log"),
                                 out / "refusal", selected=cases.invalid_records(), borrowed=False))
        filesystem, capacities = cases.filesystem_cases(), cases.capacity_cases()
        for group, specifications in (("filesystem", filesystem), ("capacity", capacities)):
            for specification in specifications:
                transactions.append(pair(original, driver, specification, out / group / specification["name"]))
        consumers = []
        for language in ("c", "c++"):
            for optimization in ("O0", "O2"):
                name = ("c11" if language == "c" else "cpp17") + "-" + optimization
                directory = out / "consumers" / name
                binary, compiled = commands.compile_c(directory / "build", HERE / "ownership_consumer.c", out / "native",
                                                      language=language, optimization=optimization)
                filesystem_root = directory / "fs"
                filesystem_root.mkdir()
                executed, stdout = commands.command(directory / "run", [binary, filesystem_root],
                    inputs=(binary, out / "native/owner.so", HERE / "ownership_consumer.c"))
                contract.require(stdout == b"LOG_SHARED_OWNERS_PASS 35\n", "Shared Log/Ack consumer did not finish every ownership call")
                consumers.append({"name": name, "calls": 35, "compile": compiled, "execution": executed})
        result.update(status="PASS", source_inputs=before, construction=identity(out / "native/build.json"),
                      original=original_proof, ordinary_observer=driver_proof, transactions=transactions,
                      valid_record_cases=len(records), persistent_recovery_calls=len(interleaved),
                      private_refusal_cases=len(cases.invalid_records()), filesystem_cases=len(filesystem), capacity_cases=len(capacities),
                      original_calls=sum(row["original_calls"] for row in transactions),
                      original_native_pairs=sum(row["native_pairs"] for row in transactions),
                      authentic_failed_byte_pairs=sum(row["authentic_failed_byte_pairs"] for row in transactions),
                      consumers=consumers, consumer_executions=len(consumers), consumer_calls=sum(row["calls"] for row in consumers),
                      complete_original_transaction_bodies=True, original_io_order_unchanged=True,
                      complete_file_contents_retained=True, same_locked_file_reader=True,
                      no_duplicate_append_image_or_cache=True, no_log_clock_operation=True,
                      synthetic_utf8_or_json_witness_used=False, failed_path_reopened=False,
                      failure_loans_survive_path_replacement_and_unlink=True, independent_failure_owner_lifetimes=True,
                      checked_single_mapping_release=True, allocator_unwind_equivalence=False,
                      concrete_rust_error_reconstruction_qualified=False)
        contract.require(before == construction["source_inputs"], "Log gate and construction source domains differ")
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        os.umask(old_umask)
        after = sources()
        save(out / "source-after.json", after)
        result.update(source_after=after, source_unchanged=before == after, seconds=time.monotonic() - started)
        if before != after:
            result["status"] = "FAIL"
        save(out / "qualification.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "Complete Log-v2 qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({key: result[key] for key in ("status", "seconds", "original_native_pairs",
        "authentic_failed_byte_pairs", "consumer_executions", "consumer_calls")}))
