"""Synthetic V3F event retention on a single existing native CAS head.

Only status() reports prefix statistics. No path issues disclosure, installation,
payment or consensus rights. See capacity_v3_owner_protocol.md for assumptions.
"""
from dataclasses import asdict
from hashlib import sha256

import capacity_v3 as history
import capacity_v3_finite as finite
from checkpoint_owner import CommitUncertain, PERMISSIONS, closed, decode_plan
from checkpoint_transport import (
    CompareFailed, ZERO, canonical, checkpoint_bytes, decode, decode_checkpoint, identity,
)
import useful_learning_gate as gate


NS = "trajectory-useful-learning/capacity-v3/finite-synthetic-owner-v1"
PROTOCOL = "b3c956d45ff27e28d8631a6458fd45bc53032e36abc5ca320b42c4e00c6d4823"
EVENTS = (finite.Open, history.Reserve, finite.Manifest, finite.Observe,
          history.Stop, history.Abort, history.Close)


def _array(value):
    gate.require(type(value) is list, "expected array")
    return tuple(value)


def _event(kind, body):
    gate.require(type(body) is dict, "event object")
    if kind == "Open":
        closed(body, "plan task_root mode", "study fields")
        return finite.Open(decode_plan(body["plan"]), body["task_root"], body["mode"])
    if kind == "Reserve":
        closed(body, "proposal training calibration", "reserve fields")
        closed(body["proposal"], "candidate_root update_digest root_work_id", "proposal fields")
        return history.Reserve(gate.Proposal(**body["proposal"]), _array(body["training"]),
                               _array(body["calibration"]))
    if kind == "Manifest":
        closed(body, "groups outcome_roots", "manifest fields")
        groups = []
        for item in _array(body["groups"]):
            closed(item, "group_root exposure_root stratum", "group fields")
            groups.append(gate.Group(**item))
        return finite.Manifest(tuple(groups), _array(body["outcome_roots"]))
    if kind == "Observe":
        closed(body, "batch", "observe fields")
        batch = []
        for item in _array(body["batch"]):
            closed(item, "row nonce slot", "reveal fields")
            row = item["row"]
            closed(row, "group_root candidate_loss_ppm reference_losses_ppm", "paired losses")
            observation = gate.Observation(row["group_root"], row["candidate_loss_ppm"],
                                           _array(row["reference_losses_ppm"]))
            batch.append(finite.Reveal(observation, item["nonce"], item["slot"]))
        return finite.Observe(tuple(batch))
    if kind == "Abort":
        closed(body, "reason evidence_root", "abort fields")
        return history.Abort(**body)
    gate.require(kind in ("Stop", "Close") and body == {}, "invalid terminal event")
    return history.Stop() if kind == "Stop" else history.Close()


def _request(request_id, expected, event, draws):
    gate.root(request_id)
    if expected is not None:
        gate.root(expected)
    gate.require(type(event) in EVENTS, "finite event")
    if draws is not None:
        history._pin(draws, gate.MAX_GROUPS_PER_TRIAL)
    value = dict(request_id=request_id, expected=expected, kind=type(event).__name__,
                 body=asdict(event), draws=None if draws is None else asdict(draws))
    frozen = decode(canonical(value))
    gate.require(_event(frozen["kind"], frozen["body"]) == event, "typed immutable event required")
    return frozen


class _Projection:
    """Recomputed from immutable predecessors. It is never itself a mutable head."""

    def __init__(self, policy):
        self.policy = policy
        self.replay = finite._FiniteReplay(policy)
        self.pin = finite.genesis(policy)
        self.requests = {}
        self.checkpoint = None

    @property
    def head(self):
        return None if self.checkpoint is None else self.checkpoint.head

    def snapshot(self):
        replay = self.replay
        exposed = len(replay.denied) + len(replay.exposed)
        return dict(schema=finite.NS, owner=self.policy.root, pin=asdict(self.pin),
                    draws=asdict(replay.draw_head), studies=replay.ordinal,
                    allocated_alpha_ppm=replay.allocated, spent_attempts=replay.spent,
                    exposed_identities=exposed, additional_balanced_rounds=history.remaining_rounds(exposed),
                    last_attempt=replay.last, replay_only=True, owner_authenticated=False,
                    uniformity_authenticated=False, freeze_order_authenticated=False,
                    durable_trial_committed=False, costs_measured=False,
                    credit_authorized=False, adoption_authorized=False, **PERMISSIONS)

    def advance(self, request, scope, profile):
        closed(request, "request_id expected kind body draws", "request fields")
        key = request["request_id"]
        gate.root(key)
        gate.require(key not in self.requests, "duplicate request in committed history")
        gate.require(request["expected"] == self.head, "request predecessor mismatch")
        gate.require(self.pin.count < self.policy.maximum_operations, "operation capacity")
        event = _event(request["kind"], request["body"])
        previous = self.pin
        self.pin = finite.extend(previous, event)
        self.replay.step(event, self.pin.count, previous.count, self.pin)
        if type(event) is finite.Observe and self.replay.mode == finite.RANDOM:
            gate.require(canonical(request["draws"]) == canonical(asdict(self.replay.draw_head)),
                         "independent draw head required")
        else:
            gate.require(request["draws"] is None, "unexpected draw head")
        raw = None if self.checkpoint is None else self.checkpoint.raw
        record = dict(schema=NS + "/event", previous=None if raw is None else raw.hex(),
                      request=request)
        state = dict(schema=NS + "/state", report=self.snapshot(),
                     inventory=identity([self.replay.exposed, sorted(self.replay.candidates),
                                         sorted(self.replay.updates)]))
        target = checkpoint_bytes(scope, profile, previous.count, ZERO if raw is None else raw[640:],
                                  identity(state), identity(record))
        self.checkpoint = decode_checkpoint(target, scope, profile)
        self.requests[key] = (identity(request), self.checkpoint)
        return record, state

    def receipt(self, request):
        found = self.requests.get(request["request_id"])
        if found is None:
            return None
        digest, original = found
        gate.require(identity(request) == digest, "request ID reused with different content")
        return dict(schema=NS + "/recorded", operation_checkpoint=original.head,
                    operation_generation=original.generation, event_root=original.event_root,
                    current_checkpoint=self.head, credit_authorized=False, adoption_authorized=False,
                    **PERMISSIONS)


class FiniteOwner:
    """No local HEAD. Native CAS selects among fully durable research objects."""

    def __init__(self, policy, client, objects):
        raw = (history.HERE / "capacity_v3_owner_protocol.md").read_bytes()
        gate.require(sha256(raw).hexdigest() == PROTOCOL, "changed owner protocol")
        self.policy, self.client, self.objects = policy, client, objects
        self.profile = identity([NS, PROTOCOL, policy.root, asdict(finite.genesis(policy))])
        self.scope = identity([NS, policy.owner_scope])

    def _load(self):
        raw = self.client.load(self.scope)
        projection = _Projection(self.policy)
        chain = []
        while raw is not None:
            cp = decode_checkpoint(raw, self.scope, self.profile)
            gate.require(cp.generation < self.policy.maximum_operations, "operation ceiling")
            if chain:
                gate.require(cp.generation + 1 == chain[-1][0].generation, "generation discontinuity")
            record = self.objects.get(cp.event_root)
            closed(record, "schema previous request", "event fields")
            gate.require(record["schema"] == NS + "/event", "event namespace")
            chain.append((cp, record))
            parent = record["previous"]
            gate.require((parent is None) == (cp.generation == 0), "missing predecessor")
            if parent is not None:
                gate.require(type(parent) is str and len(parent) == len(raw) * 2, "predecessor type")
            raw = None if parent is None else bytes.fromhex(parent)
        for cp, record in reversed(chain):
            actual, state = projection.advance(record["request"], self.scope, self.profile)
            gate.require(projection.checkpoint.raw == cp.raw and canonical(actual) == canonical(record),
                         "native history mismatch")
            gate.require(canonical(self.objects.get(cp.state_root)) == canonical(state),
                         "committed state mismatch")
        self.objects.revalidate()
        return projection

    def status(self):
        projection = self._load()
        return dict(schema=NS, checkpoint=projection.head, report=projection.snapshot())

    def apply(self, request_id, expected_checkpoint, event, draws=None):
        request = _request(request_id, expected_checkpoint, event, draws)
        projection = self._load()
        replay = projection.receipt(request)
        if replay is not None:
            return replay
        if projection.head != expected_checkpoint:
            raise CompareFailed("stale checkpoint")
        previous = projection.checkpoint
        record, state = projection.advance(request, self.scope, self.profile)
        target = projection.checkpoint
        for obj, key in ((record, target.event_root), (state, target.state_root)):
            gate.require(self.objects.put(obj) == key, "materialization mismatch")
            gate.require(canonical(self.objects.get(key)) == canonical(obj), "materialization readback")
        self.objects.revalidate()
        contested = False
        try:
            self.client.compare_and_advance(None if previous is None else previous.raw, target.raw)
        except CompareFailed:
            contested = True
        except Exception as error:
            raise CommitUncertain("native result unknown, retain exact request") from error
        try:
            current = self._load()
        except Exception as error:
            raise CommitUncertain("native readback unavailable, retain exact request") from error
        replay = current.receipt(request)
        if replay is not None:
            return replay
        if contested:
            raise CompareFailed("competing checkpoint")
        raise CommitUncertain("missing committed request, reconcile independently")
