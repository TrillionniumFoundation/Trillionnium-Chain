"""Ordinary original/native append transactions and authentic failure loans."""
from pathlib import Path
import argparse
import json
import lzma
import os
import shutil
import struct
import subprocess
import time

from hia.platform.build import new_output
from hia.platform.worker_journal_append import contract as old_contract, fixtures, observe
from hia.platform.worker_journal_append.original import compile_original
from hia.platform.worker_journal_append_v2 import contract
from hia.platform.worker_journal_append_v2.build import HERE, ROOT, build, identity, save, sources


def command(directory, argv, *, cwd=None, inputs=(), timeout=120):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    arguments = list(map(str, argv))
    before = {str(path): identity(path) for path in inputs}
    started = time.monotonic()
    code, timed_out, launch_error = None, False, None
    try:
        observed = subprocess.run(arguments, cwd=cwd, capture_output=True, timeout=timeout)
        code, stdout, stderr = observed.returncode, observed.stdout, observed.stderr
    except subprocess.TimeoutExpired as error:
        timed_out, stdout, stderr = True, error.stdout or b"", error.stderr or b""
    except OSError as error:
        launch_error, stdout, stderr = repr(error), b"", b""
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = {name: identity(name) for name in before}
    row = {"argv": arguments, "cwd": str(cwd) if cwd else None, "exit_code": code,
           "timed_out": timed_out, "launch_error": launch_error, "seconds": time.monotonic() - started,
           "stdout": {"bytes": len(stdout), "sha256": contract.digest(stdout)},
           "stderr": {"bytes": len(stderr), "sha256": contract.digest(stderr)},
           "inputs_before": before, "inputs_after": after, "inputs_unchanged": before == after}
    save(directory / "command.json", row)
    contract.require(code == 0 and not timed_out and not launch_error and not stderr and before == after,
                     "Append-v2 ordinary command failed: " + str(directory))
    return row, stdout


def compile_c(directory, source, native, *, language="c", optimization="O2"):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    compiler = Path("/usr/bin/cc" if language == "c" else "/usr/bin/g++").resolve(strict=True)
    target = directory / "caller"
    library = Path(native) / "owner.so"
    row, stdout = command(directory / "compile", [compiler, "-std=" + ("c11" if language == "c" else "c++17"),
        "-" + optimization, "-Wall", "-Wextra", "-Werror", "-fPIE", "-pie", "-x", language,
        "-I", HERE, source, "-x", "none", library, "-Wl,-z,relro,-z,now,-z,noexecstack",
        "-Wl,-rpath," + str(Path(native)), "-o", target], inputs=(source, compiler, library))
    contract.require(not stdout, "Ordinary append client compilation wrote unexpected stdout")
    return target, row


def transaction(binary, specification, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    requested, physical = fixtures.prepare(directory / "fs", specification)
    line = fixtures.materialize(specification["line"])
    wire = old_contract.HEADER.pack(1, len(requested), len(line), 0) + requested + line
    save(directory / "case.json", specification)
    row, stdout, stderr = observe.execute(binary, wire, directory, physical=physical,
        hold_lock=specification.get("hold_lock", False), release_after=specification.get("release_after"))
    contract.require(row["exit_code"] == 0 and not row["timed_out"] and not stderr and len(stdout) >= 216,
                     "Append-v2 observation failed: " + specification["name"])
    words = list(struct.unpack_from("<27Q", stdout))
    contract.require(words[0] == int.from_bytes(b"WJAPN02\0", "little") and words[2] == contract.MAGIC
                     and len(stdout) == 216 + words[26], "Append-v2 response extent/magic differs")
    context, view = words[10:26], stdout[216:]
    status, diagnostic = words[1], words[2:10]
    owned = status == 6 << 32 or status >> 32 == 9 and diagnostic[5] == 2
    if not owned:
        contract.require(not any(context) and not view, "Append-v2 returned an owner for another outcome")
    else:
        history = fixtures.materialize(specification["history"])
        kind = 1 if status == 6 << 32 else 2
        contract.require(context[0] == contract.CONTEXT_MAGIC and context[1] == kind
                         and context[2] == len(history) and context[4] == len(view)
                         and context[3] <= len(history) and len(view) <= len(history) - context[3]
                         and history[context[3]:context[3] + len(view)] == view
                         and context[5] >= 1 and context[6] == len(history) and context[7] == 67117056
                         and context[8] == status and context[9:] == diagnostic[1:],
                         "Append-v2 owner does not retain its authentic failed bytes/context")
        if kind == 1:
            contract.require(context[3] == 0 and view == history, "UTF-8 owner is not the complete same read")
            try:
                view.decode("utf-8", errors="strict")
            except UnicodeDecodeError as error:
                contract.require(error.start == context[14] and error.end - error.start == context[15],
                                 "Actual UTF-8 owner scalar diagnostic differs")
            else:
                raise ValueError("Native UTF-8 failure owns valid UTF-8 bytes")
        else:
            offset = context[3]
            contract.require(offset == 0 or history[offset - 1:offset] == b"\n", "JSON view is not a line start")
            tail = history[offset + len(view):]
            contract.require(tail.startswith(b"\n") or tail.startswith(b"\r\n"),
                             "JSON view does not preserve exact str::lines extent")
            view.decode("utf-8", errors="strict")
        with lzma.open(directory / "diagnostic-view.raw.xz", "wb", preset=1) as stream:
            stream.write(view)
    row.update(reply=words[:10], diagnostic_context=context,
               diagnostic_view={"bytes": len(view), "sha256": contract.digest(view)}, diagnostic_owned=owned)
    save(directory / "observation-v2.json", row)
    return row


def qualify(output):
    out = new_output(Path(output))
    before = sources()
    save(out / "source-before.json", before)
    started = time.monotonic()
    old_umask = os.umask(0o022)
    result = {"schema": "trnm.worker-journal-append-qualification.v2", "status": "FAIL",
              "whole_worker_native": False, "production_activation": False, "retirement_accepted": False}
    try:
        _, construction = build(out / "native")
        original, original_proof = compile_original(out / "original")
        driver, driver_proof = compile_c(out / "observer", HERE / "observer.c", out / "native")
        transactions = []
        for case in fixtures.cases():
            parent = out / "transactions" / case["name"]
            expected = observe.transaction(original, case, parent / "original")
            actual = transaction(driver, case, parent / "native")
            # Only the two declared ABI version tags differ. Every native
            # status/diagnostic word and every filesystem observation is exact.
            contract.require(expected["reply"][1] == actual["reply"][1]
                             and expected["reply"][3:] == actual["reply"][3:]
                             and expected["before"] == actual["before"]
                             and expected["after"] == actual["after"],
                             "Complete original/native append differs: " + case["name"])
            row = {"case": case["name"], "status": "PASS", "native_status": actual["reply"][1],
                   "diagnostic_owned": actual["diagnostic_owned"], "diagnostic_view": actual["diagnostic_view"]}
            save(parent / "comparison.json", row)
            transactions.append(row)
        consumers = []
        for language in ("c", "c++"):
            for optimization in ("O0", "O2"):
                name = ("c11" if language == "c" else "cpp17") + "-" + optimization
                directory = out / "consumers" / name
                binary, compiled = compile_c(directory, HERE / "ownership_consumer.c", out / "native",
                                              language=language, optimization=optimization)
                filesystem = directory / "fs"
                filesystem.mkdir()
                executed, stdout = command(directory / "run", [binary, filesystem],
                    inputs=(binary, out / "native/owner.so", HERE / "ownership_consumer.c"))
                contract.require(stdout == b"APPEND_OWNERS_PASS 35\n", "Owned-byte consumer did not finish every call")
                consumers.append({"name": name, "calls": 35, "compile": compiled, "execution": executed})
        result.update(status="PASS", source_inputs=before, construction=identity(out / "native/build.json"),
                      original=original_proof, ordinary_observer=driver_proof, transactions=transactions,
                      transaction_pairs=len(transactions), authentic_failed_byte_pairs=sum(x["diagnostic_owned"] for x in transactions),
                      consumers=consumers, consumer_executions=len(consumers), consumer_calls=140,
                      same_locked_file_reader=True, complete_original_transaction_bodies=True,
                      original_io_order_unchanged=True, synthetic_utf8_or_json_witness_used=False,
                      failed_path_reopened=False, clock_interposition_used=False,
                      failure_loans_survive_path_replacement_and_unlink=True,
                      independent_failure_owner_lifetimes=True, checked_single_mapping_release=True,
                      allocator_unwind_equivalence=False, ordinary_worker_selected=False)
        contract.require(before == construction["source_inputs"], "Append-v2 build used a different source closure")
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
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "Append-v2 qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({key: result[key] for key in ("status", "seconds", "transaction_pairs", "authentic_failed_byte_pairs",
                                                   "consumer_executions", "consumer_calls")}))
