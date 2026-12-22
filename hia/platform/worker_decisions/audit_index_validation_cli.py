"""Qualify the complete parsed audit index domain through actual Worker queries."""
from __future__ import annotations
import argparse, copy, json
from pathlib import Path
from hia.platform.worker_decisions import audit_query_cli as query

transport, display = query.transport, query.display
require = transport.require
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-index-validation-cli-qualification.v1"
MODES, MAPS, FIELDS, QUERY_FIELDS = query.MODES, query.MAPS, query.FIELDS, query.QUERY_FIELDS
MAX_BYTES, MAX_LINE_BYTES = query.MAX_BYTES, query.MAX_LINE_BYTES
U64_MAX = (1 << 64) - 1
compact, pretty, row = query.compact, query.pretty, query.row
generic_index, exported_bytes = query.generic_index, query.exported_bytes
admit_artifact, validate_index = query.admit_artifact, query.validate_index
spec_list, query_value = query.spec_list, query.query_value
prepare_fixture, validate_fixture = query.prepare_fixture, query.validate_fixture
invoke, validate_observation = query.invoke, query.validate_observation
QUERY_NAMES = query.QUERY_NAMES
ADDED_SUCCESS_SCENARIOS = (
    "index-empty-key-domain", "index-wide-key-domain",
    "index-more-entries-than-records", "index-large-empty-key",
    "index-duplicate-json-keys",
)
ADDED_REFUSAL_SCENARIOS = (
    "index-version-zero", "index-version-maximum",
    "index-total-zero", "index-total-maximum",
    *(f"index-map-priority-{n}" for n in range(8)),
    "index-empty-key-first", "index-unicode-key-first",
    "index-key-before-offset", "index-wide-diagnostic",
    "index-offset-before-invalid-filter", "index-serde-before-native",
    "index-utf8-before-native", "index-mode-before-native",
    "index-nonregular-before-native",
)
SUCCESS_SCENARIOS = (*query.SUCCESS_SCENARIOS, *ADDED_SUCCESS_SCENARIOS)
REFUSAL_SCENARIOS = (*query.REFUSAL_SCENARIOS, *ADDED_REFUSAL_SCENARIOS)
SUCCESS_INVOCATIONS = len(SUCCESS_SCENARIOS) * len(MODES) * len(QUERY_NAMES)
REFUSAL_INVOCATIONS = len(REFUSAL_SCENARIOS) * len(MODES)
AUDIT_PATH = query.AUDIT_PATH
BOUNDARY_PATH = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs"
HARNESS_PATH = "hia/tests/rust_worker_audit_index_validation_boundary.rs"
NATIVE_PATH = "hia/src/worker_agent/audit_index_validation.hepta"
SOURCE_PATHS = tuple(sorted(set(query.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_index_validation_cli.py",
    "hia/tests/test_worker_audit_index_validation_cli.py",
    "hia/tests/worker_audit_tenth_parent_original.py",
    "hia/tests/worker_audit_verified_tenth_parent.py",
    "hia/tests/test_worker_audit_index_validation_original.py",
    "hia/src/worker_agent/audit_index_validation.md",
    "hia/tests/test_worker_audit_index_validation.py",
    BOUNDARY_PATH, HARNESS_PATH, NATIVE_PATH,
}))
FROZEN_HELPERS = {
    **query.FROZEN_HELPERS,
    "hia/platform/worker_decisions/audit_query_cli.py": {
        "bytes": 32272, "sha256": "1772ba50c3230be690e25dc3bad4d2b71ac08b712556433fb5980bd54fd7efc3"},
}
REVIEWED_PATHS = frozenset((*query.REVIEWED_PATHS, *FROZEN_HELPERS,
                          BOUNDARY_PATH, HARNESS_PATH, NATIVE_PATH))
# External preparation cannot qualify an actual Worker without exact current review.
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
    "hia/platform/worker_decisions/audit_query_cli.py": {
        "bytes": 32272,
        "sha256": "1772ba50c3230be690e25dc3bad4d2b71ac08b712556433fb5980bd54fd7efc3"
    },
    "hia/platform/worker_decisions/audit_selection_cli.py": {
        "bytes": 24532,
        "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"
    },
    "hia/src/worker_agent/audit_index_validation.hepta": {
        "bytes": 30017,
        "sha256": "572a7a94afd3d0bb2680d49ac6ebdac3a5c76feb77478e12add5a9259d2dc192"
    },
    "hia/tests/rust_worker_audit_index_validation_boundary.rs": {
        "bytes": 18723,
        "sha256": "e5dfc8c4c97ed9a99fabbf6724ff4241e9a1bcfc40473bcbe81d19231d32a794"
    },
    "hia/tests/rust_worker_audit_query_boundary.rs": {
        "bytes": 26594,
        "sha256": "faab15f241fa9215d126bcc20ced48487a1d8e39cc69953e5ac659434dc5dd45"
    },
    "trillionnium/crates/trnm-worker-agent/src/audit.rs": {
        "bytes": 132606,
        "sha256": "3367fd51f7bd2e1ee9e401e38ec09bd06d3e0e76976b70b7435ece143d03b4c6"
    },
    "trillionnium/crates/trnm-worker-agent/src/main.rs": {
        "bytes": 78851,
        "sha256": "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs": {
        "bytes": 9418,
        "sha256": "363f871659d6be61494789b265f2493b1ddb766a73fb0947b0c470b8ee05ac88"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs": {
        "bytes": 14948,
        "sha256": "0b036958ca33489dc33cfa23fd7b15e5a7a7bfec86984c1db83bfc2596816339"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs": {
        "bytes": 5400,
        "sha256": "2d91d6082775732ca5a11f40ad41b941c766117d12994c6d97d0fb4c6307642c"
    }
}


def original_index_error(value, count):
    """Independent original ordering over fully parsed, correctly typed values."""
    require(type(value["version"]) is int and 0 <= value["version"] <= 255
            and type(value["total_records"]) is int and 0 <= value["total_records"] <= U64_MAX
            and type(count) is int and 0 <= count <= U64_MAX,
            "Index oracle must receive original u8/usize fields")
    for name in MAPS:
        require(type(value[name]) is dict
                and all(type(key) is str and type(offsets) is list
                        and all(type(offset) is int and 0 <= offset <= U64_MAX for offset in offsets)
                        for key, offsets in value[name].items()),
                "Index oracle must receive original map/offset types")
    if value["version"] != 1:
        return f"unsupported audit index version={value['version']} (expected=1)"
    total = value["total_records"]
    if total != count:
        return f"audit index total_records mismatch: index={total} exports={count}"
    for name in MAPS:
        for key in sorted(value[name], key=lambda item: item.encode("utf-8")):
            for offset in value[name][key]:
                if offset >= total:
                    return ("audit index offset out of bounds: "
                            f"map={name} key={key} idx={offset} total_records={total}")
    return None


def original_key_domain():
    return ("", "\0", "\n", "{}", "{index_path}", " nondecimal task ", "0007",
            "a|b:\"\\\t\r", "\u0085\u2028\u2029", "é", "漢字", "🧾")


def success_fixture(name):
    require(name in SUCCESS_SCENARIOS, "Unknown index validation success scenario")
    if name in query.SUCCESS_SCENARIOS:
        return query.success_fixture(name)
    key, primary = "opaque.key_7", 7
    rows = [row(i) for i in range(3)]
    hits = [2, 0, 2, 1]
    if name == "index-empty-key-domain":
        rows, hits = [], []
    elif name in ("index-more-entries-than-records", "index-large-empty-key",
                  "index-duplicate-json-keys"):
        rows, hits = [row(0)], [0]
    value = generic_index(len(rows), hits, key, primary)
    if name in ("index-empty-key-domain", "index-wide-key-domain"):
        for mapping in MAPS:
            for ordinal, label in enumerate(reversed(original_key_domain())):
                value[mapping][label] = [] if not rows or ordinal % 3 == 0 else [2, 0, 2, 1]
    elif name == "index-more-entries-than-records":
        for mapping in MAPS:
            for ordinal in range(1025):
                value[mapping][f"noncanonical.{ordinal:05d}"] = []
    elif name == "index-large-empty-key":
        label = "λ" * 40000 + "\0\n{index_path}"
        for mapping in MAPS:
            value[mapping][label] = []
    raw = exported_bytes(rows)
    index_raw = pretty(value)
    if name == "index-duplicate-json-keys":
        index_raw = compact(value)
        old = b'"by_task_id":{"7":[0]}'
        new = b'"by_task_id":{"7":[18446744073709551615],"7":[0]}'
        require(index_raw.count(old) == 1, "Duplicate map-key fixture original extent differs")
        index_raw = index_raw.replace(old, new, 1)
    admit_artifact(raw); admit_artifact(index_raw)
    parsed = json.loads(index_raw)
    require(parsed == value and original_index_error(parsed, len(rows)) is None,
            "Independent original validator rejects the accepted fixture")
    validate_index(value, len(rows))
    require(str(U64_MAX - 1) not in value["by_task_id"],
            "Missing query task unexpectedly exists")
    return {"name": name, "rows": rows, "index": value, "export": raw,
            "index_raw": index_raw, "key": key, "primary_task": primary}


def refusal_fixture(name):
    require(name in REFUSAL_SCENARIOS, "Unknown index validation refusal scenario")
    if name in query.REFUSAL_SCENARIOS:
        return query.refusal_fixture(name)
    value = generic_index(1, [0])
    fixture = {"name": name, "export": exported_bytes([row(0)]),
               "index_raw": pretty(value), "args": ["--task-id", "7"],
               "extension": "jsonl", "export_kind": "file", "index_kind": "file",
               "error": "", "error_is_literal": True}
    semantic = True
    if name in ("index-version-zero", "index-version-maximum"):
        version = 0 if name == "index-version-zero" else 255
        value.update(version=version, total_records=U64_MAX)
        value["by_task_id"]["7"] = [U64_MAX]
        fixture["error"] = f"unsupported audit index version={version} (expected=1)"
    elif name in ("index-total-zero", "index-total-maximum"):
        total = 0 if name == "index-total-zero" else U64_MAX
        value["total_records"] = total
        value["by_task_id"]["7"] = [U64_MAX]
        fixture["error"] = f"audit index total_records mismatch: index={total} exports=1"
    elif name.startswith("index-map-priority-"):
        selected = int(name.rsplit("-", 1)[1])
        keys = ("", "\0\n", "{index_path}", "漢字🧾", '"\\\r\t',
                " arbitrary:| ", " é\u2028\u2029\u0085 ", "fingerprint不限😀")
        label = keys[selected]
        for position, mapping in enumerate(MAPS):
            if position == selected:
                value[mapping][label] = [0, U64_MAX, 1]
            elif position > selected:
                value[mapping] = {"": [1]}
        fixture["error"] = ("audit index offset out of bounds: "
                            f"map={MAPS[selected]} key={label} idx={U64_MAX} total_records=1")
    elif name == "index-empty-key-first":
        value["by_model"] = {"🧾": [1], "z": [1], "é": [1], "\0": [U64_MAX], "": [1]}
        fixture["error"] = "audit index offset out of bounds: map=by_model key= idx=1 total_records=1"
    elif name == "index-unicode-key-first":
        value["by_model"] = {"🧾": [1], "中": [1], "é": [U64_MAX], "\u0085": [1]}
        fixture["error"] = "audit index offset out of bounds: map=by_model key=\u0085 idx=1 total_records=1"
    elif name == "index-key-before-offset":
        value["by_model"] = {"Z": [1], "A": [U64_MAX]}
        fixture["error"] = ("audit index offset out of bounds: map=by_model key=A "
                            f"idx={U64_MAX} total_records=1")
    elif name == "index-wide-diagnostic":
        label = "{" + "κ" * 40000 + "}\0\n"
        value["by_provider"][label] = [1]
        fixture["error"] = ("audit index offset out of bounds: "
                            f"map=by_provider key={label} idx=1 total_records=1")
    elif name == "index-offset-before-invalid-filter":
        value["by_model"]["\0{export_path}\n"] = [U64_MAX]
        fixture["args"] = ["--provenance-fingerprint", "非ASCII"]
        fixture["error"] = ("audit index offset out of bounds: map=by_model "
                            f"key=\0{{export_path}}\n idx={U64_MAX} total_records=1")
    elif name == "index-serde-before-native":
        semantic = False
        value.update(version=255, total_records=U64_MAX)
        value["by_task_id"]["7"] = [U64_MAX]
        raw = compact(value)
        fixture["index_raw"] = raw + b" x"
        fixture["error"] = f"trailing characters at line 1 column {len(raw) + 2}"
    elif name == "index-utf8-before-native":
        semantic = False
        fixture.update(index_raw=b"\xff",
                       error="invalid utf-8 sequence of 1 bytes from index 0")
    elif name == "index-mode-before-native":
        semantic = False
        fixture.update(index_mode=0o666,
                       error="worker audit artifact must be owned locally and not writable by other users")
    elif name == "index-nonregular-before-native":
        semantic = False
        fixture.update(index_kind="directory",
                       error="worker audit artifact requires a regular file")
    require(fixture["error"], "Index refusal lacks an independent complete diagnostic")
    if semantic:
        fixture["index_raw"] = pretty(value)
        fixture["semantic_index"] = value
        require(original_index_error(value, 1) == fixture["error"],
                "Original first-error oracle disagrees with the explicit expected diagnostic")
    admit_artifact(fixture["export"])
    if name != "index-utf8-before-native":
        admit_artifact(fixture["index_raw"])
    return fixture


def refusal_diagnostic(case, fixture):
    error = case["error"]
    if not case.get("error_is_literal", False):
        error = error.format(export_path=fixture["export"], index_path=fixture["index"])
    return ("Error: " + error + "\n").encode("utf-8")


def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}


def validate_reviewed(sources):
    require(set(REVIEWED) == REVIEWED_PATHS
            and all(sources.get(name) == expected for name, expected in REVIEWED.items())
            and all(REVIEWED.get(name) == expected for name, expected in FROZEN_HELPERS.items()),
            "Index validation CLI requires exact reviewed current sources and immutable helpers")


def strict_binding(sources):
    validate_reviewed(sources)
    from hia.tests import worker_audit_original as original
    for module, relative in (
        (query, "hia/platform/worker_decisions/audit_query_cli.py"),
        (query.previous, "hia/platform/worker_decisions/audit_jsonl_cli.py"),
        (query.index, "hia/platform/worker_decisions/audit_index_cli.py"),
        (display, query.index.DISPLAY_PATH), (transport, query.index.TRANSPORT_PATH),
        (original, "hia/tests/worker_audit_original.py"),
    ):
        require(Path(module.__file__).resolve() == ROOT / relative,
                "Index validation qualification helper belongs to another checkout")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"]
            and binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"]
            and binding.get("index_validation_projection_applied") is True
            and binding.get("query_projection_applied") is True,
            "Index validation CLI requires the strict current validator consumer inverse")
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
        "complete_original_index_semantics_independent": True,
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
            diagnostic = refusal_diagnostic(case, fixture)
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
