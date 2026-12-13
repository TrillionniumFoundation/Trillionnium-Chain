#!/usr/bin/env python3
"""Twenty-one finite controls plus the real current gate and original historical 52."""
import copy
import json
from pathlib import Path
import unittest

import pq_root_composition_current_owner_v4 as owner
import pq_root_dependency_current_v4 as current
import run_pq_root_composition_historical_v4 as historical

ROOT = Path(__file__).resolve().parents[2]
PROFILE, _ = owner.load_profile(ROOT)


def current_map():
    result = dict(PROFILE["historical_root_source_sha256"])
    for path, row in PROFILE["root_dependency_review_baseline"].items():
        result[path] = row["review_baseline_sha256"]
    return result


def synthetic_historical_receipt():
    ids = PROFILE["historical_controls"]["root"]["named_test_ids"]
    return {"schema": "trnm-pq-root-composition-historical-worker-v4", "result": "PASS", "status": "HOLD",
            "suite": "root", "historical_commit": owner.HISTORICAL_COMMIT, "historical_tree": owner.HISTORICAL_TREE,
            "historical_input_count": 77, "historical_source_map_sha256": owner.sha(owner.canonical(PROFILE["historical_inputs"])),
            "source_before_after_equal": True, "registered_test_ids": list(ids), "started_test_ids": list(ids),
            "success_test_ids": list(ids), "tests_run": 52, "failures": 0, "errors": 0, "skipped": 0,
            "expected_failures": 0, "unexpected_successes": 0, "qualification": dict(owner.QUALIFICATION),
            "historical_success_transferred_to_current": False, "native_build_or_test_executed": False,
            "elapsed_seconds": 0.0}


class RootCurrentControls(unittest.TestCase):
    def test_actual_provider_and_event_domains_cover_the_required_union(self):
        from pq_source_reader import read_regular
        import check_pq_source_provider_candidate_v4 as provider
        frozen = owner.strict_json(read_regular(ROOT, provider.FROZEN, owner.MAX_BYTES))
        current_map = owner.strict_json(read_regular(ROOT, provider.CURRENT, owner.MAX_BYTES))
        pins = dict(frozen["pinned_blobs"])
        self.assertEqual((len(pins), len(current_map["additions"])), (2613, 63))
        for path, row in current_map["replacements"].items():
            self.assertEqual(pins[path], row["frozen_git_blob"])
            pins[path] = row["current_git_blob"]
        for path, row in current_map["additions"].items():
            self.assertNotIn(path, pins)
            pins[path] = row["current_git_blob"]
        self.assertEqual(owner.sha(owner.canonical(pins)), current_map["current_git_blob_map_sha256"])
        domain = set(pins) | set(provider.SUPPLEMENTAL_PATHS)
        event = dict(PROFILE["current_event_source_sha256"])
        mapping_raw = read_regular(ROOT, owner.EVENT_MAP, owner.MAX_BYTES)
        self.assertEqual(owner.sha(mapping_raw), PROFILE["current_frozen_inputs"][owner.EVENT_MAP]["sha256"])
        mapping = owner.strict_json(mapping_raw)
        required = set(PROFILE["root_source_paths"]) | set(event)
        missing = ["trillionnium/crates/trnm-pon-node/src/consensus.rs"]
        self.assertEqual(sorted(required - domain), missing)
        coverage = owner.check_source_owner_domains(PROFILE, domain, mapping, event)
        self.assertEqual(coverage["event_owner_only_paths"], missing)
        self.assertEqual((coverage["root_paths"], coverage["event_paths"], coverage["root_event_shared_paths"],
                          coverage["required_union_paths"], len(coverage["provider_covered_required_paths"])), (46, 21, 1, 66, 65))
        self.assertIs(coverage["production_authority"], False)
        for changed in ({path: value for path, value in event.items() if path != missing[0]},
                        {**event, missing[0]: "0" * 64}):
            with self.subTest(event=changed), self.assertRaises(owner.OwnerError):
                owner.check_source_owner_domains(PROFILE, domain, mapping, changed)
        with self.assertRaises(owner.OwnerError):
            owner.check_source_owner_domains(PROFILE, domain | {"unreviewed/source.rs"}, mapping, event)

    def test_profile_preserves_historical_owner_and_counts(self):
        self.assertEqual((PROFILE["historical_commit"], PROFILE["historical_tree"]), (owner.HISTORICAL_COMMIT, owner.HISTORICAL_TREE))
        self.assertEqual([PROFILE["historical_controls"][x]["count"] for x in ("root", "composition")], [52, 60])
        self.assertEqual(len(PROFILE["historical_inputs"]), 77)
        historical.validate_result(synthetic_historical_receipt(), PROFILE, "root")

    def test_exact_four_dependency_input_delta_is_reported(self):
        rows = owner.inspect_root_delta(PROFILE, current_map())
        self.assertEqual({row["path"] for row in rows}, owner.DELTA_PATHS)

    def test_old_root_snapshot_is_refused_as_current(self):
        with self.assertRaises(owner.OwnerError):
            owner.inspect_root_delta(PROFILE, dict(PROFILE["historical_root_source_sha256"]))

    def test_any_unreviewed_source_delta_is_refused(self):
        path = next(path for path in current_map() if path not in owner.DELTA_PATHS)
        values = current_map(); values[path] = "a" * 64
        with self.assertRaises(owner.OwnerError):
            owner.inspect_root_delta(PROFILE, values)

    def test_missing_source_path_is_refused(self):
        values = current_map(); values.pop(next(iter(values)))
        with self.assertRaises(owner.OwnerError):
            owner.inspect_root_delta(PROFILE, values)

    def test_additional_source_path_is_refused(self):
        values = current_map(); values["unreviewed.rs"] = "a" * 64
        with self.assertRaises(owner.OwnerError):
            owner.inspect_root_delta(PROFILE, values)

    def test_malformed_digest_is_refused(self):
        values = current_map(); values[next(iter(values))] = "not-a-digest"
        with self.assertRaises(owner.OwnerError):
            owner.inspect_root_delta(PROFILE, values)

    def test_each_omitted_dependency_delta_is_refused(self):
        for path in owner.DELTA_PATHS:
            with self.subTest(path=path):
                values = current_map(); values[path] = PROFILE["historical_root_source_sha256"][path]
                with self.assertRaises(owner.OwnerError): owner.inspect_root_delta(PROFILE, values)

    def test_noncanonical_paths_are_refused(self):
        for path in ("", "/x", "../x", "x/../y", "x//y", "x\\y"):
            with self.subTest(path=path), self.assertRaises(owner.OwnerError): owner.path_name(path)

    def test_duplicate_json_fields_are_refused(self):
        with self.assertRaises(owner.OwnerError): owner.strict_json(b'{"key":1,"key":2}')

    def test_nonfinite_json_is_refused(self):
        for raw in (b'{"key":NaN}', b'{"key":Infinity}', b'{"key":-Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(owner.OwnerError): owner.strict_json(raw)

    def test_qualification_stays_false_and_unknown(self):
        owner.exact_qualification(dict(owner.QUALIFICATION))
        self.assertIsNone(owner.QUALIFICATION["actual_lifetime_failure_bound"])

    def test_each_qualification_promotion_is_refused(self):
        for key in owner.QUALIFICATION:
            values = dict(owner.QUALIFICATION); values[key] = True
            with self.subTest(key=key), self.assertRaises(owner.OwnerError): owner.exact_qualification(values)

    def test_boolean_numeric_aliases_are_refused(self):
        for key, value in owner.QUALIFICATION.items():
            if value is False:
                values = dict(owner.QUALIFICATION); values[key] = 0
                with self.subTest(key=key), self.assertRaises(owner.OwnerError): owner.exact_qualification(values)

    def test_qualification_field_omission_is_refused(self):
        values = dict(owner.QUALIFICATION); values.pop(next(iter(values)))
        with self.assertRaises(owner.OwnerError): owner.exact_qualification(values)

    def test_historical_registration_omission_is_refused(self):
        values = synthetic_historical_receipt(); values["registered_test_ids"].pop()
        with self.assertRaises(owner.OwnerError): historical.validate_result(values, PROFILE, "root")

    def test_historical_start_omission_is_refused(self):
        values = synthetic_historical_receipt(); values["started_test_ids"].pop()
        with self.assertRaises(owner.OwnerError): historical.validate_result(values, PROFILE, "root")

    def test_historical_success_omission_is_refused(self):
        values = synthetic_historical_receipt(); values["success_test_ids"].pop()
        with self.assertRaises(owner.OwnerError): historical.validate_result(values, PROFILE, "root")

    def test_historical_owner_and_source_changes_are_refused(self):
        for key in ("historical_commit", "historical_tree", "historical_source_map_sha256"):
            values = synthetic_historical_receipt(); values[key] = "0" * len(values[key])
            with self.subTest(key=key), self.assertRaises(owner.OwnerError): historical.validate_result(values, PROFILE, "root")


    def test_historical_counts_skips_and_transfers_are_refused(self):
        for key, bad in (("tests_run", True), ("tests_run", 51), ("skipped", 1), ("expected_failures", 1),
                         ("unexpected_successes", 1), ("source_before_after_equal", False),
                         ("historical_success_transferred_to_current", True), ("native_build_or_test_executed", True)):
            values = synthetic_historical_receipt(); values[key] = bad
            with self.subTest(key=key), self.assertRaises(owner.OwnerError): historical.validate_result(values, PROFILE, "root")
        values = synthetic_historical_receipt(); values["unreviewed_qualification"] = True
        with self.assertRaises(owner.OwnerError): historical.validate_result(values, PROFILE, "root")


EXPECTED_IDS = ["RootCurrentControls." + name for name in (
    "test_actual_provider_and_event_domains_cover_the_required_union",
    "test_profile_preserves_historical_owner_and_counts", "test_exact_four_dependency_input_delta_is_reported",
    "test_old_root_snapshot_is_refused_as_current", "test_any_unreviewed_source_delta_is_refused",
    "test_missing_source_path_is_refused", "test_additional_source_path_is_refused", "test_malformed_digest_is_refused",
    "test_each_omitted_dependency_delta_is_refused", "test_noncanonical_paths_are_refused",
    "test_duplicate_json_fields_are_refused", "test_nonfinite_json_is_refused", "test_qualification_stays_false_and_unknown",
    "test_each_qualification_promotion_is_refused", "test_boolean_numeric_aliases_are_refused",
    "test_qualification_field_omission_is_refused", "test_historical_registration_omission_is_refused",
    "test_historical_start_omission_is_refused", "test_historical_success_omission_is_refused",
    "test_historical_owner_and_source_changes_are_refused", "test_historical_counts_skips_and_transfers_are_refused",
)]


def main():
    finite = owner.run_finite_controls(RootCurrentControls, EXPECTED_IDS)
    print(json.dumps({"current_finite_controls": finite}, sort_keys=True))
    if finite["result"] != "PASS":
        return 2
    try:
        current_report = current.inspect(ROOT)
        print(json.dumps({"actual_current_gate": current_report}, sort_keys=True))
        historical_report = historical.run(ROOT, historical.default_output(ROOT, "root"), "root")
        print(json.dumps({"historical_52_controls": historical_report}, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, ImportError) as error:
        print(json.dumps(owner.failure("trnm-pq-root-current-controls-v4", error), sort_keys=True))
        return 2
    return 0 if historical_report["result"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
