"""Compare complete audit exports from two real Worker builds at original display limits.

This helper owns deterministic inputs and independent display expectations. The
already qualified selector utility retains subprocess, timeout, raw-stream,
metadata, and output-byte observation. Pure tests of this helper do not qualify
a Worker. The caller separately binds the two actual ELF identities to its
formal default/selected build observations.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from hia.platform.worker_decisions import audit_selection_cli as transport

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-display-cli-qualification.v1"
MODES, FORMATS = transport.MODES, transport.FORMATS
INCLUDED = transport.INCLUDED
MAX_LOG_BYTES = 64 * 1024 * 1024
NEAR_LIMIT_BYTES = MAX_LOG_BYTES - 4096
WIDE_FIELD_BYTES = (17 << 20) + 4097
FIELDS = ("schema", "provider", "model", "adapter")
LIMITS = {"provider": 64, "model": 128, "adapter": 64}
SCENARIOS = ("optional-aliases", "unicode-length-boundaries", "ascii-duplicates",
             "wide-schema", "wide-provider", "wide-model", "wide-adapter",
             "near-journal-limit")
INVOCATIONS = len(SCENARIOS) * len(MODES) * len(FORMATS)
RUST_WHITESPACE = (9, 10, 11, 12, 13, 32, 0x85, 0xa0, 0x1680, 0x2000, 0x2001,
                   0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008,
                   0x2009, 0x200a, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000)
RUST_WHITESPACE_CHARS = "".join(map(chr, RUST_WHITESPACE))
NONTRIM = (0, 0x1c, 0x1d, 0x1e, 0x1f, 0x7f, 0xfeff, 0x180e, 0x200b, 0x2060)
EXPORT_FIELDS = ("request_id", "task_id", "status", "provider_request_id",
    "provenance_schema_version", "provenance_fingerprint", "provider", "model",
    "adapter", "agent_protocol", "compliance_profile", "reputation_label",
    "reputation_delta", "reputation_tier", "reputation_weight_bps",
    "reputation_score_bps", "reputation_rank_ordinal", "reputation_gap_bps_from_best")
INDEX_FIELDS = ("version", "total_records", "by_task_id", "by_status", "by_status_phase",
    "by_provider", "by_model", "by_agent_protocol", "by_compliance_profile",
    "by_provenance_fingerprint")
NUMERIC_FIELDS = frozenset(("task_id", "reputation_delta", "reputation_tier",
    "reputation_weight_bps", "reputation_score_bps", "reputation_rank_ordinal",
    "reputation_gap_bps_from_best"))
AUDIT_PATH = "trillionnium/crates/trnm-worker-agent/src/audit.rs"
TRANSPORT_PATH = "hia/platform/worker_decisions/audit_selection_cli.py"
SOURCE_PATHS = tuple(sorted(set(transport.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_display_cli.py",
    "hia/tests/test_worker_audit_display_cli.py",
    "hia/tests/rust_worker_audit_display_boundary.rs",
    "hia/src/worker_agent/audit_display_labels.hepta",
    "hia/src/worker_agent/audit_report.hepta",
    "hia/src/codec/json_primitives.hepta", "hia/src/oracle/values.hepta",
    "hia/components.json",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_display.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_source.json",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_binding.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_selfhost.hex",
}))
REVIEWED = {
    AUDIT_PATH: {"bytes": 57890, "sha256": "906f3dfa5508861680739f62cd79825150c622037c0216461d7606064f49c6a3"},
    TRANSPORT_PATH: {"bytes": 24532, "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"},
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs":
        {"bytes": 5129, "sha256": "e44307ff4a79142bf6c5e99effbafdbddf9e8605e0c706caba1b683d5122beb0"},
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_display.rs":
        {"bytes": 4805, "sha256": "5e56a8928ee80d474270b18aed2300580617cf36386a5e4bdd6ee399155f99ee"},
}
require = transport.require


def canonical_schema(value):
    """Only ASCII alphanumerics survive; Unicode case folding is not admitted."""
    require(value is None or isinstance(value, str), "Display schema fixture is not optional text")
    if value is None:
        return None
    key = "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in value
                  if "A" <= c <= "Z" or "a" <= c <= "z" or "0" <= c <= "9")
    return {"llmv1": "llm.v1", "llm1": "llm.v1", "llmv2": "llm.v2", "llm2": "llm.v2"}.get(key)


def canonical_label(value, maximum):
    require(value is None or isinstance(value, str), "Display label fixture is not optional text")
    require(maximum in (64, 128), "Display label bound is not an original field bound")
    if value is None:
        return None
    # Python's default strip also accepts U+001C..U+001F. Use exactly the 25
    # original Rust whitespace scalars, including on very large source values.
    trimmed = value.strip(RUST_WHITESPACE_CHARS)
    if not trimmed or len(trimmed.encode("utf-8")) > maximum:
        return None
    return trimmed if all(0x20 <= ord(c) <= 0x7e for c in trimmed) else None


def raw_fields(row):
    provenance = row.get("llm_provenance")
    require(provenance is None or isinstance(provenance, dict), "Display provenance fixture differs")
    provenance = provenance or {}
    return {"schema": row.get("provenance_schema_version"),
            **{name: provenance.get(name) for name in LIMITS}}


def expectations(rows):
    selected = []
    for row in rows:
        if row["status"] not in INCLUDED:
            continue
        values = raw_fields(row)
        selected.append({"request_id": row["request_id"], "task_id": row["task_id"],
            "status": row["status"], "provenance_schema_version": canonical_schema(values["schema"]),
            **{name: canonical_label(values[name], maximum) for name, maximum in LIMITS.items()}})
    return selected


def record(index, status=None):
    row = transport.record(index, INCLUDED[index % len(INCLUDED)] if status is None else status)
    row.update(session_id="display-cli", text="full original optional display values",
               idempotency_key=f"display-{index}", provider_request_id="  request|鏈  ",
               provenance_schema_version="LLM.v2", llm_provenance={
                   "provider": " Provider A ", "model": " Model B ", "adapter": " Adapter C ",
                   "agent_protocol": "A2A", "compliance_profile": "CN-PII-RESTRICTED"})
    return row


def set_field(row, field, value):
    require(field in FIELDS, "Unknown display fixture field")
    if field == "schema":
        row["provenance_schema_version"] = value
    else:
        row["llm_provenance"][field] = value


def whitespace_bytes(length):
    require(type(length) is int and length >= 0, "Invalid Unicode padding extent")
    return "\u3000" * (length // 3) + " " * (length % 3)


def sized_value(field, length):
    require(field in FIELDS, "Unknown wide display field")
    marker = "L-L_M/v.2" if field == "schema" else field[0].upper() * LIMITS[field]
    remaining = length - len(marker)
    require(remaining >= 2, "Wide display fixture is too small")
    if field == "schema":
        # Seven UTF-8 bytes per repetition, with no JSON escaping expansion.
        value = "!🧾-_" * (remaining // 7) + marker + "!" * (remaining % 7)
    else:
        left = remaining // 2
        value = whitespace_bytes(left) + marker + whitespace_bytes(remaining - left)
    require(len(value.encode("utf-8")) == length, "Wide display raw field extent differs")
    return value


def sized_field_rows(field, length):
    rows = [record(0, "rejected"), record(1, "pending"), record(2, "failed_adapter")]
    set_field(rows[0], field, sized_value(field, length))
    return rows


def near_limit_rows(total=NEAR_LIMIT_BYTES):
    rows = [record(0, "rejected"), record(1, "pending"), record(2, "failed_adapter")]
    set_field(rows[0], "provider", "")
    length = total - len(transport.encode(rows))
    set_field(rows[0], "provider", sized_value("provider", length))
    require(len(transport.encode(rows)) == total, "Near-capacity journal extent differs")
    return rows


def success_rows(scenario):
    require(scenario in SCENARIOS, "Unknown display success scenario")
    if scenario.startswith("wide-"):
        return sized_field_rows(scenario[5:], WIDE_FIELD_BYTES)
    if scenario == "near-journal-limit":
        return near_limit_rows()
    rows = []
    if scenario == "optional-aliases":
        schemas = (None, "", " \t", "llm.v1", "LLM1", "LLM V1", "llm.v2", "LLM2",
                   "l/🧾l_m\0v.2", "LKLM2", "LLMv10", "ＬＬＭ２", "LLM/v3")
        for schema in schemas:
            for presence in ("missing", "none", "empty", "labels"):
                row = record(len(rows))
                row["provenance_schema_version"] = schema
                if presence == "missing":
                    del row["llm_provenance"]
                elif presence == "none":
                    row["llm_provenance"] = None
                elif presence == "empty":
                    for name in LIMITS:
                        row["llm_provenance"][name] = ""
                rows.append(row)
        row = record(len(rows))
        del row["provenance_schema_version"]
        for name in LIMITS:
            row["llm_provenance"][name] = None
        rows.append(row)
    elif scenario == "unicode-length-boundaries":
        for code in RUST_WHITESPACE:
            char = chr(code)
            row = record(len(rows))
            row["provenance_schema_version"] = char + "LLM-v.2" + char
            rows.append(row)
            for name in LIMITS:
                for value in (char + "Keep Case !" + char, "A" + char + "B", char):
                    row = record(len(rows))
                    set_field(row, name, value)
                    rows.append(row)
        for code in NONTRIM:
            for name in LIMITS:
                for value in (chr(code) + "Keep" + chr(code), "A" + chr(code) + "B"):
                    row = record(len(rows))
                    set_field(row, name, value)
                    rows.append(row)
        for name, maximum in LIMITS.items():
            for length in (0, 1, maximum - 1, maximum, maximum + 1):
                row = record(len(rows))
                set_field(row, name, "\u3000" + "X" * length + "\u0085")
                rows.append(row)
    else:
        for code in range(0x20, 0x7f):
            row = record(len(rows))
            for name in LIMITS:
                set_field(row, name, "A " + chr(code) + "  B")
            rows.append(row)
        row = record(len(rows))
        row["llm_provenance"]["model"] = "A" + "".join(map(chr, range(0x20, 0x7f))) + "Z"
        rows.append(row)
        for index in (0, 3, 0, len(rows) - 1):
            rows.append(copy.deepcopy(rows[index]))
    # An excluded record between chosen records must not change their positions.
    rows.insert(1, record(10001, "REJECTED"))
    rows.append(record(10002, "rejected\u00a0"))
    return rows


def fixture_summary(scenario, rows, source):
    require(len(source) <= MAX_LOG_BYTES, "Display success journal exceeds the original file limit")
    maxima = {field: max((len((raw_fields(row)[field] or "").encode("utf-8"))
                         for row in rows), default=0) for field in FIELDS}
    if scenario.startswith("wide-"):
        field = scenario[5:]
        require(maxima[field] == WIDE_FIELD_BYTES and maxima[field] > 17 << 20
                and all(maxima[other] < 1 << 20 for other in FIELDS if other != field),
                "Wide display scenario must contain exactly its one original oversized field")
    if scenario == "near-journal-limit":
        require(len(source) == NEAR_LIMIT_BYTES and maxima["provider"] > 63 << 20,
                "Near-capacity display fixture lost its exact journal or selected raw field extent")
    expected = expectations(rows)
    return {"input_records": len(rows), "selected_records": len(expected),
            "journal_bytes": len(source), "maximum_raw_field_bytes": maxima,
            "expected_projection": expected,
            "expected_attendance": [[row[k] for k in ("request_id", "task_id", "status")]
                                    for row in expected]}


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "Duplicate JSON object key in actual audit artifact")
        value[key] = item
    return value


def json_value(raw):
    def nonfinite(_):
        raise ValueError("Non-finite JSON number in actual audit artifact")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=nonfinite)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Actual audit artifact is not complete UTF-8 JSON") from error


def validate_projection(payload, expected):
    require(payload.endswith(b"\n") if expected else not payload,
            "Actual display JSONL completion or empty extent differs")
    rows = [json_value(line) for line in payload.split(b"\n")[:-1]] if payload else []
    require(len(rows) == len(expected), "Actual display projection attendance differs")
    for row, wanted in zip(rows, expected):
        require(isinstance(row, dict) and set(row) == set(EXPORT_FIELDS),
                "Actual display export does not contain exactly the complete 18 fields")
        require(all(row[key] == value for key, value in wanted.items()),
                "Actual display output differs from independent projection or selected order")
        for key in EXPORT_FIELDS:
            value = row[key]
            require(value is None or (type(value) is int if key in NUMERIC_FIELDS else isinstance(value, str)),
                    "Actual display export field representation differs")
        if wanted["provenance_schema_version"] != "llm.v2":
            require(row["agent_protocol"] is None and row["compliance_profile"] is None,
                    "Actual display schema changed original v2 gating")
    return rows


def projected_index(expected, key):
    result = {}
    for index, row in enumerate(expected):
        value = row[key]
        if value is not None:
            result.setdefault(str(value), []).append(index)
    return result


def validate_index(payload, expected):
    value = json_value(payload)
    require(isinstance(value, dict) and set(value) == set(INDEX_FIELDS)
            and type(value["version"]) is int and type(value["total_records"]) is int
            and value["version"] == 1 and value["total_records"] == len(expected),
            "Actual display index shape or attendance differs")
    require(all(isinstance(value[key], dict)
                and all(isinstance(indexes, list) and all(type(i) is int for i in indexes)
                        for indexes in value[key].values())
                for key in INDEX_FIELDS[2:]),
            "Actual display index ordinal representation differs")
    for target, key in (("by_task_id", "task_id"), ("by_status", "status"),
                        ("by_provider", "provider"), ("by_model", "model")):
        require(value[target] == projected_index(expected, key),
                "Actual display index differs from independent canonical inputs: " + target)
    return value


def markdown_bytes(rows):
    def cell(value):
        return ("-" if value is None else str(value)).replace("\r", " ").replace("\n", " ").replace("|", "\\|")
    header = "| " + " | ".join(EXPORT_FIELDS) + " |\n"
    separator = "| " + " | ".join("---" for _ in EXPORT_FIELDS) + " |\n"
    return (header + separator + "".join("| " + " | ".join(cell(row[key]) for key in EXPORT_FIELDS)
                                      + " |\n" for row in rows)).encode("utf-8")


def validate_observation(observation, expected, fixture, worker):
    """Re-read actual evidence; an unrelated success or changed metadata cannot pass."""
    destination = Path(observation["destination"])
    evidence = destination.parent.parent / "evidence"
    receipt = observation["process"]
    require(Path(receipt["directory"]) == evidence
            and receipt["cwd"] == str(destination.parent.parent)
            and receipt["argv"] == [str(worker), "export-audit", "--ingress-file", fixture["journal"],
                                    "--output-file", str(destination)],
            "Actual display CLI command binding differs")
    require(json_value(transport.regular(evidence / "process.json").read_bytes()) == receipt
            and json_value(transport.regular(evidence / "observation.json").read_bytes()) == observation,
            "Actual display CLI observation record changed after capture")
    attendance = [[row[k] for k in ("request_id", "task_id", "status")] for row in expected]
    checked = transport.validate_success(observation, attendance)
    require(observation["input_before"] == observation["input_after"]
            and observation["input_after"] == {"content": transport.file_identity(fixture["journal"]),
                                                 "metadata": transport.metadata(fixture["journal"])}
            and transport.file_identity(fixture["source"]) == fixture["identity"]
            and transport.equal_files(fixture["source"], fixture["journal"]),
            "Actual display CLI input content or metadata changed")
    require(observation["worker_before"] == observation["worker_after"]
            == transport.file_identity(worker, allow_hardlinks=True),
            "Actual display CLI executable identity changed")
    index = Path(str(destination) + ".index.json")
    require({path.name for path in destination.parent.iterdir()} == {destination.name, index.name},
            "Actual display CLI has an unrecorded output side effect")
    for name, path in ((".", destination.parent), (destination.name, destination), (index.name, index)):
        require(transport.metadata(path) == observation["after"]["entries"][name]["metadata"],
                "Actual display CLI output metadata changed after capture")
    validate_index(index.read_bytes(), expected)
    rows = validate_projection(destination.read_bytes(), expected) if observation["extension"] == "jsonl" else None
    return {"artifacts": checked, "independent_projection_checked": rows is not None}, rows


def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}


def strict_binding(sources):
    from hia.tests import worker_audit_original as original

    require(Path(transport.__file__).resolve() == ROOT / TRANSPORT_PATH
            and Path(original.__file__).resolve() == ROOT / "hia/tests/worker_audit_original.py",
            "Display qualification helpers belong to another checkout")
    require(all(sources.get(name) == expected for name, expected in REVIEWED.items()),
            "Display CLI requires the exact reviewed native consumer and transport")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"]
            and binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"],
            "Display CLI strict audit inverse belongs to another consumer")
    return binding


def validate_roster(report):
    require(report["schema"] == SCHEMA and set(report["successes"]) == set(SCENARIOS)
            and report["success_invocations"] == INVOCATIONS,
            "Display CLI actual scenario or invocation roster differs")
    for row in report["successes"].values():
        require(set(row["observations"]) == set(MODES), "Display CLI Worker profile roster differs")
        for observed in row["observations"].values():
            require(set(observed) == set(FORMATS), "Display CLI actual format roster differs")


def qualify(output, workers):
    require(set(workers) == set(MODES), "Display CLI requires default and selfhost Workers")
    workers = {mode: transport.regular(Path(workers[mode]).absolute(), allow_hardlinks=True) for mode in MODES}
    before_workers = {mode: transport.file_identity(worker, allow_hardlinks=True) for mode, worker in workers.items()}
    require(workers["default"] != workers["selfhost"] and before_workers["default"] != before_workers["selfhost"],
            "Display CLI requires two independently built Worker executables")
    output = Path(output).absolute()
    require(not output.is_relative_to(ROOT) and not output.exists() and ".." not in output.parts
            and not any(path.is_symlink() for path in (output, *output.parents)),
            "Display CLI evidence must be a fresh external nonaliased directory")
    sources = source_snapshot()
    binding = strict_binding(sources)
    output.mkdir(mode=0o700)
    fixtures, invocations = output / "fixtures", output / "invocations"
    fixtures.mkdir(mode=0o700)
    invocations.mkdir(mode=0o700)
    report = {"schema": SCHEMA, "status": "RUNNING", "directory": str(output),
        "sources_before": sources, "audit_binding": binding, "workers_before": before_workers,
        "journal_limit_bytes": MAX_LOG_BYTES, "near_limit_bytes": NEAR_LIMIT_BYTES,
        "wide_field_bytes": WIDE_FIELD_BYTES, "rust_whitespace_scalars": list(RUST_WHITESPACE),
        "successes": {}, "success_invocations": 0, "unexpected_nonzero_is_failure": True,
        "other_fields_reference": "default complete 18-field output and index bytes",
        "synthetic_worker_observations": False}
    transport.save(output / "result.json", report)
    try:
        for scenario in SCENARIOS:
            rows = success_rows(scenario)
            source = transport.encode(rows)
            summary = fixture_summary(scenario, rows, source)
            summary["fixture"] = transport.prepare_fixture(fixtures / scenario, source)
            del rows, source
            summary["observations"], summary["verification"] = {}, {}
            report["successes"][scenario] = summary
            for mode in MODES:
                summary["observations"][mode], summary["verification"][mode] = {}, {}
                exports = None
                for extension in FORMATS:
                    directory = invocations / f"{scenario}-{mode}-{extension}"
                    observation = transport.invoke(directory, workers[mode], summary["fixture"], extension, "absent-parent")
                    summary["observations"][mode][extension] = observation
                    report["success_invocations"] += 1
                    transport.save(output / "result.json", report)
                    verified, projected = validate_observation(observation, summary["expected_projection"],
                                                               summary["fixture"], workers[mode])
                    summary["verification"][mode][extension] = verified
                    if extension == "jsonl":
                        exports = projected
                    else:
                        require(exports is not None and Path(observation["destination"]).read_bytes() == markdown_bytes(exports),
                                "Actual complete display Markdown differs from the validated JSONL fields")
                        verified["complete_markdown_matches_validated_jsonl"] = True
            summary["comparison"] = transport.compare_success(summary["observations"])
            transport.save(output / "result.json", report)
        validate_roster(report)
        # Revalidate all retained observations after the last real child, so a
        # later child cannot silently replace earlier files or process records.
        for summary in report["successes"].values():
            for mode in MODES:
                exports = None
                for extension in FORMATS:
                    observation = summary["observations"][mode][extension]
                    _, projected = validate_observation(observation, summary["expected_projection"],
                                                        summary["fixture"], workers[mode])
                    if extension == "jsonl":
                        exports = projected
                    else:
                        require(Path(observation["destination"]).read_bytes() == markdown_bytes(exports),
                                "Retained display Markdown changed after a later invocation")
            transport.compare_success(summary["observations"])
        report["sources_after"] = source_snapshot()
        report["workers_after"] = {mode: transport.file_identity(worker, allow_hardlinks=True) for mode, worker in workers.items()}
        require(report["sources_after"] == sources and report["workers_after"] == before_workers
                and strict_binding(report["sources_after"]) == binding,
                "Display CLI sources, strict inverse, or actual executables changed")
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
                      "success_invocations": report["success_invocations"],
                      "result": str(Path(report["directory"]) / "result.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
