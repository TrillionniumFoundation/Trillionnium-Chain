"""Real native-daemon qualification controls. Synthetic scores are not model efficacy.

Set TRNM_CHECKPOINT_BIN to the original built checkpoint binary. Missing native
execution is a failure, never a fake backend or a silently skipped control.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

import useful_learning_gate as gate
from checkpoint_owner import CommitUncertain, OwnerPolicy, PERMISSIONS, TrialOwner
from checkpoint_transport import (
    CompareFailed, ImmutableObjects, NativeCheckpointClient, ZERO, canonical, decode, identity,
)
from test_checkpoint_transport import original_v1_transport


HERE = Path(__file__).resolve().parent
DEFAULT_BINARY = HERE.parents[1] / "trillionnium/target/debug/trnm-external-node-checkpoint-v2"


def wire(value):
    return decode(canonical(asdict(value)))


class NativeFixture:
    def __init__(self, binary):
        self.binary = str(binary)
        self.temporary = tempfile.TemporaryDirectory(prefix="tul-cas-", dir="/tmp")
        self.directory = Path(self.temporary.name)
        self.authority = self.directory / "authority"
        self.authority.mkdir(mode=0o700)
        self.object_path = self.directory / "objects"
        self.object_path.mkdir(mode=0o700)
        self.custody = self.directory / "custody"
        self.custody.mkdir(mode=0o700)
        self.socket = self.authority / "cas.sock"
        self.log = self.authority / "journal"
        self.stderr = self.directory / "daemon.stderr"
        self.client = NativeCheckpointClient(self.socket, 2)
        self.process = None
        self.objects = None
        try:
            self.start()
            self.objects = ImmutableObjects(self.object_path)
        except BaseException:
            self.close()
            raise

    def start(self, pin=None):
        args = [self.binary, "register-new" if pin is None else "reopen", str(self.socket), str(self.log)]
        if pin is not None:
            args.append(str(pin))
        with self.stderr.open("ab") as output:
            self.process = subprocess.Popen(args, stdout=output, stderr=output)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError(self.stderr.read_text()[-4000:])
            try:
                self.client.load(identity("readiness-scope"))
                return
            except (OSError, RuntimeError):
                time.sleep(0.01)
        raise RuntimeError("native checkpoint startup deadline")

    def export(self, name):
        path = self.custody / name
        subprocess.run([self.binary, "journal-checkpoint", str(self.socket), str(path)],
                       check=True, capture_output=True, timeout=5)
        return path

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=5)

    def close(self):
        self.stop()
        if self.objects is not None:
            self.objects.close()
        self.temporary.cleanup()


class NativeOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = Path(os.environ.get("TRNM_CHECKPOINT_BIN", DEFAULT_BINARY)).resolve()
        if not cls.binary.is_file():
            raise RuntimeError("build trnm-checkpoint-store and set TRNM_CHECKPOINT_BIN; native controls cannot skip")

    def setUp(self):
        self.fixture = NativeFixture(self.binary)
        self.addCleanup(self.fixture.close)
        self.policy = OwnerPolicy(identity("externally-pinned-owner"), 50_000)
        self.owner = TrialOwner(self.policy, self.fixture.client, self.fixture.objects)
        self.head = None
        self.sequence = 0
        self.perform("initialize", {})

    def perform(self, operation, payload, owner=None):
        self.sequence += 1
        request = (identity([self.id(), self.sequence]), self.head, operation, payload)
        result = (owner or self.owner).apply(*request)
        self.head = result["current_checkpoint"]
        return result, request

    def plan(self, ordinal=1, alpha=30_000, max_trials=8, parent=None):
        parent = parent or identity("complete-parent")
        return gate.Plan(self.policy.study_scope(ordinal), identity("family"), identity("semantics"), parent,
                         (parent, identity("strong-control")),
                         (gate.Stratum("new", 10_000), gate.Stratum("retention", -250_000)),
                         alpha, 32, max_trials, tuple((name, 1000) for name in gate.COST_FIELDS))

    def open_study(self, **kwargs):
        plan = self.plan(**kwargs)
        self.perform("open_study", {"plan": wire(plan)})
        return plan

    def reserve(self, plan, label="first", owner=None, training_roots=(), calibration_roots=()):
        return self.perform("reserve", {
            "plan_digest": gate.digest(plan),
            "proposal": wire(gate.Proposal(identity(label + "/full-release"), identity(label + "/update"),
                                             identity(label + "/root-work"))),
            "training_roots": list(training_roots), "calibration_roots": list(calibration_roots),
        }, owner)

    def challenge(self, plan, reservation, label="first"):
        groups = [gate.Group(identity([label, s, i, "group"]), identity([label, s, i, "source"]), s)
                  for s in ("new", "retention") for i in range(128)]
        result, request = self.perform("challenge", {
            "plan_digest": gate.digest(plan), "reservation_digest": reservation["result"]["pending_digest"],
            "groups": [wire(group) for group in groups],
        })
        return result, request, groups

    def finish_payload(self, plan, challenge, groups, high_cost=False):
        costs = {name: 100 for name in gate.COST_FIELDS}
        if high_cost:
            costs["resident_bytes"] = 1001
        return {
            "plan_digest": gate.digest(plan), "challenge_digest": challenge["result"]["pending_digest"],
            "observations": [wire(gate.Observation(group.group_root, 200_000, (800_000, 750_000))) for group in groups],
            "costs": costs,
        }

    def abort(self, plan, pending):
        return self.perform("abort", {"plan_digest": gate.digest(plan),
                                      "pending_digest": pending["result"]["pending_digest"],
                                      "reason": "execution_failed", "owner_evidence_root": identity("failure-evidence")})

    def test_native_candidate_challenge_finish_and_cost_no_update_round_trip(self):
        plan = self.open_study()
        for label, high_cost, expected in (("first", False, "EligibleForOwnerReview"), ("second", True, "NoUpdate")):
            reservation, _ = self.reserve(plan, label)
            challenge, _, groups = self.challenge(plan, reservation, label)
            done, request = self.perform("finish", self.finish_payload(plan, challenge, groups, high_cost))
            self.assertEqual(done["result"]["decision"], expected)
            receipt = done["result"]["gate_receipt"]
            self.assertEqual(receipt["proposal"]["candidate_root"], identity(label + "/full-release"))
            self.assertEqual(receipt["installed_parent_root"], plan.parent_root)
            self.assertTrue(all(done["result"][name] is False for name in PERMISSIONS))
            status = self.owner.status()
            self.assertEqual(status["state"]["current"]["gate_state"]["terminal_digests"][-1], gate.digest(receipt))
            self.assertEqual(self.owner.apply(*request), done)
        self.assertEqual(self.owner.status()["state"]["current"]["gate_state"]["next_trial"], 3)

    def test_incomplete_execution_and_mismatched_bindings_never_release_pending_trial(self):
        plan = self.open_study(max_trials=1)
        reservation, _ = self.reserve(plan)
        challenge, _, groups = self.challenge(plan, reservation)
        before = self.owner.status()
        invalid = self.finish_payload(plan, challenge, groups)
        invalid["observations"].pop()
        for payload in (invalid, dict(self.finish_payload(plan, challenge, groups), challenge_digest=identity("other-candidate")),
                        dict(self.finish_payload(plan, challenge, groups), plan_digest=identity("other-plan"))):
            with self.assertRaises(ValueError):
                self.perform("finish", payload)
            self.assertEqual(self.owner.status(), before)
        with self.assertRaisesRegex(ValueError, "pending trial"):
            self.perform("close_study", {"plan_digest": gate.digest(plan), "reason_evidence_root": identity("close")})
        aborted, _ = self.abort(plan, challenge)
        receipt = aborted["result"]["gate_receipt"]
        self.assertEqual(receipt["decision"], "Aborted")
        self.assertEqual(self.owner.status()["state"]["exposure_roots"], before["state"]["exposure_roots"])
        with self.assertRaisesRegex(ValueError, "budget exhausted"):
            self.reserve(plan, "retry-with-new-alias")

    def test_lifetime_budget_and_exposure_survive_changed_parent_and_plan(self):
        first = self.open_study()
        reservation, _ = self.reserve(first)
        challenge, _, groups = self.challenge(first, reservation)
        self.abort(first, challenge)
        self.perform("close_study", {"plan_digest": gate.digest(first), "reason_evidence_root": identity("first-close")})
        pin = self.fixture.export("lifetime-pin.bin")
        self.fixture.stop()
        self.fixture.start(pin)
        second = self.open_study(ordinal=2, alpha=20_000, parent=identity("next-parent"))
        self.assertEqual(self.owner.status()["state"]["allocated_alpha_ppm"], 50_000)
        reserved, _ = self.reserve(second, "second")
        with self.assertRaisesRegex(ValueError, "nonfresh"):
            self.perform("challenge", {"plan_digest": gate.digest(second),
                                       "reservation_digest": reserved["result"]["pending_digest"],
                                       "groups": [wire(group) for group in groups]})
        self.abort(second, reserved)
        self.perform("close_study", {"plan_digest": gate.digest(second), "reason_evidence_root": identity("second-close")})
        before = self.owner.status()
        with self.assertRaisesRegex(ValueError, "lifetime alpha exhausted"):
            self.open_study(ordinal=3, alpha=1)
        self.assertEqual(self.owner.status(), before)
        with self.assertRaises(CompareFailed):
            self.owner.apply(identity("new-initialize"), None, "initialize", {})

    def test_training_and_calibration_survive_abort_cold_recovery_and_changed_study(self):
        first = self.open_study()
        training, calibration = identity("old-training"), identity("old-calibration")
        reserved, _ = self.reserve(first, training_roots=(training,), calibration_roots=(calibration,))
        self.assertEqual(self.owner.status()["state"]["exposure_roots"], sorted((training, calibration)))
        self.abort(first, reserved)
        self.perform("close_study", {"plan_digest": gate.digest(first), "reason_evidence_root": identity("first-close")})
        pin = self.fixture.export("training-exposure-pin.bin")
        before_reopen = self.owner.status()
        self.fixture.stop()
        self.fixture.start(pin)
        self.assertEqual(self.owner.status(), before_reopen)
        second = self.open_study(ordinal=2, alpha=20_000, parent=identity("next-parent"))
        reserved, _ = self.reserve(second, "second")
        groups = [gate.Group(identity([s, i, "new-group"]), identity([s, i, "new-source"]), s)
                  for s in ("new", "retention") for i in range(128)]
        before = self.owner.status()
        for known in (training, calibration):
            for field in ("group_root", "exposure_root"):
                with self.subTest(known=known, field=field):
                    changed = [replace(groups[0], **{field: known})] + groups[1:]
                    with self.assertRaisesRegex(ValueError, "nonfresh"):
                        self.perform("challenge", {
                            "plan_digest": gate.digest(second),
                            "reservation_digest": reserved["result"]["pending_digest"],
                            "groups": [wire(group) for group in changed],
                        })
                    self.assertEqual(self.owner.status(), before)
        self.assertEqual(before["state"]["allocated_alpha_ppm"], 50_000)
        self.assertEqual(before["state"]["study_count"], 2)
        self.challenge(second, reserved, "actually-fresh")

    def test_existing_v1_checkpoint_refuses_v2_initialize_without_any_mutation(self):
        legacy = original_v1_transport()
        scope = legacy["identity"]("same-owner-scope-through-upgrade")
        policy = OwnerPolicy(scope, 50_000)
        policy_root = legacy["identity"](asdict(policy))
        raw = legacy["checkpoint_bytes"](
            scope, policy_root, 0, ZERO, legacy["identity"]("v1-state"), legacy["identity"]("v1-event"),
        )
        self.fixture.client.compare_and_advance(None, raw)
        before_objects = {p.name: p.read_bytes() for p in self.fixture.object_path.iterdir()}
        before_journal = self.fixture.log.read_bytes()
        candidate = TrialOwner(policy, self.fixture.client, self.fixture.objects)
        with self.assertRaisesRegex(ValueError, "checkpoint profile or integrity differs"):
            candidate.status()
        with self.assertRaisesRegex(ValueError, "checkpoint profile or integrity differs"):
            candidate.apply(identity("cannot-reset-old-owner"), None, "initialize", {})
        self.assertEqual(self.fixture.client.load(scope), raw)
        self.assertEqual(self.fixture.log.read_bytes(), before_journal)
        self.assertEqual({p.name: p.read_bytes() for p in self.fixture.object_path.iterdir()}, before_objects)

    def test_exact_request_replay_after_later_commits_and_changed_request_refusal(self):
        plan = self.plan(max_trials=1)
        opened, request = self.perform("open_study", {"plan": wire(plan)})
        reservation, _ = self.reserve(plan)
        replay = self.owner.apply(*request)
        self.assertEqual(replay["event_root"], opened["event_root"])
        self.assertEqual(replay["operation_generation"], opened["operation_generation"])
        self.assertEqual(replay["current_checkpoint"], reservation["current_checkpoint"])
        changed = json.loads(json.dumps(request[3]))
        changed["plan"]["max_trials"] = True
        with self.assertRaisesRegex(ValueError, "request identifier reused"):
            self.owner.apply(request[0], request[1], request[2], changed)
        wrong_policy = TrialOwner(replace(self.policy, lifetime_alpha_ppm=50_001), self.fixture.client, self.fixture.objects)
        with self.assertRaisesRegex(ValueError, "profile"):
            wrong_policy.status()

    def test_two_concurrent_writers_have_exactly_one_reservation(self):
        plan = self.open_study()
        barrier = threading.Barrier(2)
        backend = self.fixture.client

        class ConcurrentClient:
            load = staticmethod(backend.load)

            @staticmethod
            def compare_and_advance(expected, target):
                barrier.wait(timeout=5)
                backend.compare_and_advance(expected, target)

        expected = self.head

        def attempt(label):
            owner = TrialOwner(self.policy, ConcurrentClient(), self.fixture.objects)
            payload = {"plan_digest": gate.digest(plan),
                       "proposal": wire(gate.Proposal(identity(label), identity(label + "/update"), identity(label + "/work"))),
                       "training_roots": [], "calibration_roots": []}
            try:
                return owner.apply(identity(label + "/request"), expected, "reserve", payload)
            except CompareFailed:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(attempt, ("a", "b")))
        self.assertEqual(sum(result == "conflict" for result in results), 1)
        self.assertEqual(sum(type(result) is dict and result["committed"] for result in results), 1)
        state = self.owner.status()["state"]["current"]["gate_state"]
        self.assertEqual((state["next_trial"], len(state["candidate_roots"])), (2, 1))

    def test_lost_ack_and_unavailable_readback_resolve_only_exact_committed_request(self):
        plan = self.open_study()
        backend = self.fixture.client

        class LostAck:
            load = staticmethod(backend.load)

            @staticmethod
            def compare_and_advance(expected, target):
                backend.compare_and_advance(expected, target)
                raise TimeoutError("response lost after native commit")

        reservation, _ = self.reserve(plan, owner=TrialOwner(self.policy, LostAck(), self.fixture.objects))
        self.assertEqual(reservation["result"]["decision"], "CandidateReserved")
        self.abort(plan, reservation)

        class LostReadback:
            fail = False

            def load(self, scope):
                if self.fail:
                    self.fail = False
                    raise TimeoutError("readback unavailable")
                return backend.load(scope)

            def compare_and_advance(self, expected, target):
                backend.compare_and_advance(expected, target)
                self.fail = True

        payload = {"plan_digest": gate.digest(plan),
                   "proposal": wire(gate.Proposal(identity("next-candidate"), identity("next-update"), identity("next-work"))),
                   "training_roots": [], "calibration_roots": []}
        request = (identity("uncertain-request"), self.head, "reserve", payload)
        with self.assertRaises(CommitUncertain):
            TrialOwner(self.policy, LostReadback(), self.fixture.objects).apply(*request)
        after = self.owner.status()
        replay = self.owner.apply(*request)
        self.assertTrue(replay["committed"])
        self.assertEqual(self.owner.status(), after)
        self.assertEqual(after["state"]["current"]["gate_state"]["next_trial"], 3)

    def test_native_cold_reopen_preserves_trial_and_refuses_stale_external_pin(self):
        plan = self.open_study()
        old_pin = self.fixture.export("old.bin")
        reservation, _ = self.reserve(plan)
        challenge, _, _ = self.challenge(plan, reservation)
        before = self.owner.status()
        fresh_pin = self.fixture.export("fresh.bin")
        self.fixture.stop()
        stale = subprocess.run([str(self.binary), "reopen", str(self.fixture.socket), str(self.fixture.log), str(old_pin)],
                               capture_output=True, timeout=5)
        self.assertNotEqual(stale.returncode, 0)
        self.assertIn(b"checkpoint", stale.stderr)
        self.fixture.start(fresh_pin)
        reopened = TrialOwner(self.policy, self.fixture.client, self.fixture.objects)
        self.assertEqual(reopened.status(), before)
        self.abort(plan, challenge)
        self.assertEqual(self.owner.status()["state"]["current"]["gate_state"]["next_trial"], 2)

    def test_process_death_before_and_after_native_cas_never_refunds_a_committed_trial(self):
        plan = self.open_study()
        child = '''
import json, os, sys
from checkpoint_owner import OwnerPolicy, TrialOwner
from checkpoint_transport import ImmutableObjects, NativeCheckpointClient
value = json.load(sys.stdin)
backend = NativeCheckpointClient(value["socket"])
class CrashClient:
    load = staticmethod(backend.load)
    @staticmethod
    def compare_and_advance(expected, target):
        if value["phase"] == "before": os._exit(71)
        backend.compare_and_advance(expected, target)
        os._exit(72)
objects = ImmutableObjects(value["objects"])
TrialOwner(OwnerPolicy(**value["policy"]), CrashClient(), objects).apply(*value["request"])
'''
        for phase, code in (("before", 71), ("after", 72)):
            training, calibration = identity(phase + "/training"), identity(phase + "/calibration")
            request = (identity(phase + "/request"), self.head, "reserve", {
                "plan_digest": gate.digest(plan),
                "proposal": wire(gate.Proposal(identity(phase + "/candidate"), identity(phase + "/update"), identity(phase + "/work"))),
                "training_roots": [training], "calibration_roots": [calibration],
            })
            before = self.owner.status()
            arguments = dict(socket=str(self.fixture.socket), objects=str(self.fixture.object_path),
                             policy=asdict(self.policy), phase=phase, request=request)
            process = subprocess.run([sys.executable, "-B", "-c", child], input=json.dumps(arguments), text=True,
                                     cwd=HERE, capture_output=True, timeout=10)
            self.assertEqual(process.returncode, code, process.stderr)
            observed = self.owner.status()
            if phase == "before":
                self.assertEqual(observed, before)
            else:
                self.assertNotEqual(observed["checkpoint"], before["checkpoint"])
            replay = self.owner.apply(*request)
            self.head = replay["current_checkpoint"]
            self.assertEqual(self.owner.status()["state"]["current"]["gate_state"]["next_trial"],
                             before["state"]["current"]["gate_state"]["next_trial"] + 1)
            self.assertTrue({training, calibration}.issubset(self.owner.status()["state"]["exposure_roots"]))
            self.abort(plan, replay)
            self.assertTrue({training, calibration}.issubset(self.owner.status()["state"]["exposure_roots"]))

    def test_operation_capacity_holds_and_missing_evidence_never_resets_owner(self):
        policy = replace(self.policy, owner_scope=identity("one-operation-scope"), maximum_operations=1)
        bounded = TrialOwner(policy, self.fixture.client, self.fixture.objects)
        initial = bounded.apply(identity("bounded-init"), None, "initialize", {})
        with self.assertRaisesRegex(ValueError, "capacity exhausted"):
            bounded.apply(identity("bounded-open"), initial["current_checkpoint"], "open_study", {})
        raw = self.fixture.client.load(policy.owner_scope)
        state_root = raw[424:456].hex()
        (self.fixture.object_path / (state_root + ".json")).unlink()
        with self.assertRaises(FileNotFoundError):
            bounded.status()
        with self.assertRaises(FileNotFoundError):
            bounded.apply(identity("cannot-reset"), None, "initialize", {})

    def test_operation_capacity_reserves_a_terminal_transition_and_study_close(self):
        self.policy = replace(self.policy, owner_scope=identity("six-operation-scope"), maximum_operations=6)
        self.owner = TrialOwner(self.policy, self.fixture.client, self.fixture.objects)
        self.head = None
        self.perform("initialize", {})
        plan = self.open_study()
        reservation, _ = self.reserve(plan)
        challenge, _, groups = self.challenge(plan, reservation)
        self.perform("finish", self.finish_payload(plan, challenge, groups))
        with self.assertRaisesRegex(ValueError, "capacity reserved"):
            self.reserve(plan, "would-strand-pending")
        self.perform("close_study", {"plan_digest": gate.digest(plan), "reason_evidence_root": identity("capacity-close")})
        state = self.owner.status()["state"]
        self.assertIsNone(state["current"])
        self.assertEqual((len(state["requests"]), state["allocated_alpha_ppm"]), (6, 30_000))

    def test_materialization_failure_never_advances_native_head_or_returns_disclosure_result(self):
        plan = self.open_study()
        backend = self.fixture.objects

        class FailedMaterialization:
            get = staticmethod(backend.get)
            revalidate = staticmethod(backend.revalidate)
            writes = 0

            def put(self, value):
                self.writes += 1
                if self.writes == 2:
                    raise OSError("injected state materialization failure before CAS")
                return backend.put(value)

        payload = {"plan_digest": gate.digest(plan),
                   "proposal": wire(gate.Proposal(identity("material-candidate"), identity("material-update"), identity("material-work"))),
                   "training_roots": [], "calibration_roots": []}
        request = (identity("material-request"), self.head, "reserve", payload)
        before = self.owner.status()
        with self.assertRaisesRegex(OSError, "before CAS"):
            TrialOwner(self.policy, self.fixture.client, FailedMaterialization()).apply(*request)
        self.assertEqual(self.owner.status(), before)
        recovered = self.owner.apply(*request)
        self.assertEqual(recovered["result"]["decision"], "CandidateReserved")


if __name__ == "__main__":
    unittest.main()
