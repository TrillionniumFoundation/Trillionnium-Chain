"""Public synthetic observations only. Full native checks run in public_version_run.py."""
from copy import deepcopy
import json
import unittest

import public_version as v
import public_version_run as runner


class VersionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((runner.HERE/"public_version_results.json").read_bytes())
        cls.history = runner.history_check()

    def test_current_source_and_explicit_compatibility(self):
        self.assertEqual(self.report["pins"],runner.pins())
        self.assertEqual(self.report["supplied_lock"],runner.LOCKS["compatibility"])
        self.assertIs(self.report["uses_original_lock"],False)
        self.assertEqual(self.report["native_runs"],2)
        self.assertFalse(any(self.report[k] for k in ("authority","execution","reward","production")))

    def test_native_metering_does_not_record_use(self):
        n = self.report["native"]
        self.assertEqual((n["durable_reserved"],n["durable_spent"],n["charged_mismatches"]),(3,3,2))
        self.assertEqual([n[k] for k in ("work","recorded_attempts","credit","separate_owner_reserved")],[0]*4)
        self.assertEqual((n["journal_cap"],n["separate_owner_limit"],n["separate_owner_receivers"]),(256,8,2))
        self.assertEqual(n["rejected_material"],["version","matrix","requests","expiry"])
        self.assertTrue(n["same_generation_different_version_changes_commitment"])
        labels = self.report["labels"]
        self.assertEqual((labels["native_generation"],labels["tcv_selected_generation"],
                          labels["consumer_comparison_ordinal"]),(1,2,3))
        self.assertEqual([labels[k] for k in ("reported_candidate_bytes","native_version_bytes",
                                               "prepared_commitment_bytes","tcv_commitment_bytes")],
                         [32,32,32,64])

    def test_real_consumer_owner_and_supplied_plans(self):
        h = self.history
        self.assertEqual(h["verified_rows"],3)
        self.assertTrue(h["coherent_alternate_label_passed_without_plan"])
        self.assertEqual(h["rejected"]["coherent_alternate_label"],"GENERATION_SEQUENCE_CANDIDATE_BINDING")
        self.assertEqual(h["rejected"]["alternate_plan_and_label"],"GENERATION_SEQUENCE_PLAN_BINDING")
        self.assertEqual(h["retained_previous_despite_improvement"],["safety_hold","consent_withdrawn"])
        self.assertEqual(len(h["rejected"]),14)
        self.assertEqual(h["rejected"],self.report["history"]["rejected"])
        self.assertEqual(list(map(v.pin,h["generations"])),v.FIXTURE["ordered_reports"])
        self.assertFalse(any(h[k] for k in ("actual_installation","benefit","reward","production")))

    def test_preexisting_generation_and_release_owners(self):
        h = self.history
        self.assertEqual(h["sequence_schema"],"pon-model-context-bound-generation-sequence-v2")
        self.assertEqual(h["rejected"]["wrong_initial"],"GENERATION_SEQUENCE_INITIAL_MODEL")
        self.assertEqual(h["rejected"]["context_only_fixture_as_parent"],
                         "GENERATION_SEQUENCE_PARENT_CONTROL_BINDING")
        retained = h["separate_parent_fixture"]
        self.assertEqual(retained["schema"],"pon-model-parent-bound-generation-sequence-v3")
        self.assertTrue(retained["retained_predecessor_evaluated"])
        self.assertEqual(retained["path"],["adopted","no_update","adopted"])
        review = h["release_control"]
        self.assertEqual(review,self.report["history"]["release_control"])
        self.assertTrue(review["common_v3_parent_result"])
        self.assertEqual(review["qualification"],"HOLD_NO_GO")
        self.assertEqual(review["statuses"],dict(complete="MATERIAL_REVIEW_COMPLETE",
                                                missing="UNRESOLVED",same_operator="CONFLICT"))
        self.assertFalse(any(review[k] for k in ("external_use","operator_association","production")))

    def test_declared_relationship_and_missing_evidence(self):
        wrong = deepcopy(v.FIXTURE)
        wrong["ordered_reports"].reverse()
        for table in (None,{},wrong,dict(v.FIXTURE,compared_report=True),
                      dict(v.FIXTURE,compared_report=3.0),dict(v.FIXTURE,authority=True)):
            with self.assertRaisesRegex(ValueError,"correspondence"):
                v.compare({},self.history,table,v.CURRENT,1_500_000_000)
        for observation in ({},{"native":{"registry_sequence":1}},self.report["native"]):
            with self.assertRaisesRegex(ValueError,"native_context"):
                v.compare(observation,self.history,v.FIXTURE,v.CURRENT,1_500_000_000)

    def test_exact_count_and_decision_scope(self):
        value = self.report["comparison"]
        self.assertEqual(value["negative_count"],len(value["negative"]))
        self.assertEqual(value["negative_count"],100)
        errors = value["negative"]
        self.assertEqual(errors["no_mapping"],"missing_or_unrecognized_correspondence")
        self.assertEqual(errors["current_withdrawal_head"],"changed_withdrawal_head")
        self.assertEqual(errors["withdrawn"],"missing_or_withdrawn")
        self.assertEqual(errors["at_expiry"],"time")
        self.assertEqual(errors["claim_as_use"],"different_fixture_result")
        self.assertEqual(errors["borrowed_budget"],"different_consumer_lineage")
        self.assertEqual([key for key,ok in value["positive"].items() if ok],
                         ["synthetic_pairing_matched"])
        self.assertFalse(self.report["external_mapping_provided"])
