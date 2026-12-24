"""Qualify original audit lookup normalization and both handler lookups."""
from __future__ import annotations
import argparse, copy, json
from pathlib import Path
from hia.platform.worker_decisions import audit_index_validation_cli as validation

query = validation.query
transport, display = validation.transport, validation.display
require = transport.require
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-lookup-cli-qualification.v1"
MODES, MAPS, FIELDS, QUERY_FIELDS = validation.MODES, validation.MAPS, validation.FIELDS, validation.QUERY_FIELDS
MAX_BYTES, MAX_LINE_BYTES = validation.MAX_BYTES, validation.MAX_LINE_BYTES
compact, pretty, row = validation.compact, validation.pretty, validation.row
generic_index, exported_bytes = validation.generic_index, validation.exported_bytes
admit_artifact, validate_index = validation.admit_artifact, validation.validate_index
prepare_fixture, validate_fixture = validation.prepare_fixture, validation.validate_fixture
invoke, validate_observation = validation.invoke, validation.validate_observation
refusal_diagnostic = validation.refusal_diagnostic
QUERY_NAMES = validation.QUERY_NAMES
RUST_WHITESPACE = frozenset((*range(9, 14), 0x20, 0x85, 0xA0, 0x1680,
                           *range(0x2000, 0x200B), 0x2028, 0x2029, 0x202F, 0x205F, 0x3000))
INVISIBLE_FILLERS = frozenset((0xFEFF, 0x200B, 0x200C, 0x200D, 0x200E, 0x200F,
    0x061C, 0x2060, 0x2061, 0x2062, 0x2063, 0x2064, 0x2066, 0x2067, 0x2068,
    0x2069, 0x00AD, 0x034F, 0x180E, 0xFE0E, 0xFE0F))
CONTROLS = frozenset((*range(0x20), *range(0x7F, 0xA0)))
BOUNDARY = RUST_WHITESPACE | INVISIBLE_FILLERS | CONTROLS
SINGLE, DOUBLE, BACKTICK, SLASH = map(chr, (39, 34, 96, 92))
QUOTES = (SINGLE, DOUBLE, BACKTICK)


def trim_set(value, points):
    left, right = 0, len(value)
    while left < right and ord(value[left]) in points:
        left += 1
    while right > left and ord(value[right - 1]) in points:
        right -= 1
    return value[left:right]


def original_lookup(value):
    """Independent text oracle; exact original Rust remains the executable reference."""
    require(type(value) is str, "Lookup oracle requires the original str domain")
    value.encode("utf-8")
    normalized = trim_set(value, RUST_WHITESPACE)
    if not normalized:
        return None
    normalized = trim_set(normalized, BOUNDARY)
    for _ in range(16):
        if len(normalized) >= 2 and normalized[0] in QUOTES and normalized[-1] == normalized[0]:
            normalized = normalized[1:-1]
        elif (len(normalized) >= 4 and normalized[0] == SLASH and normalized[-2] == SLASH
              and normalized[1] in QUOTES and normalized[-1] == normalized[1]):
            normalized = normalized[2:-2]
        else:
            break
        normalized = trim_set(trim_set(normalized, RUST_WHITESPACE), BOUNDARY)
        if not normalized:
            return None
    normalized = trim_set(normalized, RUST_WHITESPACE)
    if (not normalized or len(normalized.encode("utf-8")) > 128
            or any(ord(c) < 0x20 or ord(c) > 0x7E for c in normalized)):
        return None
    return normalized.lower()


def wrapped(value, quote, count=1, escaped=False):
    edge = (SLASH if escaped else "") + quote
    return edge * count + value + edge * count


def success_cases():
    ws = "".join(map(chr, sorted(RUST_WHITESPACE)))
    fillers = "".join(map(chr, sorted(INVISIBLE_FILLERS)))
    controls = "".join(map(chr, sorted(CONTROLS - {0})))
    printable = "A" + "".join(map(chr, range(0x20, 0x7F))) + "Z"
    mixed = "AbC"
    for depth in range(16):
        mixed = wrapped(" \t" + mixed + "\r ", QUOTES[depth % 3], escaped=bool(depth % 2))
    cases = {
        "lookup-all-printable-ascii": (wrapped(printable, DOUBLE), printable.lower(), printable.lower()),
        "lookup-punctuation": (" *** ", "***", "***"),
        "lookup-internal-spaces": (" AbC  /  DEf ", "abc  /  def", "abc  /  def"),
        "lookup-mismatched-quotes": (SINGLE + "AbC" + DOUBLE, SINGLE + "abc" + DOUBLE, SINGLE + "abc" + DOUBLE),
        "lookup-literal-backslashes": (SLASH + "AbC" + SLASH, SLASH + "abc" + SLASH, SLASH + "abc" + SLASH),
        "lookup-whitespace-boundary": (ws + "AbC" + ws[::-1], "abc", "abc"),
        "lookup-fillers-boundary": (fillers + "AbC" + fillers[::-1], "abc", "abc"),
        "lookup-controls-boundary": (controls + "AbC" + controls[::-1], "abc", "abc"),
        "lookup-mixed-boundary": (fillers + controls + ws + "AbC" + ws + controls + fillers, "abc", "abc"),
        "lookup-mixed-sixteen-layers": (mixed, "abc", "abc"),
        "lookup-second-single-empty": (wrapped("", SINGLE, 17), SINGLE * 2, None),
        "lookup-second-double-empty": (wrapped("", DOUBLE, 17), DOUBLE * 2, None),
        "lookup-second-space-empty": (wrapped(" ", BACKTICK, 17), BACKTICK + " " + BACKTICK, None),
        "lookup-exact-128": ("A" * 128, "a" * 128, "a" * 128),
        "lookup-residual-quote-128": (wrapped("A" * 126, SINGLE, 17), wrapped("a" * 126, SINGLE), "a" * 126),
        "lookup-residual-sixteen-128": (wrapped("A" * 96, SINGLE, 32), wrapped("a" * 96, SINGLE, 16), "a" * 96),
        "lookup-large-trimmable-whitespace": (" " * 20000 + "AbC" + " " * 20000, "abc", "abc"),
        "lookup-large-trimmable-fillers": ("\u200b" * 8000 + "AbC" + "\u200b" * 8000, "abc", "abc"),
        "lookup-sixty-three-layers": (wrapped("AbC", SINGLE, 63), wrapped("abc", SINGLE, 47), wrapped("abc", SINGLE, 31)),
    }
    for name, quote in (("single", SINGLE), ("double", DOUBLE), ("backtick", BACKTICK)):
        cases["lookup-" + name + "-quotes"] = (wrapped("AbC", quote), "abc", "abc")
        cases["lookup-escaped-" + name] = (wrapped("AbC", quote, escaped=True), "abc", "abc")
    for depth in (15, 16, 17, 32, 33):
        first = wrapped("abc", SINGLE, max(0, depth - 16))
        second = wrapped("abc", SINGLE, max(0, depth - 32))
        cases[f"lookup-depth-{depth}"] = (wrapped("AbC", SINGLE, depth), first, second)
    require(len(cases) == 30, "Explicit lookup success roster changed")
    for name, (raw, first, second) in cases.items():
        require("\0" not in raw and len(raw.encode()) < 65536, "Lookup CLI case exceeds argv domain")
        require(original_lookup(raw) == first and original_lookup(first) == second,
                "Independent lookup oracle disagrees with explicit first/second expectations: " + name)
    return cases


def refused_cases():
    cases = {
        "lookup-empty": "",
        "lookup-whitespace-only": "".join(map(chr, sorted(RUST_WHITESPACE))),
        "lookup-fillers-only": "".join(map(chr, sorted(INVISIBLE_FILLERS))),
        "lookup-controls-only": "".join(map(chr, sorted(CONTROLS - {0}))),
        "lookup-length-129": "A" * 129,
        "lookup-quoted-length-129": wrapped("A" * 129, DOUBLE),
        "lookup-residual-length-129": wrapped("A" * 127, SINGLE, 17),
        "lookup-nonascii-letter": "abé",
        "lookup-nonascii-ideograph": "ab漢字",
        "lookup-internal-c0": "ab\x01cd",
        "lookup-internal-del": "ab\x7fcd",
        "lookup-internal-c1": "ab\x80cd",
        "lookup-internal-filler": "ab\u200bcd",
        "lookup-internal-unicode-space": "ab\u2000cd",
        "lookup-internal-newline": "ab\ncd",
        "lookup-unlisted-format-prefix": "\u202aAbC",
        "lookup-unlisted-format-suffix": "AbC\u2065",
        "lookup-sixteen-empty-layers": wrapped("", SINGLE, 16),
    }
    for name, quote in (("single", SINGLE), ("double", DOUBLE), ("backtick", BACKTICK)):
        cases["lookup-empty-" + name] = wrapped("", quote)
        cases["lookup-escaped-empty-" + name] = wrapped("", quote, escaped=True)
    require(len(cases) == 24, "Explicit lookup refusal roster changed")
    for name, raw in cases.items():
        require("\0" not in raw and original_lookup(raw) is None,
                "Independent lookup oracle accepts a refusal: " + name)
    return cases


ADDED_SUCCESS_SCENARIOS = tuple(success_cases())
ADDED_REFUSAL_SCENARIOS = tuple(refused_cases())
SUCCESS_SCENARIOS = (*validation.SUCCESS_SCENARIOS, *ADDED_SUCCESS_SCENARIOS)
REFUSAL_SCENARIOS = (*validation.REFUSAL_SCENARIOS, *ADDED_REFUSAL_SCENARIOS)
SUCCESS_INVOCATIONS = len(SUCCESS_SCENARIOS) * len(MODES) * len(QUERY_NAMES)
REFUSAL_INVOCATIONS = len(REFUSAL_SCENARIOS) * len(MODES)
AUDIT_PATH = validation.AUDIT_PATH
BOUNDARY_PATH = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs"
HARNESS_PATH = "hia/tests/rust_worker_audit_lookup_boundary.rs"
NATIVE_PATH = "hia/src/worker_agent/audit_lookup.hepta"
SOURCE_PATHS = tuple(sorted(set(validation.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_lookup_cli.py",
    "hia/tests/test_worker_audit_lookup_cli.py",
    "hia/tests/worker_audit_eleventh_parent_original.py",
    "hia/tests/worker_audit_verified_eleventh_parent.py",
    "hia/tests/test_worker_audit_lookup_original.py",
    "hia/src/worker_agent/audit_lookup.md",
    "hia/tests/test_worker_audit_lookup.py",
    BOUNDARY_PATH, HARNESS_PATH, NATIVE_PATH,
}))
FROZEN_HELPERS = {
    **validation.FROZEN_HELPERS,
    "hia/platform/worker_decisions/audit_index_validation_cli.py": {
        "bytes": 25130, "sha256": "e6ed4db9dc268694ff7aaa497078e6031b6db3bceeb1a44a6271ef4b07d67b8b"},
}
REVIEWED_PATHS = frozenset((*validation.REVIEWED_PATHS, *FROZEN_HELPERS,
                          BOUNDARY_PATH, HARNESS_PATH, NATIVE_PATH))
# Exact current source review is installed only after independent native/Rust review.
REVIEWED = {
    "hia/platform/worker_decisions/audit_display_cli.py": {
        "bytes": 26144,
        "sha256": "337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94"
    },
    "hia/platform/worker_decisions/audit_index_cli.py": {
        "bytes": 27244,
        "sha256": "8126d6b0fbb8b3969117d13e0ca71daeecba53de32d9eb4d3a8bb0ded0a7b146"
    },
    "hia/platform/worker_decisions/audit_index_validation_cli.py": {
        "bytes": 25130,
        "sha256": "e6ed4db9dc268694ff7aaa497078e6031b6db3bceeb1a44a6271ef4b07d67b8b"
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
    "hia/src/worker_agent/audit_lookup.hepta": {
        "bytes": 7740,
        "sha256": "1e03702d0b2e03f1014acb7c6c1851fa8e53f8e44348f7114986489988a3c5db"
    },
    "hia/tests/rust_worker_audit_index_validation_boundary.rs": {
        "bytes": 18723,
        "sha256": "e5dfc8c4c97ed9a99fabbf6724ff4241e9a1bcfc40473bcbe81d19231d32a794"
    },
    "hia/tests/rust_worker_audit_lookup_boundary.rs": {
        "bytes": 14179,
        "sha256": "553b01a0d61d574f8a6a7ff18611fc23de5a22e53378cfbdccb508fc49650c41"
    },
    "hia/tests/rust_worker_audit_query_boundary.rs": {
        "bytes": 26594,
        "sha256": "faab15f241fa9215d126bcc20ced48487a1d8e39cc69953e5ac659434dc5dd45"
    },
    "trillionnium/crates/trnm-worker-agent/src/audit.rs": {
        "bytes": 142392,
        "sha256": "ed7fedd0a942e743d8a2a37d2bc6b9caa4324c68f7d641fcc8d630763c64ddb9"
    },
    "trillionnium/crates/trnm-worker-agent/src/main.rs": {
        "bytes": 78851,
        "sha256": "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs": {
        "bytes": 9418,
        "sha256": "363f871659d6be61494789b265f2493b1ddb766a73fb0947b0c470b8ee05ac88"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs": {
        "bytes": 5688,
        "sha256": "7a82fcfe730b119fd81ab9b47c165dfcac85aaf3c12e373e30d17b9659637af5"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs": {
        "bytes": 14948,
        "sha256": "0b036958ca33489dc33cfa23fd7b15e5a7a7bfec86984c1db83bfc2596816339"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs": {
        "bytes": 5452,
        "sha256": "d4fb4d6014a57115aa6535f65a8158b97a91de2a685fe3015c395d7e5f2955b2"
    }
}


def success_fixture(name):
    require(name in SUCCESS_SCENARIOS, "Unknown lookup success scenario")
    if name in validation.SUCCESS_SCENARIOS:
        return validation.success_fixture(name)
    raw, first, second = success_cases()[name]
    rows = [row(i) for i in range(3)]
    primary, first_hits, second_hits = 7, [0, 2, 0], [1, 1]
    value = generic_index(len(rows), [2, 0, 2, 1], first, primary)
    value["by_provenance_fingerprint"] = {first: first_hits}
    if second is not None and second != first:
        value["by_provenance_fingerprint"][second] = second_hits
        third = original_lookup(second)
        if third is not None and third not in (first, second):
            value["by_provenance_fingerprint"][third] = [2]
    export_raw, index_raw = exported_bytes(rows), pretty(value)
    admit_artifact(export_raw); admit_artifact(index_raw)
    validate_index(value, len(rows))
    require(validation.original_index_error(value, len(rows)) is None,
            "Lookup case must pass original complete index validation")
    return {"name": name, "rows": rows, "index": value, "export": export_raw,
            "index_raw": index_raw, "key": first, "primary_task": primary,
            "raw_lookup": raw, "first_lookup": first, "second_lookup": second}


def spec_list(case):
    if "raw_lookup" not in case:
        return validation.spec_list(case)
    old = validation.spec_list(case)
    return (*old[:2], ("fingerprint-hit", "--provenance-fingerprint",
                      case["raw_lookup"], "by_provenance_fingerprint", case["first_lookup"]))


def query_value(rows, value, spec):
    if spec[3] != "by_provenance_fingerprint":
        return validation.query_value(rows, value, spec)
    first = original_lookup(spec[2])
    require(first is not None and first == spec[4], "First original lookup expectation differs")
    second = original_lookup(first)
    hits = value["by_provenance_fingerprint"].get(first, [])
    record_hits = [] if second is None else value["by_provenance_fingerprint"].get(second, [])
    result = {"hit_indexes": list(hits), "records": []}
    for offset in record_hits:
        record = dict(rows[offset])
        record.update(proof_type=None, settlement_status=record["status"], timestamp_unix_ms=None)
        require(tuple(record) == QUERY_FIELDS, "Lookup expectation lost original output field order")
        result["records"].append(record)
    result["provenance_fingerprint"] = first
    return result


def refusal_fixture(name):
    require(name in REFUSAL_SCENARIOS, "Unknown lookup refusal scenario")
    if name in validation.REFUSAL_SCENARIOS:
        return validation.refusal_fixture(name)
    case = validation.refusal_fixture("invalid-filter")
    case.update(name=name, args=["--provenance-fingerprint", refused_cases()[name]],
                error="invalid provenance fingerprint filter", error_is_literal=True)
    require(original_lookup(case["args"][1]) is None, "Expected invalid original lookup")
    return case


def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}

def validate_reviewed(sources):
    require(set(REVIEWED) == REVIEWED_PATHS
            and all(sources.get(name) == expected for name, expected in REVIEWED.items())
            and all(REVIEWED.get(name) == expected for name, expected in FROZEN_HELPERS.items()),
            "Lookup CLI requires exact reviewed current sources and immutable helpers")


def strict_binding(sources):
    validate_reviewed(sources)
    from hia.tests import worker_audit_original as original
    for module, relative in (
        (validation, "hia/platform/worker_decisions/audit_index_validation_cli.py"),
        (query, "hia/platform/worker_decisions/audit_query_cli.py"),
        (query.previous, "hia/platform/worker_decisions/audit_jsonl_cli.py"),
        (query.index, "hia/platform/worker_decisions/audit_index_cli.py"),
        (display, query.index.DISPLAY_PATH), (transport, query.index.TRANSPORT_PATH),
        (original, "hia/tests/worker_audit_original.py"),
    ):
        require(Path(module.__file__).resolve() == ROOT / relative,
                "Lookup qualification helper belongs to another checkout")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"]
            and binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"]
            and binding.get("lookup_projection_applied") is True
            and binding.get("index_validation_projection_applied") is True
            and binding.get("query_projection_applied") is True,
            "Lookup CLI requires the strict current lookup consumer inverse")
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
        "complete_original_lookup_semantics_independent": True,
        "both_original_normalizations_executed_by_worker": True,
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
