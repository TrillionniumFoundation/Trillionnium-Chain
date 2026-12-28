"""Physical-history controls; synthetic scores are not learning efficacy.

Local tests exercise planned immutable bytes without a native head. The separate
native class requires the original checkpoint executable, with no fake or skip.
"""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

import checkpoint_history_codec as codec
from checkpoint_history_objects import SharedHistoryMaterializerV1, SharedHistoryObjectsV1
from checkpoint_owner import CommitUncertain, OwnerPolicy, PERMISSIONS, TrialOwner
from checkpoint_transport import CompareFailed, ImmutableObjects, canonical, decode, decode_checkpoint, identity
import useful_learning_gate as gate
import test_checkpoint_owner as baseline


def directory_bytes(path):
    return {p.name: p.read_bytes() for p in path.iterdir()}


def rewrite_private(path, value):
    path.write_bytes(canonical(value))
    path.chmod(0o600)


class PlannedHistory:
    """Pure original plans plus real files, without an installed/current claim."""

    def __init__(self, objects):
        self.objects = objects
        self.policy = OwnerPolicy(identity("local-physical-codec-scope"), 50_000, maximum_operations=128)
        self.strategy = SharedHistoryMaterializerV1(objects)
        self.owner = TrialOwner(self.policy, None, objects, materializer=self.strategy)
        self.checkpoint, self.state = None, None
        self.plans = []
        self.apply_plan("initialize", {})
        parent = identity("local-parent")
        self.plan = gate.Plan(
            self.policy.study_scope(1), identity("local-family"), identity("local-semantics"),
            parent, (parent, identity("local-control")),
            (gate.Stratum("new", 0), gate.Stratum("retention", -100_000)),
            30_000, 2, 24, tuple((name, 1000) for name in gate.COST_FIELDS),
        )
        self.apply_plan("open_study", {"plan": baseline.wire(self.plan)})

    def apply_plan(self, operation, payload):
        request = {
            "request_id": identity(["local-plan", len(self.plans)]),
            "expected_checkpoint": None if self.checkpoint is None else self.checkpoint.head,
            "operation": operation, "payload": payload,
        }
        planned = self.owner._plan(self.checkpoint, self.state, request)
        self.owner._materialize_plan(planned)
        self.checkpoint = decode_checkpoint(planned.target_bytes, self.policy.owner_scope, self.policy.root)
        self.state = decode(planned.state_bytes)
        self.plans.append(planned)
        return planned

    def reserve(self, name="one", training=(), calibration=()):
        return self.apply_plan("reserve", {
            "plan_digest": gate.digest(self.plan),
            "proposal": baseline.wire(gate.Proposal(identity([name, "candidate"]), identity([name, "update"]),
                                                  identity([name, "work"]))),
            "training_roots": list(training), "calibration_roots": list(calibration),
        })

    def challenge(self, name="one"):
        pending = self.state["current"]["gate_state"]["pending"]
        groups = [gate.Group(identity([name, s, i, "group"]), identity([name, s, i, "source"]), s)
                  for s in ("new", "retention") for i in range(2)]
        return self.apply_plan("challenge", {
            "plan_digest": gate.digest(self.plan), "reservation_digest": gate.digest(pending),
            "groups": [baseline.wire(item) for item in groups],
        })

    def abort(self):
        pending = self.state["current"]["gate_state"]["pending"]
        return self.apply_plan("abort", {
            "plan_digest": gate.digest(self.plan), "pending_digest": gate.digest(pending),
            "reason": "cancelled", "owner_evidence_root": identity("local-cancel-evidence"),
        })

    def close(self):
        return self.apply_plan("close_study", {
            "plan_digest": gate.digest(self.plan), "reason_evidence_root": identity("local-close-evidence"),
        })


class SharedHistoryObjectTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="tul-history-local-")
        self.path = Path(self.temporary.name)
        self.objects = SharedHistoryObjectsV1(self.path)
        self.history = PlannedHistory(self.objects)

    def tearDown(self):
        self.objects.close()
        self.temporary.cleanup()

    def test_original_logical_bytes_and_independent_returned_containers(self):
        training, calibration = identity("local-training"), identity("local-calibration")
        self.history.reserve(training=(training,), calibration=(calibration,))
        self.history.challenge()
        current_key = identity(self.history.state)
        current = self.objects.get(current_key)
        previous = list(current["current"]["gate_state"]["exposure_roots"])
        current["exposure_roots"].append(identity("caller-mutated-only-one-container"))
        self.assertEqual(current["current"]["gate_state"]["exposure_roots"], previous)
        self.assertEqual(canonical(self.objects.get(current_key)), canonical(self.history.state))
        self.history.abort()
        self.history.close()
        for planned in self.history.plans:
            for raw in planned.object_bytes:
                self.assertEqual(canonical(self.objects.get(identity(decode(raw)))), raw)
        terminal = self.history.state["closed_studies"][0]["terminal_object"]
        self.assertTrue((self.path / (terminal + codec.VIEW_SUFFIX)).is_file())
        self.assertFalse((self.path / (terminal + ".json")).exists())

    def test_closed_recipe_bindings_and_self_reference_refuse_without_repair(self):
        self.history.reserve(training=(identity("new-known-source"),))
        key = identity(self.history.state)
        path = self.path / (key + codec.DELTA_SUFFIX)
        original = path.read_bytes()
        base = decode(original)
        variants = [
            dict(base, unknown_field=True), dict(base, generation=base["generation"] + 1),
            dict(base, base_state_root=key), dict(base, request_id=identity("different-request")),
            dict(base, event_root=identity("missing-event")),
            dict(base, exposure_additions=base["exposure_additions"] * 2),
        ]
        for value in variants:
            with self.subTest(value=value):
                rewrite_private(path, value)
                before = directory_bytes(self.path)
                try:
                    with self.assertRaises((ValueError, FileNotFoundError)):
                        self.objects.get(key)
                    with self.assertRaises((ValueError, FileNotFoundError)):
                        self.objects.put(self.history.state)
                    self.assertEqual(directory_bytes(self.path), before)
                finally:
                    path.write_bytes(original)
        self.assertEqual(self.objects.get(key), self.history.state)

    def test_missing_ancestor_is_not_absent_leaf_and_put_does_not_heal_it(self):
        self.history.reserve()
        value = deepcopy(self.history.state)
        key = identity(value)
        genesis = identity(decode(self.history.plans[0].state_bytes))
        path = self.path / (genesis + ".json")
        original = path.read_bytes()
        path.unlink()
        before = directory_bytes(self.path)
        self.assertTrue((self.path / (key + codec.DELTA_SUFFIX)).exists())
        try:
            with self.assertRaises(FileNotFoundError):
                self.objects.get(key)
            with self.assertRaises(FileNotFoundError):
                self.objects.put(value)
            self.assertEqual(directory_bytes(self.path), before)
            self.assertFalse((self.path / (key + ".json")).exists())
        finally:
            path.write_bytes(original)
            path.chmod(0o600)

    def test_terminal_projection_requires_verified_close_ready_base(self):
        self.history.reserve()
        self.history.abort()
        self.history.close()
        terminal = self.history.state["closed_studies"][0]["terminal_object"]
        path = self.path / (terminal + codec.VIEW_SUFFIX)
        raw = path.read_bytes()
        value = decode(raw)
        variants = [
            dict(value, projection="requests"),
            dict(value, base_generation=value["base_generation"] + 1),
            dict(value, base_state_root=identity(self.history.state), base_generation=self.history.state["generation"]),
            dict(value, base_state_root=terminal),
        ]
        for changed in variants:
            with self.subTest(changed=changed):
                rewrite_private(path, changed)
                try:
                    with self.assertRaises(ValueError):
                        self.objects.get(terminal)
                finally:
                    path.write_bytes(raw)

    def test_real_legacy_writer_dual_form_fails_closed(self):
        key = identity(self.history.state)
        legacy = ImmutableObjects(self.path)
        try:
            self.assertEqual(legacy.put(self.history.state), key)
        finally:
            legacy.close()
        self.assertTrue((self.path / (key + ".json")).is_file())
        self.assertTrue((self.path / (key + codec.DELTA_SUFFIX)).is_file())
        before = directory_bytes(self.path)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.objects.get(key)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.objects.put(self.history.state)
        self.assertEqual(directory_bytes(self.path), before)

    def test_raw_orphans_and_interrupted_temporaries_are_all_charged(self):
        self.objects.put({"orphan": identity("not-referenced-by-any-head")})
        leftover = self.path / ".pending-interrupted-attempt"
        leftover.write_bytes(b"x" * 97)
        leftover.chmod(0o600)
        self.objects.maximum_bytes = sum(p.stat().st_size for p in self.path.iterdir())
        before = directory_bytes(self.path)
        self.assertEqual(self.objects.put(self.history.state), identity(self.history.state))
        with self.assertRaisesRegex(ValueError, "byte capacity exhausted"):
            self.objects.put({"new": "would-exceed-actual-retained-bytes"})
        self.assertEqual(directory_bytes(self.path), before)
        self.objects.maximum_bytes = 512 * 1024 * 1024
        self.objects.maximum_files = len(list(self.path.iterdir())) + 1
        with self.assertRaisesRegex(ValueError, "file capacity exhausted"):
            self.objects.put({"new": "headroom-counts-every-file"})
        self.assertEqual(directory_bytes(self.path), before)

    def test_recipe_permissions_and_symlink_are_rejected(self):
        key = identity(self.history.state)
        path = self.path / (key + codec.DELTA_SUFFIX)
        raw = path.read_bytes()
        path.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "private regular"):
            self.objects.get(key)
        path.chmod(0o600)
        other = self.path / "same-bytes-but-untrusted-link-target"
        other.write_bytes(raw)
        other.chmod(0o600)
        path.unlink()
        path.symlink_to(other.name)
        try:
            with self.assertRaisesRegex(ValueError, "private regular"):
                self.objects.get(key)
        finally:
            path.unlink()
            path.write_bytes(raw)
            path.chmod(0o600)

    def test_materializer_actual_objects_binding_and_original_plan_type(self):
        other = SharedHistoryObjectsV1(self.path)
        try:
            before = directory_bytes(self.path)
            with self.assertRaisesRegex(ValueError, "object binding"):
                TrialOwner(self.history.policy, None, other, materializer=self.history.strategy)
            with self.assertRaisesRegex(ValueError, "original transition"):
                self.history.strategy.materialize({"state": self.history.state})
            self.assertEqual(directory_bytes(self.path), before)
        finally:
            other.close()

    def test_local_recipe_size_and_exact_reuse_at_capacity(self):
        for index in range(8):
            self.history.reserve(str(index), training=(identity(["training", index]),))
            self.history.abort()
        self.history.close()
        deltas, views = [], []
        for path in self.path.iterdir():
            if path.name.endswith(codec.DELTA_SUFFIX):
                value = decode(path.read_bytes())
                event = self.objects.get(value["event_root"])
                self.assertNotIn("requests", value)
                self.assertNotIn("closed_studies", value)
                self.assertIsInstance(value["base_state_root"], str)
                self.assertLessEqual(len(value["closed_append"]), 1)
                self.assertLessEqual(path.stat().st_size, 8192 + 3 * len(canonical(event)))
                deltas.append(path)
            elif path.name.endswith(codec.VIEW_SUFFIX):
                self.assertLessEqual(path.stat().st_size, 512)
                views.append(path)
        self.assertEqual(len(deltas), len(self.history.plans) - 1)
        self.assertEqual(len(views), 1)
        key = identity(self.history.state)
        path = self.path / (key + codec.DELTA_SUFFIX)
        before = directory_bytes(self.path)
        inode = (path.stat().st_dev, path.stat().st_ino)
        self.objects.maximum_bytes = sum(len(raw) for raw in before.values())
        self.assertEqual(self.objects.put(self.history.state), key)
        self.assertEqual((path.stat().st_dev, path.stat().st_ino), inode)
        self.assertEqual(directory_bytes(self.path), before)


    def test_new_raw_delta_and_view_reserve_two_directory_entries(self):
        base = self.history.state
        base_key = identity(base)
        request = {
            "request_id": identity("two-entry-admission"),
            "expected_checkpoint": self.history.checkpoint.head,
            "operation": "reserve",
            "payload": {
                "plan_digest": gate.digest(self.history.plan),
                "proposal": baseline.wire(gate.Proposal(identity("quota-candidate"),
                                                       identity("quota-update"),
                                                       identity("quota-work"))),
                "training_roots": [], "calibration_roots": [],
            },
        }
        planned = self.history.owner._plan(self.history.checkpoint, base, request)
        event, after = decode(planned.object_bytes[-2]), decode(planned.state_bytes)
        event_key = identity(event)
        delta = codec.build_delta(base_key, base, event_key, event, after)
        terminal = deepcopy(base["current"])
        view = codec.build_view(terminal, base_key, base)
        cases = [
            ("raw", event, event, lambda: self.objects.put(event)),
            ("delta", after, delta, lambda: self.objects.put_state_delta(after, base_key, event_key)),
            ("view", terminal, view, lambda: self.objects.put_terminal_view(terminal, base_key)),
        ]
        for kind, logical, record, persist in cases:
            with self.subTest(kind=kind):
                before = directory_bytes(self.path)
                used = sum(len(raw) for raw in before.values())
                length = len(canonical(record))
                self.objects.maximum_bytes = used + length
                with self.assertRaisesRegex(ValueError, "byte capacity exhausted"):
                    persist()
                self.assertEqual(directory_bytes(self.path), before)
                self.objects.maximum_bytes = used + 2 * length
                self.assertEqual(persist(), identity(logical))
                self.assertLessEqual(sum(p.stat().st_size for p in self.path.iterdir()),
                                     self.objects.maximum_bytes)
                self.assertEqual(canonical(self.objects.get(identity(logical))), canonical(logical))
        self.objects.maximum_bytes = 512 * 1024 * 1024


class NativeSharedHistoryTests(unittest.TestCase):
    perform = baseline.NativeOwnerTests.perform
    plan = baseline.NativeOwnerTests.plan
    open_study = baseline.NativeOwnerTests.open_study
    reserve = baseline.NativeOwnerTests.reserve
    challenge = baseline.NativeOwnerTests.challenge
    finish_payload = baseline.NativeOwnerTests.finish_payload
    abort = baseline.NativeOwnerTests.abort

    @classmethod
    def setUpClass(cls):
        cls.binary = Path(os.environ.get("TRNM_CHECKPOINT_BIN", baseline.DEFAULT_BINARY)).resolve()
        if not cls.binary.is_file():
            raise RuntimeError("set TRNM_CHECKPOINT_BIN to original real checkpoint executable; no skip")

    def setUp(self):
        self.fixture = baseline.NativeFixture(self.binary)
        self.addCleanup(self.fixture.close)
        self.fixture.objects.close()
        self.fixture.objects = SharedHistoryObjectsV1(self.fixture.object_path)
        self.policy = OwnerPolicy(identity("externally-pinned-owner"), 50_000)
        self.strategy = SharedHistoryMaterializerV1(self.fixture.objects)
        self.owner = TrialOwner(self.policy, self.fixture.client, self.fixture.objects, materializer=self.strategy)
        self.head, self.sequence = None, 0
        self.initial_result, self.initial_request = self.perform("initialize", {})

    def replace_objects(self, **kwargs):
        self.fixture.objects.close()
        self.fixture.objects = SharedHistoryObjectsV1(self.fixture.object_path, **kwargs)
        self.strategy = SharedHistoryMaterializerV1(self.fixture.objects)
        self.owner = TrialOwner(self.policy, self.fixture.client, self.fixture.objects, materializer=self.strategy)

    def test_actual_raw_and_shared_owners_match_events_states_and_672_bytes(self):
        raw_fixture = baseline.NativeFixture(self.binary)
        self.addCleanup(raw_fixture.close)
        raw_owner = TrialOwner(self.policy, raw_fixture.client, raw_fixture.objects)
        self.assertEqual(raw_owner.apply(*self.initial_request), self.initial_result)
        requests = [self.initial_request]

        def mirror(result, request):
            requests.append(request)
            self.assertEqual(raw_owner.apply(*request), result)
            self.assertEqual(raw_fixture.client.load(self.policy.owner_scope),
                             self.fixture.client.load(self.policy.owner_scope))
            self.assertEqual(len(self.fixture.client.load(self.policy.owner_scope)), 672)
            self.assertEqual(raw_owner.status(), self.owner.status())
            state = self.owner.status()["state"]
            for event_root in state["requests"].values():
                self.assertEqual(canonical(raw_fixture.objects.get(event_root)),
                                 canonical(self.fixture.objects.get(event_root)))
            self.assertTrue(all(result["result"][name] is False for name in PERMISSIONS))

        plan = self.plan()
        mirror(*self.perform("open_study", {"plan": baseline.wire(plan)}))
        reserved, request = self.reserve(plan, training_roots=(identity("paired-training"),),
                                         calibration_roots=(identity("paired-calibration"),))
        mirror(reserved, request)
        challenged, request, groups = self.challenge(plan, reserved)
        mirror(challenged, request)
        mirror(*self.perform("finish", self.finish_payload(plan, challenged, groups, high_cost=True)))
        reserved, request = self.reserve(plan, "paired-second")
        mirror(reserved, request)
        mirror(*self.abort(plan, reserved))
        mirror(*self.perform("close_study", {"plan_digest": gate.digest(plan),
                                            "reason_evidence_root": identity("paired-close")}))
        terminal = self.owner.status()["state"]["closed_studies"][0]["terminal_object"]
        self.assertEqual(canonical(raw_fixture.objects.get(terminal)),
                         canonical(self.fixture.objects.get(terminal)))
        second = self.plan(ordinal=2, alpha=20_000, parent=identity("paired-next-parent"))
        mirror(*self.perform("open_study", {"plan": baseline.wire(second)}))
        self.assertEqual(self.owner.apply(*requests[1]), raw_owner.apply(*requests[1]))
        changed = deepcopy(requests[1][3])
        changed["plan"]["max_trials"] = True
        with self.assertRaisesRegex(ValueError, "request identifier reused"):
            self.owner.apply(requests[1][0], requests[1][1], requests[1][2], changed)

    def test_reserved_cancel_close_at_full_quota_adds_no_object_bytes(self):
        plan = self.open_study()
        reservation, _ = self.reserve(plan, training_roots=(identity("quota-training"),))
        self.challenge(plan, reservation)
        before = directory_bytes(self.fixture.object_path)
        self.replace_objects(maximum_bytes=sum(len(raw) for raw in before.values()),
                             maximum_files=len(before))
        previous_generation = self.owner.status()["state"]["generation"]
        first = self.owner.complete_reserved(self.head)
        self.head = first["current_checkpoint"]
        self.assertEqual(first["result"]["decision"], "Aborted")
        second = self.owner.complete_reserved(self.head)
        self.head = second["current_checkpoint"]
        self.assertEqual(second["result"]["decision"], "StudyClosed")
        self.assertEqual(directory_bytes(self.fixture.object_path), before)
        state = self.owner.status()["state"]
        self.assertEqual(state["generation"], previous_generation + 2)
        self.assertEqual(state["allocated_alpha_ppm"], 30_000)
        self.assertIn(identity("quota-training"), state["exposure_roots"])
        self.assertIsNone(state["current"])

    def test_existing_raw_nonempty_owner_upgrades_without_rewriting_old_objects(self):
        fixture = baseline.NativeFixture(self.binary)
        self.addCleanup(fixture.close)
        legacy = TrialOwner(self.policy, fixture.client, fixture.objects)
        initial = legacy.apply(identity("upgrade-init"), None, "initialize", {})
        plan = self.plan()
        opened = legacy.apply(identity("upgrade-open"), initial["current_checkpoint"],
                              "open_study", {"plan": baseline.wire(plan)})
        before = directory_bytes(fixture.object_path)
        status = legacy.status()
        fixture.objects.close()
        fixture.objects = SharedHistoryObjectsV1(fixture.object_path)
        owner = TrialOwner(self.policy, fixture.client, fixture.objects,
                           materializer=SharedHistoryMaterializerV1(fixture.objects))
        self.assertEqual(owner.status(), status)
        request = (identity("upgrade-reserve"), opened["current_checkpoint"], "reserve", {
            "plan_digest": gate.digest(plan),
            "proposal": baseline.wire(gate.Proposal(identity("upgrade-candidate"), identity("upgrade-update"),
                                                  identity("upgrade-work"))),
            "training_roots": [], "calibration_roots": [],
        })
        done = owner.apply(*request)
        self.assertTrue(done["committed"])
        current_key = identity(owner.status()["state"])
        self.assertTrue((fixture.object_path / (current_key + codec.DELTA_SUFFIX)).is_file())
        for name, raw in before.items():
            self.assertEqual((fixture.object_path / name).read_bytes(), raw)

    def test_native_cold_reopen_retains_exposure_and_rejects_old_external_pin(self):
        plan = self.open_study()
        old_pin = self.fixture.export("history-old-pin.bin")
        training, calibration = identity("cold-known-training"), identity("cold-known-calibration")
        reservation, request = self.reserve(plan, training_roots=(training,), calibration_roots=(calibration,))
        challenged, _, _ = self.challenge(plan, reservation)
        self.abort(plan, challenged)
        self.perform("close_study", {"plan_digest": gate.digest(plan), "reason_evidence_root": identity("cold-close")})
        before = self.owner.status()
        fresh_pin = self.fixture.export("history-fresh-pin.bin")
        self.fixture.stop()
        self.fixture.objects.close()
        stale = subprocess.run([str(self.binary), "reopen", str(self.fixture.socket), str(self.fixture.log), str(old_pin)],
                               capture_output=True, timeout=5)
        self.assertNotEqual(stale.returncode, 0)
        self.assertIn(b"checkpoint", stale.stderr)
        self.fixture.start(fresh_pin)
        self.fixture.objects = SharedHistoryObjectsV1(self.fixture.object_path)
        self.strategy = SharedHistoryMaterializerV1(self.fixture.objects)
        self.owner = TrialOwner(self.policy, self.fixture.client, self.fixture.objects, materializer=self.strategy)
        self.assertEqual(self.owner.status(), before)
        replay = self.owner.apply(*request)
        self.assertEqual(replay["event_root"], reservation["event_root"])
        self.assertEqual(replay["current_checkpoint"], before["checkpoint"])
        self.assertTrue({training, calibration}.issubset(before["state"]["exposure_roots"]))
        second = self.open_study(ordinal=2, alpha=20_000, parent=identity("new-cold-parent"))
        reserved, _ = self.reserve(second, "cold-next")
        groups = [gate.Group(identity([s, i, "fresh-group"]), identity([s, i, "fresh-source"]), s)
                  for s in ("new", "retention") for i in range(128)]
        groups[0] = gate.Group(groups[0].group_root, training, groups[0].stratum)
        with self.assertRaisesRegex(ValueError, "nonfresh"):
            self.perform("challenge", {
                "plan_digest": gate.digest(second), "reservation_digest": reserved["result"]["pending_digest"],
                "groups": [baseline.wire(item) for item in groups],
            })

    def test_future_materialization_failure_keeps_old_head_and_exact_retry(self):
        plan = self.open_study()
        objects = self.fixture.objects

        class FailFuture(SharedHistoryMaterializerV1):
            calls = 0

            def materialize(self, planned):
                super().materialize(planned)
                self.calls += 1
                if self.calls == 2:
                    raise OSError("injected future closure failure before CAS")

        failing = TrialOwner(self.policy, self.fixture.client, objects, materializer=FailFuture(objects))
        before = self.owner.status()
        files_before = directory_bytes(self.fixture.object_path)
        with self.assertRaisesRegex(OSError, "before CAS"):
            self.reserve(plan, "orphan-attempt", owner=failing)
        self.assertEqual(self.owner.status(), before)
        files_after = directory_bytes(self.fixture.object_path)
        self.assertGreater(len(files_after), len(files_before))
        for name, raw in files_before.items():
            self.assertEqual(files_after[name], raw)
        request = (identity([self.id(), self.sequence]), self.head, "reserve", {
            "plan_digest": gate.digest(plan),
            "proposal": baseline.wire(gate.Proposal(identity("orphan-attempt/full-release"),
                                                  identity("orphan-attempt/update"),
                                                  identity("orphan-attempt/root-work"))),
            "training_roots": [], "calibration_roots": [],
        })
        recovered = self.owner.apply(*request)
        self.head = recovered["current_checkpoint"]
        self.assertTrue(recovered["committed"])
        self.assertEqual(self.owner.status()["state"]["current"]["gate_state"]["next_trial"], 2)

    def test_lost_ack_and_failed_readback_replay_only_original_commit(self):
        plan = self.open_study()
        backend = self.fixture.client

        class LostReadback:
            fail = False

            def load(self, scope):
                if self.fail:
                    self.fail = False
                    raise TimeoutError("one unavailable committed readback")
                return backend.load(scope)

            def compare_and_advance(self, expected, target):
                backend.compare_and_advance(expected, target)
                self.fail = True
                raise TimeoutError("ACK lost after actual CAS")

        owner = TrialOwner(self.policy, LostReadback(), self.fixture.objects, materializer=self.strategy)
        request = (identity("history-lost-ack"), self.head, "reserve", {
            "plan_digest": gate.digest(plan),
            "proposal": baseline.wire(gate.Proposal(identity("ack-candidate"), identity("ack-update"), identity("ack-work"))),
            "training_roots": [identity("ack-training")], "calibration_roots": [],
        })
        with self.assertRaises(CommitUncertain):
            owner.apply(*request)
        observed = self.owner.status()
        replay = self.owner.apply(*request)
        self.assertTrue(replay["committed"])
        self.assertEqual(replay["current_checkpoint"], observed["checkpoint"])
        self.assertEqual(self.owner.status(), observed)
        self.assertEqual(observed["state"]["current"]["gate_state"]["next_trial"], 2)
        self.assertIn(identity("ack-training"), observed["state"]["exposure_roots"])

    def test_two_actual_cas_writers_keep_one_winner_and_orphan_loser(self):
        plan = self.open_study()
        barrier = threading.Barrier(2)
        backend, objects, expected = self.fixture.client, self.fixture.objects, self.head

        class RacingClient:
            load = staticmethod(backend.load)

            @staticmethod
            def compare_and_advance(before, target):
                barrier.wait(timeout=5)
                backend.compare_and_advance(before, target)

        def attempt(label):
            owner = TrialOwner(self.policy, RacingClient(), objects, materializer=SharedHistoryMaterializerV1(objects))
            request = (identity([label, "request"]), expected, "reserve", {
                "plan_digest": gate.digest(plan),
                "proposal": baseline.wire(gate.Proposal(identity([label, "candidate"]), identity([label, "update"]),
                                                      identity([label, "work"]))),
                "training_roots": [identity([label, "training"])], "calibration_roots": [],
            })
            try:
                return owner.apply(*request)
            except CompareFailed:
                return "conflict"

        before_files = directory_bytes(self.fixture.object_path)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, ("history-a", "history-b")))
        self.assertEqual(results.count("conflict"), 1)
        self.assertEqual(sum(type(value) is dict and value["committed"] for value in results), 1)
        self.assertEqual(self.owner.status()["state"]["current"]["gate_state"]["next_trial"], 2)
        for name, raw in before_files.items():
            self.assertEqual((self.fixture.object_path / name).read_bytes(), raw)
        events = [decode(p.read_bytes()) for p in self.fixture.object_path.glob("*.json")]
        reservations = [e for e in events if type(e) is dict and type(e.get("request")) is dict
                        and e["request"]["operation"] == "reserve"]
        self.assertEqual(len(reservations), 2)

    def test_process_exit_before_and_after_cas_preserves_exact_retry(self):
        plan = self.open_study()
        child = """
import json,os,sys
from checkpoint_owner import OwnerPolicy,TrialOwner
from checkpoint_transport import NativeCheckpointClient
from checkpoint_history_objects import SharedHistoryObjectsV1,SharedHistoryMaterializerV1
v=json.load(sys.stdin)
backend=NativeCheckpointClient(v["socket"])
class CrashClient:
 load=staticmethod(backend.load)
 @staticmethod
 def compare_and_advance(expected,target):
  if v["phase"]=="before":os._exit(71)
  backend.compare_and_advance(expected,target)
  os._exit(72)
objects=SharedHistoryObjectsV1(v["objects"])
TrialOwner(OwnerPolicy(**v["policy"]),CrashClient(),objects,
           materializer=SharedHistoryMaterializerV1(objects)).apply(*v["request"])
"""
        for phase, code in (("before", 71), ("after", 72)):
            request = (identity(["history-process", phase]), self.head, "reserve", {
                "plan_digest": gate.digest(plan),
                "proposal": baseline.wire(gate.Proposal(identity([phase, "candidate"]), identity([phase, "update"]),
                                                      identity([phase, "work"]))),
                "training_roots": [identity([phase, "training"])], "calibration_roots": [],
            })
            before = self.owner.status()
            process = subprocess.run([sys.executable, "-B", "-c", child], input=json.dumps({
                "socket": str(self.fixture.socket), "objects": str(self.fixture.object_path),
                "policy": asdict(self.policy), "phase": phase, "request": request,
            }), text=True, cwd=baseline.HERE, capture_output=True, timeout=20)
            self.assertEqual(process.returncode, code, process.stderr)
            after = self.owner.status()
            if phase == "before":
                self.assertEqual(after, before)
            else:
                self.assertNotEqual(after["checkpoint"], before["checkpoint"])
            replay = self.owner.apply(*request)
            self.head = replay["current_checkpoint"]
            self.assertEqual(self.owner.status()["state"]["current"]["gate_state"]["next_trial"],
                             before["state"]["current"]["gate_state"]["next_trial"] + 1)
            self.abort(plan, replay)
            self.assertIn(identity([phase, "training"]), self.owner.status()["state"]["exposure_roots"])

    def test_process_exit_after_link_keeps_charged_temporary_and_native_head(self):
        plan = self.open_study()
        child = """
import json,os,sys
from checkpoint_owner import OwnerPolicy,TrialOwner
from checkpoint_transport import NativeCheckpointClient
from checkpoint_history_objects import SharedHistoryObjectsV1,SharedHistoryMaterializerV1
from checkpoint_history_codec import DELTA_SUFFIX
v=json.load(sys.stdin)
original_link=os.link
def exit_after_link(*args,**kwargs):
 original_link(*args,**kwargs)
 if str(args[1]).endswith(DELTA_SUFFIX):os._exit(73)
os.link=exit_after_link
objects=SharedHistoryObjectsV1(v["objects"],maximum_bytes=v["maximum_bytes"])
TrialOwner(OwnerPolicy(**v["policy"]),NativeCheckpointClient(v["socket"]),objects,
           materializer=SharedHistoryMaterializerV1(objects)).apply(*v["request"])
"""
        request = (identity("history-link-exit"), self.head, "reserve", {
            "plan_digest": gate.digest(plan),
            "proposal": baseline.wire(gate.Proposal(identity("link-candidate"), identity("link-update"), identity("link-work"))),
            "training_roots": [], "calibration_roots": [],
        })
        before = self.owner.status()
        checkpoint, state = self.owner._load()
        wire_request = dict(zip(("request_id", "expected_checkpoint", "operation", "payload"), request))
        planned = self.owner._plan(checkpoint, state, wire_request)
        event = decode(planned.object_bytes[-2])
        after = decode(planned.state_bytes)
        event_length = len(canonical(event))
        delta_length = len(canonical(codec.build_delta(identity(state), state, identity(event), event, after)))
        files_before = directory_bytes(self.fixture.object_path)
        used_before = sum(len(raw) for raw in files_before.values())
        old_cap = self.fixture.objects.maximum_bytes
        self.fixture.objects.maximum_bytes = used_before + event_length
        try:
            with self.assertRaisesRegex(ValueError, "byte capacity exhausted"):
                self.owner.apply(*request)
            self.assertEqual(directory_bytes(self.fixture.object_path), files_before)
            self.assertEqual(self.owner.status(), before)
        finally:
            self.fixture.objects.maximum_bytes = old_cap
        # Enough at every write stage, including two names for the delta when
        # the child exits immediately after link and before unlink.
        child_cap = used_before + max(2 * event_length, event_length + 2 * delta_length)
        process = subprocess.run([sys.executable, "-B", "-c", child], input=json.dumps({
            "socket": str(self.fixture.socket), "objects": str(self.fixture.object_path),
            "policy": asdict(self.policy), "request": request, "maximum_bytes": child_cap,
        }), text=True, cwd=baseline.HERE, capture_output=True, timeout=20)
        self.assertEqual(process.returncode, 73, process.stderr)
        self.assertEqual(self.owner.status(), before)
        leftovers = list(self.fixture.object_path.glob(".pending-history-*"))
        self.assertEqual(len(leftovers), 1)
        self.assertEqual(leftovers[0].stat().st_nlink, 2)
        raw = leftovers[0].read_bytes()
        used = sum(p.stat().st_size for p in self.fixture.object_path.iterdir())
        self.assertLessEqual(used, child_cap)
        self.fixture.objects.maximum_bytes = used
        with self.assertRaisesRegex(ValueError, "byte capacity exhausted"):
            self.fixture.objects.put({"would-ignore-crash-orphan": True})
        self.fixture.objects.maximum_bytes = old_cap
        self.assertTrue(self.owner.apply(*request)["committed"])
        self.assertEqual(leftovers[0].read_bytes(), raw)

    def test_missing_reserved_dependency_cannot_reset_or_repair_admitted_owner(self):
        plan = self.open_study()
        self.reserve(plan)
        requests = self.owner.reserved_completion(self.head)
        checkpoint, state = self.owner._load()
        planned = self.owner._plan(checkpoint, state, requests[0])
        event = decode(planned.object_bytes[-2])
        event_path = self.fixture.object_path / (identity(event) + ".json")
        self.assertTrue(event_path.is_file())
        event_path.unlink()
        before_files = directory_bytes(self.fixture.object_path)
        raw_head = self.fixture.client.load(self.policy.owner_scope)
        with self.assertRaises(FileNotFoundError):
            self.owner.reserved_completion(self.head)
        with self.assertRaises(FileNotFoundError):
            self.owner.complete_reserved(self.head)
        with self.assertRaises(FileNotFoundError):
            self.owner.apply(**requests[0])
        self.assertEqual(self.fixture.client.load(self.policy.owner_scope), raw_head)
        self.assertEqual(directory_bytes(self.fixture.object_path), before_files)

    def test_missing_primary_base_of_future_close_rejects_before_any_plan_write(self):
        plan = self.open_study()
        reserved, _ = self.reserve(plan)
        challenged, _, groups = self.challenge(plan, reserved)
        request = (identity("finish-future-close-missing-base"), self.head, "finish",
                   self.finish_payload(plan, challenged, groups, high_cost=True))
        checkpoint, state = self.owner._load()
        wire_request = dict(zip(("request_id", "expected_checkpoint", "operation", "payload"), request))
        primary = self.owner._plan(checkpoint, state, wire_request)
        future_checkpoint = decode_checkpoint(primary.target_bytes, self.policy.owner_scope, self.policy.root)
        future_state = decode(primary.state_bytes)
        completions = self.owner._completion_plans(future_checkpoint, future_state)
        self.assertEqual(len(completions), 1)
        close = completions[0]
        self.assertEqual(decode(close.object_bytes[-2])["request"]["operation"], "close_study")
        objects = self.fixture.objects

        class FailAfterFuture(SharedHistoryMaterializerV1):
            calls = 0

            def materialize(self, planned):
                super().materialize(planned)
                self.calls += 1
                if self.calls == 2:
                    raise OSError("injected after future close before primary CAS")

        strategy = FailAfterFuture(objects)
        failing = TrialOwner(self.policy, self.fixture.client, objects, materializer=strategy)
        before = self.owner.status()
        raw_head = self.fixture.client.load(self.policy.owner_scope)
        with self.assertRaisesRegex(OSError, "future close"):
            failing.apply(*request)
        self.assertEqual(strategy.calls, 2)
        self.assertEqual(self.owner.status(), before)
        self.assertEqual(self.fixture.client.load(self.policy.owner_scope), raw_head)
        base_key = identity(future_state)
        base_path = self.fixture.object_path / (base_key + codec.DELTA_SUFFIX)
        terminal_key = identity(decode(close.object_bytes[0]))
        terminal_path = self.fixture.object_path / (terminal_key + codec.VIEW_SUFFIX)
        close_path = self.fixture.object_path / (identity(decode(close.state_bytes)) + codec.DELTA_SUFFIX)
        self.assertTrue(base_path.is_file())
        self.assertTrue(terminal_path.is_file())
        self.assertTrue(close_path.is_file())
        self.assertEqual(decode(terminal_path.read_bytes())["base_state_root"], base_key)
        self.assertEqual(decode(close_path.read_bytes())["base_state_root"], base_key)
        base_path.unlink()
        after_damage = directory_bytes(self.fixture.object_path)
        self.assertEqual(self.owner.status(), before)
        with self.assertRaises(FileNotFoundError):
            self.owner.apply(*request)
        self.assertEqual(self.fixture.client.load(self.policy.owner_scope), raw_head)
        self.assertEqual(self.owner.status(), before)
        self.assertEqual(directory_bytes(self.fixture.object_path), after_damage)
        self.assertFalse(base_path.exists())



if __name__ == "__main__":
    unittest.main()
