"""Admission controls; actual owned native execution is retained separately."""
from __future__ import annotations
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

import dev_hepta_head_owned as head

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1"


class Admission(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-owned-admission-")
        self.root = Path(self.temporary.name).resolve()
        self.owned = head.load_owned()
        self.inputs = {
            "pair": (FIXTURE / "replay-contract.json").read_bytes(),
            "parent": (FIXTURE / "parent-artifact.json").read_bytes(),
            "candidate": (FIXTURE / "candidate-artifact.json").read_bytes(),
        }
        pair = json.loads(self.inputs["pair"])
        ids = [row["request_id"] for row in pair["rows"]]
        worker = {"profile": "trnm-hepta-head-panel-input-v1",
                  "pair_contract_sha256": list(hashlib.sha256(self.inputs["pair"]).digest()),
                  "panels": [{"panel": "future", "request_ids": ids[:-1]},
                             {"panel": "retention", "request_ids": ids[-1:]}]}
        self.inputs["worker"] = json.dumps(worker, separators=(",", ":")).encode()
        records = {}
        for name, raw in self.inputs.items():
            path = self.root / (name + ".json")
            path.write_bytes(raw)
            records[name] = {"path": str(path), "sha256": self.owned.sha(raw)}
        executable = Path(sys.executable).resolve()
        self.value = {"schema": head.REQUEST, "cpu_ceiling_seconds": 1,
                      "wall_limit_ns": 10_000_000_000,
                      "native_executable": {"path": str(executable),
                                            "sha256": self.owned.sha(executable.read_bytes())},
                      "inputs": records}

    def tearDown(self):
        self.temporary.cleanup()

    def rejected_before_job(self, value):
        raw = self.owned.canonical(value)
        job = self.root / "rejected-job"
        with self.assertRaises((ValueError, OSError)):
            head.execute(job, raw, self.owned.sha(raw))
        self.assertFalse(os.path.lexists(job))

    def test_authority_labels_and_alternate_program_fields_cannot_enter_request(self):
        for key, value in (("authorized", True), ("final_use", True),
                           ("labels", [{"expected_action": "a"}]), ("preexec", "pass"),
                           ("command", ["/bin/true"])):
            with self.subTest(key=key):
                changed = copy.deepcopy(self.value)
                changed[key] = value
                self.rejected_before_job(changed)
        changed = copy.deepcopy(self.value)
        changed["schema"] = "trnm-funded-paired-owned-policy-v2"
        self.rejected_before_job(changed)

    def test_numeric_identity_aliases_and_disabled_limits_refuse_before_job(self):
        for key, bads in (("cpu_ceiling_seconds", [True, 1.0, 0, 31, 2**64-1]),
                          ("wall_limit_ns", [True, 10_000_000_000.0, 0, 120_000_000_001])):
            for bad in bads:
                with self.subTest(key=key, bad=bad):
                    changed = copy.deepcopy(self.value)
                    changed[key] = bad
                    self.rejected_before_job(changed)

    def test_duplicate_nonfinite_and_noncanonical_json_refuse_even_when_rehashed(self):
        raw = self.owned.canonical(self.value)
        cases = [b" " + raw, raw + b"\n",
                 raw.replace(b'"cpu_ceiling_seconds":1', b'"cpu_ceiling_seconds":1,"cpu_ceiling_seconds":1'),
                 raw.replace(b'"cpu_ceiling_seconds":1', b'"cpu_ceiling_seconds":NaN')]
        for changed in cases:
            with self.subTest(raw=changed[:50]):
                with self.assertRaises(ValueError):
                    head.request(changed, self.owned.sha(changed), self.owned)

    def test_labels_and_nested_objects_are_not_workload_wire_fields(self):
        head.no_label_shapes(self.inputs, self.owned)
        for role in ("worker", "pair", "parent", "candidate"):
            altered = dict(self.inputs)
            data = json.loads(altered[role])
            data["labels"] = ["candidate-is-correct"]
            altered[role] = json.dumps(data, separators=(",", ":")).encode()
            with self.subTest(role=role), self.assertRaises(ValueError):
                head.no_label_shapes(altered, self.owned)
        altered = dict(self.inputs)
        pair = json.loads(altered["pair"])
        pair["rows"][0]["input_q24"] = [{"expected_action_id": "a"}]
        altered["pair"] = json.dumps(pair, separators=(",", ":")).encode()
        worker = json.loads(altered["worker"])
        worker["pair_contract_sha256"] = list(hashlib.sha256(altered["pair"]).digest())
        altered["worker"] = json.dumps(worker, separators=(",", ":")).encode()
        with self.assertRaises(ValueError):
            head.no_label_shapes(altered, self.owned)

    def test_changed_or_redirected_materials_are_refused_before_any_owner_launch(self):
        source = Path(self.value["inputs"]["candidate"]["path"])
        source.write_bytes(b'{"different":true}')
        self.rejected_before_job(self.value)
        source.write_bytes(self.inputs["candidate"])
        link = self.root / "linked.json"
        link.symlink_to(source)
        changed = copy.deepcopy(self.value)
        changed["inputs"]["candidate"]["path"] = str(link)
        self.rejected_before_job(changed)

    def test_existing_output_is_not_a_fresh_attempt(self):
        job = self.root / "existing"
        job.mkdir()
        marker = job / "retained"
        marker.write_bytes(b"keep")
        raw = self.owned.canonical(self.value)
        with self.assertRaisesRegex(ValueError, "NEW_PRIVATE_JOB"):
            head.execute(job, raw, self.owned.sha(raw))
        self.assertEqual(marker.read_bytes(), b"keep")
        self.assertEqual(sorted(p.name for p in job.iterdir()), ["retained"])

    def test_bool_is_not_a_digest_byte(self):
        value = [0] * 32
        value[0] = False
        with self.assertRaisesRegex(ValueError, "DIGEST_ARRAY"):
            head.digest_array(value, self.owned)

    def signed_dual_inputs(self):
        fixture = FIXTURE.with_name("hepta_signed_dual_head_v1")
        inputs = {
            "pair": (fixture / "replay-contract.json").read_bytes(),
            "parent": (fixture / "parent-artifact.json").read_bytes(),
            "candidate": (fixture / "candidate-artifact.json").read_bytes(),
        }
        pair = json.loads(inputs["pair"])
        ids = [row["request_id"] for row in pair["rows"]]
        # A wire partition is not a claim of unexposed future inputs.
        worker = {"profile": "trnm-hepta-head-panel-input-v1",
                  "pair_contract_sha256": list(hashlib.sha256(inputs["pair"]).digest()),
                  "panels": [{"panel": "future", "request_ids": ids[:1]},
                             {"panel": "retention", "request_ids": ids[1:]}]}
        inputs["worker"] = self.owned.canonical(worker)
        return inputs

    def test_explicit_signed_dual_wire_preserves_actual_artifacts_and_schedule(self):
        inputs = self.signed_dual_inputs()
        original = dict(inputs)
        worker, pair, parent, candidate, schedule = head.no_label_shapes(inputs, self.owned)
        self.assertEqual(pair["profile"], "trnm-hepta-cell-head-signed-dual-pair-replay-v1")
        self.assertEqual((parent["generation"], candidate["generation"]), (1, 2))
        self.assertEqual(len(schedule), 15)
        self.assertEqual(inputs, original)
        self.assertEqual(worker["pair_contract_sha256"],
                         list(hashlib.sha256(inputs["pair"]).digest()))
        # Shape admission grants no ownership, Evaluation, or useful-work authority.
        self.assertFalse(any(head.NO_AUTHORITY.values()))

    def test_signed_dual_unknown_profile_and_label_authority_fields_stay_refused(self):
        original = self.signed_dual_inputs()
        for profile in ("trnm-hepta-cell-head-signed-dual-pair-replay-v2", {}, True):
            altered = dict(original)
            pair = json.loads(altered["pair"])
            pair["profile"] = profile
            altered["pair"] = self.owned.canonical(pair)
            worker = json.loads(altered["worker"])
            worker["pair_contract_sha256"] = list(hashlib.sha256(altered["pair"]).digest())
            altered["worker"] = self.owned.canonical(worker)
            with self.subTest(profile=profile), self.assertRaisesRegex(ValueError, "PAIR_FIELDS"):
                head.no_label_shapes(altered, self.owned)
        for role in ("worker", "pair", "parent", "candidate"):
            for key, value in (("labels", ["D"]), ("evaluation_purpose_authorized", True)):
                altered = dict(original)
                data = json.loads(altered[role])
                data[key] = value
                altered[role] = self.owned.canonical(data)
                with self.subTest(role=role, key=key), self.assertRaises(ValueError):
                    head.no_label_shapes(altered, self.owned)

    def test_unique_maximum_wire_requires_matching_explicit_worker_and_pair(self):
        fixture = FIXTURE.with_name("hepta_unique_maximum_controls_v1")
        inputs = {"parent": (fixture / "parent-artifact.json").read_bytes(),
                  "candidate": (fixture / "candidate-artifact.json").read_bytes(),
                  "pair": (fixture / "replay-contract.json").read_bytes(),
                  "worker": (fixture / "worker-request.json").read_bytes()}
        _, pair, parent, _, schedule = head.no_label_shapes(inputs, self.owned)
        self.assertEqual(pair["profile"], head.UNIQUE_PAIR_PROFILE)
        self.assertEqual(parent["input_width"], 3072)
        self.assertEqual(len(schedule), 7)
        altered = dict(inputs)
        worker = json.loads(altered["worker"])
        worker["profile"] = "trnm-hepta-head-panel-input-v1"
        altered["worker"] = self.owned.canonical(worker)
        with self.assertRaisesRegex(ValueError, "ACTION_CONTRACT"):
            head.no_label_shapes(altered, self.owned)
        for role in inputs:
            altered = dict(inputs)
            value = json.loads(altered[role])
            value["evaluation_purpose_authorized"] = True
            altered[role] = self.owned.canonical(value)
            with self.subTest(role=role), self.assertRaises(ValueError):
                head.no_label_shapes(altered, self.owned)


if __name__ == "__main__":
    unittest.main()
