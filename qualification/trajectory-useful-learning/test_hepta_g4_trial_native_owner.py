"""Actual checkpoint-owner requests with synthetic fact/score/meter fixtures.

The actual native daemon supplies CAS/durable history only. It does not authenticate
these synthetic Hepta facts or physical meters. No model adoption/payment occurs.
"""
import os
from dataclasses import asdict
from pathlib import Path
import unittest

import useful_learning_gate as gate
from checkpoint_owner import OwnerPolicy, TrialOwner
from checkpoint_transport import canonical, decode
from test_checkpoint_owner import DEFAULT_BINARY, NativeFixture
from test_hepta_g4_trial_bridge import Fixture, pin
import hepta_g4_trial_bridge as bridge
from hepta_g4_trial_record import Unavailable


class BridgeNativeOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = Path(os.environ.get("TRNM_CHECKPOINT_BIN", DEFAULT_BINARY)).resolve()
        if not cls.binary.is_file():
            raise RuntimeError("actual checkpoint binary required; native bridge checks cannot skip")

    def setUp(self):
        self.native = NativeFixture(self.binary)
        self.addCleanup(self.native.close)
        self.policy = OwnerPolicy(pin("actual-trial-owner"), 50000)
        self.owner = TrialOwner(self.policy, self.native.client, self.native.objects)
        self.head = None
        self.ordinal = 0
        self.perform("initialize", {})
        self.f = Fixture(self.policy.study_scope(1))
        self.perform("open_study", {"plan": decode(canonical(asdict(self.f.plan)))})

    def perform(self, operation, payload):
        self.ordinal += 1
        request = (pin([self.id(), self.ordinal]), self.head, operation, payload)
        reply = self.owner.apply(*request)
        self.head = reply["current_checkpoint"]
        return reply

    def test_bridge_requests_commit_with_real_cas_and_exact_retry_without_granting_authority(self):
        frozen = self.f.reserve()
        reserved = self.perform("reserve", frozen["reserve_payload"])
        self.perform("challenge", {
            "plan_digest": gate.digest(self.f.plan),
            "reservation_digest": reserved["result"]["pending_digest"],
            "groups": [asdict(group) for group in self.f.groups],
        })
        status = self.owner.status()
        with self.assertRaises(Unavailable):
            bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, status,
                                          self.f.observations, None)
        self.assertEqual(self.owner.status(), status, "missing measurements cannot finish/refund")
        finish = bridge.prepare_finish_payload(
            self.f.plan, frozen, self.f.current_raw, status, self.f.observations, self.f.measurements(frozen))
        request = (finish["request_id"], finish["expected_checkpoint"], "finish", finish["finish_payload"])
        committed = self.owner.apply(*request)
        self.assertTrue(committed["committed"])
        self.assertEqual(committed["result"]["decision"], "EligibleForOwnerReview")
        receipt = committed["result"]["gate_receipt"]
        self.assertEqual(receipt["installed_parent_root"], self.f.plan.parent_root)
        for field in ("execution_authenticated", "independence_authenticated", "reward_authorized",
                      "consensus_work_admitted", "production_activation"):
            self.assertIs(receipt[field], False)
        replay = self.owner.apply(*request)
        self.assertEqual(replay["event_root"], committed["event_root"])
        self.assertEqual(replay["operation_generation"], committed["operation_generation"])
        self.assertIsNone(self.owner.status()["state"]["current"]["gate_state"]["pending"])
        self.assertTrue(set(self.f.record["binding"]["required_training_roots"])
                        <= set(self.owner.status()["state"]["exposure_roots"]))

    def test_bridge_work_label_alias_cannot_rereserve_a_consumed_parameter_update(self):
        first = self.f.reserve("first-label")
        reserved = self.perform("reserve", first["reserve_payload"])
        self.perform("abort", {
            "plan_digest": gate.digest(self.f.plan),
            "pending_digest": reserved["result"]["pending_digest"],
            "reason": "execution_failed", "owner_evidence_root": pin("synthetic-execution-stop"),
        })
        before = self.owner.status()
        alias = self.f.reserve("renamed-work")
        self.assertNotEqual(first["reserve_payload"]["proposal"]["root_work_id"],
                            alias["reserve_payload"]["proposal"]["root_work_id"])
        with self.assertRaises(ValueError):
            self.perform("reserve", alias["reserve_payload"])
        self.assertEqual(self.owner.status(), before)
        self.assertTrue(set(first["reserve_payload"]["training_roots"]) <= set(before["state"]["exposure_roots"]))


if __name__ == "__main__":
    unittest.main()
