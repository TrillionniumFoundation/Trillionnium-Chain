"""Qualify generic query-audit output through both actual Worker CLIs."""
from __future__ import annotations
import argparse, copy, json, os
from pathlib import Path
from hia.platform.worker_decisions import audit_jsonl_cli as previous

index = previous.index
transport, display = index.transport, index.display
require = transport.require
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-query-cli-qualification.v1"
MODES = index.MODES
MAX_BYTES, MAX_LINE_BYTES = 64 << 20, 1 << 20
MAPS = ("by_task_id", "by_status", "by_status_phase", "by_provider", "by_model",
        "by_agent_protocol", "by_compliance_profile", "by_provenance_fingerprint")
FIELDS = display.EXPORT_FIELDS
QUERY_FIELDS = (*FIELDS, "proof_type", "settlement_status", "timestamp_unix_ms")
SUCCESS_SCENARIOS = (
    "empty", "sparse-no-task", "all-none", "present-empty", "option-masks",
    "full-integers", "escaped-unicode", "repeated-unsorted", "inconsistent-maps",
    "unknown-fields-blank-lines", "exact-line-boundary", "repeated-large-rows",
    "more-than-100000", "opaque-128-key", "near-artifact-limit", "raw-labels",
)
REFUSAL_SCENARIOS = (
    "neither-filter-first", "both-filters-first", "missing-index-first",
    "format-before-read", "missing-export", "nonregular-export",
    "untrusted-export-mode", "oversize-export", "invalid-export-utf8",
    "oversize-export-line", "malformed-export-first", "late-malformed-export",
    "oversize-index", "oversize-index-line", "index-version-first",
    "index-total-first", "selected-map-offset", "unselected-map-offset",
    "index-before-invalid-filter", "invalid-filter",
)
QUERY_NAMES = ("task-hit", "task-missing", "fingerprint-hit")
SUCCESS_INVOCATIONS = len(SUCCESS_SCENARIOS) * len(MODES) * len(QUERY_NAMES)
REFUSAL_INVOCATIONS = len(REFUSAL_SCENARIOS) * len(MODES)
AUDIT_PATH = index.AUDIT_PATH
BOUNDARY_PATH = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs"
HARNESS_PATH = "hia/tests/rust_worker_audit_query_boundary.rs"
SOURCE_PATHS = tuple(sorted(set(previous.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_query_cli.py",
    "hia/tests/test_worker_audit_query_cli.py",
    "hia/src/worker_agent/audit_query_row.hepta",
    "hia/src/worker_agent/audit_query_row_measure.hepta",
    "hia/src/worker_agent/audit_query_layout.hepta",
    "hia/src/worker_agent/audit_query_layout_measure.hepta",
    "hia/src/worker_agent/audit_query_native.md",
    "hia/tests/test_worker_audit_query_native.py",
    "hia/src/worker_agent/audit_task_query_pretty.hepta",
    "hia/src/worker_agent/audit_provenance.hepta",
    "hia/src/worker_agent/audit_metadata_normalize.hepta",
    "hia/tests/worker_audit_ninth_parent_original.py",
    "hia/tests/worker_audit_verified_ninth_parent.py",
    "hia/tests/test_worker_audit_query_original.py",
    "hia/tests/worker_audit_eighth_parent_original.py",
    "hia/tests/worker_audit_verified_eighth_parent.py",
    "hia/tests/test_worker_audit_provenance_original.py",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs", BOUNDARY_PATH, HARNESS_PATH,
}))
FROZEN_HELPERS = {
    "hia/platform/worker_decisions/audit_jsonl_cli.py": {
        "bytes": 18264, "sha256": "fa6c80e82c8507913ec17ea0c17d89da91ccaa46d141fdf6ae799265bad3305b"},
    "hia/platform/worker_decisions/audit_index_cli.py": {
        "bytes": 27244, "sha256": "8126d6b0fbb8b3969117d13e0ca71daeecba53de32d9eb4d3a8bb0ded0a7b146"},
    "hia/platform/worker_decisions/audit_display_cli.py": {
        "bytes": 26144, "sha256": "337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94"},
    "hia/platform/worker_decisions/audit_selection_cli.py": {
        "bytes": 24532, "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"},
}
REVIEWED_PATHS = frozenset((*FROZEN_HELPERS, AUDIT_PATH, BOUNDARY_PATH, HARNESS_PATH,
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs"))
# Actual qualification requires these reviewed current sources and immutable helpers.
REVIEWED = {
    "hia/platform/worker_decisions/audit_display_cli.py": {
        "bytes": 26144,
        "sha256": "337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94"
    },
    "hia/platform/worker_decisions/audit_index_cli.py": {
        "bytes": 27244,
        "sha256": "8126d6b0fbb8b3969117d13e0ca71daeecba53de32d9eb4d3a8bb0ded0a7b146"
    },
    "hia/platform/worker_decisions/audit_jsonl_cli.py": {
        "bytes": 18264,
        "sha256": "fa6c80e82c8507913ec17ea0c17d89da91ccaa46d141fdf6ae799265bad3305b"
    },
    "hia/platform/worker_decisions/audit_selection_cli.py": {
        "bytes": 24532,
        "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"
    },
    "hia/tests/rust_worker_audit_query_boundary.rs": {
        "bytes": 26594,
        "sha256": "faab15f241fa9215d126bcc20ced48487a1d8e39cc69953e5ac659434dc5dd45"
    },
    "trillionnium/crates/trnm-worker-agent/src/audit.rs": {
        "bytes": 120491,
        "sha256": "70a4623bd2be4c6b80f92d6da84a902addc544a4625ed34eda5ff84fdb7dfb99"
    },
    "trillionnium/crates/trnm-worker-agent/src/main.rs": {
        "bytes": 78851,
        "sha256": "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs": {
        "bytes": 14948,
        "sha256": "0b036958ca33489dc33cfa23fd7b15e5a7a7bfec86984c1db83bfc2596816339"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs": {
        "bytes": 5338,
        "sha256": "3e6f3a027bc915d0e9127bb0f93393e862f80459e6b46adfbcecfc53a9cbeabe"
    }
}


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")


def row(number=0):
    value = dict.fromkeys(FIELDS)
    value.update(request_id=f"query-{number}", task_id=(0, 1, (1 << 64) - 1)[number % 3],
                 status=("", "PENDING", " arbitrary status ")[number % 3])
    require(tuple(value) == FIELDS, "Query fixture field order differs")
    return value


def generic_index(count, hits, key="opaque.key_7", primary=7):
    value = {"version": 1, "total_records": count}
    value.update({name: {} for name in MAPS})
    value["by_task_id"][str(primary)] = list(hits)
    value["by_provenance_fingerprint"][key] = list(reversed(hits))
    return value


def exported_bytes(rows):
    return b"".join(compact(value) + b"\n" for value in rows)


def admit_artifact(raw):
    require(len(raw) <= MAX_BYTES, "Query fixture exceeds original artifact byte capacity")
    raw.decode("utf-8")
    parts = raw.split(b"\n")
    lines = [line.removesuffix(b"\r") for line in parts[:-1]] + [parts[-1]]
    require(all(len(line) <= MAX_LINE_BYTES for line in lines),
            "Query fixture exceeds original artifact line capacity")


def validate_index(value, count):
    require(value["version"] == 1 and value["total_records"] == count
            and all(isinstance(value[name], dict) for name in MAPS),
            "Generic query fixture index identity differs")
    require(all(isinstance(key, str) and isinstance(offsets, list)
                and all(type(offset) is int and 0 <= offset < count for offset in offsets)
                for name in MAPS for key, offsets in value[name].items()),
            "Generic query fixture offset is outside original bounds")


def spec_list(fixture):
    key, primary = fixture["key"], fixture["primary_task"]
    return (
        ("task-hit", "--task-id", str(primary), "by_task_id", str(primary)),
        ("task-missing", "--task-id", str((1 << 64) - 2), "by_task_id", str((1 << 64) - 2)),
        ("fingerprint-hit", "--provenance-fingerprint",
         ' "' + key.upper() + '" ', "by_provenance_fingerprint", key),
    )


def query_value(rows, value, spec):
    hits = value[spec[3]].get(spec[4], [])
    result = {"hit_indexes": list(hits), "records": []}
    for offset in hits:
        record = dict(rows[offset])
        record.update(proof_type=None, settlement_status=record["status"], timestamp_unix_ms=None)
        require(tuple(record) == QUERY_FIELDS, "Query expectation lost original field order")
        result["records"].append(record)
    if spec[3] == "by_provenance_fingerprint":
        result["provenance_fingerprint"] = spec[4]
    return result


def success_fixture(name):
    require(name in SUCCESS_SCENARIOS, "Unknown generic query scenario")
    key, primary = "opaque.key_7", 7
    rows = [row(i) for i in range(3)]
    hits = list(range(len(rows)))
    raw_override = None
    if name == "empty":
        rows, hits = [], []
    elif name == "sparse-no-task":
        hits = []
    elif name == "all-none":
        rows, hits = [row(0)], [0]
    elif name == "present-empty":
        rows, hits = [row(0)], [0]
        for field in FIELDS[3:]:
            rows[0][field] = "" if field in FIELDS[3:12] else 0
    elif name == "option-masks":
        rows = []
        for mask in range(128):
            item = row(mask)
            for at, field in enumerate(FIELDS[3:]):
                if mask & (1 << (at % 7)):
                    item[field] = ("opt-" + str(at)) if field in FIELDS[3:12] else 0
            rows.append(item)
        hits = [127, 0, 64, 1, *range(128), 127, 0]
    elif name == "full-integers":
        rows = []
        for n, task in enumerate((0, 1, (1 << 32) - 1, 1 << 32, (1 << 64) - 1)):
            item = row(n)
            item.update(task_id=task, reputation_delta=(-(1 << 31), (1 << 31) - 1)[n % 2],
                reputation_tier=(0, 255)[n % 2], reputation_weight_bps=(0, 65535)[n % 2],
                reputation_score_bps=((1 << 31) - 1, -(1 << 31))[n % 2],
                reputation_rank_ordinal=(255, 0)[n % 2],
                reputation_gap_bps_from_best=(-(1 << 31), (1 << 31) - 1)[n % 2])
            rows.append(item)
        primary, hits = (1 << 64) - 1, [4, 0, 3, 1, 2, 4]
    elif name == "escaped-unicode":
        rows = [row(i) for i in range(131)]
        text = '|"\\\n\r\t\b\f\0' + "".join(chr(i) for i in range(1, 32)) + "鏈🧾\u2028\u2029\u007f\u0085"
        for i, item in enumerate(rows):
            for field in ("request_id", "status", *FIELDS[3:12]):
                item[field] = text + str(i)
        hits = [130, 0, *range(131), 0]
    elif name == "repeated-unsorted":
        rows, hits = [row(i) for i in range(4)], [3, 0, 3, 1, 2, 0, 3]
    elif name == "inconsistent-maps":
        hits = [2, 0, 2]
    elif name == "unknown-fields-blank-lines":
        rows, hits = [row(i) for i in range(7)], [6, 0, 3, 6]
        minimal = [{k: r[k] for k in FIELDS[:3]} for r in rows]
        for item in minimal:
            item["ignored_extra"] = {"opaque": [None, True, "\0鏈"]}
        raw_override = b"\r\n \t\r\n" + b"\r\n\n".join(compact(r) for r in minimal) + b"\r\n"
    elif name == "exact-line-boundary":
        rows, hits = [row(0)], [0]
        remaining = MAX_LINE_BYTES - len(compact(rows[0]))
        rows[0]["status"] = "\0" * (remaining // 6) + "x" * (remaining % 6)
        require(len(compact(rows[0])) == MAX_LINE_BYTES, "Exact query line extent differs")
    elif name == "repeated-large-rows":
        rows, hits = [row(0)], [0] * 19
        rows[0]["status"] = "q" * ((1 << 19) + 17)
    elif name == "more-than-100000":
        rows = [row(0) for _ in range(100001)]
        raw_override = exported_bytes([{k: item[k] for k in FIELDS[:3]} for item in rows])
        hits = list(range(len(rows)))
    elif name == "opaque-128-key":
        key = "opaque." + "z" * 121
        hits = [2, 1, 2, 0]
    elif name == "near-artifact-limit":
        raw = exported_bytes(rows)
        amount = MAX_BYTES - 4096 - len(raw)
        parts = [raw]
        while amount:
            extent = min(amount, MAX_LINE_BYTES)
            parts.append(b" " * (extent - 1) + b"\n")
            amount -= extent
        raw_override = b"".join(parts)
    elif name == "raw-labels":
        key = "***"
        for item in rows:
            item.update(provider=" untouched provider / \0 ", model="🧾", adapter="",
                agent_protocol="NOT-A-KNOWN-PROTOCOL", compliance_profile="  arbitrary\t ",
                provenance_schema_version="unknown-v999", provenance_fingerprint="unvalidated|鏈",
                provider_request_id="  not admitted by the exporter  ", reputation_label="other")
        hits = [2, 0, 1]
    value = generic_index(len(rows), hits, key, primary)
    if name in ("inconsistent-maps", "sparse-no-task"):
        for mapping in MAPS:
            value[mapping][" unnormalized|\0鏈 "] = [2, 1, 2] if rows else []
        value["by_task_id"]["0007"] = [1, 0]
    raw = raw_override if raw_override is not None else exported_bytes(rows)
    index_raw = pretty(value)
    admit_artifact(raw); admit_artifact(index_raw); validate_index(value, len(rows))
    fixture = {"name": name, "rows": rows, "index": value, "export": raw, "index_raw": index_raw,
               "key": key, "primary_task": primary}
    require((1 << 64) - 2 != primary and str((1 << 64) - 2) not in value["by_task_id"],
            "Missing query task unexpectedly exists")
    return fixture


def refusal_fixture(name):
    require(name in REFUSAL_SCENARIOS, "Unknown query refusal scenario")
    value = generic_index(1, [0])
    fixture = {"name": name, "export": exported_bytes([row(0)]), "index_raw": pretty(value),
               "args": ["--task-id", "7"], "extension": "jsonl", "export_kind": "file",
               "index_kind": "file", "error": ""}
    if name in ("neither-filter-first", "both-filters-first"):
        fixture.update(export_kind="missing", index_kind="missing",
            args=[] if name == "neither-filter-first" else ["--task-id", "7", "--provenance-fingerprint", "非ASCII"],
            error="query-audit requires exactly one filter: --task-id or --provenance-fingerprint")
    elif name == "missing-index-first":
        fixture.update(export_kind="missing", index_kind="missing", extension="md",
                       error="query-audit missing index file: {index_path}")
    elif name == "format-before-read":
        fixture.update(extension="md", export=b"{", index_raw=b"{",
                       error="query-audit only supports JSONL audit exports: {export_path}")
    elif name == "missing-export":
        fixture.update(export_kind="missing", error="No such file or directory (os error 2)")
    elif name == "nonregular-export":
        fixture.update(export_kind="directory", error="worker audit artifact requires a regular file")
    elif name == "untrusted-export-mode":
        fixture.update(export_mode=0o666,
                       error="worker audit artifact must be owned locally and not writable by other users")
    elif name in ("oversize-export", "oversize-index"):
        fixture[("export" if name == "oversize-export" else "index") + "_kind"] = "sparse"
        fixture["error"] = "worker audit artifact byte capacity"
    elif name == "invalid-export-utf8":
        fixture.update(export=b"\xff", error="invalid utf-8 sequence of 1 bytes from index 0")
    elif name in ("oversize-export-line", "oversize-index-line"):
        fixture["export" if name == "oversize-export-line" else "index_raw"] = b" " * (MAX_LINE_BYTES + 1)
        fixture["error"] = "worker audit artifact line capacity"
    elif name == "malformed-export-first":
        fixture.update(export=b"{\n", index_raw=b"{", error="EOF while parsing an object at line 1 column 1")
    elif name == "late-malformed-export":
        fixture.update(export=fixture["export"] + b"{}\n", index_raw=b"{",
                       error="missing field " + chr(96) + "request_id" + chr(96) + " at line 1 column 2")
    elif name in ("index-version-first", "index-before-invalid-filter"):
        value.update(version=2, total_records=2)
        value["by_task_id"]["7"] = [99]
        fixture["error"] = "unsupported audit index version=2 (expected=1)"
        if name == "index-before-invalid-filter":
            fixture["args"] = ["--provenance-fingerprint", "非ASCII"]
    elif name == "index-total-first":
        value["total_records"] = 2
        value["by_task_id"]["7"] = [99]
        fixture["error"] = "audit index total_records mismatch: index=2 exports=1"
    elif name in ("selected-map-offset", "unselected-map-offset"):
        mapping = "by_task_id" if name == "selected-map-offset" else "by_model"
        key = "7" if name == "selected-map-offset" else "a"
        value[mapping][key] = [1]
        fixture["error"] = f"audit index offset out of bounds: map={mapping} key={key} idx=1 total_records=1"
    elif name == "invalid-filter":
        fixture.update(args=["--provenance-fingerprint", "非ASCII"], error="invalid provenance fingerprint filter")
    if name in ("index-version-first", "index-before-invalid-filter", "index-total-first",
                "selected-map-offset", "unselected-map-offset"):
        fixture["index_raw"] = pretty(value)
    require(fixture["error"], "Query refusal lacks an independent diagnostic")
    return fixture


def state(path):
    path = Path(path)
    if not os.path.lexists(path):
        return {"exists": False}
    require(not path.is_symlink(), "Query fixture became a symlink")
    value = {"exists": True, "metadata": transport.metadata(path), "directory": path.is_dir()}
    if path.is_file():
        value["content"] = transport.file_identity(path)
    return value


def prepare_fixture(directory, fixture):
    directory.mkdir(mode=0o700)
    export = directory / ("audit." + fixture.get("extension", "jsonl"))
    idx = Path(str(export) + ".index.json")
    for label, path, raw in (("export", export, fixture["export"]),
                             ("index", idx, fixture["index_raw"])):
        kind = fixture.get(label + "_kind", "file")
        if kind == "missing":
            continue
        if kind == "directory":
            path.mkdir(mode=0o700)
        elif kind == "sparse":
            with path.open("xb") as stream:
                stream.truncate(MAX_BYTES + 1)
            path.chmod(0o600)
        else:
            require(kind == "file", "Unknown query fixture file kind")
            transport.write_new(path, raw)
        if label + "_mode" in fixture:
            path.chmod(fixture[label + "_mode"])
    entries = {str(path): state(path) for path in (export, idx)}
    return {"directory": str(directory), "export": str(export), "index": str(idx),
            "entries": entries, "names": sorted(path.name for path in directory.iterdir())}


def validate_fixture(fixture):
    directory = Path(fixture["directory"])
    require({path: state(path) for path in fixture["entries"]} == fixture["entries"]
            and sorted(path.name for path in directory.iterdir()) == fixture["names"],
            "Query input artifacts or their metadata changed")


def invoke(directory, worker, fixture, args, name):
    directory.mkdir(mode=0o700)
    evidence = directory / "evidence"
    evidence.mkdir(mode=0o700)
    validate_fixture(fixture)
    before = transport.file_identity(worker, allow_hardlinks=True)
    argv = [str(worker), "query-audit", "--output-file", fixture["export"], *args]
    receipt = transport.run_process(argv, directory, evidence)
    observation = {"name": name, "args": args, "fixture": fixture, "process": receipt,
                   "worker_before": before,
                   "worker_after": transport.file_identity(worker, allow_hardlinks=True)}
    validate_fixture(fixture)
    transport.save(evidence / "query-observation.json", observation)
    return observation


def validate_observation(observation, worker, *, returncode, stdout, stderr):
    receipt, fixture = observation["process"], observation["fixture"]
    evidence = Path(receipt["directory"])
    require(evidence.name == "evidence" and receipt["cwd"] == str(evidence.parent)
            and receipt["argv"] == [str(worker), "query-audit", "--output-file",
                                   fixture["export"], *observation["args"]],
            "Actual generic query command binding differs")
    require(display.json_value(transport.regular(evidence / "process.json").read_bytes()) == receipt
            and display.json_value(transport.regular(evidence / "query-observation.json").read_bytes()) == observation,
            "Actual generic query observation changed")
    require(observation["worker_before"] == observation["worker_after"]
            == transport.file_identity(worker, allow_hardlinks=True),
            "Actual generic query executable changed")
    validate_fixture(fixture)
    transport.validate_process(receipt, returncode=returncode, stdout=stdout, stderr=stderr)
    if returncode == 0:
        payload = display.json_value(stdout)
        require(isinstance(payload, dict) and isinstance(payload.get("records"), list)
                and all(tuple(item) == QUERY_FIELDS for item in payload["records"]),
                "Actual generic query lost the complete ordered twenty-one fields")
    return {"returncode": returncode, "stdout": transport.identity(stdout),
            "stderr": transport.identity(stderr), "actual_raw_streams_and_inputs_rechecked": True}


def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}


def validate_reviewed(sources):
    require(set(REVIEWED) == REVIEWED_PATHS
            and all(sources.get(name) == expected for name, expected in REVIEWED.items())
            and all(REVIEWED.get(name) == expected for name, expected in FROZEN_HELPERS.items()),
            "Query CLI requires exact reviewed current sources and immutable helpers")


def strict_binding(sources):
    validate_reviewed(sources)
    from hia.tests import worker_audit_original as original
    for module, relative in ((previous, "hia/platform/worker_decisions/audit_jsonl_cli.py"),
                            (index, "hia/platform/worker_decisions/audit_index_cli.py"),
                            (display, index.DISPLAY_PATH), (transport, index.TRANSPORT_PATH),
                            (original, "hia/tests/worker_audit_original.py")):
        require(Path(module.__file__).resolve() == ROOT / relative,
                "Query qualification helper belongs to another checkout")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"]
            and binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"]
            and binding.get("query_projection_applied") is True,
            "Query CLI requires the strict current query consumer inverse")
    return binding


def validate_roster(report):
    require(report["schema"] == SCHEMA
            and set(report["successes"]) == set(SUCCESS_SCENARIOS)
            and set(report["refusals"]) == set(REFUSAL_SCENARIOS)
            and report["success_invocations"] == SUCCESS_INVOCATIONS
            and report["refusal_invocations"] == REFUSAL_INVOCATIONS,
            "Actual generic query invocation roster differs")
    for group in report["successes"].values():
        require(set(group["observations"]) == set(MODES)
                and [spec[0] for spec in group["specs"]] == list(QUERY_NAMES)
                and all(set(group["observations"][mode]) == set(QUERY_NAMES) for mode in MODES),
                "Actual generic query success filter roster differs")
    for group in report["refusals"].values():
        require(set(group["observations"]) == set(MODES),
                "Actual generic query refusal profile roster differs")


def qualify(output, workers):
    output = Path(output).resolve()
    workers = {mode: transport.regular(Path(workers[mode]).resolve(), allow_hardlinks=True)
               for mode in MODES}
    require(len(set(workers.values())) == len(MODES), "Query profiles must use distinct Workers")
    sources = source_snapshot()
    binding = strict_binding(sources)
    identities = {mode: transport.file_identity(worker, allow_hardlinks=True)
                  for mode, worker in workers.items()}
    require(len({value["sha256"] for value in identities.values()}) == len(MODES),
            "Query profiles must use distinct actual executable bytes")
    output.mkdir(mode=0o700, parents=False)
    for name in ("fixtures", "invocations", "expectations"):
        (output / name).mkdir(mode=0o700)
    report = {
        "schema": SCHEMA, "status": "RUNNING", "sources_before": sources,
        "workers_before": identities, "audit_binding": binding,
        "successes": {}, "refusals": {}, "success_invocations": 0, "refusal_invocations": 0,
        "historical_qualification_or_binding_invoked": False,
        "synthetic_worker_observations": False,
        "all_original_twenty_one_fields_independent": True,
        "aggregate_above_u32_execution_claimed": False, "whole_worker_native": False,
    }
    transport.save(output / "result.json", report)
    try:
        for name in SUCCESS_SCENARIOS:
            case = success_fixture(name)
            fixture = prepare_fixture(output / "fixtures" / name, case)
            specs = spec_list(case)
            group = {"fixture": fixture, "records": len(case["rows"]),
                     "specs": [list(spec) for spec in specs],
                     "observations": {}, "expectations": {}, "verification": {}}
            for spec in specs:
                expected = pretty(query_value(case["rows"], case["index"], spec)) + b"\n"
                path = output / "expectations" / (name + "-" + spec[0] + ".stdout")
                transport.write_new(path, expected)
                group["expectations"][spec[0]] = {
                    "path": str(path), "identity": transport.identity(expected)}
            del case, expected
            report["successes"][name] = group
            for mode in MODES:
                group["observations"][mode] = {}
                group["verification"][mode] = {}
                for spec in specs:
                    observation = invoke(output / "invocations" / (name + "-" + mode + "-" + spec[0]),
                                         workers[mode], fixture, list(spec[1:3]), spec[0])
                    group["observations"][mode][spec[0]] = observation
                    report["success_invocations"] += 1
                    transport.save(output / "result.json", report)
                    require(observation["name"] == spec[0] and observation["args"] == list(spec[1:3]),
                            "Query observation does not match its independent filter")
                    expectation = group["expectations"][spec[0]]
                    expected = transport.regular(expectation["path"]).read_bytes()
                    require(transport.identity(expected) == expectation["identity"],
                            "Query expected output changed")
                    group["verification"][mode][spec[0]] = validate_observation(
                        observation, workers[mode], returncode=0, stdout=expected, stderr=b"")
                    del expected
                    transport.save(output / "result.json", report)
        for name in REFUSAL_SCENARIOS:
            case = refusal_fixture(name)
            fixture = prepare_fixture(output / "fixtures" / name, case)
            diagnostic = ("Error: " + case["error"].format(
                export_path=fixture["export"], index_path=fixture["index"]) + "\n").encode("utf-8")
            group = {"fixture": fixture, "diagnostic": diagnostic.decode("utf-8"),
                     "args": case["args"], "observations": {}, "verification": {}}
            report["refusals"][name] = group
            for mode in MODES:
                observation = invoke(output / "invocations" / (name + "-" + mode),
                                     workers[mode], fixture, case["args"], name)
                group["observations"][mode] = observation
                report["refusal_invocations"] += 1
                transport.save(output / "result.json", report)
                require(observation["name"] == name and observation["args"] == group["args"],
                        "Query refusal does not match its independent filter")
                group["verification"][mode] = validate_observation(
                    observation, workers[mode], returncode=1, stdout=b"", stderr=diagnostic)
                transport.save(output / "result.json", report)
        validate_roster(report)

        for name, group in report["successes"].items():
            validate_fixture(group["fixture"])
            for spec in group["specs"]:
                expectation = group["expectations"][spec[0]]
                expected = transport.regular(expectation["path"]).read_bytes()
                require(transport.identity(expected) == expectation["identity"],
                        "Final independent query expectation changed")
                for mode in MODES:
                    observation = group["observations"][mode][spec[0]]
                    require(observation["name"] == spec[0] and observation["args"] == list(spec[1:3]),
                            "Final query filter binding changed")
                    require(validate_observation(observation, workers[mode],
                            returncode=0, stdout=expected, stderr=b"")
                            == group["verification"][mode][spec[0]],
                            "Final query verification changed")
                left, right = [group["observations"][mode][spec[0]] for mode in MODES]
                require(transport.equal_files(
                    Path(left["process"]["directory"]) / "stdout.raw",
                    Path(right["process"]["directory"]) / "stdout.raw"),
                    "Actual Worker query profiles disagree")
                del expected
        for name, group in report["refusals"].items():
            validate_fixture(group["fixture"])
            for mode in MODES:
                observation = group["observations"][mode]
                require(observation["name"] == name and observation["args"] == group["args"],
                        "Final query refusal filter binding changed")
                require(validate_observation(observation, workers[mode], returncode=1,
                        stdout=b"", stderr=group["diagnostic"].encode("utf-8"))
                        == group["verification"][mode],
                        "Final query refusal verification changed")
        report["sources_after"] = source_snapshot()
        report["workers_after"] = {
            mode: transport.file_identity(worker, allow_hardlinks=True)
            for mode, worker in workers.items()}
        require(report["sources_after"] == sources and report["workers_after"] == identities
                and strict_binding(report["sources_after"]) == binding,
                "Query source, inverse, or actual Worker binding changed")
        report["source_unchanged"] = True
        report["status"] = "PASS"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = f"{type(error).__name__}: {error}"
        report["sources_after"] = source_snapshot()
        report["workers_after"] = {
            mode: transport.file_identity(worker, allow_hardlinks=True)
            for mode, worker in workers.items()}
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
    print(json.dumps({key: report[key] for key in
                      ("schema", "status", "success_invocations", "refusal_invocations")},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
