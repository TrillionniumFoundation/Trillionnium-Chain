#!/usr/bin/env python3
"""Eleven finite controls plus the real current gate and original historical 60."""
import json
from pathlib import Path
import unittest

import pq_root_composition_current_owner_v4 as owner
import pq_lifetime_composition_current_v4 as current
import pq_lifetime_composition as original
import pq_lifetime_budget as legacy
import pq_root_dependency_register as original_root
import run_pq_root_composition_historical_v4 as historical
from test_pq_root_dependency_current_v4 import current_map, synthetic_historical_receipt

ROOT = Path(__file__).resolve().parents[2]
PROFILE, _ = owner.load_profile(ROOT)


def child_models():
    old = legacy.evaluate(legacy.strict_json((ROOT / legacy.DEFAULT_MANIFEST).read_bytes()))
    old["manifest_sha256"] = original.INPUTS["legacy"]["sha256"]
    root = original_root.validate_manifest(original_root.strict_json((ROOT / original_root.DEFAULT_MANIFEST).read_bytes()))
    root["manifest_sha256"] = original.INPUTS["root"]["sha256"]
    event = {"source_files_checked": True, "source_revision_bound": False}
    return old, root, event


class CompositionCurrentControls(unittest.TestCase):
    def test_source_union_has_66_distinct_actual_input_names(self):
        values = owner.check_union(PROFILE, dict(PROFILE["current_event_source_sha256"]), current_map())
        self.assertEqual(len(values), 66)

    def test_shared_source_conflict_is_refused(self):
        root = current_map(); root[PROFILE["shared_source_paths"][0]] = "a" * 64
        with self.assertRaises(owner.OwnerError): owner.check_union(PROFILE, dict(PROFILE["current_event_source_sha256"]), root)

    def test_changed_event_digest_is_refused(self):
        event = dict(PROFILE["current_event_source_sha256"]); event[next(iter(event))] = "a" * 64
        with self.assertRaises(owner.OwnerError): owner.check_union(PROFILE, event, current_map())

    def test_event_domain_addition_or_omission_is_refused(self):
        event = dict(PROFILE["current_event_source_sha256"]); event.pop(next(iter(event)))
        with self.assertRaises(owner.OwnerError): owner.check_union(PROFILE, event, current_map())
        event = dict(PROFILE["current_event_source_sha256"]); event["new.rs"] = "a" * 64
        with self.assertRaises(owner.OwnerError): owner.check_union(PROFILE, event, current_map())

    def test_original_child_contracts_stay_unbound(self):
        old, root, event = child_models()
        current.check_child_contracts(original, old, root, event)
        self.assertIs(root["source_files_checked"], False)
        self.assertIsNone(root["actual_lifetime_failure_bound"])

    def test_changed_child_manifest_identity_is_refused(self):
        for selected in (0, 1):
            models = child_models(); models[selected]["manifest_sha256"] = "0" * 64
            with self.subTest(selected=selected), self.assertRaises(owner.OwnerError): current.check_child_contracts(original, *models)

    def test_historical_qualification_promotions_are_refused(self):
        for selected in (0, 1):
            for key, value in (("whole_chain_pq_qualified", True), ("production_activation", True),
                               ("composition_coverage_proved", True), ("actual_lifetime_failure_bound", 0)):
                models = child_models(); models[selected][key] = value
                with self.subTest(selected=selected, key=key), self.assertRaises(owner.OwnerError): current.check_child_contracts(original, *models)

    def test_child_revision_rebinding_is_refused(self):
        old, root, event = child_models(); old["experiment"]["source_revision"] = "0" * 40
        with self.assertRaises(owner.OwnerError): current.check_child_contracts(original, old, root, event)
        old, root, event = child_models(); root["review_base_revision"] = "0" * 40
        with self.assertRaises(owner.OwnerError): current.check_child_contracts(original, old, root, event)

    def test_model_source_checks_cannot_be_silently_transferred(self):
        for selected, key, bad in ((0, "source_revision_bound", True), (1, "source_files_checked", True),
                                   (1, "source_revision_bound", True), (2, "source_files_checked", False),
                                   (2, "source_revision_bound", True)):
            models = child_models(); models[selected][key] = bad
            with self.subTest(selected=selected, key=key), self.assertRaises(owner.OwnerError): current.check_child_contracts(original, *models)

    def test_unknown_terms_or_domain_bounds_cannot_disappear(self):
        old, root, event = child_models(); old["unknown_terms"].pop()
        with self.assertRaises(owner.OwnerError): current.check_child_contracts(original, old, root, event)
        old, root, event = child_models(); root["domain_failure_bounds"][next(iter(root["domain_failure_bounds"]))] = 0
        with self.assertRaises(owner.OwnerError): current.check_child_contracts(original, old, root, event)

    def test_root_52_cannot_satisfy_composition_60(self):
        receipt = synthetic_historical_receipt()
        with self.assertRaises(owner.OwnerError): historical.validate_result(receipt, PROFILE, "composition")


EXPECTED_IDS = ["CompositionCurrentControls." + name for name in (
    "test_source_union_has_66_distinct_actual_input_names", "test_shared_source_conflict_is_refused",
    "test_changed_event_digest_is_refused", "test_event_domain_addition_or_omission_is_refused",
    "test_original_child_contracts_stay_unbound", "test_changed_child_manifest_identity_is_refused",
    "test_historical_qualification_promotions_are_refused", "test_child_revision_rebinding_is_refused",
    "test_model_source_checks_cannot_be_silently_transferred", "test_unknown_terms_or_domain_bounds_cannot_disappear",
    "test_root_52_cannot_satisfy_composition_60",
)]


def main():
    finite = owner.run_finite_controls(CompositionCurrentControls, EXPECTED_IDS)
    print(json.dumps({"current_finite_controls": finite}, sort_keys=True))
    if finite["result"] != "PASS":
        return 2
    try:
        current_report = current.inspect(ROOT)
        print(json.dumps({"actual_current_gate": current_report}, sort_keys=True))
        historical_report = historical.run(ROOT, historical.default_output(ROOT, "composition"), "composition")
        print(json.dumps({"historical_60_controls": historical_report}, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, ImportError) as error:
        print(json.dumps(owner.failure("trnm-pq-composition-current-controls-v4", error), sort_keys=True))
        return 2
    return 0 if historical_report["result"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
