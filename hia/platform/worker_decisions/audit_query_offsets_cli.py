"""Replay all original audit queries against the current native offset selector."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from hia.platform.worker_decisions import audit_lookup_cli as lookup

validation, query = lookup.validation, lookup.query
transport, display = lookup.transport, lookup.display
require = transport.require
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-query-offsets-cli-qualification.v1"
MODES, QUERY_NAMES = lookup.MODES, lookup.QUERY_NAMES
SUCCESS_SCENARIOS, REFUSAL_SCENARIOS = lookup.SUCCESS_SCENARIOS, lookup.REFUSAL_SCENARIOS
SUCCESS_INVOCATIONS, REFUSAL_INVOCATIONS = lookup.SUCCESS_INVOCATIONS, lookup.REFUSAL_INVOCATIONS
success_fixture, refusal_fixture = lookup.success_fixture, lookup.refusal_fixture
spec_list, query_value, pretty = lookup.spec_list, lookup.query_value, lookup.pretty
prepare_fixture, validate_fixture = lookup.prepare_fixture, lookup.validate_fixture
invoke, validate_observation = lookup.invoke, lookup.validate_observation
refusal_diagnostic = lookup.refusal_diagnostic
AUDIT_PATH = lookup.AUDIT_PATH
BOUNDARY_PATH = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query_offsets.rs"
HARNESS_PATH = "hia/tests/rust_worker_audit_query_offsets_boundary.rs"
NATIVE_PATH = "hia/src/worker_agent/audit_query_offsets.hepta"
SOURCE_PATHS = tuple(sorted(set(lookup.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_query_offsets_cli.py",
    "hia/tests/test_worker_audit_query_offsets_cli.py",
    "hia/tests/worker_audit_twelfth_parent_original.py",
    "hia/tests/worker_audit_verified_twelfth_parent.py",
    "hia/tests/test_worker_audit_query_offsets_original.py",
    "hia/src/worker_agent/audit_query_offsets.md",
    "hia/tests/test_worker_audit_query_offsets.py",
    BOUNDARY_PATH, HARNESS_PATH, NATIVE_PATH,
}))
FROZEN_HELPERS = {
    **lookup.FROZEN_HELPERS,
    "hia/platform/worker_decisions/audit_lookup_cli.py": {
        "bytes": 26808, "sha256": "755828895afc5bffe28564939a92f27e46bf0f30ae24dad4f756eea17e9e6bb3"},
}
REVIEWED_PATHS = frozenset((*lookup.REVIEWED_PATHS, *FROZEN_HELPERS,
                          BOUNDARY_PATH, HARNESS_PATH, NATIVE_PATH))
# Actual Worker qualification requires exact independent current source review.
REVIEWED = {'hia/platform/worker_decisions/audit_display_cli.py': {'bytes': 26144, 'sha256': '337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94'}, 'hia/platform/worker_decisions/audit_index_cli.py': {'bytes': 27244, 'sha256': '8126d6b0fbb8b3969117d13e0ca71daeecba53de32d9eb4d3a8bb0ded0a7b146'}, 'hia/platform/worker_decisions/audit_index_validation_cli.py': {'bytes': 25130, 'sha256': 'e6ed4db9dc268694ff7aaa497078e6031b6db3bceeb1a44a6271ef4b07d67b8b'}, 'hia/platform/worker_decisions/audit_jsonl_cli.py': {'bytes': 18264, 'sha256': 'fa6c80e82c8507913ec17ea0c17d89da91ccaa46d141fdf6ae799265bad3305b'}, 'hia/platform/worker_decisions/audit_lookup_cli.py': {'bytes': 26808, 'sha256': '755828895afc5bffe28564939a92f27e46bf0f30ae24dad4f756eea17e9e6bb3'}, 'hia/platform/worker_decisions/audit_query_cli.py': {'bytes': 32272, 'sha256': '1772ba50c3230be690e25dc3bad4d2b71ac08b712556433fb5980bd54fd7efc3'}, 'hia/platform/worker_decisions/audit_selection_cli.py': {'bytes': 24532, 'sha256': 'aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3'}, 'hia/src/worker_agent/audit_index_validation.hepta': {'bytes': 30017, 'sha256': '572a7a94afd3d0bb2680d49ac6ebdac3a5c76feb77478e12add5a9259d2dc192'}, 'hia/src/worker_agent/audit_lookup.hepta': {'bytes': 7740, 'sha256': '1e03702d0b2e03f1014acb7c6c1851fa8e53f8e44348f7114986489988a3c5db'}, 'hia/src/worker_agent/audit_query_offsets.hepta': {'bytes': 6949, 'sha256': '4a196683e7ff9f1df160ef3a930a0f0fbf64514b1b983cd10818c00791705c47'}, 'hia/tests/rust_worker_audit_index_validation_boundary.rs': {'bytes': 18723, 'sha256': 'e5dfc8c4c97ed9a99fabbf6724ff4241e9a1bcfc40473bcbe81d19231d32a794'}, 'hia/tests/rust_worker_audit_lookup_boundary.rs': {'bytes': 14179, 'sha256': '553b01a0d61d574f8a6a7ff18611fc23de5a22e53378cfbdccb508fc49650c41'}, 'hia/tests/rust_worker_audit_query_boundary.rs': {'bytes': 26594, 'sha256': 'faab15f241fa9215d126bcc20ced48487a1d8e39cc69953e5ac659434dc5dd45'}, 'hia/tests/rust_worker_audit_query_offsets_boundary.rs': {'bytes': 9048, 'sha256': 'fff7251cad13f5c9d7c0fd03465d50852ba08f01646743ef840afd3224752160'}, 'trillionnium/crates/trnm-worker-agent/src/audit.rs': {'bytes': 154511, 'sha256': '8be5f923075a53d5efaf1f3b28f890fdf471b23341d632f839c7355cc7d225ce'}, 'trillionnium/crates/trnm-worker-agent/src/main.rs': {'bytes': 78851, 'sha256': '047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs': {'bytes': 9418, 'sha256': '363f871659d6be61494789b265f2493b1ddb766a73fb0947b0c470b8ee05ac88'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs': {'bytes': 5688, 'sha256': '7a82fcfe730b119fd81ab9b47c165dfcac85aaf3c12e373e30d17b9659637af5'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs': {'bytes': 14948, 'sha256': '0b036958ca33489dc33cfa23fd7b15e5a7a7bfec86984c1db83bfc2596816339'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query_offsets.rs': {'bytes': 7830, 'sha256': '48e28a8cd3d9a0e1489bbb4761a99e02d6daa49c2a66b3a42938228abdba51f9'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs': {'bytes': 5511, 'sha256': '730265833972cd8e2596ef1266337dde91e3354e1321d3ab650a2e1761568957'}}


def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}


def validate_reviewed(sources):
    require(set(REVIEWED) == REVIEWED_PATHS
            and all(sources.get(name) == expected for name, expected in REVIEWED.items())
            and all(REVIEWED.get(name) == expected for name, expected in FROZEN_HELPERS.items()),
            "Query offsets CLI requires exact reviewed current sources and immutable helpers")


def strict_binding(sources):
    validate_reviewed(sources)
    from hia.tests import worker_audit_original as original
    for module, relative in (
        (lookup, "hia/platform/worker_decisions/audit_lookup_cli.py"),
        (validation, "hia/platform/worker_decisions/audit_index_validation_cli.py"),
        (query, "hia/platform/worker_decisions/audit_query_cli.py"),
        (query.previous, "hia/platform/worker_decisions/audit_jsonl_cli.py"),
        (query.index, "hia/platform/worker_decisions/audit_index_cli.py"),
        (display, query.index.DISPLAY_PATH), (transport, query.index.TRANSPORT_PATH),
        (original, "hia/tests/worker_audit_original.py"),
    ):
        require(Path(module.__file__).resolve() == ROOT / relative,
                "Query offsets qualification helper belongs to another checkout")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"]
            and binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"]
            and binding.get("query_offsets_projection_applied") is True
            and binding.get("lookup_projection_applied") is True
            and binding.get("index_validation_projection_applied") is True
            and binding.get("query_projection_applied") is True,
            "Query offsets CLI requires the strict current query offsets consumer inverse")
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
        "current_query_offsets_inverse_required": True,
        "generic_bad_offset_helper_domain_claimed_by_cli": False,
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
