"""Reserved cancel/close capacity over the unchanged real native checkpoint owner.

The fixtures use reduced object quotas and synthetic evaluation scores. They do
not exhaust a production disk, prove arbitrary finish capacity, or run models.
The original native binary is mandatory; there is no fake CAS or skipped gate.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest

import useful_learning_gate as gate
from checkpoint_owner import CommitUncertain, OwnerPolicy, PERMISSIONS, TrialOwner
from checkpoint_transport import (
    CompareFailed, ImmutableObjects, NativeCheckpointClient,
    canonical, decode, decode_checkpoint, identity,
)
import test_checkpoint_owner as owner_fixture
from test_checkpoint_owner import wire


class ReservedCompletionTests(unittest.TestCase):
    setUpClass = classmethod(owner_fixture.NativeOwnerTests.setUpClass.__func__)
    setUp = owner_fixture.NativeOwnerTests.setUp
    perform = owner_fixture.NativeOwnerTests.perform
    plan = owner_fixture.NativeOwnerTests.plan
    open_study = owner_fixture.NativeOwnerTests.open_study
    reserve = owner_fixture.NativeOwnerTests.reserve
    challenge = owner_fixture.NativeOwnerTests.challenge
    finish_payload = owner_fixture.NativeOwnerTests.finish_payload

    def inventory(self):
        return {p.name: p.read_bytes() for p in self.fixture.object_path.iterdir()}

    def recapture_owner(self, maximum_bytes, maximum_files):
        self.fixture.objects.close()
        self.fixture.objects = ImmutableObjects(
            self.fixture.object_path, maximum_bytes=maximum_bytes, maximum_files=maximum_files)
        self.owner = TrialOwner(self.policy, self.fixture.client, self.fixture.objects)

    def freeze_current_capacity(self):
        entries = self.inventory()
        self.recapture_owner(sum(map(len, entries.values())), max(3, len(entries) + 1))
        return entries

    def request(self, checkpoint, sequence, operation, payload):
        return dict(request_id=identity([self.id(), sequence]),
                    expected_checkpoint=None if checkpoint is None else checkpoint.head,
                    operation=operation, payload=payload)

    def project(self, operations):
        """Enumerate exact immutable bytes, never claiming these heads committed."""
        checkpoint, state = self.owner._load()
        requests, planned = [], []
        for offset, (operation, payload) in enumerate(operations, 1):
            request = self.request(checkpoint, self.sequence + offset, operation, payload)
            transition = self.owner._plan(checkpoint, state, request)
            requests.append(request)
            planned.append(transition)
            checkpoint = decode_checkpoint(transition.target_bytes, self.policy.owner_scope, self.policy.root)
            state = decode(transition.state_bytes)
            planned.extend(self.owner._completion_plans(checkpoint, state))
        entries = self.inventory()
        for transition in planned:
            for raw in transition.object_bytes:
                name = identity(decode(raw)) + ".json"
                if name in entries:
                    self.assertEqual(entries[name], raw)
                entries[name] = raw
        return requests, entries

    def choose_all_reserved(self):
        results = []
        while self.owner.status()["state"]["current"] is not None:
            head = self.owner.status()["checkpoint"]
            results.append(self.owner.complete_reserved(head))
        return results

    def test_exact_frozen_bytes_and_files_admit_then_cancel_close_without_allocation(self):
        plan = self.plan(max_trials=1)
        training = identity("capacity-known-training")
        reservation = dict(
            plan_digest=gate.digest(plan),
            proposal=wire(gate.Proposal(identity("capacity-candidate"), identity("capacity-update"),
                                        identity("capacity-work"))),
            training_roots=[training], calibration_roots=[])
        operations = [("open_study", {"plan": wire(plan)}), ("reserve", reservation)]
        requests, exact_entries = self.project(operations)
        self.recapture_owner(sum(map(len, exact_entries.values())), len(exact_entries) + 1)
        for (operation, payload), projected in zip(operations, requests):
            _, actual = self.perform(operation, payload)
            self.assertEqual(dict(zip(("request_id", "expected_checkpoint", "operation", "payload"), actual)),
                             projected)
        self.assertEqual(self.inventory(), exact_entries)
        with self.assertRaisesRegex(ValueError, "capacity exhausted"):
            self.fixture.objects.put({"new": "not-reserved"})
        before = self.owner.status()
        results = self.choose_all_reserved()
        self.assertEqual([r["result"]["decision"] for r in results], ["Aborted", "StudyClosed"])
        self.assertEqual(self.inventory(), exact_entries)
        state = self.owner.status()["state"]
        self.assertEqual(state["allocated_alpha_ppm"], before["state"]["allocated_alpha_ppm"])
        self.assertEqual(state["exposure_roots"], before["state"]["exposure_roots"])
        self.assertIn(training, state["exposure_roots"])
        self.assertEqual(len(state["requests"]), len(before["state"]["requests"]) + 2)
        for result in results:
            self.assertTrue(all(result["result"][key] is False for key in PERMISSIONS))

    def test_failed_challenge_keeps_old_head_and_orphan_then_old_route_closes(self):
        plan = self.open_study()
        reservation, _ = self.reserve(plan, training_roots=[identity("known-training")])
        before = self.owner.status()
        groups = [gate.Group(identity(["blocked", i]), identity(["blocked-source", i]), "new")
                  for i in range(128)]
        groups += [gate.Group(identity(["blocked-retention", i]),
                              identity(["blocked-retention-source", i]), "retention")
                   for i in range(128)]
        payload = dict(plan_digest=gate.digest(plan),
                       reservation_digest=reservation["result"]["pending_digest"],
                       groups=[wire(g) for g in groups])
        checkpoint, state = self.owner._load()
        request = self.request(checkpoint, self.sequence + 1, "challenge", payload)
        planned = self.owner._plan(checkpoint, state, request)
        old = self.inventory()
        first = planned.object_bytes[0]
        self.assertNotIn(identity(decode(first)) + ".json", old)
        self.recapture_owner(sum(map(len, old.values())) + len(first), len(old) + 8)
        with self.assertRaisesRegex(ValueError, "capacity exhausted"):
            self.perform("challenge", payload)
        self.assertEqual(self.owner.status(), before)
        orphaned = self.inventory()
        self.assertEqual(len(orphaned), len(old) + 1)
        self.assertEqual(orphaned[identity(decode(first)) + ".json"], first)
        self.assertEqual([r["result"]["decision"] for r in self.choose_all_reserved()],
                         ["Aborted", "StudyClosed"])
        self.assertEqual(self.inventory(), orphaned)
        self.assertEqual(self.owner.status()["state"]["exposure_roots"], before["state"]["exposure_roots"])

    def test_arbitrary_finish_is_not_reserved_but_cancel_close_still_is(self):
        plan = self.open_study()
        reservation, _ = self.reserve(plan)
        challenged, _, groups = self.challenge(plan, reservation)
        before = self.owner.status()
        frozen = self.freeze_current_capacity()
        with self.assertRaisesRegex(ValueError, "capacity exhausted"):
            self.perform("finish", self.finish_payload(plan, challenged, groups))
        self.assertEqual(self.owner.status(), before)
        self.assertEqual(self.inventory(), frozen)
        self.choose_all_reserved()
        self.assertEqual(self.inventory(), frozen)
        state = self.owner.status()["state"]
        self.assertEqual(state["exposure_roots"], before["state"]["exposure_roots"])
        self.assertEqual(state["allocated_alpha_ppm"], plan.total_alpha_ppm)

    def test_successful_finish_materializes_close_before_its_commit(self):
        plan = self.open_study()
        reservation, _ = self.reserve(plan)
        challenged, _, groups = self.challenge(plan, reservation)
        result, _ = self.perform("finish", self.finish_payload(plan, challenged, groups))
        self.assertEqual(result["result"]["decision"], "EligibleForOwnerReview")
        frozen = self.freeze_current_capacity()
        requests = self.owner.reserved_completion(self.owner.status()["checkpoint"])
        self.assertEqual([r["operation"] for r in requests], ["close_study"])
        self.assertEqual(self.choose_all_reserved()[0]["result"]["decision"], "StudyClosed")
        self.assertEqual(self.inventory(), frozen)

    def test_cold_native_reopen_retains_reserved_path_at_the_same_full_quota(self):
        plan = self.open_study()
        reservation, _ = self.reserve(plan)
        self.challenge(plan, reservation)
        before = self.owner.status()
        pin = self.fixture.export("completion-pin.bin")
        self.fixture.stop()
        self.fixture.start(pin)
        frozen = self.freeze_current_capacity()
        self.assertEqual(self.owner.status(), before)
        self.choose_all_reserved()
        self.assertEqual(self.inventory(), frozen)
        self.assertEqual(self.owner.status()["state"]["exposure_roots"], before["state"]["exposure_roots"])

    def test_missing_reserved_bytes_refuse_before_native_cas_without_repair(self):
        plan = self.open_study()
        self.reserve(plan)
        before = self.owner.status()
        checkpoint, state = self.owner._load()
        planned = self.owner._completion_plans(checkpoint, state)[0]
        missing = self.fixture.object_path / (identity(decode(planned.state_bytes)) + ".json")
        # Isolated fault injection in a future, uncommitted fixture object.
        missing.unlink()
        damaged = self.inventory()
        with self.assertRaises(FileNotFoundError):
            self.owner.complete_reserved(before["checkpoint"])
        self.assertEqual(self.owner.status(), before)
        self.assertEqual(self.inventory(), damaged)

    def test_legacy_head_without_materialized_path_is_not_retroactively_admitted(self):
        # Commit valid original-format bytes directly through the actual native
        # CAS, intentionally omitting the new admission's future write set.
        checkpoint, state = self.owner._load()
        plan = self.plan()
        request = self.request(checkpoint, self.sequence + 1, "open_study", {"plan": wire(plan)})
        unprotected = self.owner._plan(checkpoint, state, request)
        self.owner._materialize_plan(unprotected)
        self.fixture.client.compare_and_advance(checkpoint.raw, unprotected.target_bytes)
        before = self.owner.status()
        objects = self.inventory()
        with self.assertRaises(FileNotFoundError):
            self.owner.reserved_completion(before["checkpoint"])
        self.assertEqual(self.owner.status(), before)
        self.assertEqual(self.inventory(), objects)
        # Original exact-request historical readback still has its old meaning.
        self.assertTrue(self.owner.apply(**request)["committed"])
        self.assertEqual(self.inventory(), objects)

    def test_reserved_exact_request_resolves_lost_ack_and_replays_after_closure(self):
        plan = self.open_study()
        self.reserve(plan)
        frozen = self.freeze_current_capacity()
        original = self.owner.reserved_completion(self.owner.status()["checkpoint"])[0]
        client = self.fixture.client

        class LostReadback:
            def __init__(self):
                self.committed = False

            def load(self, scope):
                if self.committed:
                    raise OSError("fixture readback lost after actual commit")
                return client.load(scope)

            def compare_and_advance(self, expected, target):
                client.compare_and_advance(expected, target)
                self.committed = True
                raise OSError("fixture ACK lost after actual commit")

        uncertain = TrialOwner(self.policy, LostReadback(), self.fixture.objects)
        with self.assertRaises(CommitUncertain):
            uncertain.apply(**original)
        committed = self.owner.apply(**original)
        self.assertEqual(committed["result"]["decision"], "Aborted")
        request_count = len(self.owner.status()["state"]["requests"])
        self.choose_all_reserved()
        replay = self.owner.apply(**original)
        self.assertEqual(replay["event_root"], committed["event_root"])
        self.assertEqual(replay["result"], committed["result"])
        self.assertEqual(len(self.owner.status()["state"]["requests"]), request_count + 1)
        self.assertEqual(self.inventory(), frozen)

    def test_two_real_cas_writers_preserve_the_winner_route_and_all_loser_objects(self):
        plan = self.open_study()
        current = self.owner.status()["checkpoint"]
        rendezvous = threading.Barrier(2)
        client = self.fixture.client

        class ConcurrentClient:
            def load(self, scope):
                return client.load(scope)

            def compare_and_advance(self, expected, target):
                rendezvous.wait(timeout=5)
                return client.compare_and_advance(expected, target)

        def attempt(label):
            candidate = TrialOwner(self.policy, ConcurrentClient(), self.fixture.objects)
            payload = dict(
                plan_digest=gate.digest(plan),
                proposal=wire(gate.Proposal(identity([label, "candidate"]), identity([label, "update"]),
                                            identity([label, "work"]))),
                training_roots=[identity([label, "training"])], calibration_roots=[])
            try:
                return candidate.apply(identity([self.id(), label]), current, "reserve", payload)
            except CompareFailed:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt, ("left", "right")))
        self.assertEqual(sum(result is not None for result in outcomes), 1)
        committed = self.owner.status()
        self.assertEqual(committed["state"]["current"]["gate_state"]["next_trial"], 2)
        objects = self.freeze_current_capacity()
        requests = self.owner.reserved_completion(committed["checkpoint"])
        self.assertEqual([r["operation"] for r in requests], ["abort", "close_study"])
        self.choose_all_reserved()
        self.assertEqual(self.inventory(), objects)
        self.assertEqual(self.owner.status()["state"]["exposure_roots"], committed["state"]["exposure_roots"])

    def child_interrupt(self, mode):
        plan = self.open_study()
        before = self.owner.status()
        checkpoint, _ = self.owner._load()
        request = self.request(checkpoint, self.sequence + 1, "reserve", dict(
            plan_digest=gate.digest(plan),
            proposal=wire(gate.Proposal(identity([mode, "candidate"]), identity([mode, "update"]),
                                        identity([mode, "work"]))),
            training_roots=[identity([mode, "training"])], calibration_roots=[]))
        script = r"""
import json, os, sys
import checkpoint_transport as transport
from checkpoint_owner import OwnerPolicy, TrialOwner
config = json.loads(sys.stdin.read())
native = transport.NativeCheckpointClient(config["socket"], 2)
class InterruptingClient:
    def load(self, scope):
        return native.load(scope)
    def compare_and_advance(self, expected, target):
        if config["mode"] == "before-cas":
            os._exit(71)
        native.compare_and_advance(expected, target)
        os._exit(72)
objects = transport.ImmutableObjects(config["objects"])
if config["mode"] == "after-link":
    original_link = transport.os.link
    def after_link(*args, **kwargs):
        original_link(*args, **kwargs)
        os._exit(74)
    transport.os.link = after_link
client = native if config["mode"] == "after-link" else InterruptingClient()
owner = TrialOwner(OwnerPolicy(**config["policy"]), client, objects)
owner.apply(**config["request"])
raise RuntimeError("fixture interruption did not occur")
"""
        config = dict(mode=mode, socket=str(self.fixture.socket),
                      objects=str(self.fixture.object_path), policy=asdict(self.policy), request=request)
        run = subprocess.run([sys.executable, "-B", "-c", script], input=json.dumps(config),
                             text=True, capture_output=True, timeout=10,
                             cwd=Path(__file__).resolve().parent)
        self.assertEqual(run.returncode, {"before-cas": 71, "after-cas": 72, "after-link": 74}[mode],
                         msg=run.stdout + run.stderr)
        after = self.owner.status()
        if mode == "after-cas":
            self.assertNotEqual(after["checkpoint"], before["checkpoint"])
            self.assertIsNotNone(after["state"]["current"]["gate_state"]["pending"])
        else:
            self.assertEqual(after, before)
        return before, after

    def test_process_death_before_primary_cas_keeps_old_reserved_close(self):
        self.child_interrupt("before-cas")
        frozen = self.freeze_current_capacity()
        self.assertEqual([r["result"]["decision"] for r in self.choose_all_reserved()], ["StudyClosed"])
        self.assertEqual(self.inventory(), frozen)

    def test_process_death_after_primary_cas_keeps_new_reserved_abort_close(self):
        _, committed = self.child_interrupt("after-cas")
        frozen = self.freeze_current_capacity()
        self.assertEqual([r["result"]["decision"] for r in self.choose_all_reserved()], ["Aborted", "StudyClosed"])
        self.assertEqual(self.inventory(), frozen)
        self.assertEqual(self.owner.status()["state"]["exposure_roots"], committed["state"]["exposure_roots"])

    def test_real_temporary_hardlink_orphan_never_consumes_old_completion_route(self):
        self.child_interrupt("after-link")
        pending = list(self.fixture.object_path.glob(".pending-*"))
        self.assertEqual(len(pending), 1)
        temporary = pending[0].stat()
        self.assertEqual(temporary.st_nlink, 2)
        self.assertTrue(any(p.name.endswith(".json") and p.stat().st_ino == temporary.st_ino
                            for p in self.fixture.object_path.iterdir()))
        frozen = self.freeze_current_capacity()
        self.assertEqual([r["result"]["decision"] for r in self.choose_all_reserved()], ["StudyClosed"])
        self.assertEqual(self.inventory(), frozen)
        self.assertTrue(pending[0].exists())


if __name__ == "__main__":
    unittest.main()
