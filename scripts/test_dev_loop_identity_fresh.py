"""Cross-reader vectors and refusal of retargeted or historical loop evidence."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dev_circuit_evaluation import digest, prepare
import dev_intake_evaluation as intake
import dev_loop_identity as loop


class LoopIdentityTests(unittest.TestCase):
    def setUp(self):
        # Deliberately an engineering shape, never a human or execution receipt.
        parent = dict(schema="hepta.experimental-model.v1", family="test-model-family",
                      parent=None, runtime={"threads": 1}, files=[{"sha256": "a" * 64}])
        candidate = dict(parent, parent=digest(parent), files=[{"sha256": "b" * 64}])
        self.frozen = dict(schema="hepta.paired-cold.freeze.v1", parent=parent, candidate=candidate,
                           retention=[{"test": "old"}], timeout_seconds=12)
        self.request = dict(self.frozen, schema="hepta.paired-cold.request.v1", future=[{"test": "unseen"}])
        self.release = dict(schema="hepta.paired-intake.release.v1", scope="engineering_fixture",
                            study_sha256="1" * 64, admission_sha256="2" * 64,
                            freeze_sha256=digest(self.frozen), request_sha256=digest(self.request),
                            candidate_sha256=digest(candidate))
        self.runtime = dict(package_sha256="3" * 64, executable_sha256="4" * 64, python="test-runtime",
                            packages={p: "test-version" for p in loop.PACKAGES},
                            dependency_identity_kind="installed_versions_only", runtime_closure_complete=False)
        self.identity = dict(schema="hepta.paired-learning.loop-identity.v1", release=self.release,
            release_sha256=digest(self.release), family=parent["family"], model_schema=parent["schema"],
            parent_sha256=digest(parent), candidate_sha256=digest(candidate),
            source_exposure_sha256=digest(None), router_sha256=digest(None),
            model_runtime_sha256=digest({a: self.request[a]["runtime"] for a in ("parent", "candidate")}),
            evaluation_sha256=digest({k: self.request[k] for k in ("future", "retention", "timeout_seconds")}),
            native_consent_sha256="5" * 64, implementation=self.runtime)
        self.pin = digest(self.identity)

    def check(self, identity=None, **kwargs):
        return loop.validate(identity or self.identity, self.pin, self.release, self.request, self.frozen, **kwargs)

    def test_matching_reader_and_actual_runtime(self):
        self.assertEqual(self.check(runtime=self.runtime), self.pin)
        self.assertFalse(self.identity["implementation"]["runtime_closure_complete"])

    def test_rehashed_freeze_cannot_change_json_types_in_the_bound_loop(self):
        # Preserve the original bound loop control: recomputing every local
        # release and identity pin does not authorize different frozen fields.
        for field in ("parent", "candidate", "timeout_seconds"):
            with self.subTest(field=field):
                frozen = copy.deepcopy(self.frozen)
                if field == "timeout_seconds":
                    frozen[field] = float(frozen[field])
                else:
                    frozen[field]["runtime"]["threads"] = True
                release = dict(self.release, freeze_sha256=digest(frozen))
                identity = dict(self.identity, release=release, release_sha256=digest(release))
                with self.assertRaisesRegex(ValueError, "freeze or request differs"):
                    loop.validate(identity, digest(identity), release, self.request, frozen)

    def test_rehashed_retention_type_and_signed_zero_refuse_but_key_order_does_not(self):
        from dev_circuit_evaluation import canonical

        for original, changed in ((True, 1), (False, 0), (1, 1.0), (0.0, -0.0)):
            with self.subTest(original=original, changed=changed):
                request = copy.deepcopy(self.request)
                request["retention"][0]["fixture"] = original
                frozen = copy.deepcopy(self.frozen)
                frozen["retention"] = copy.deepcopy(request["retention"])
                frozen["retention"][0]["fixture"] = changed
                self.assertEqual(frozen["retention"], request["retention"])
                self.assertNotEqual(canonical(frozen["retention"]), canonical(request["retention"]))
                release = dict(self.release, freeze_sha256=digest(frozen), request_sha256=digest(request))
                identity = dict(self.identity, release=release, release_sha256=digest(release),
                                evaluation_sha256=digest({key: request[key] for key in
                                    ("future", "retention", "timeout_seconds")}))
                with self.assertRaisesRegex(ValueError, "freeze or request differs"):
                    loop.validate(identity, digest(identity), release, request, frozen)
        reordered = copy.deepcopy(self.frozen)
        reordered["candidate"] = dict(reversed(list(reordered["candidate"].items())))
        self.assertEqual(loop.validate(self.identity, self.pin, self.release, self.request, reordered),
                         self.pin)

    def test_retargeted_release_is_rejected_even_if_its_own_digest_is_recomputed(self):
        for key in ("study_sha256", "admission_sha256", "freeze_sha256", "candidate_sha256", "request_sha256"):
            with self.subTest(key=key):
                new = copy.deepcopy(self.identity)
                new["release"][key] = "f" * 64
                new["release_sha256"] = digest(new["release"])
                with self.assertRaises(ValueError):
                    loop.validate(new, digest(new), self.release, self.request, self.frozen)

    def test_each_executable_component_must_match_observed_runtime(self):
        for key in ("package_sha256", "executable_sha256", "python", "packages"):
            runtime = copy.deepcopy(self.runtime)
            runtime[key] = {"torch": "different"} if key == "packages" else "different"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "actual source"):
                self.check(runtime=runtime)

    def test_no_namespace_or_claim_upgrade(self):
        for key, value in (("router_sha256", "9" * 64), ("evaluation_sha256", "8" * 64),
                           ("family", "hepta-neuron-q24"), ("source_exposure_sha256", "7" * 64)):
            new = copy.deepcopy(self.identity)
            new[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                loop.validate(new, digest(new), self.release, self.request, self.frozen)
        new = copy.deepcopy(self.identity)
        new["implementation"]["runtime_closure_complete"] = True
        with self.assertRaisesRegex(ValueError, "identity scope"):
            loop.validate(new, digest(new), self.release, self.request, self.frozen)

    def test_v1_study_guard_stays_fixed_and_v2_requires_explicit_study(self):
        pins = {k: self.release[k + "_sha256"] for k in ("request", "candidate", "freeze")}
        with self.assertRaisesRegex(ValueError, "study"):
            intake.check_release(self.release, digest(self.release), pins, self.request["candidate"])
        intake.check_release(self.release, digest(self.release), pins, self.request["candidate"],
                             expected_study=self.release["study_sha256"])

    def test_all_six_identity_namespaces_and_epoch_conflict(self):
        versions = ((loop.LOOP_V1, loop.ADMISSION, loop.OWNED_ADMISSION, loop.RAW_OWNED_ADMISSION),
                    (loop.LOOP_V2, loop.ARTIFACT_ADMISSION, loop.OWNED_ARTIFACT_ADMISSION, loop.RAW_OWNED_ARTIFACT_ADMISSION))
        for version, plain, owned, raw in versions:
            self.assertEqual(loop.schemas({"schema": version})[0], plain)
            self.assertEqual(loop.schemas({"schema": version}, owned=True)[0], owned)
            self.assertEqual(loop.schemas({"schema": version}, raw_owned=True)[0], raw)
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                loop.schemas({"schema": version}, owned=True, raw_owned=True)

    def test_exact_request_and_delivery_namespaces_and_unknown_identity_refusal(self):
        # Preserve the original Rust test's literal two-way namespace check;
        # current active policy additionally distinguishes both owned epochs.
        pairs = (
            ("hepta.paired-learning.loop-identity.v1", {}, "v2"),
            ("hepta.paired-learning.loop-identity.v2", {}, "v3"),
            ("hepta.paired-learning.loop-identity.v1", {"owned": True}, "v4"),
            ("hepta.paired-learning.loop-identity.v2", {"owned": True}, "v5"),
            ("hepta.paired-learning.loop-identity.v1", {"raw_owned": True}, "v6"),
            ("hepta.paired-learning.loop-identity.v2", {"raw_owned": True}, "v7"),
        )
        for version, flags, wire in pairs:
            with self.subTest(version=version, flags=flags):
                self.assertEqual(loop.schemas({"schema": version}, **flags), (
                    f"trnm-isolated-bound-paired-evaluation-request-{wire}",
                    f"trnm-isolated-bound-paired-evaluation-delivery-{wire}",
                ))
        for identity in ({}, {"schema": True},
                         {"schema": "hepta.paired-learning.loop-identity.v3"}):
            for flags in ({}, {"owned": True}, {"raw_owned": True}):
                with self.subTest(identity=identity, flags=flags), self.assertRaisesRegex(
                        ValueError, "unknown loop identity"):
                    loop.schemas(identity, **flags)

    def test_fresh_embedded_catalog_hash_and_tampering(self):
        candidate = self.frozen["candidate"]
        candidate["paired_source_exposure"] = dict(schema="hepta.paired-learning.source-exposure.v1",
            record_digests=["a"*64], known_prompt_hashes=["b"*64], input_ids_sha256=["c"*64], source_keys=["d"*64],
            registered_catalogs=[])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source"
            job = root / "job"
            source.mkdir()
            job.mkdir()
            (job / "FROZEN.json").write_text(json.dumps(self.frozen))
            frozen_pin = digest(self.frozen)
            entry = intake.catalog_snapshot(job, source, frozen_pin)
            self.assertEqual(entry, {"manifest_exposure_sha256": digest(candidate["paired_source_exposure"])})
            intake.check_catalog(job, entry, frozen_pin)
            with self.assertRaisesRegex(ValueError, "commitment"):
                intake.check_catalog(job, {"manifest_exposure_sha256": "e"*64}, frozen_pin)
            with self.assertRaisesRegex(ValueError, "catalog path"):
                intake.check_catalog(job, dict(entry, path="../external", sha256="f"*64), frozen_pin)
            with self.assertRaisesRegex(ValueError, "immutable source"):
                intake.check_catalog(job, entry, "e"*64)

    def test_owner_release_needs_retention_but_fixture_does_not(self):
        release = dict(self.release, scope="owner_intake")
        candidate = dict(self.request["candidate"], paired_source_exposure={})
        pins = {k: release[k+"_sha256"] for k in ("request", "candidate", "freeze")}
        with self.assertRaisesRegex(ValueError, "retention"):
            intake.check_release(release, digest(release), pins, candidate, expected_study=release["study_sha256"])
        release["source_retention_sha256"] = "9"*64
        intake.check_release(release, digest(release), pins, candidate, expected_study=release["study_sha256"])
        invalid = dict(release, source_retention_sha256="0"*64)
        with self.assertRaisesRegex(ValueError, "digest"):
            intake.check_release(invalid, digest(invalid), pins, candidate, expected_study=invalid["study_sha256"])

if __name__ == "__main__":
    unittest.main()
