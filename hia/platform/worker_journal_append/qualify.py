"""Fresh source-matched original/native qualification of the callable append owner."""
from pathlib import Path
import argparse
import json
import os
import shutil
import time
from hia.platform.build import new_output
from hia.platform.worker_journal_append import contract, fixtures, observe
from hia.platform.worker_journal_append.build import REPOSITORY, build, save, sources
from hia.platform.worker_journal_append.original import compile_original, current_graph

def qualify(output):
    out = new_output(Path(output))
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        target = out / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPOSITORY / name, target)
    started = time.monotonic()
    old_umask = os.umask(0o022)
    try:
        native, build_proof = build(out / "native")
        original, original_proof = compile_original(out / "original")
        transaction_rows = []
        for specification in fixtures.cases():
            parent = out / "transactions" / specification["name"]
            observations = {
                "original": observe.transaction(original, specification, parent / "original"),
                "native": observe.transaction(native, specification, parent / "native"),
            }
            expected, actual = observations["original"], observations["native"]
            contract.require(expected["reply"] == actual["reply"],
                             "Actual append response differs: "+specification["name"])
            contract.require(expected["before"] == actual["before"]
                             and expected["after"] == actual["after"],
                             "Actual append filesystem effects differ: "+specification["name"])
            row = {"name": specification["name"], "status": "PASS", "reply": actual["reply"],
                   "original_seconds": expected["seconds"], "native_seconds": actual["seconds"]}
            save(parent / "comparison.json", row)
            transaction_rows.append(row)
        protocol_rows = []
        for specification in observe.protocol_cases():
            parent = out / "protocol" / specification["name"]
            observations = {
                "original": observe.protocol(original, specification, parent / "original"),
                "native": observe.protocol(native, specification, parent / "native"),
            }
            expected, actual = observations["original"], observations["native"]
            contract.require(expected["exit_code"] == actual["exit_code"]
                             and expected["stdout"] == actual["stdout"]
                             and expected["before"] == actual["before"]
                             and expected["after"] == actual["after"],
                             "Actual ordinary protocol differs: "+specification["name"])
            row = {"name": specification["name"], "status": "PASS", "exit_code": actual["exit_code"]}
            save(parent / "comparison.json", row)
            protocol_rows.append(row)
        stream_rows = {
            "original": observe.stream(original, out / "stream/original"),
            "native": observe.stream(native, out / "stream/native"),
        }
        contract.require(stream_rows["original"]["replies"] == stream_rows["native"]["replies"]
                         and stream_rows["original"]["before"] == stream_rows["native"]["before"]
                         and stream_rows["original"]["after"] == stream_rows["native"]["after"],
                         "Persistent ordinary append process differs")
        consumers = observe.consumers(out / "native", out / "consumers")
        after = sources()
        save(out / "source-after.json", after)
        contract.require(before == after == build_proof["source_inputs"],
                         "Qualification source changed or build used another source set")
        proof = {
            "schema": "trnm.worker-journal-append-qualification.v2",
            "dependency_profile": current_graph.profile(),
            "status": "PASS", "seconds": time.monotonic()-started,
            "source_inputs": before, "source_after": after,
            "transactions": transaction_rows, "transaction_pairs": len(transaction_rows),
            "protocol": protocol_rows, "ordinary_protocol_pairs": len(protocol_rows),
            "persistent_stream_pairs": 1, "persistent_stream_requests": len(observe.stream_lines()),
            "consumer_executions": len(consumers), "consumer_calls": sum(row["calls"] for row in consumers),
            "native_artifacts": build_proof["artifacts"], "original_artifact": original_proof["artifact"],
            "genuine_hia_value_admission": True, "complete_native_append_api": True,
            "runtime_host_business_proxy": False, "runtime_host_language": False,
            "whole_worker_native": False, "production_activation": False,
            "allocator_panic_unwind_equivalence": False,
            "historical_loader_hold_resolved": False,
            "hosted_build_driver": True,
            "qualification_scope": "ordinary live-owned-buffer API and filesystem transactions",
        }
        save(out / "qualification.json", proof)
        from hia.platform.worker_journal_append.verification import verify
        checked = verify(out, current=True)
        save(out / "verification.json", checked)
        return proof
    except BaseException as error:
        save(out / "failure.json", {"status": "FAIL", "type": type(error).__name__, "message": str(error),
                                   "seconds": time.monotonic()-started})
        raise
    finally:
        os.umask(old_umask)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    proof = qualify(arguments.output)
    print(json.dumps({name: proof[name] for name in
                      ("status", "seconds", "transaction_pairs", "ordinary_protocol_pairs",
                       "persistent_stream_requests", "consumer_executions", "consumer_calls")}))
