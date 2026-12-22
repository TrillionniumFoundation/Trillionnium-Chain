"""Qualify complete HIA JSONL serialization through the two real Workers.

The original transport and preceding index helper supply only pure projections,
process capture and artifact validation. Their historical qualification
entrypoints are never called. All eighteen fields, their order, JSON escaping,
numeric representation and final line feed have an independent byte oracle.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from hia.platform.worker_decisions import audit_index_cli as index

transport, display = index.transport, index.display
require = transport.require
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-jsonl-cli-qualification.v1"
MODES, FORMATS = index.MODES, index.FORMATS
MAX_LOG_BYTES, MAX_RECORDS = index.MAX_LOG_BYTES, index.MAX_RECORDS
NEAR_LIMIT_BYTES = MAX_LOG_BYTES - 4096
WIDE_BYTES = (17 << 20) + 4097
SCENARIOS = ("empty", "all-excluded", "complete-eighteen-fields",
    "escaped-unicode", "many-rows-1025", "wide-request", "wide-utf8-request",
    "wide-escaped-request", "full-100000", "near-journal-limit")
QUERY_SCENARIOS = ("empty", "complete-eighteen-fields", "escaped-unicode",
                   "many-rows-1025", "full-100000")
QUERY_NAMES = index.QUERY_NAMES
EXPORT_INVOCATIONS = len(SCENARIOS) * len(MODES) * len(FORMATS)
QUERY_INVOCATIONS = len(QUERY_SCENARIOS) * len(MODES) * len(QUERY_NAMES)
AUDIT_PATH = index.AUDIT_PATH
INDEX_PATH = "hia/platform/worker_decisions/audit_index_cli.py"
SOURCE_PATHS = tuple(sorted(set(index.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_jsonl_cli.py",
    "hia/tests/test_worker_audit_jsonl_cli.py",
    "hia/src/worker_agent/audit_jsonl_line.hepta",
    "hia/src/worker_agent/audit_jsonl_line_measure.hepta",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_jsonl.rs",
    "hia/tests/rust_worker_audit_jsonl_boundary.rs",
    "hia/tests/worker_audit_seventh_parent_original.py",
    "hia/tests/worker_audit_verified_seventh_parent.py",
    "hia/tests/test_worker_audit_jsonl_original.py",
}))
# Exact reviewed consumer and immutable helper identities.
REVIEWED = {
    "hia/platform/worker_decisions/audit_display_cli.py": {
        "bytes": 26144,
        "sha256": "337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94"
    },
    "hia/platform/worker_decisions/audit_index_cli.py": {
        "bytes": 27244,
        "sha256": "8126d6b0fbb8b3969117d13e0ca71daeecba53de32d9eb4d3a8bb0ded0a7b146"
    },
    "hia/platform/worker_decisions/audit_selection_cli.py": {
        "bytes": 24532,
        "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"
    },
    "hia/tests/rust_worker_audit_jsonl_boundary.rs": {
        "bytes": 19956,
        "sha256": "b6213bcabb99db781632cd92b6bb637ec80a00407dab25c1b304efdff818e7fd"
    },
    "trillionnium/crates/trnm-worker-agent/src/audit.rs": {
        "bytes": 92075,
        "sha256": "ca9dafd7fc357e2cab8e4e49a6080d55bf47c7846eed293b0807f1920d2bf1b8"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_jsonl.rs": {
        "bytes": 9810,
        "sha256": "4590faad37f1a82724e02254a9f7212535d2294f644c193a77de50be9e0913ea"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs": {
        "bytes": 5231,
        "sha256": "588df983914d7ea1cf263d26ccfe9a8fcaccecaa318fca2bcb0823b7859fdf2d"
    }
}
REVIEWED_PATHS = frozenset((AUDIT_PATH, INDEX_PATH, index.TRANSPORT_PATH,
    index.DISPLAY_PATH,
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_jsonl.rs",
    "hia/tests/rust_worker_audit_jsonl_boundary.rs"))
REPUTATION = {
    3: ("accepted", 3, 3, 10000, 10000, 0, 0),
    -1: ("adapter_retry_exhausted", -1, 2, 6666, -3333, 1, 13333),
    -2: ("verifier_rejected", -2, 1, 3333, -6666, 2, 16666),
    -3: ("adapter_non_retriable", -3, 0, 0, -10000, 3, 20000),
}
REPUTATION_FIELDS = display.EXPORT_FIELDS[11:]
TASKS = (0, 1, 255, 256, (1 << 32) - 1, 1 << 32, 1 << 63, (1 << 64) - 1)
DELTAS = (None, 3, -1, -2, -3, 0, 1, -2147483648, 2147483647)
ESCAPES = ("".join(map(chr, range(32))) + '"\\/|'
           + "\u007f\u0085\u00a0\u2028\u2029\ufeff鏈🧾")
REQUESTS = ("", "plain", '"quoted"\\path/', ESCAPES, "重複|request\n\0")

def jsonl_bytes(rows):
    return b"".join(json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                               allow_nan=False).encode("utf-8") + b"\n" for row in rows)

def complete_projection(row):
    projected = index.projection(row)
    require(row.get("provider_request_id") in (None, "request-1"),
            "JSONL fixture uses an unreviewed provider request normalization")
    projected.update(zip(REPUTATION_FIELDS,
                         REPUTATION.get(row.get("reputation_delta"), (None,) * 7)))
    require(tuple(projected) == display.EXPORT_FIELDS,
            "Independent complete original export field order changed")
    return projected

def expectations(rows):
    return [complete_projection(row) for row in rows if row["status"] in index.INCLUDED]

def record(number):
    row = index.record(number)
    row["task_id"] = TASKS[number % len(TASKS)]
    row["request_id"] = REQUESTS[number % len(REQUESTS)]
    row["provider_request_id"] = None if number % 3 == 0 else "request-1"
    row["reputation_delta"] = DELTAS[number % len(DELTAS)]
    return row

def success_rows(scenario):
    require(scenario in SCENARIOS, "Unknown JSONL scenario")
    if scenario == "empty":
        return []
    if scenario == "all-excluded":
        rows = [record(i) for i in range(129)]
        for i, row in enumerate(rows):
            row["status"] = ("pending", "REJECTED", "rejected ")[i % 3]
        return rows
    if scenario == "full-100000":
        return index.success_rows(scenario)
    if scenario == "complete-eighteen-fields":
        return [record(i) for i in range(513)]
    if scenario == "escaped-unicode":
        rows = [record(i) for i in range(256)]
        for i, row in enumerate(rows):
            row["request_id"] = chr(i) + ESCAPES + chr(0x10ffff) + str(i)
        return rows
    if scenario == "many-rows-1025":
        return [record(i) for i in range(1025)]
    rows = [record(i) for i in range(3)]
    if scenario == "wide-request":
        rows[1]["request_id"] = "x" * WIDE_BYTES
    elif scenario == "wide-utf8-request":
        unit = "鏈🧾"
        rows[1]["request_id"] = unit * (WIDE_BYTES // len(unit.encode("utf-8")))
        rows[1]["request_id"] += "x" * (WIDE_BYTES - len(rows[1]["request_id"].encode("utf-8")))
    elif scenario == "wide-escaped-request":
        rows[1]["request_id"] = "\0" * ((3 << 20) + 8193)
    else:
        rows[1]["request_id"] = ""
        padding = NEAR_LIMIT_BYTES - len(transport.encode(rows))
        require(padding > 63 << 20, "Near-limit JSONL fixture lost its wide selected request")
        rows[1]["request_id"] = "x" * padding
        require(len(transport.encode(rows)) == NEAR_LIMIT_BYTES,
                "Near-limit JSONL journal extent differs")
    return rows

def fixture_summary(scenario, rows, source, expected):
    require(len(source) <= MAX_LOG_BYTES and len(rows) <= MAX_RECORDS,
            "JSONL fixture exceeds the original journal domain")
    payload = jsonl_bytes(expected)
    maximum = max((len(row["request_id"].encode("utf-8")) for row in rows), default=0)
    if scenario in ("wide-request", "wide-utf8-request"):
        require(maximum == WIDE_BYTES and maximum > 17 << 20,
                "Wide JSONL request no longer spans the original raw string domain")
    if scenario == "wide-escaped-request":
        require(maximum > 3 << 20 and len(payload) > 18 << 20 and b"\\u0000" in payload,
                "Escaped JSONL fixture lost its measured output expansion")
    if scenario == "near-journal-limit":
        require(len(source) == NEAR_LIMIT_BYTES and maximum > 63 << 20,
                "Near-limit selected JSONL request changed")
    if scenario == "full-100000":
        require(len(rows) == len(expected) == MAX_RECORDS,
                "Full JSONL fixture lost original attendance")
    if scenario in QUERY_SCENARIOS:
        require(len(payload) <= MAX_LOG_BYTES and
                all(len(line) <= 1 << 20 for line in payload.split(b"\n")),
                "JSONL query fixture exceeds the unchanged original artifact limits")
    return {"input_records": len(rows), "selected_records": len(expected),
        "journal_bytes": len(source), "maximum_raw_request_bytes": maximum,
        "expected_complete_jsonl": transport.identity(payload),
        "expected_index": transport.identity(index.pretty(index.expected_index(expected))),
        "actual_queries_expected": scenario in QUERY_SCENARIOS}

def validate_complete_jsonl(payload, expected):
    exports = display.validate_projection(payload, expected)
    require(all(tuple(row) == display.EXPORT_FIELDS for row in exports),
            "Actual complete JSONL field order differs")
    require(payload == jsonl_bytes(expected),
            "Actual complete JSONL differs from independent eighteen-field bytes")
    return exports

def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}

def strict_binding(sources):
    from hia.tests import worker_audit_original as original
    require(Path(index.__file__).resolve() == ROOT / INDEX_PATH and
            Path(original.__file__).resolve() == ROOT / "hia/tests/worker_audit_original.py",
            "JSONL qualification belongs to another checkout")
    require(set(REVIEWED) == REVIEWED_PATHS and
            all(sources.get(name) == expected for name, expected in REVIEWED.items()),
            "JSONL CLI requires the exact reviewed eighth consumer and immutable helpers")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"] and
            binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"] and
            binding.get("jsonl_projection_applied") is True,
            "JSONL CLI requires the strict active eighth consumer inverse")
    return binding

def validate_observation(observation, expected, fixture, worker):
    verified, exports = index.validate_observation(observation, expected, fixture, worker)
    payload = Path(observation["destination"]).read_bytes()
    if observation["extension"] == "jsonl":
        exports = validate_complete_jsonl(payload, expected)
        verified["complete_eighteen_field_jsonl_bytes_checked"] = True
    else:
        require(payload == display.markdown_bytes(expected),
                "Actual Markdown differs from independent complete original export")
        verified["complete_independent_markdown_bytes_checked"] = True
    return verified, exports

def validate_roster(report):
    require(report["schema"] == SCHEMA and set(report["successes"]) == set(SCENARIOS)
            and report["success_invocations"] == EXPORT_INVOCATIONS
            and report["query_invocations"] == QUERY_INVOCATIONS,
            "JSONL actual invocation roster differs")
    for scenario, row in report["successes"].items():
        require(set(row["observations"]) == set(MODES) and set(row["queries"]) == set(MODES),
                "JSONL Worker profile or query roster differs")
        for mode, observed in row["observations"].items():
            require(set(observed) == set(FORMATS), "JSONL actual format roster differs")
            names = tuple(item["name"] for item in row["queries"][mode])
            require(names == (QUERY_NAMES if scenario in QUERY_SCENARIOS else ()),
                    "JSONL actual query roster differs")

def qualify(output, workers):
    require(set(workers) == set(MODES), "JSONL CLI requires both real Worker profiles")
    workers = {mode: transport.regular(Path(workers[mode]).absolute(), allow_hardlinks=True)
               for mode in MODES}
    before_workers = {mode: transport.file_identity(worker, allow_hardlinks=True)
                      for mode, worker in workers.items()}
    require(workers["default"] != workers["selfhost"] and
            before_workers["default"] != before_workers["selfhost"],
            "JSONL CLI requires two independently built Workers")
    output = Path(output).absolute()
    require(not output.is_relative_to(ROOT) and not output.exists() and ".." not in output.parts
            and not any(path.is_symlink() for path in (output, *output.parents)),
            "JSONL evidence must be a fresh external nonaliased directory")
    sources = source_snapshot()
    binding = strict_binding(sources)
    output.mkdir(mode=0o700)
    fixtures, invocations, queries = output / "fixtures", output / "invocations", output / "queries"
    for path in (fixtures, invocations, queries):
        path.mkdir(mode=0o700)
    report = {"schema": SCHEMA, "status": "RUNNING", "directory": str(output),
        "sources_before": sources, "audit_binding": binding, "workers_before": before_workers,
        "journal_limit_bytes": MAX_LOG_BYTES, "journal_limit_records": MAX_RECORDS,
        "successes": {}, "success_invocations": 0, "query_invocations": 0,
        "unexpected_nonzero_is_failure": True, "synthetic_worker_observations": False,
        "complete_original_eighteen_fields_independent": True,
        "historical_index_qualification_invoked": False}
    transport.save(output / "result.json", report)
    try:
        for scenario in SCENARIOS:
            rows = success_rows(scenario)
            source = transport.encode(rows)
            expected = expectations(rows)
            summary = fixture_summary(scenario, rows, source, expected)
            summary["fixture"] = transport.prepare_fixture(fixtures / scenario, source)
            summary["expectation_files"] = index.expectation_files(fixtures / scenario, expected)
            del rows, source
            summary["observations"], summary["verification"], summary["queries"] = {}, {}, {}
            report["successes"][scenario] = summary
            for mode in MODES:
                summary["observations"][mode], summary["verification"][mode] = {}, {}
                for extension in FORMATS:
                    observation = transport.invoke(invocations / f"{scenario}-{mode}-{extension}",
                        workers[mode], summary["fixture"], extension, "absent-parent")
                    summary["observations"][mode][extension] = observation
                    report["success_invocations"] += 1
                    transport.save(output / "result.json", report)
                    verified, _ = validate_observation(observation, expected,
                                                       summary["fixture"], workers[mode])
                    summary["verification"][mode][extension] = verified
                summary["queries"][mode] = []
                if scenario in QUERY_SCENARIOS:
                    destination = summary["observations"][mode]["jsonl"]["destination"]
                    for spec in index.query_specs(expected):
                        observation = index.invoke_query(queries / f"{scenario}-{mode}-{spec[0]}",
                            workers[mode], destination, expected, spec)
                        summary["queries"][mode].append(observation)
                        report["query_invocations"] += 1
                        transport.save(output / "result.json", report)
                        index.validate_query(observation, workers[mode], expected)
            summary["comparison"] = transport.compare_success(summary["observations"])
            transport.save(output / "result.json", report)
        validate_roster(report)
        for summary in report["successes"].values():
            expected = index.read_expectation(summary)
            require(transport.identity(jsonl_bytes(expected)) == summary["expected_complete_jsonl"],
                    "Independent complete original export expectation changed")
            for mode in MODES:
                for extension in FORMATS:
                    validate_observation(summary["observations"][mode][extension],
                                         expected, summary["fixture"], workers[mode])
                for observation in summary["queries"][mode]:
                    index.validate_query(observation, workers[mode], expected)
            transport.compare_success(summary["observations"])
        report["sources_after"] = source_snapshot()
        report["workers_after"] = {mode: transport.file_identity(worker, allow_hardlinks=True)
                                    for mode, worker in workers.items()}
        require(report["sources_after"] == sources and report["workers_after"] == before_workers
                and strict_binding(report["sources_after"]) == binding,
                "JSONL sources, strict inverse or actual executable identities changed")
        report["status"] = "PASS"
    except Exception as error:
        report["status"], report["error"] = "FAIL", repr(error)
        try:
            report["sources_after"] = source_snapshot()
            report["workers_after"] = {mode: transport.file_identity(worker, allow_hardlinks=True)
                                      for mode, worker in workers.items()}
        except Exception as capture_error:
            report["final_snapshot_error"] = repr(capture_error)
        transport.save(output / "result.json", report)
        raise
    transport.save(output / "result.json", report)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--default-worker", type=Path, required=True)
    parser.add_argument("--selected-worker", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.output, {"default": args.default_worker, "selfhost": args.selected_worker})
    print(json.dumps({"schema": SCHEMA, "status": report["status"],
        "success_invocations": report["success_invocations"], "query_invocations": report["query_invocations"],
        "result": str(Path(report["directory"]) / "result.json")}, sort_keys=True))

if __name__ == "__main__":
    main()
