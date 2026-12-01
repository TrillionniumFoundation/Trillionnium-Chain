#!/usr/bin/env python3
"""Verify retained log hashes and inert reader fixtures; execute no native target."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def message(line: str) -> str:
    return re.sub(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z ", "", line)


def main() -> None:
    readback = json.loads((HERE / "READBACK.json").read_text())
    terminal = json.loads((HERE / "WORKFLOW_TERMINAL.json").read_text())
    original = (HERE.parent / "original-job-142400471953.log").read_text()
    starts = [index for index, line in enumerate(original.splitlines())
              if "Running tests/native_task_operation_v2.rs " in line]
    require(len(starts) == 1, "original native target header is ambiguous")
    section = []
    for line in original.splitlines()[starts[0] + 1:]:
        section.append(message(line))
        if "test result:" in line:
            break
    text = "\n".join(section)
    names = re.findall(r"^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. ", text, re.MULTILINE)
    require(len(names) == 22 and len(set(names)) == 22,
            "original target no longer has exactly 22 unique test identities")
    require(names == readback["original_roster"], "original roster readback differs")
    ignored = re.findall(r"^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. ignored(?:,.*)?$",
                         text, re.MULTILINE)
    require(ignored == readback["original_ignored_tests"], "original ignored identities differ")
    reconstructed = ("\n".join(name + ": test" for name in names)
                     + "\n\n22 tests, 0 benchmarks\n").encode()
    require(reconstructed == (HERE / "ORIGINAL_22_TEST_LIST_RECONSTRUCTION.txt").read_bytes(),
            "retained reconstruction differs from the original full log")
    roster_hash = hashlib.sha256(reconstructed).hexdigest()
    require(roster_hash == readback["reconstructed_original_list_sha256"],
            "reconstructed test-list digest differs")

    files = {}
    for job_id, observed in readback["jobs"].items():
        name = "job-" + job_id + ".log"
        raw = (HERE / name).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        require(len(raw) == observed["full_log_bytes"]
                and digest == observed["full_log_sha256"], "full log hash differs: " + job_id)
        records = []
        for line in raw.decode().splitlines():
            body = message(line)
            if not body.startswith("{"):
                continue
            try:
                value = json.loads(body)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and "step" in value and "command" in value:
                records.append(value)
        require(records == observed["driver_steps"], "actual command readback differs: " + job_id)
        listing = [record for record in records if record["step"] == "candidate-list"]
        require(len(listing) == 1 and listing[0]["stdout_sha256"] == roster_hash,
                "candidate list does not match the proven original roster: " + job_id)
        files[name] = {"bytes": len(raw), "sha256": digest}
    require(len(terminal["jobs"]) == 2 and all(
        job["head_sha"] == readback["source_commit"] and job["status"] == "completed"
        and job["conclusion"] == "failure" for job in terminal["jobs"]),
        "provider terminal state differs")
    require(not readback["full_provider_zip_downloaded"]
            and not readback["raw_candidate_stdout_archive_members_read"]
            and not readback["candidate_parser_native_qualification"],
            "retained evidence overstates its scope")

    spec = importlib.util.spec_from_file_location(
        "offline_cost_reader", ROOT / "scripts/ci/qualify_owned_cost_json_features.py")
    require(spec is not None and spec.loader is not None, "reader module unavailable")
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    require(reader.ORIGINAL_TESTS == frozenset(names)
            and reader.ORIGINAL_IGNORED_TESTS == frozenset(ignored),
            "proposed reader changed the original roster")
    results = []

    def control(name: str, expected_refusal: bool, action) -> None:
        refused = False
        try:
            action()
        except RuntimeError:
            refused = True
        require(refused == expected_refusal, "inert reader fixture differs: " + name)
        results.append({"name": name, "expected_refusal": expected_refusal, "observed": True})

    candidate_list = "\n".join(name + ": test" for name in sorted(reader.CANDIDATE_TESTS))
    candidate_list += "\n\n26 tests, 0 benchmarks\n"
    control("observed_old_22_roster_is_still_valid_only_for_baseline", False,
            lambda: reader.check_listing(reconstructed.decode(), reader.ORIGINAL_TESTS))
    control("observed_stale_22_roster_refused_for_candidate", True,
            lambda: reader.check_listing(reconstructed.decode(), reader.CANDIDATE_TESTS))
    control("declared_26_name_list_fixture_passes", False,
            lambda: reader.check_listing(candidate_list, reader.CANDIDATE_TESTS))
    added = sorted(reader.ADDED_TESTS)[0]
    retained = sorted(reader.ORIGINAL_TESTS)[0]
    duplicate = candidate_list.replace(added + ": test", retained + ": test")
    control("26_lines_with_duplicate_instead_of_new_test_refused", True,
            lambda: reader.check_listing(duplicate, reader.CANDIDATE_TESTS))
    lines = ["synthetic reader fixture; no native execution", "running 26 tests"]
    for name in sorted(reader.CANDIDATE_TESTS):
        status = "ignored, retained" if name in reader.ORIGINAL_IGNORED_TESTS else "ok"
        if name.startswith("circuit_evaluation::retained_"):
            status = '{"inert_fixture": true}\nok'
        lines.append("test " + name + " ... " + status)
    lines += ["", "test result: ok. 18 passed; 0 failed; 8 ignored; 0 measured; "
              "0 filtered out; finished in 0.00s", ""]
    complete = "\n".join(lines)
    control("synthetic_complete_result_retains_multiline_original_stdout", False,
            lambda: reader.check_candidate_results(complete))
    original_ignored = sorted(reader.ORIGINAL_IGNORED_TESTS)[0]
    swapped = complete.replace("test " + added + " ... ok",
                               "test " + added + " ... ignored, swapped fixture")
    swapped = swapped.replace("test " + original_ignored + " ... ignored, retained",
                              "test " + original_ignored + " ... ok")
    control("unchanged_counts_cannot_hide_ignored_new_test", True,
            lambda: reader.check_candidate_results(swapped))
    control("zero_filtered_requirement_preserved", True,
            lambda: reader.check_candidate_results(complete.replace("0 filtered out;",
                                                                    "1 filtered out;")))
    previous = json.loads((HERE / "OFFLINE_READER_PREPARATION.json").read_text())
    require(results == previous["controls"], "retained offline fixture record differs")
    print(json.dumps({"result": "PASS", "full_decoded_job_logs": files,
                      "original_roster_sha256": roster_hash, "inert_reader_controls": len(results),
                      "native_tests_run": False, "new_workflow_started": False,
                      "provider_zips_downloaded": False}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
