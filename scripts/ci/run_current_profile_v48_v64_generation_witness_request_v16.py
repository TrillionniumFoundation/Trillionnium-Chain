#!/usr/bin/env python3
'Execute retained generation-witness-request-v16 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
import traceback
import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile

ROOT = Path(__file__).resolve().parents[2]
ANCHOR = "f26884ed65c3cc80163e36230ae949d92dedd395"
RUST_TREE = "590c080d68b458b7cfc574ed368bb7bfc271a63c"
FORMAL = {
    "formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json": {
        "blob": "c3a86442e0b2d0b57fbdd5d0954288b5e92e6dc2", "bytes": 31741,
        "sha256": "e1146d6a055790c89a8b66f96bc5a9c36bc1b0bf1102d6bf3b4063cc308ab737"},
    "formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json": {
        "blob": "97203541ef5d72bda982dfdb9bff2d6d3202e943", "bytes": 34557,
        "sha256": "2ebfa83522e95b9ce259b18f16905a7fb6b62bd8cf7a71c3419d1c0343e87836"},
}
COUNTS = {"cases_per_profile": 26, "native_calls": 52,
          "actual_service_exchanges": 48, "actual_late_complete_receipts": 6}


def lineage_snapshot():
    inputs.require(inputs.git(ROOT, "cat-file", "-t", ANCHOR) == b"commit\n",
                   "Missing genuine v13 lineage anchor")
    tree = inputs.git(ROOT, "rev-parse", ANCHOR + ":trillionnium").decode().strip()
    inputs.require(tree == RUST_TREE, "Original Witness lineage Rust tree differs")
    files = {}
    for name, expected in FORMAL.items():
        path = ROOT / name
        info = path.lstat()
        inputs.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                       and path.resolve(strict=True) == path,
                       "Original formal include is not an ordinary file: " + name)
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                            usedforsecurity=False).hexdigest()
        actual = {"blob": blob, **inputs.identity(path)}
        entry = inputs.git(ROOT, "ls-tree", "-z", "HEAD", "--", name).split(b"\0")
        inputs.require(len(entry) == 2 and entry[-1] == b""
                       and entry[0] == ("100644 blob " + blob + "\t" + name).encode()
                       and actual == expected,
                       "Original formal bytes/Git mode/blob differ: " + name)
        files[name] = actual
    return {"anchor": ANCHOR, "rust_tree": tree, "formal_inputs": files}


def qualify(input_receipt, expected_head, output):
    output = Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT),
                   "Use fresh evidence outside the producer")
    output.mkdir(parents=True)
    result = {"schema": 'trnm.hia-current-profile.generation-witness-request-v16.v48-v64', "status": "FAIL",
              "expected_head": expected_head, "normal_and_deadline_domain_qualified": False,
              "old_results_reused": False, "source_unchanged": False,
              "whole_chain_native": False, "all_error_domains_qualified": False,
              "production_activation": False}
    before = lineage_before = None
    try:
        _, env = current_profile.load_inputs('generation-witness-request-v16', input_receipt, ROOT, expected_head)
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-before.json", before)
        lineage_before = lineage_snapshot()
        inputs.save(output / "original-lineage-before.json", lineage_before)
        gate = output / "qualification"
        process = inputs.run(output, "native-request-and-original-deadline-gate",
            [sys.executable, "-B", "-m", "hia.platform.generation_witness_request_v16.qualify",
             "--output", gate], cwd=ROOT, env=env, timeout=1800, check=False)
        result["gate_exit_code"] = process.returncode
        observed = json.loads((gate / "result.json").read_bytes())
        result["qualification_receipt"] = inputs.identity(gate / "result.json")
        inputs.require(process.returncode == 0
                       and observed["schema"] == "trnm.witness-request-qualified.v16"
                       and observed["status"] == "NORMAL_AND_DEADLINE_DOMAIN_PASS"
                       and observed["source_unchanged"] is True
                       and observed["git_before"][0] == expected_head
                       and observed["git_after"] == observed["git_before"]
                       and set(observed["backends"]) == {"selfhost", "direct"},
                       "The exact-head native request/original deadline gate did not pass")
        actual = observed["actual"]
        inputs.require(actual["status"] == "PASS"
                       and all(actual[key] == value for key, value in COUNTS.items()),
                       "The actual complete request/deadline case roster differs")
        for flag in ("original_implementation_unchanged", "forbid_unsafe_unchanged",
                     "original_and_native_separate_processes", "copied_source_unchanged"):
            inputs.require(actual[flag] is True, "Missing actual oracle/input observation: " + flag)
        for flag in ("release_tree_unmodified_claim", "all_error_domains_qualified", "whole_chain_native"):
            inputs.require(actual[flag] is False, "Actual profile scope changed: " + flag)
        for flag in ("whole_chain_native", "all_error_domains_qualified", "authenticated_constructor_retired",
                     "independent_administration_qualified", "runtime_c_carrier", "production_activation",
                     "unchanged_release_tree_claim"):
            inputs.require(observed[flag] is False, "Qualification scope changed: " + flag)
        current_profile.load_inputs('generation-witness-request-v16', input_receipt, ROOT, expected_head)
        result.update(status="PENDING_SOURCE_INTERVAL", actual_counts=COUNTS,
                      original_implementation_unchanged=True, explicit_test_only_delta=True,
                      copied_source_inputs=actual["copied_source_inputs"],
                      original_build_inputs=actual["original_build_inputs"],
                      native_images={name: data["image"] for name, data in observed["backends"].items()})
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / "producer-after.json", after)
                inputs.require(before == after, "Actual producer changed during the request gate")
                if lineage_before is not None:
                    lineage_after = lineage_snapshot()
                    inputs.save(output / "original-lineage-after.json", lineage_after)
                    inputs.require(lineage_before == lineage_after, "Original lineage input changed")
                result["source_unchanged"] = True
            except Exception as error:
                result.update(status="FAIL", source_interval_failure=repr(error))
                (output / "source-interval-failure.txt").write_text(traceback.format_exc())
        if result["status"] == "PENDING_SOURCE_INTERVAL" and result["source_unchanged"]:
            result.update(status="PASS", normal_and_deadline_domain_qualified=True)
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: result[key] for key in
                      ("status", "expected_head", "normal_and_deadline_domain_qualified")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
