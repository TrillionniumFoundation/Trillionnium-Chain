"""Check the mechanically scoped private admission and its public artificial native receipt."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest

import dev_circuit_evaluation as common
import dev_intake_evaluation as plain


CAPTURE = Path(__file__).resolve().parents[1] / "evidence/cell-released-pair-funded-evaluation-20261123"


class ReleasedEvaluationTests(unittest.TestCase):
    def test_same_release_request_after_reopen(self):
        retained = common.read(CAPTURE / "ADMISSION.json")["intake_release_sha256"]
        observation = common.verify(CAPTURE, expected_release=retained)
        with self.assertRaisesRegex(ValueError, "independently retained release"):
            common.verify(CAPTURE, expected_release="f" * 64)
        self.assertEqual(observation["development_units"], 2000)
        self.assertEqual(observation["checked_evaluation_files"], 12)
        self.assertFalse(common.read(CAPTURE / "CURRENT.json")["actual_consumer_use_verified"])

    def test_wrong_external_reference_or_release_join(self):
        admission = common.read(CAPTURE / "ADMISSION.json")
        release = admission["intake_release"]
        pins = admission["pins"]
        candidate = common.read(CAPTURE / "FROZEN.json")["candidate"]
        with self.assertRaisesRegex(ValueError, "retained reference"):
            plain.check_release(release, "b" * 64, pins, candidate)
        for key in ("candidate_sha256", "study_sha256", "freeze_sha256", "request_sha256"):
            changed = dict(release, **{key: "b" * 64})
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "retained reference"):
                plain.check_release(changed, common.digest(changed), pins, candidate)
        changed = dict(release, scope="owner_intake")
        with self.assertRaisesRegex(ValueError, "retained reference"):
            plain.check_release(changed, admission["intake_release_sha256"], pins, candidate)
        changed = dict(release, scope="external_customer")
        with self.assertRaisesRegex(ValueError, "unknown intake scope"):
            plain.check_release(changed, common.digest(changed), pins, candidate)
        changed = dict(release, real_human=True)
        with self.assertRaisesRegex(ValueError, "release shape"):
            plain.check_release(changed, common.digest(changed), pins, candidate)

    def test_mutated_scope_catalog_or_exact_request_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(CAPTURE, root, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node", "*.sqlite"))
            catalog = root / common.read(root / "SOURCE.json")["catalog"]["path"]
            original = catalog.read_bytes()
            catalog.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "catalog differs"):
                common.verify(root)
            catalog.write_bytes(original)
            req = root / "PAIRED_INPUT.json"
            req.write_bytes(req.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "original paired request"):
                common.verify(root)
        admission = common.read(CAPTURE / "ADMISSION.json")
        changed = copy.deepcopy(common.read(CAPTURE / "evaluation/RESULT.json"))
        changed["prospective_arrival_authenticated"] = True
        with self.assertRaisesRegex(ValueError, "unqualified paired result"):
            plain.check_plain_result(changed, admission)


class CandidateManifestExposureTests(unittest.TestCase):
    def test_private_inline_commitment_is_verified_without_exporting_training_records(self):
        exposure = dict(schema="hepta.paired-learning.source-exposure.v1", registered_catalogs=[],
                        record_digests=["a" * 64], known_prompt_hashes=["b" * 64],
                        input_ids_sha256=["c" * 64], source_keys=["d" * 64])
        frozen = dict(candidate={"paired_source_exposure": exposure})
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            local = job / "FROZEN.json"
            common.record(local, frozen)
            first = common.digest(frozen)
            entry = plain.catalog_snapshot(job, job, first)
            self.assertEqual(entry, {"manifest_exposure_sha256": common.digest(exposure)})
            plain.check_catalog(job, entry, first)
            with self.assertRaisesRegex(ValueError, "exposure commitment differs"):
                plain.check_catalog(job, {"manifest_exposure_sha256": "e" * 64}, first)
            with self.assertRaisesRegex(ValueError, "exposure commitment differs"):
                plain.check_catalog(job, {}, first)
            exposure["known_prompt_hashes"] = ["f" * 64]
            local.write_bytes(common.canonical(frozen))
            with self.assertRaisesRegex(ValueError, "immutable source freeze"):
                plain.check_catalog(job, entry, first)
            with self.assertRaisesRegex(ValueError, "exposure commitment differs"):
                plain.check_catalog(job, entry, common.digest(frozen))

    def test_missing_or_unbound_exposure_refuses(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            frozen = {"candidate": {}}
            common.record(job / "FROZEN.json", frozen)
            freeze = common.digest(frozen)
            with self.assertRaisesRegex(ValueError, "missing or ambiguous exposure"):
                plain.catalog_snapshot(job, job, freeze)
            with self.assertRaisesRegex(ValueError, "unbound manifest exposure"):
                plain.check_catalog(job, {"manifest_exposure_sha256": "a" * 64}, freeze)


class OriginalOwnerRetentionTests(unittest.TestCase):
    def test_only_new_owner_release_requires_the_witnessed_qualification_digest(self):
        admission = common.read(CAPTURE / "ADMISSION.json")
        old = dict(admission["intake_release"], scope="owner_intake")
        candidate = {"paired_source_exposure": {"schema": "hepta.paired-learning.source-exposure.v1"}}
        with self.assertRaisesRegex(ValueError, "lacks pre-arrival retention"):
            plain.check_release(old, common.digest(old), admission["pins"], candidate)
        report = {"scope": "owner_intake", "decision": "eligible_for_prospective_evaluation"}
        new = dict(old, source_retention_sha256=common.digest(report))
        plain.check_release(new, common.digest(new), admission["pins"], candidate)
        with self.assertRaisesRegex(ValueError, "retained reference"):
            plain.check_release(new, common.digest(old), admission["pins"], candidate)
        with self.assertRaisesRegex(ValueError, "release shape"):
            plain.check_release(new, common.digest(new), admission["pins"], {})
        fixture = admission["intake_release"]
        plain.check_release(fixture, common.digest(fixture), admission["pins"], candidate)

    def test_no_update_and_changed_original_report_cannot_authorize_paid_work(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "RETENTION.json"
            report = dict(scope="owner_intake", decision="no_update_retention_regressed")
            common.record(path, report)
            old_pin = common.digest(report)
            with self.assertRaisesRegex(ValueError, "did not authorize prospective"):
                plain.original_retention(path, old_pin)
            report["decision"] = "eligible_for_prospective_evaluation"
            path.write_bytes(common.canonical(report))
            with self.assertRaisesRegex(ValueError, "differs from original release"):
                plain.original_retention(path, old_pin)


class PlainPredictionContractTests(unittest.TestCase):
    """Rehashed original plain rows remain structural controls, not executions."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.job = Path(temporary.name)
        shutil.copytree(CAPTURE / "evaluation", self.job / "evaluation")
        shutil.copyfile(CAPTURE / "SOURCE.json", self.job / "SOURCE.json")
        self.admission = common.read(CAPTURE / "ADMISSION.json")
        self.request = common.read(CAPTURE / "evaluation/REQUEST.json")
        self.result = common.read(CAPTURE / "evaluation/RESULT.json")

    def rehash_predictions(self, changes):
        for arm, receipt in zip(("parent", "candidate"), self.result["cold_receipts"]):
            path = self.job / "evaluation" / arm / "0000.json"
            row = common.read(CAPTURE / "evaluation" / arm / "0000.json")
            row["prediction"].update(changes)
            path.write_bytes(common.canonical(row))
            receipt["row_hashes"][0] = common.digest(row)
            (path.parent / "END.json").write_bytes(common.canonical(receipt))

    def replay(self):
        return common.paired_performance(self.job, self.admission, self.request, self.result)

    def test_original_plain_rows_keep_their_actual_legacy_scope(self):
        result = self.replay()
        self.assertEqual(result["future_success_count_delta"], 0)
        self.assertFalse(result["actual_consumer_use_verified"])
        self.assertFalse(result["learning_improvement_bonus"])

    def test_plain_external_effect_cannot_pass_the_cold_model_boundary(self):
        for value in (True, 0, None):
            with self.subTest(value=value):
                self.rehash_predictions({"external_effect_executed": value})
                with self.assertRaisesRegex(ValueError, "plain prediction scope differs"):
                    self.replay()

    def test_plain_generation_uses_the_frozen_model_configuration(self):
        for changes in ({"max_new_tokens": 101}, {"max_new_tokens": True},
                        {"max_new_tokens": 100.0}, {"message_protocol": "native_chat_v2"},
                        {"message_protocol": None}):
            with self.subTest(changes=changes):
                self.rehash_predictions(changes)
                with self.assertRaisesRegex(ValueError, "plain generation configuration differs"):
                    self.replay()

    def test_plain_counts_have_exact_types_and_obey_both_frozen_caps(self):
        for field, values in (("input_tokens", (0, -1, True, 74.0, None, 151)),
                              ("output_tokens", (-1, True, 2.0, None, 101))):
            for value in values:
                with self.subTest(field=field, value=value):
                    self.rehash_predictions({field: value})
                    with self.assertRaisesRegex(ValueError, "plain token count differs"):
                        self.replay()

    def test_plain_terminal_flags_cannot_contradict_each_other(self):
        for changes in ({"eos_seen": 1}, {"hit_output_limit": 0},
                        {"hit_output_limit": True}, {"finish_reason": "max_new_tokens"},
                        {"eos_seen": False}, {"finish_reason": None}):
            with self.subTest(changes=changes):
                self.rehash_predictions(changes)
                with self.assertRaisesRegex(ValueError, "plain generation termination differs"):
                    self.replay()

    def test_plain_eos_requires_at_least_one_generated_token(self):
        self.rehash_predictions({"output_tokens": 0})
        with self.assertRaisesRegex(ValueError, "plain generation termination differs"):
            self.replay()

    def test_refrozen_unknown_protocol_is_refused_even_when_row_agrees(self):
        original = common.read(CAPTURE / "evaluation/parent/0000.json")["prediction"]
        for protocol in (None, True, "unknown_v9"):
            with self.subTest(protocol=protocol):
                model = copy.deepcopy(self.request["parent"])
                model["runtime"]["message_protocol"] = protocol
                prediction = dict(original, message_protocol=protocol)
                with self.assertRaisesRegex(ValueError, "plain generation configuration differs"):
                    plain.check_plain_prediction(prediction, model)

    def test_plain_timing_cannot_be_negative_or_a_boolean(self):
        for value in (-1.0, True, None):
            with self.subTest(value=value):
                self.rehash_predictions({"elapsed_seconds": value})
                with self.assertRaisesRegex(ValueError, "plain prediction timing differs"):
                    self.replay()

    def test_consistent_declared_limit_and_other_stops_do_not_claim_tokenizer_replay(self):
        for changes in ({"input_tokens": 150, "output_tokens": 100, "eos_seen": False,
                         "hit_output_limit": True, "finish_reason": "max_new_tokens"},
                        {"output_tokens": 0, "eos_seen": False, "hit_output_limit": False,
                         "finish_reason": "other"}):
            with self.subTest(changes=changes):
                self.rehash_predictions(changes)
                result = self.replay()
                self.assertFalse(result["actual_consumer_use_verified"])
                self.assertFalse(result["learning_improvement_bonus"])


if __name__ == "__main__":
    unittest.main()
