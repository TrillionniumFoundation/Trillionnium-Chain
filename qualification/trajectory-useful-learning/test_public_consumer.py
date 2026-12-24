"""Offline checks of the two archived compatibility probes. No owner actions."""
import json
import unittest

import public_consumer as study
import public_consumer_build as builder


def load(name):
    return study.read.panel_io.load_json(study.HERE/name)


class NativeComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = load("public_consumer_results.json")
        cls.fixed = load("public_consumer_fixed_results.json")

    def test_version_bindings(self):
        self.assertEqual(study.audit.cpu.digest(study.HERE/"public_consumer_protocol.md"), study.PROTOCOL)
        expected = [(self.base, study.read.HEPTA, study.read.TREE, False,
                     "6a9e0b230c1a873921dbc0e0371ff0421d7ac90e362d05b3ef188aa99f35e13a"),
                    (self.fixed, study.FIXED, study.FIXED_TREE, True,
                     "71a18e25bb97ebda8bb4cf4977153262391d8a2bc10c62bea757ef95342dc030")]
        for record, hepta, tree, supplement, controller in expected:
            self.assertEqual((record["plan"], record["protocol_sha256"]), (study.PLAN, study.PROTOCOL))
            self.assertEqual((record["hepta"], record["tree"]), (hepta, tree))
            self.assertIs(record["supplemental_recheck"], supplement)
            self.assertEqual(set(record["host_files"]), set(study.HOST_FILES))
            self.assertEqual(record["host_files"]["host/controller.py"], controller)
            self.assertEqual(record["final_use_source"], study.BINDING)
            self.assertEqual(record["native_executables"], study.read.BINS)
            self.assertEqual(record["probe_source"], study.audit.cpu.digest(study.HERE/"public_consumer_probe.rs"))
            self.assertEqual(record["vectors"], study.VECTORS)
            self.assertEqual(record["contracts"], study.CONTRACTS)
            self.assertIs(record["original_lock"], False)
            self.assertEqual(record["dependency_lock"], study.LOCKS["compatibility"])
        self.assertEqual(self.base["probe_binary"], self.fixed["probe_binary"])
        with self.assertRaisesRegex(ValueError, "unregistered host"):
            study.validate(None, None, "unknown")

    def test_historical_observations_are_unchanged(self):
        before = self.base["simulation"]
        self.assertEqual(before, self.fixed["simulation"])
        self.assertEqual(before["panel"], study.read.PINS["panel"])
        self.assertFalse(before["sdk_runtime_invoked"])
        for name in ("external_requests", "new_real_users", "tools_executed"):
            self.assertEqual(before[name], 0)
        self.assertEqual(set(before["domains"]), {"airline", "retail"})
        totals = {}
        for domain in before["domains"].values():
            self.assertTrue(domain["all_events_matched"] and domain["parent_restored"] and domain["final_zero"])
            counts = domain["counts"]
            self.assertEqual(counts["episodes"], counts["learned"]+counts["observed"]+counts["failed"])
            for key, value in counts.items():
                totals[key] = totals.get(key, 0)+value
        for key, value in dict(episodes=1092, learned=631, failed=241, observed=220, frames=30137,
                               training_steps=7725, suggestions=2750, matched=2530).items():
            self.assertEqual(totals[key], value)

    def test_tie_disagreement_then_abstention(self):
        self.assertEqual((self.base["second_sample"], self.fixed["second_sample"]), ("tied", "restored_unique"))
        for domain in ("airline", "retail"):
            before = self.base["host_controls"][domain]
            after = self.fixed["host_controls"][domain]
            self.assertIs(before["local_tie_first"], True)
            self.assertIs(after["local_tie_first"], False)
            for key in ("local_tie_abstained", "later_unique_suggested", "observation_continued"):
                self.assertNotIn(key, before)
                self.assertIs(after[key], True)
            for key in ("duplicate_single_result", "unique_native_match", "native_tie_refused",
                        "stale_retry_refused", "expired_refused", "training_withdrawal_refused",
                        "restored_old_version_refused", "reader_retry_refused",
                        "withdrawn_during_replay_refused", "empty_after_withdrawal"):
                self.assertIs(before[key], True)
                self.assertIs(after[key], True)

    def test_exact_controls_and_refusals(self):
        controls = self.base["native_controls"]
        self.assertEqual(self.fixed["native_controls"], controls)
        self.assertEqual(study.checked_controls(json.dumps(controls).encode()), controls)
        for key in controls:
            missing = dict(controls)
            del missing[key]
            with self.assertRaises(ValueError):
                study.checked_controls(json.dumps(missing).encode())
        for changes in (dict(admission_refusals=15), dict(fixture_admitted=1),
                        dict(unknown=True), dict(width=65), dict(wrong_loader_commitment_refused=False)):
            with self.assertRaises(ValueError):
                study.checked_controls(json.dumps({**controls, **changes}).encode())
        for raw in (b'{"v":true,"v":false}', b"0.5", b"null", b" " * 262145):
            with self.assertRaises(ValueError):
                study.checked_controls(raw)

    def test_no_production_rights_or_historical_reentry(self):
        for record in (self.base, self.fixed):
            for key, expected in study.read.scope("incompatible_model_and_missing_external_owners").items():
                if key != "schema":
                    self.assertEqual(record[key], expected)
            self.assertEqual(record["historical_decision"], "Aborted")
            self.assertEqual(record["new_independent_groups"], 0)
            self.assertEqual(record["signatures_created"], 0)
            for key in ("deployed", "model_conversion", "hidden_user_data_collected"):
                self.assertIs(record[key], False)

    def test_field_inventory(self):
        for record in (self.base, self.fixed):
            inventory = record["missing_struct_fields"]
            self.assertEqual({k: len(v) for k, v in inventory.items()},
                             dict(FinalUseBinding=5, FinalUseGrant=8, OwnerAdmission=12, HeptaArtifactAdmissionV1=17))
            self.assertEqual(set(record["suggestion_fields"]), {"label", "after_seq", "version"})
            for names in inventory.values():
                self.assertFalse(set(names).intersection(record["suggestion_fields"]))
        sample = b"pub struct Binding {\n    pub id: u64,\n    pub digest: [u8; 32],\n}"
        self.assertEqual(study.fields(sample, "Binding"), ["id", "digest"])
        for altered in (sample.replace(b"Binding", b"Other"), sample.replace(b"digest", b"id")):
            with self.assertRaises(ValueError):
                study.fields(altered, "Binding")

    def test_failures_must_have_the_expected_cause(self):
        def stale():
            raise ValueError("stale model")

        self.assertTrue(study.expected_failure(stale, ValueError, "stale model"))
        with self.assertRaisesRegex(ValueError, "wrong reason"):
            study.expected_failure(stale, ValueError, "expired")
        with self.assertRaisesRegex(ValueError, "expected rejection"):
            study.expected_failure(lambda: True, ValueError, "")
        with self.assertRaisesRegex(ValueError, "stale model"):
            study.expected_failure(stale, PermissionError, "")

    def test_unregistered_compatibility_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unregistered lock"):
            builder.compatible(b"bad", b"old")
        with self.assertRaisesRegex(ValueError, "outside this repository"):
            builder.stage(study.HERE/"invalid-local-directory", None)


if __name__ == "__main__":
    unittest.main()
