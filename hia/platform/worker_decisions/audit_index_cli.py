"""Qualify complete HIA audit indexes through the two real Worker command lines.

Only fixed original transport and pure display helpers are reused. This helper
does not invoke their historical consumer qualification. All eight index maps
and exact pretty JSON are independently derived from the original input
projection. Actual export and query processes retain their raw observations.
"""
from __future__ import annotations

import argparse
import copy
from hashlib import sha256
import json
from pathlib import Path

from hia.platform.worker_decisions import audit_display_cli as display
from hia.platform.worker_decisions import audit_selection_cli as transport

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-index-cli-qualification.v1"
MODES, FORMATS = transport.MODES, transport.FORMATS
INCLUDED = transport.INCLUDED
MAX_LOG_BYTES = 64 * 1024 * 1024
NEAR_LIMIT_BYTES = MAX_LOG_BYTES - 4096
MAX_RECORDS = 100000
SCENARIOS = ("empty", "all-excluded", "canonical-eight-maps",
    "merge-63", "merge-64", "merge-65", "merge-127", "merge-128", "merge-129",
    "many-groups-1025", "full-100000", "near-journal-limit")
QUERY_SCENARIOS = ("empty", "canonical-eight-maps", "many-groups-1025",
                   "full-100000", "near-journal-limit")
QUERY_NAMES = ("task-first", "task-missing", "fingerprint-first")
EXPORT_INVOCATIONS = len(SCENARIOS) * len(MODES) * len(FORMATS)
QUERY_INVOCATIONS = len(QUERY_SCENARIOS) * len(MODES) * len(QUERY_NAMES)
PROVIDERS = (None, "", " Provider A ", 'Provider "quoted" \\ path | A',
             "Case", "case", "P" * 64)
MODELS = (None, "", " Model B ", 'Model "quoted" \\ | B', "M" * 128)
ADAPTERS = (None, " Adapter C ", "")
SCHEMAS = (None, "LLM.v1", "LLM.v2", "L-L_M/v.2", "LLMv3")
PROTOCOL_CASES = {None: None, "": None, "A2A": "a2a", "MCP": "mcp", "unknown": None}
WIDE_COMPLIANCE = "a" * 31 + "-" + "b" * 32
COMPLIANCE_CASES = {None: None, "": None,
    "CN-PII-RESTRICTED": "cn-pii-restricted", "CN.PII.Restricted": "cn-pii-restricted",
    WIDE_COMPLIANCE: WIDE_COMPLIANCE, "single": None}
TASKS = (1, 10, 2, (1 << 64) - 1, 0)
MAP_FIELDS = (
    ("by_task_id", "task_id"), ("by_status", "status"),
    ("by_status_phase", "status_phase"), ("by_provider", "provider"),
    ("by_model", "model"), ("by_agent_protocol", "agent_protocol"),
    ("by_compliance_profile", "compliance_profile"),
    ("by_provenance_fingerprint", "provenance_fingerprint"))
AUDIT_PATH = "trillionnium/crates/trnm-worker-agent/src/audit.rs"
TRANSPORT_PATH = "hia/platform/worker_decisions/audit_selection_cli.py"
DISPLAY_PATH = "hia/platform/worker_decisions/audit_display_cli.py"
SOURCE_PATHS = tuple(sorted(set(display.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_index_cli.py",
    "hia/tests/test_worker_audit_index_cli.py",
    "hia/tests/worker_audit_sixth_parent_original.py",
    "hia/tests/worker_audit_verified_sixth_parent.py",
    "hia/tests/test_worker_audit_index_original.py",
    "hia/tests/rust_worker_audit_index_boundary.rs",
    "hia/src/worker_agent/audit_index_group_wig2.hepta",
    "hia/src/worker_agent/audit_index_group.hepta",
    "hia/src/worker_agent/audit_index_wire_measure.hepta",
    "hia/src/worker_agent/audit_index_wire.hepta",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index.rs",
    "trillionnium/crates/trnm-worker-agent/src/audit/artifact.rs",
    "trillionnium/crates/trnm-worker-agent/src/cli.rs",
    "trillionnium/crates/trnm-worker-agent/src/dispatch.rs",
}))
REVIEWED = {
    AUDIT_PATH: {"bytes": 71752, "sha256": "b8e172c40bd31098d6fc7f744531a4cb4342f0d55bfe0aff04675a651b2b6e93"},
    TRANSPORT_PATH: {"bytes": 24532, "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"},
    DISPLAY_PATH: {"bytes": 26144, "sha256": "337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94"},
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs":
        {"bytes": 5180, "sha256": "733c9e5207ff5a9ea5092483214d064c2637dacaf71be60a832a895c7922b177"},
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index.rs":
        {"bytes": 23040, "sha256": "d19ad68c1970b0ef9a1d69b45627d29d2cd4e1ea7faa8a166128343054ad894f"},
    "hia/tests/rust_worker_audit_index_boundary.rs":
        {"bytes": 21501, "sha256": "61173dbfd1a9866596374717f851f63e749dc2c62327d9aae709a0746f2f1a44"},
}
require = transport.require


def pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def record(index, *, unique=False):
    row = transport.record(index, INCLUDED[index % len(INCLUDED)])
    row.update(request_id=f"index-{index % 19}", task_id=index if unique else TASKS[index % len(TASKS)],
        channel="i", user_id="u", session_id="s", text="",
        idempotency_key=f"i{index}", provider_request_id="request-1",
        provenance_schema_version=SCHEMAS[index % len(SCHEMAS)],
        llm_provenance={
            "provider": f"Provider-{index:06d}" if unique else PROVIDERS[index % len(PROVIDERS)],
            "model": f"Model-{index:06d}" if unique else MODELS[index % len(MODELS)],
            "adapter": ADAPTERS[index % len(ADAPTERS)],
            "agent_protocol": tuple(PROTOCOL_CASES)[index % len(PROTOCOL_CASES)],
            "compliance_profile": tuple(COMPLIANCE_CASES)[index % len(COMPLIANCE_CASES)]})
    if not unique and index % 17 == 0:
        row["llm_provenance"] = None
    if index % 101 == 13:
        row["request_id"] = "repeat|鏈\r\n\0🧾"
    return row


def success_rows(scenario):
    require(scenario in SCENARIOS, "Unknown index success scenario")
    if scenario == "empty":
        return []
    if scenario == "all-excluded":
        rows = [record(i) for i in range(129)]
        for i, row in enumerate(rows):
            row["status"] = ("pending", "REJECTED", "rejected ")[i % 3]
        return rows
    if scenario.startswith("merge-"):
        return [record(i) for i in range(int(scenario[6:]))]
    if scenario == "many-groups-1025":
        return [record(i, unique=True) for i in range(1025)]
    if scenario == "full-100000":
        return [record(i) for i in range(MAX_RECORDS)]
    if scenario == "canonical-eight-maps":
        rows = [record(i) for i in range(513)]
        # Source positions and selected ordinals are deliberately different.
        rows.insert(64, dict(record(888), status="pending"))
        rows.insert(129, dict(record(889), status="REJECTED"))
        rows.extend(copy.deepcopy(rows[i]) for i in (0, 63, 64, 128, 256, 0))
        return rows
    rows = [record(i) for i in range(129)]
    padding = NEAR_LIMIT_BYTES - len(transport.encode(rows))
    require(padding > 63 << 20, "Near-limit index fixture lost its nonindexed wide text")
    rows[0]["text"] = "x" * padding
    require(len(transport.encode(rows)) == NEAR_LIMIT_BYTES, "Near-limit index journal extent differs")
    return rows


def projection(row):
    provenance = row.get("llm_provenance") or {}
    schema = display.canonical_schema(row.get("provenance_schema_version"))
    provider = display.canonical_label(provenance.get("provider"), 64)
    model = display.canonical_label(provenance.get("model"), 128)
    adapter = display.canonical_label(provenance.get("adapter"), 64)
    raw_protocol, raw_compliance = provenance.get("agent_protocol"), provenance.get("compliance_profile")
    require(raw_protocol in PROTOCOL_CASES and raw_compliance in COMPLIANCE_CASES,
            "Index fixture uses an unreviewed protocol/compliance expectation")
    protocol = PROTOCOL_CASES[raw_protocol] if schema == "llm.v2" else None
    compliance = COMPLIANCE_CASES[raw_compliance] if schema == "llm.v2" else None
    fingerprint = None
    if schema is not None and any(value is not None for value in
                                   (provider, model, adapter, protocol, compliance)):
        values = (schema, provider, model, adapter, protocol, compliance)
        material = ";".join(key + "=" + (value if value is not None else "-")
            for key, value in zip(("schema", "provider", "model", "adapter",
                                  "agent_protocol", "compliance_profile"), values))
        # Functional interoperability with the unchanged provenance constructor.
        fingerprint = sha256(material.encode("utf-8")).hexdigest()
    return {"request_id": row["request_id"], "task_id": row["task_id"], "status": row["status"],
        "provider_request_id": row.get("provider_request_id"),
        "provenance_schema_version": schema, "provenance_fingerprint": fingerprint,
        "provider": provider, "model": model, "adapter": adapter,
        "agent_protocol": protocol, "compliance_profile": compliance}


def expectations(rows):
    return [projection(row) for row in rows if row["status"] in INCLUDED]


def expected_index(expected):
    result = {"version": 1, "total_records": len(expected)}
    for target, field in MAP_FIELDS:
        groups = {}
        for ordinal, row in enumerate(expected):
            value = ("terminal" if row["status"] == "rejected" else "active") \
                if field == "status_phase" else row[field]
            if value is not None:
                groups.setdefault(str(value), []).append(ordinal)
        result[target] = {key: groups[key] for key in sorted(groups)}
    return result


def fixture_summary(scenario, rows, source, expected):
    require(len(source) <= MAX_LOG_BYTES and len(rows) <= MAX_RECORDS,
            "Index fixture exceeds the original journal domain")
    selected = len(expected)
    if scenario.startswith("merge-"):
        require(selected == int(scenario[6:]), "Index merge-boundary attendance differs")
    if scenario == "full-100000":
        require(len(rows) == selected == MAX_RECORDS and len(source) > 17 << 20,
                "Index complete-domain journal must retain every original row")
    if scenario == "near-journal-limit":
        require(len(source) == NEAR_LIMIT_BYTES
                and len(rows[0]["text"].encode("utf-8")) > 63 << 20,
                "Near-limit index input must exercise original nonindexed source text")
    index = expected_index(expected)
    return {"input_records": len(rows), "selected_records": selected,
        "journal_bytes": len(source),
        "maximum_nonindexed_text_bytes": max((len(row["text"].encode("utf-8")) for row in rows), default=0),
        "map_key_counts": {name: len(index[name]) for name, _ in MAP_FIELDS},
        "expected_index": transport.identity(pretty(index))}


def validate_index(payload, expected):
    value = display.json_value(payload)
    require(isinstance(value, dict) and tuple(value) == display.INDEX_FIELDS,
            "Actual index fields or serialized field order differ")
    wanted = expected_index(expected)
    require(payload == pretty(wanted), "Actual complete index differs from independent eight-map pretty bytes")
    return value


def expectation_files(directory, expected):
    projection_file, index_file = directory / "expected-projection.jsonl", directory / "expected-index.json"
    transport.write_new(projection_file, b"".join(json.dumps(row, ensure_ascii=False,
        separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n" for row in expected))
    transport.write_new(index_file, pretty(expected_index(expected)))
    return {"projection": {"path": str(projection_file), **transport.file_identity(projection_file)},
            "index": {"path": str(index_file), **transport.file_identity(index_file)}}


def read_expectation(summary):
    paths = summary["expectation_files"]
    for item in paths.values():
        require(transport.file_identity(item["path"]) == {k: item[k] for k in ("bytes", "sha256")},
                "Independent index expectation artifact changed")
    payload = Path(paths["projection"]["path"]).read_bytes()
    require(not payload or payload.endswith(b"\n"), "Independent projection is incomplete")
    expected = [display.json_value(line) for line in payload.split(b"\n")[:-1]] if payload else []
    require(len(expected) == summary["selected_records"], "Independent projection attendance changed")
    validate_index(Path(paths["index"]["path"]).read_bytes(), expected)
    return expected


def validate_observation(observation, expected, fixture, worker):
    destination = Path(observation["destination"])
    evidence = destination.parent.parent / "evidence"
    receipt = observation["process"]
    require(Path(receipt["directory"]) == evidence and receipt["cwd"] == str(destination.parent.parent)
        and receipt["argv"] == [str(worker), "export-audit", "--ingress-file", fixture["journal"],
                                "--output-file", str(destination)],
        "Actual index export command binding differs")
    require(display.json_value(transport.regular(evidence / "process.json").read_bytes()) == receipt
        and display.json_value(transport.regular(evidence / "observation.json").read_bytes()) == observation,
        "Actual index export observation changed")
    attendance = [[row[k] for k in ("request_id", "task_id", "status")] for row in expected]
    checked = transport.validate_success(observation, attendance)
    require(observation["input_before"] == observation["input_after"]
        == {"content": transport.file_identity(fixture["journal"]), "metadata": transport.metadata(fixture["journal"])}
        and transport.file_identity(fixture["source"]) == fixture["identity"]
        and transport.equal_files(fixture["source"], fixture["journal"]),
        "Actual index export changed its source journal")
    require(observation["worker_before"] == observation["worker_after"]
        == transport.file_identity(worker, allow_hardlinks=True), "Actual index Worker identity changed")
    index = Path(str(destination) + ".index.json")
    require({p.name for p in destination.parent.iterdir()} == {destination.name, index.name},
            "Actual index export created unrecorded files")
    for name, path in ((".", destination.parent), (destination.name, destination), (index.name, index)):
        require(transport.metadata(path) == observation["after"]["entries"][name]["metadata"],
                "Actual index export metadata changed after capture")
    validate_index(index.read_bytes(), expected)
    rows = display.validate_projection(destination.read_bytes(), expected) \
        if observation["extension"] == "jsonl" else None
    return {"artifacts": checked, "all_eight_maps_and_exact_pretty_bytes_checked": True,
            "independent_projection_checked": rows is not None}, rows


def query_specs(expected):
    first = expected[0]["task_id"] if expected else 1
    missing = (1 << 64) - 2
    require(all(row["task_id"] != missing for row in expected), "Missing task fixture unexpectedly exists")
    fingerprint = next((row["provenance_fingerprint"] for row in expected
                        if row["provenance_fingerprint"] is not None), "0" * 64)
    return (("task-first", "--task-id", str(first), "by_task_id", str(first)),
            ("task-missing", "--task-id", str(missing), "by_task_id", str(missing)),
            ("fingerprint-first", "--provenance-fingerprint", fingerprint.upper(),
             "by_provenance_fingerprint", fingerprint))


def query_value(exports, expected, spec):
    _, _, _, field, key = spec
    hits = expected_index(expected)[field].get(key, [])
    result = {"hit_indexes": hits, "records": []}
    for i in hits:
        row = dict(exports[i])
        row.update(proof_type=None, settlement_status=row["status"], timestamp_unix_ms=None)
        result["records"].append(row)
    if field == "by_provenance_fingerprint":
        result["provenance_fingerprint"] = key
    return result


def artifact_state(path):
    return {"content": transport.file_identity(path), "metadata": transport.metadata(path)}


def invoke_query(directory, worker, export, expected, spec):
    directory.mkdir(mode=0o700)
    evidence = directory / "evidence"
    evidence.mkdir(mode=0o700)
    paths = (Path(export), Path(str(export) + ".index.json"))
    before = {str(path): artifact_state(path) for path in paths}
    worker_before = transport.file_identity(worker, allow_hardlinks=True)
    argv = [str(worker), "query-audit", "--output-file", str(export), spec[1], spec[2]]
    receipt = transport.run_process(argv, directory, evidence)
    result = {"name": spec[0], "spec": list(spec), "export": str(export), "process": receipt,
        "before": before, "after": {str(path): artifact_state(path) for path in paths},
        "worker_before": worker_before, "worker_after": transport.file_identity(worker, allow_hardlinks=True)}
    transport.save(evidence / "query-observation.json", result)
    return result


def validate_query(observation, worker, expected):
    export = Path(observation["export"])
    receipt, spec = observation["process"], observation["spec"]
    evidence = Path(receipt["directory"])
    require(spec in [list(row) for row in query_specs(expected)] and observation["name"] == spec[0],
            "Actual query filter is outside the fixed scenario")
    require(receipt["cwd"] == str(evidence.parent) and evidence.name == "evidence"
        and receipt["argv"] == [str(worker), "query-audit", "--output-file", str(export), spec[1], spec[2]],
        "Actual query command binding differs")
    require(display.json_value(transport.regular(evidence / "process.json").read_bytes()) == receipt
        and display.json_value(transport.regular(evidence / "query-observation.json").read_bytes()) == observation,
        "Actual query observation changed")
    paths = (export, Path(str(export) + ".index.json"))
    require(observation["before"] == observation["after"]
        == {str(path): artifact_state(path) for path in paths}, "Actual query changed export/index artifacts")
    require(observation["worker_before"] == observation["worker_after"]
        == transport.file_identity(worker, allow_hardlinks=True), "Actual query Worker changed")
    exports = display.validate_projection(export.read_bytes(), expected)
    validate_index(paths[1].read_bytes(), expected)
    wanted = query_value(exports, expected, spec)
    transport.validate_process(receipt, returncode=0, stdout=pretty(wanted) + b"\n", stderr=b"")
    return {"complete_query_bytes_checked": True, "hit_count": len(wanted["hit_indexes"])}


def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}


def strict_binding(sources):
    from hia.tests import worker_audit_original as original
    require(Path(transport.__file__).resolve() == ROOT / TRANSPORT_PATH
        and Path(display.__file__).resolve() == ROOT / DISPLAY_PATH
        and Path(original.__file__).resolve() == ROOT / "hia/tests/worker_audit_original.py",
        "Index qualification helpers belong to another checkout")
    require(all(sources.get(name) == expected for name, expected in REVIEWED.items()),
            "Index CLI requires the exact reviewed consumer and immutable helpers")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"]
        and binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"]
        and binding.get("index_projection_applied") is True,
        "Index CLI requires the strict active seventh consumer inverse")
    return binding


def validate_roster(report):
    require(report["schema"] == SCHEMA and set(report["successes"]) == set(SCENARIOS)
        and report["success_invocations"] == EXPORT_INVOCATIONS
        and report["query_invocations"] == QUERY_INVOCATIONS, "Index actual invocation roster differs")
    for scenario, row in report["successes"].items():
        require(set(row["observations"]) == set(MODES) and set(row["queries"]) == set(MODES),
                "Index Worker profile or query roster differs")
        for mode, observed in row["observations"].items():
            require(set(observed) == set(FORMATS), "Index actual format roster differs")
            names = tuple(item["name"] for item in row["queries"].get(mode, []))
            require(names == (QUERY_NAMES if scenario in QUERY_SCENARIOS else ()),
                    "Index actual query roster differs")


def qualify(output, workers):
    require(set(workers) == set(MODES), "Index CLI requires default and selfhost Workers")
    workers = {mode: transport.regular(Path(workers[mode]).absolute(), allow_hardlinks=True) for mode in MODES}
    before_workers = {mode: transport.file_identity(worker, allow_hardlinks=True) for mode, worker in workers.items()}
    require(workers["default"] != workers["selfhost"] and before_workers["default"] != before_workers["selfhost"],
            "Index CLI requires two independently built Workers")
    output = Path(output).absolute()
    require(not output.is_relative_to(ROOT) and not output.exists() and ".." not in output.parts
        and not any(path.is_symlink() for path in (output, *output.parents)),
        "Index evidence must be a fresh external nonaliased directory")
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
        "pure_helpers_from_immutable_display_qualification": True,
        "historical_display_qualification_invoked": False}
    transport.save(output / "result.json", report)
    try:
        for scenario in SCENARIOS:
            rows = success_rows(scenario)
            source = transport.encode(rows)
            expected = expectations(rows)
            summary = fixture_summary(scenario, rows, source, expected)
            summary["fixture"] = transport.prepare_fixture(fixtures / scenario, source)
            summary["expectation_files"] = expectation_files(fixtures / scenario, expected)
            del rows, source
            summary["observations"], summary["verification"], summary["queries"] = {}, {}, {}
            report["successes"][scenario] = summary
            for mode in MODES:
                summary["observations"][mode], summary["verification"][mode] = {}, {}
                exports = None
                for extension in FORMATS:
                    observation = transport.invoke(invocations / f"{scenario}-{mode}-{extension}",
                        workers[mode], summary["fixture"], extension, "absent-parent")
                    summary["observations"][mode][extension] = observation
                    report["success_invocations"] += 1
                    transport.save(output / "result.json", report)
                    verified, projected = validate_observation(observation, expected, summary["fixture"], workers[mode])
                    summary["verification"][mode][extension] = verified
                    if extension == "jsonl":
                        exports = projected
                    else:
                        require(exports is not None and Path(observation["destination"]).read_bytes()
                                == display.markdown_bytes(exports), "Actual complete index Markdown differs")
                        verified["complete_markdown_matches_validated_jsonl"] = True
                summary["queries"][mode] = []
                if scenario in QUERY_SCENARIOS:
                    destination = summary["observations"][mode]["jsonl"]["destination"]
                    for spec in query_specs(expected):
                        observation = invoke_query(queries / f"{scenario}-{mode}-{spec[0]}", workers[mode],
                                                   destination, expected, spec)
                        summary["queries"][mode].append(observation)
                        report["query_invocations"] += 1
                        transport.save(output / "result.json", report)
                        validate_query(observation, workers[mode], expected)
                del exports
            summary["comparison"] = transport.compare_success(summary["observations"])
            transport.save(output / "result.json", report)
        validate_roster(report)
        for summary in report["successes"].values():
            expected = read_expectation(summary)
            for mode in MODES:
                exports = None
                for extension in FORMATS:
                    observed = summary["observations"][mode][extension]
                    _, projected = validate_observation(observed, expected, summary["fixture"], workers[mode])
                    if extension == "jsonl":
                        exports = projected
                    else:
                        require(Path(observed["destination"]).read_bytes() == display.markdown_bytes(exports),
                                "Retained index Markdown changed after a later invocation")
                for observation in summary["queries"][mode]:
                    validate_query(observation, workers[mode], expected)
            transport.compare_success(summary["observations"])
        report["sources_after"] = source_snapshot()
        report["workers_after"] = {mode: transport.file_identity(worker, allow_hardlinks=True) for mode, worker in workers.items()}
        require(report["sources_after"] == sources and report["workers_after"] == before_workers
                and strict_binding(report["sources_after"]) == binding,
                "Index sources, strict inverse, or actual executables changed")
        report["status"] = "PASS"
    except Exception as error:
        report["status"], report["error"] = "FAIL", repr(error)
        try:
            report["sources_after"] = source_snapshot()
            report["workers_after"] = {mode: transport.file_identity(worker, allow_hardlinks=True) for mode, worker in workers.items()}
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
