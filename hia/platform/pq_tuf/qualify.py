"""Complete original/native TUF message differential on the actual source."""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import sys
import traceback

from hia.platform.build import new_output, run_native, require_success
from hia.platform.execution_state.rust_oracle import run_command
from hia.platform.pq_tuf import build, cases, contract, original
from hia.platform.pq_tuf.controls import qualify_controls
from hia.tools import ml_dsa_original, qualify_ml_dsa

def qualify(output, *, rust_bin, provider_environment, original_prepared=None):
    ml_dsa_original.check_environment(contract.ROOT, os.environ)
    contract.require_source_pins()
    before = contract.sources()
    out = new_output(Path(output))
    report = {"schema": "trnm.pq-tuf-message-qualification.v1", "status": "FAIL",
              "whole_tuf_native_complete": False, "whole_ci": False,
              "production_activation": False, "source_inputs": before}
    def save():
        (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    save()
    try:
        # This retained helper executes every original crypto test and doctest,
        # unchanged formatting, strict Clippy and the actual locked Cargo graph.
        if original_prepared is None:
            full_command = [sys.executable, "-B", "-m", "hia.tools.ml_dsa_original",
                            "--repository", str(contract.ROOT), "--output", str(out / "full-original"),
                            "--rust-bin", str(rust_bin), "--provider-environment", str(provider_environment)]
            stages = []
            run_command(full_command, contract.ROOT, out, "full-original-command", stages,
                        timeout=1200, environment=dict(os.environ))
            report["full_original_command"] = stages[0]
            full = json.loads((out / "full-original/report.json").read_bytes())
            original_execution = "fresh actual complete original execution"
        else:
            prepared = Path(original_prepared).absolute()
            if prepared != prepared.resolve() or not prepared.is_dir():
                raise ValueError("Prepared original prerequisite must be a real absolute directory")
            raw = (prepared / "report.json").read_bytes()
            full = json.loads(raw)
            bindings = qualify_ml_dsa.sources()
            # Use the unchanged independent reader: complete exact commands,
            # all 79 raw stages, 34 executables, 343 tests, doctests and sources.
            qualify_ml_dsa.validate_original(full, prepared, bindings)
            if Path(full["environment"]["RUSTC"]).parent != Path(rust_bin).absolute():
                raise ValueError("Prepared original Rust family differs")
            provider_values = dict(line.split("=", 1) for line in Path(provider_environment).read_text().splitlines())
            if not all(full["environment"].get(key) == value for key, value in provider_values.items()):
                raise ValueError("Prepared original provider environment differs")
            needed = {"report.json", "artifacts.json", full["reference"]["retained"]}
            needed.update(row["retained"] for row in full["tests"])
            needed.update(row["retained"] for row in full["adapter_graph"])
            for stage in full["stages"]:
                needed.add(stage["label"] + ".receipt.json")
                needed.update(stage[stream]["path"] for stream in ("stdout", "stderr"))
            copied = out / "full-original"
            copied.mkdir(mode=0o700)
            inventory = {}
            for name in sorted(needed):
                relative = qualify_ml_dsa.relative(name)
                source = prepared / relative
                expected = contract.file_identity(source)
                destination = copied / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
                if contract.file_identity(source) != expected or contract.file_identity(destination) != expected:
                    raise ValueError("Prepared original bytes changed during independent copy")
                inventory[name] = expected
            if qualify_ml_dsa.sources() != bindings or (copied / "report.json").read_bytes() != raw:
                raise ValueError("Prepared original source or report changed")
            qualify_ml_dsa.validate_original(full, copied, bindings)
            report["prepared_original"] = {
                "path": str(prepared), "report": contract.identity(raw),
                "copied_complete_retained_inventory": inventory,
                "independent_reader": "hia.tools.qualify_ml_dsa.validate_original",
                "actual_tests_reexecuted_in_this_run": False,
            }
            original_execution = "verified exact-source retained prerequisite; no repeated original execution"
        if (full["status"], full["passed"], full["doc_passed"]) != ("PASS", 343, 2):
            raise ValueError("Complete original crypto prerequisite did not pass")
        corpus = cases.canonical_bytes()
        corpus_path = out / "corpus.jsonl"
        corpus_path.write_bytes(corpus)
        inputs = [json.loads(line) for line in corpus.splitlines()]
        if len(inputs) != 206:
            raise ValueError("Unexpected canonical TUF corpus count")
        observations, original_proof = original.run(out / "original-tuf", corpus_path,
                                                    rust_bin, provider_environment)
        target, build_proof = build.build(out / "native")
        image = target.read_bytes()
        requests = [bytes.fromhex(row["request_hex"]) for row in inputs]
        payload = b"".join(struct.pack("<Q", len(raw)) + raw for raw in requests)
        stdout, native_run = run_native(image, payload, out, "ordinary-206-cases", timeout=60)
        require_success(native_run)
        cursor = 0
        rows = []
        for index, (case, expected) in enumerate(zip(inputs, observations, strict=True), 1):
            if expected["name"] != case["name"] or len(stdout) - cursor < 24:
                raise ValueError("Original/native order or complete native header differs")
            magic, ordinal, status, length = struct.unpack_from("<8sQII", stdout, cursor)
            cursor += 24
            if (magic, ordinal, length) != (b"TUFMSG01", index, 68 if status == 0 else 0):
                raise ValueError("Malformed complete native response")
            message = stdout[cursor:cursor + length]
            cursor += length
            rows.append({"name": case["name"], "status": status,
                         "original_status": expected["status"], "message_hex": message.hex(),
                         "matches_complete_original": status == expected["status"]
                         and message.hex() == expected["message_hex"]})
        (out / "comparison.json").write_text(json.dumps(rows, sort_keys=True, indent=2) + "\n")
        if cursor != len(stdout) or not all(row["matches_complete_original"] for row in rows):
            raise ValueError("Actual ordinary native TUF message differs from complete original")
        original_by_name = {row["name"]: row for row in observations}
        if [original_by_name["nested-count-" + name + "-limit"]["status"]
                for name in ("below", "at", "over")] != [0, 0, 4]:
            raise ValueError("Original exact nested count boundary differs")
        controls = qualify_controls(image, {row["name"]: raw for row, raw in zip(inputs, requests, strict=True)},
                                    original_by_name, out / "ordinary-controls")
        after = contract.sources()
        if after != before or contract.file_identity(corpus_path) != contract.identity(corpus):
            raise ValueError("TUF qualification source or corpus changed")
        report.update(status="PASS", source_after=after, source_after_status="PASS",
                      full_original={"tests": full["passed"], "doctests": full["doc_passed"],
                                     "report": contract.file_identity(out / "full-original/report.json"),
                                     "execution": original_execution},
                      original_tuf={"cases": original_proof["original_cases"],
                                    "public_sign_verify_crosschecks": original_proof["public_sign_verify_crosschecks"],
                                    "report": contract.file_identity(out / "original-tuf/report.json")},
                      corpus=contract.identity(corpus), native_image=contract.identity(image),
                      native_build=build_proof, ordinary_run=native_run, comparisons=rows,
                      comparison_count=len(rows), controls=controls,
                      runtime_host_language=False, runtime_dynamic_loader=False,
                      borrowed_public_extent_unchanged=True)
        save()
        return report
    except BaseException as error:
        report.update(error=repr(error), traceback=traceback.format_exc())
        save()
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rust-bin", type=Path, required=True)
    parser.add_argument("--provider-environment", type=Path, required=True)
    parser.add_argument("--original-prepared", type=Path)
    args = parser.parse_args()
    proof = qualify(args.output, rust_bin=args.rust_bin,
                    provider_environment=args.provider_environment, original_prepared=args.original_prepared)
    print(json.dumps({"status": proof["status"], "comparisons": proof["comparison_count"],
                      "image": proof["native_image"]}, sort_keys=True))
