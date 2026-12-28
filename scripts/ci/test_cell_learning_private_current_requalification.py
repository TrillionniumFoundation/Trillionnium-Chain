"""Synthetic adversarial controls only; never a native qualification receipt."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cell_learning_private_current_requalification as check


class PrivateRequalificationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.profile = check.read_profile(check.ROOT)
        self.selectors = self.profile["actor"]["selectors"]
        self.actor = b"new synthetic engineering-only actor output"
        self.pins = copy.deepcopy(self.profile["actor"])
        self.pins.update(raw_stdout_sha256=check.sha(self.actor), raw_stdout_bytes=len(self.actor))
        self.source = dict(head=self.pins["source"], tree=self.pins["tree"],
                           tracked_entries_verified=self.pins["tracked_entries"])
        self.xml = ("<testsuites><testsuite>" +
                    "".join(f'<testcase name="{x}"/>' for x in self.selectors) +
                    "</testsuite></testsuites>").encode()
        self.result = dict(schema="hepta-completed-learning-native-controls-v1",
                           before=self.source, after=self.source, source=self.source["head"],
                           selectors=self.selectors, observed_names=self.selectors,
                           result="PASS", exit_code=0, native_tests_passed=5,
                           native_tests_failed=0, native_tests_skipped=0, engineering_controls_only=True,
                           actual_model_execution_accepted=False, production_activation=False,
                           qualification="HOLD_NO_GO", log_bytes=len(self.actor),
                           log_sha256=check.sha(self.actor), junit_sha256=check.sha(self.xml))
        self.write(check.ACTOR + "/native.log", self.actor)
        self.write(check.ACTOR + "/native.junit.xml", self.xml)
        self.pins["junit_sha256"] = check.sha(self.xml)
        for name in ("source-before.json", "source-after.json"):
            self.write(check.ACTOR + "/" + name, json.dumps(self.source).encode())
        self.rehash_result()

    def write(self, name, raw):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        p.write_bytes(raw)
        p.chmod(0o600)
        return p

    def rehash_result(self):
        raw = json.dumps(self.result).encode()
        self.write(check.ACTOR + "/result.json", raw)
        self.pins["result_sha256"] = check.sha(raw)

    def rehash_junit(self, xml):
        self.write(check.ACTOR + "/native.junit.xml", xml)
        self.result["junit_sha256"] = self.pins["junit_sha256"] = check.sha(xml)
        self.rehash_result()

    def test_synthetic_actor_shape_only(self):
        self.assertEqual(check.verify_actor(self.root, self.pins), self.actor)

    def test_result_digest_cannot_be_rewritten(self):
        self.result["exit_code"] = 1
        self.write(check.ACTOR + "/result.json", json.dumps(self.result).encode())
        with self.assertRaisesRegex(check.Refusal, "FILE_DIGEST"):
            check.verify_actor(self.root, self.pins)

    def test_rehashed_wrong_actor_source(self):
        self.result["source"] = "0" * 40
        self.rehash_result()
        with self.assertRaisesRegex(check.Refusal, "ACTOR_RESULT_NOT_QUALIFIED"):
            check.verify_actor(self.root, self.pins)

    def test_rehashed_boolean_zero_counts(self):
        self.result["native_tests_failed"] = False
        self.rehash_result()
        with self.assertRaisesRegex(check.Refusal, "ACTOR_RESULT_NOT_QUALIFIED"):
            check.verify_actor(self.root, self.pins)

    def test_rehashed_wrong_junit_selector(self):
        self.rehash_junit(self.xml.replace(self.selectors[0].encode(), b"other"))
        with self.assertRaisesRegex(check.Refusal, "ACTOR_SELECTOR_ROSTER"):
            check.verify_actor(self.root, self.pins)

    def test_rehashed_junit_skip(self):
        self.rehash_junit(self.xml.replace(b'"/>', b'"><skipped/></testcase>', 1))
        with self.assertRaisesRegex(check.Refusal, "ACTOR_JUNIT_FAILURE_OR_SKIP"):
            check.verify_actor(self.root, self.pins)

    def test_symlink_and_fifo(self):
        p = self.root / "indirect"
        p.symlink_to(self.root / check.ACTOR / "native.log")
        with self.assertRaises(check.Refusal):
            check.read_regular(self.root, "indirect", 100, private=True)
        p.unlink()
        os.mkfifo(p, 0o600)
        with self.assertRaisesRegex(check.Refusal, "FILE_TYPE_OR_BOUND"):
            check.read_regular(self.root, "indirect", 100, private=True)

    def test_owner_only_permission(self):
        p = self.root / check.ACTOR / "native.log"
        p.chmod(0o644)
        with self.assertRaisesRegex(check.Refusal, "PRIVATE_FILE_NOT_OWNER_ONLY"):
            check.verify_actor(self.root, self.pins)

    def test_missing_and_traversal(self):
        for name in ("missing", "../outside", "/etc/passwd"):
            with self.subTest(name=name), self.assertRaises(check.Refusal):
                check.read_regular(self.root, name, 100, private=True)

    def test_duplicate_and_nonfinite_json(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}'):
            with self.assertRaises(check.Refusal):
                check.decode(raw)

    def test_reader_roster_rejects_skip_and_missing(self):
        names = self.profile["reader"]["tests"]
        log = "".join(f"{n} (__main__.CompletedNativeLearningTests.{n}) ... ok\n" for n in names)
        log += "\nRan 13 tests in 0.5s\n\nOK\n"
        check.reader_passed(log.encode(), names)
        for changed in (log.replace("... ok", "... skipped", 1), log.replace(names[0], "test_other")):
            with self.assertRaisesRegex(check.Refusal, "CURRENT_READER_EXACT_ROSTER"):
                check.reader_passed(changed.encode(), names)

    def test_private_root_inside_checkout_refusal(self):
        with self.assertRaisesRegex(check.Refusal, "PRIVATE_ROOT_INSIDE_CHECKOUT"):
            check.verify_private(self.root, self.root, self.profile)

    def test_old_projection_refused_even_if_prior_actor_stage_claims_success(self):
        p = copy.deepcopy(self.profile)
        p["historical"]["sanitized_stdout_sha256"] = check.sha(self.actor)
        with patch.object(check, "verify_sources", return_value={}), patch.object(
                check, "verify_actor", return_value=self.actor):
            with self.assertRaisesRegex(check.Refusal, "OLD_PROJECTION_NOT_CURRENT"):
                check.verify_private(check.ROOT, self.root, p)

    def test_profile_is_pinned(self):
        self.write(check.PROFILE, b'{}')
        with self.assertRaisesRegex(check.Refusal, "FILE_DIGEST"):
            check.read_profile(self.root)


if __name__ == "__main__":
    unittest.main()
