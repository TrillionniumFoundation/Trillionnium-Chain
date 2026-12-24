"""Complete normal readback through both native owners and an independent original oracle."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.generation_sqlite_readback_current_v11 import qualify as original
from hia.platform.generation_sqlite_readback_native_current_v14.binding import bind_sources
from hia.platform.generation_sqlite_readback_native_current_v14.build import LinkedOwner
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies

REFERENCE = ROOT / "hia/tests/rust_generation_sqlite_readback_native_current_v14_reference.rs"
require = original.require
identity = original.identity
file_identity = original.file_identity
save = original.save


def source_snapshot(execute):
    sources = original.source_snapshot(execute)
    for path, raw in bind_sources().items():
        require(path.read_bytes() == raw, "Composition input changed while captured")
        key = path.relative_to(ROOT).as_posix()
        value = identity(raw)
        require(key not in sources or sources[key] == value, "Nested snapshots disagree")
        sources[key] = value
    return sources


def reference_pair(output, commands):
    """Execute the unchanged original helper and add a real candidate link.

    Both links use the same actual fresh original libraries. The original helper
    removes only its own target after both recorded compiler commands finish.
    It still compiles its exact original source and returns its actual receipt.
    """
    candidate = output / "native-current-v14-reference"
    candidate_record = None

    def paired_execute(argv, **options):
        nonlocal candidate_record
        result = commands(argv, **options)
        args = [os.fspath(value) for value in argv]
        source = str(original.REFERENCE)
        if source in args:
            require(args.count(source) == 1 and args[-3] == source and args[-2] == "-o"
                    and candidate_record is None, "Original reference link shape changed")
            candidate_args = [*args[:-3], str(REFERENCE), "-o", str(candidate)]
            commands(candidate_args, **options)
            candidate_record = {
                "path": candidate.name, "image": file_identity(candidate),
                "source": file_identity(REFERENCE), "argv": candidate_args,
                "same_actual_original_libraries": True,
                "original_reference_command_unchanged": True}
        return result

    reference, receipt = original.original_reference(output, paired_execute)
    require(candidate_record is not None and candidate.is_file(),
            "The real candidate link did not execute")
    return reference, receipt, candidate, candidate_record


def read_u64(raw, offset=0):
    return int.from_bytes(raw[offset:offset + 8], "little")


def validate_candidate(value, directory):
    require(value["schema"] == "trnm.native-current-readback-normal.v14"
            and value["status"] == "NORMAL_SCENARIO_PASS" and value["candidate"] is True,
            "Native composition normal driver failed")
    require(tuple(row["case"] for row in value["cases"]) == original.CASE_NAMES,
            "Original normal readback roster changed")
    require(value["proof_callbacks_executed"] == 0
            and value["actual_mldsa65_signing_and_verification"]
            and value["actual_unix_stream"] and value["actual_durable_witness"]
            and value["actual_cold_service_reopen_with_retained_authenticated_head"],
            "Actual authority or cold-reopen observation missing")
    require(value["canonical_auth_constructor_retained"]
            and value["native_current_protocol_in_readback"]
            and value["authenticated_client_retained"] is False
            and value["retained_rust_current_in_native_readback"] is False
            and value["rust_v3_mutation_fixture_retained"]
            and value["current_original_none_only"]
            and not value["inherited_deadline_migrated"]
            and not value["external_independent_administration_qualified"]
            and not value["current_is_a_lease"], "Composition authority boundary changed")
    require(value["native_current_calls"] == 7 and value["original_public_current_calls"] == 0,
            "Native/public call census changed")
    transcript_path = directory / "actual-witness-transcript.json"
    transcript = json.loads(transcript_path.read_bytes())
    require(len(transcript) == value["actual_service_exchanges"], "Actual service census differs")
    currents = []
    for row in transcript:
        require(row["actual_unix_stream"] and "error" not in row, "Actual signed exchange failed")
        request, reply = bytes.fromhex(row["request"]), bytes.fromhex(row["reply"])
        require(len(request) == 3554 and len(reply) == 3481
                and request[:4] == b"PWR1" and reply[:4] == b"PWS1", "Signed frame extent changed")
        require(request[4] in (1, 2) and request[5:69] == reply[4:68]
                and request[213:245] == reply[140:172] and any(request[213:245]),
                "Actual binding or challenge echo changed")
        if row["client"] == "native-current":
            require(request[4] == 1 and request[69:213] == bytes(144),
                    "The native readback did not select genuine Current")
            currents.append((request, reply))
    require(len(currents) == 7, "Seven actual native Current exchanges required")
    require(tuple(row["status"] for row in value["cases"]) == (0, 0, 0, 0, 0, 108, 0),
            "Original success/unknown results changed")

    for index, (row, (request, reply)) in enumerate(zip(value["cases"], currents)):
        case = directory / (str(index).zfill(2) + "-" + row["case"])
        require(row["fenced"] == 0 and row["input_and_output_guards"]
                and row["native_step_calls"] == 4 and row["native_witness_step_calls"] == 9
                and row["native_physical_effect_calls"] == 8
                and len(row["actual_witness_calls"]) == 1, "Complete native composition missing")
        require(row["fixture_fds_before"] == row["fixture_fds_after"],
                "Composed readback retained a SQLite descriptor")
        physical = json.loads((case / "witness-effects.json").read_bytes())
        audit = json.loads((case / "witness-audit.json").read_bytes())
        require([effect["action"] for effect in physical] == [1, 1, 2, 3, 1, 4, 5, 1],
                "Actual physical-effect order changed")
        for effect in physical:
            require(effect["real_instant_epoch"] and "error" not in effect
                    and type(effect["start_ns"]) is int and type(effect["end_ns"]) is int
                    and 0 <= effect["start_ns"] <= effect["end_ns"]
                    and effect["elapsed_ns"] == effect["end_ns"] - effect["start_ns"],
                    "Actual physical-effect timing missing")
        require(bytes.fromhex(physical[2]["response"]) == request[213:245],
                "Real entropy differs from signed challenge")
        require(bytes.fromhex(physical[3]["request"]) ==
                b"TRNM/PNQ2/external-owner-witness/request/v1\0" + request[:245]
                and bytes.fromhex(physical[3]["response"]) == request[245:],
                "Real original signer input/output differs")
        transport_packet = bytes.fromhex(physical[5]["request"])
        require(transport_packet[8:] == request and bytes.fromhex(physical[5]["response"]) == reply,
                "Real transport bytes differ from native protocol")
        require(bytes.fromhex(physical[6]["request"]) ==
                b"TRNM/PNQ2/external-owner-witness/reply/v1\0" + reply
                and bytes.fromhex(physical[6]["response"]) == bytes(8), "Real verification differs")
        clocks = [int.from_bytes(bytes.fromhex(effect["response"]), "little")
                  for effect in physical if effect["action"] == 1]
        deadline = clocks[0] + 250000000
        observed = row["actual_witness_calls"][0]
        require(clocks == sorted(clocks) and len(clocks) == 4
                and all(now < deadline for now in clocks[1:])
                and read_u64(transport_packet) == deadline
                and observed["real_clock_readings"] == clocks and observed["deadline_ns"] == deadline,
                "Original common-epoch deadline changed")
        require(observed["result"] == "native_authenticated_current"
                and observed["hia_calls"] == 9 and observed["physical_effects"] == 8
                and observed["unavailable"] == 0, "Native Current observation replaced")
        callback_packet = bytes.fromhex(observed["wire"])
        require(callback_packet == bytes(8) + reply[68:140]
                and identity(callback_packet) == row["native_current_bridge_packet"],
                "The real HIA callback packet differs from the signed point")
        require(len(audit) == 35 and sum(a["event"] == 11 for a in audit) == 9,
                "Complete native Current audit missing")
        for entry in audit:
            raw, state = (case / entry["raw_file"]).read_bytes(), (case / entry["state_file"]).read_bytes()
            require(identity(raw) == entry["raw"] and identity(state) == entry["state"]
                    and len(state) == 16384 and read_u64(state) == entry["phase"]
                    and state[256:328].hex() == entry["last_verified"],
                    "Native Current audit differs from actual bytes")
        stages = [entry for entry in audit if entry["event"] == 11]
        require([entry["phase"] for entry in stages] == [1, 2, 3, 4, 5, 6, 7, 8, 0]
                and stages[-1]["last_verified"] == callback_packet[8:].hex()
                and stages[-1]["has_last_verified"] == 1
                and stages[-1]["unavailable"] == 0, "Private Current state was not retained")
        snapshots, bridges = [], []
        for entry in row["audit"]:
            raw, state = (case / entry["raw_file"]).read_bytes(), (case / entry["state_file"]).read_bytes()
            require(identity(raw) == entry["raw"] and identity(state) == entry["state"]
                    and len(state) == 65536 and read_u64(state) == entry["phase"],
                    "Readback audit differs from actual bytes")
            if entry["event"] == 20:
                require(len(raw) == 1048576 and read_u64(raw) == 23
                        and read_u64(raw, 8) == 3 and read_u64(raw, 248) == 0,
                        "Physical snapshot did not actually close")
                snapshots.append(entry)
            if entry["event"] == 10 and len(raw) == 80:
                bridges.append(raw)
        require(len(snapshots) == 2 and [r["phase"] for r in snapshots] == [1, 3],
                "Both full physical snapshots required")
        require(bridges == [callback_packet], "Actual v11 input did not come from native Current")
        telemetry = [entry for entry in row["audit"] if entry["event"] == 21]
        require(len(telemetry) == 2
                and all(t["telemetry"][0] == 1 and t["telemetry"][2:] == [0, 1]
                        and 1 <= t["telemetry"][1] <= 196640 for t in telemetry),
                "Actual provider reset/free lifetime changed")
        terminal = [entry for entry in row["audit"] if entry["event"] == 11][-1]
        require(terminal["checkpoint_first"] == callback_packet[8:].hex()
                and terminal["checkpoint_second"] == callback_packet[8:].hex()
                and terminal["fenced"] == 0, "Native owners disagreed on the authenticated point")
    return identity(transcript_path.read_bytes())


def qualify(output):
    output = Path(output)
    require(output.is_absolute() and output.resolve() == output and not output.exists()
            and output != ROOT and ROOT not in output.parents, "Fresh canonical external evidence required")
    output.mkdir(mode=0o700, parents=True)
    began = time.monotonic()
    commands = original.Commands(output)
    report = {
        "schema": "trnm.generation-native-current-readback-normal-gate.v14", "status": "RUNNING",
        "scope": "native-readback-current-composition-with-actual-physical-effects-and-independent-oracle",
        "backends": {}, "commands": [], "runtime_c_carrier": False,
        "v11_v13_composition_qualified": False,
        "external_authenticated_current_callback": False, "host_business_decision_proxy": False,
        "canonical_auth_constructor_retired": False, "original_v3_constructor_retired": False,
        "inherited_deadline_migrated": False, "advance_or_cas_late_match_migrated": False,
        "all_error_equivalence": False, "rollback_or_fault_qualification": False,
        "stress_or_fuzz": False, "production_activation": False, "current_is_a_lease": False}
    problem = None
    try:
        commands(["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=30)
        require(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None, "", "0"),
                "Optimized Python refused")
        commands([sys.executable, "-I", "-S", "-B", HERE / "authoring/generate_reference.py",
                  "--reference-root", ROOT, "--check"], timeout=30)
        compiler = os.environ.get("HIA_NATIVE_COMPILER")
        require(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == original.COMPILER_SHA256
                and file_identity(compiler)["sha256"] == original.COMPILER_SHA256,
                "The actual pinned HIA compiler is required")
        report["compiler"] = {"path": compiler, **file_identity(compiler)}
        report["source_before"] = source_snapshot(commands)
        report["git_before"] = commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        reference, old, candidate, new = reference_pair(output, commands)
        report["original"], report["candidate_reference"] = old, new
        inputs = output / "normal-inputs"
        commands([reference, "--inputs", inputs], timeout=30)
        report["normal_inputs_before"] = {p.name: file_identity(p) for p in inputs.iterdir() if p.is_file()}
        provider = ProviderBuild(provider_dependencies(), output / "provider").run()
        check_provider(Reader().read, provider.parent, ROOT)
        provider_report = file_identity(provider.parent / "build.json")
        report["provider"] = {"origin": "fresh_build", "directory": str(provider.parent),
                              "image": file_identity(provider), "build_receipt": provider_report}
        emitted = {}
        for backend in ("selfhost", "direct"):
            print(json.dumps({"native_current_readback_v14": "build_" + backend}), flush=True)
            destination = output / ("native-" + backend)
            with LinkedOwner(backend, provider.parent, output=destination) as image:
                require(file_identity(reference) == old["reference"]
                        and file_identity(candidate) == new["image"], "Actual reference binary changed")
                normal = output / (backend + "-normal")
                answer = commands([candidate, "--native", image.library, image.artifact_sha256,
                                   inputs, normal], timeout=180)
                require(not answer.stderr, "Candidate normal diagnostics")
                result = json.loads((normal / "result.json").read_bytes())
                require(result == json.loads(answer.stdout), "Retained result differs from stdout")
                transcript = validate_candidate(result, normal)
                require(file_identity(image.library)["sha256"] == image.artifact_sha256,
                        "Executed native image changed")
                emitted[backend] = (destination / "carrier.o").read_bytes()
                report["backends"][backend] = {
                    "image": file_identity(image.library), "image_path": str(image.library.relative_to(output)),
                    "build": file_identity(destination / "build.json"),
                    "normal_result": file_identity(normal / "result.json"),
                    "normal_result_path": str((normal / "result.json").relative_to(output)),
                    "actual_witness_transcript": transcript, "result": result}
        require(emitted["selfhost"] == emitted["direct"], "HIA-emitted carrier differs by backend")

        # The exact original public binary receives only original input files.
        # No candidate image, source, selector, or result enters this invocation.
        oracle_dir = output / "original-normal"
        answer = commands([reference, "--original", inputs, oracle_dir], timeout=180)
        require(not answer.stderr, "Original public readback diagnostics")
        oracle = json.loads((oracle_dir / "result.json").read_bytes())
        require(oracle == json.loads(answer.stdout), "Original retained result differs from stdout")
        report["oracle_transcript"] = original.validate_scenario(oracle, oracle_dir, False)
        report["oracle"] = {"result": oracle, "receipt": file_identity(oracle_dir / "result.json")}
        report["comparisons"] = {key: original.compare(value["result"], oracle)
                                 for key, value in report["backends"].items()}
        report["normal_inputs_after"] = {p.name: file_identity(p) for p in inputs.iterdir() if p.is_file()}
        require(report["normal_inputs_before"] == report["normal_inputs_after"], "Original inputs changed")
        require(file_identity(reference) == old["reference"] and file_identity(candidate) == new["image"],
                "Executed reference changed")
        require(provider_report == file_identity(provider.parent / "build.json"), "Provider receipt changed")
        check_provider(Reader().read, provider.parent, ROOT)
        require(file_identity(compiler) == {key: report["compiler"][key] for key in ("bytes", "sha256")},
                "Actual pinned compiler changed")
        for tool in old["tools"].values():
            require(file_identity(tool["path"]) == {key: tool[key] for key in ("bytes", "sha256")},
                    "Actual original compiler tool changed")
        rows = [row for value in report["backends"].values() for row in value["result"]["cases"]]
        currents = [row["actual_witness_calls"][0] for row in rows]
        report.update(
            status="NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL", normal_calls_per_backend=7,
            native_readback_calls=len(rows), native_readback_stage_calls=sum(r["native_step_calls"] for r in rows),
            native_witness_current_calls=len(currents), native_witness_stage_calls=sum(r["hia_calls"] for r in currents),
            native_physical_effect_calls=sum(r["physical_effects"] for r in currents),
            actual_clock_reads=sum(len(r["real_clock_readings"]) for r in currents),
            actual_sign_and_selfverify_calls=sum(r["actual_sign_and_selfverify"] for r in currents),
            actual_reply_verify_calls=sum(r["actual_reply_verify"] for r in currents),
            actual_current_transport_calls=sum(r["actual_transport"] for r in currents),
            actual_full_snapshots=sum(sum(a["event"] == 20 for a in r["audit"]) for r in rows),
            native_owner_pairs=4, original_public_current_calls=oracle["original_public_current_calls"],
            complete_original_fields=9, original_deadline_ns=250000000,
            original_public_oracle_unchanged=True, source_only_oracle=False,
            all_native_calls_completed_before_original_public_current=True,
            two_real_closed_snapshots_per_call=True, native_current_packet_reaches_real_readback=True,
            actual_cold_witness_reopen=True, persistent_private_native_last_verified=True,
            valid_unknown_does_not_quarantine=True,
            proof_callbacks_executed=0)
    except BaseException as error:
        problem = error
        report.update(status="FAIL", traceback=traceback.format_exc())
    finally:
        if "source_before" in report:
            try:
                report["source_after"] = source_snapshot(commands)
                report["git_after"] = commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
                require(report["source_before"] == report["source_after"]
                        and report["git_before"] == report["git_after"], "Composition source interval changed")
                report["source_unchanged"] = True
            except BaseException as error:
                report.update(status="FAIL", source_interval_traceback=traceback.format_exc())
                if problem is None:
                    problem = error
        if report["status"] == "NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL":
            require(report.get("source_unchanged") is True, "Final source interval missing")
            report["status"] = "NORMAL_DOMAIN_PASS"
            report["v11_v13_composition_qualified"] = True
        report["commands"], report["seconds"] = commands.rows, time.monotonic() - began
        save(output / "result.json", report)
    if problem is not None:
        raise problem
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.output), sort_keys=True))


if __name__ == "__main__":
    main()
