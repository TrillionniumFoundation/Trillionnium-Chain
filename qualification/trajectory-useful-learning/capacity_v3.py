"""Read-only synthetic prefix replay. Pins and their order need an external owner.

This module cannot append to any owner, return V2 state or issue receipts.
Inputs are typed, immutable event values. See CAPACITY_V3.md for the trust boundary.
"""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

import capacity_v3_math as evidence
from checkpoint_owner import OwnerPolicy, PERMISSIONS
from replay_cell_panel import STRATA
import useful_learning_gate as gate


NS = "trajectory-useful-learning/capacity-v3/synthetic"
PREREG = "55762e8844a404da1376dcdb4eb9215b35825afef19771eced595f3e2b6e5948"
PRIOR = "ea6b1687686d051b7e7357234ea86c7e7867657d9d830cda6c8522b4b2f0d122"
HERE = Path(__file__).resolve().parent


def frozen_prior():
    protocol = (HERE / "capacity_v3_preregistration.md").read_bytes()
    prior = (HERE / "capacity_v3_prior.json").read_bytes()
    gate.require(sha256(protocol).hexdigest() == PREREG, "changed protocol")
    gate.require(sha256(prior).hexdigest() == PRIOR, "changed prior exposure inventory")
    denied = frozenset(json.loads(prior)["prior_identity_hashes"])
    gate.require(len(denied) == 109 + 2 * 55, "incomplete prior exposures")
    return denied


def remaining_rounds(exposures):
    gate.integer(exposures, 0, gate.MAX_EXPOSURE_ROOTS, "exposure capacity")
    return min(gate.MAX_GROUPS_PER_TRIAL // 2, (gate.MAX_EXPOSURE_ROOTS - exposures) // 4)


def semantics(task_root):
    gate.root(task_root)
    return gate.digest([NS, PREREG, PRIOR, task_root])


@dataclass(frozen=True)
class Pin:
    count: int
    root: str


@dataclass(frozen=True)
class Open:
    plan: gate.Plan
    task_root: str


@dataclass(frozen=True)
class Reserve:
    proposal: gate.Proposal
    training: tuple = ()
    calibration: tuple = ()


@dataclass(frozen=True)
class Challenge:
    groups: tuple


@dataclass(frozen=True)
class Observe:
    rows: tuple


@dataclass(frozen=True)
class Abort:
    reason: str
    evidence_root: str


@dataclass(frozen=True)
class Stop:
    """Terminate a statistical prefix, with no qualification or cost decision."""


@dataclass(frozen=True)
class Close:
    """End a study permanently, retaining all allocated alpha and exposures."""


def genesis(policy):
    gate.require(type(policy) is OwnerPolicy, "policy type")
    policy.validate()
    gate.require(policy.lifetime_alpha_ppm <= 50_000, "synthetic lifetime allocation")
    return Pin(0, gate.digest([NS, PREREG, PRIOR, policy.root]))


def _pin(pin, limit):
    gate.require(type(pin) is Pin, "independent owner pin required")
    gate.root(pin.root)
    gate.integer(pin.count, 0, limit, "pin sequence")


def extend(pin, event):
    """Compute an event commitment. Computing it locally does not authenticate it."""
    _pin(pin, 65_535)
    gate.require(type(event) in (Open, Reserve, Challenge, Observe, Abort, Stop, Close),
                 "event type")
    return Pin(pin.count + 1, gate.digest([NS, asdict(pin), type(event).__name__, asdict(event)]))


class _Replay:
    """Transient projection only. Never serialize this as a trusted owner state."""

    def __init__(self, policy):
        self.policy = policy
        self.denied = frozen_prior()
        self.allocated = self.ordinal = self.spent = 0
        self.candidates, self.updates = set(), set()
        self.plan, self.state = None, None
        self.exposed = ()
        self.last = None

    def _fresh(self, identities):
        for root in identities:
            gate.root(root)
            gate.require(gate.digest(["capacity-v3/prior-identity", root]) not in self.denied,
                         "historical exposure")

    def _capacity(self):
        self.exposed = self.state["exposure_roots"]
        return remaining_rounds(len(self.denied) + len(self.exposed))

    def _open(self, event):
        gate.require(self.plan is None, "study already open")
        plan = event.plan
        gate.require(type(plan) is gate.Plan, "plan type")
        plan.validate()
        gate.require(all(type(row) is tuple for row in plan.resource_caps), "immutable caps")
        self.ordinal += 1
        gate.require(plan.owner_study_scope == self.policy.study_scope(self.ordinal), "study scope")
        gate.require(plan.semantics_root == semantics(event.task_root), "protocol binding")
        gate.require(plan.strata == STRATA and plan.minimum_groups == 2, "fixed study strata")
        gate.require(len(plan.reference_roots) == 2 and plan.reference_roots[0] == plan.parent_root,
                     "ordered references")
        self.allocated += plan.total_alpha_ppm
        gate.require(self.allocated <= self.policy.lifetime_alpha_ppm, "lifetime alpha exhausted")
        self.plan, self.state = plan, gate.initial_state(plan, self.exposed)

    def _reserve(self, event, index):
        for roots in (event.training, event.calibration):
            gate.require(type(roots) is tuple and len(roots) <= gate.MAX_EXPOSURE_ROOTS,
                         "known source inventory")
            self._fresh(roots)
            gate.require(len(set(roots)) == len(roots), "duplicate known source")
        self.state = gate.reserve_trial(self.plan, self.state, gate.digest(self.state),
                                        event.proposal, event.training, event.calibration)
        self._capacity()
        pending = self.state["pending"]
        candidate = event.proposal.candidate_root
        gate.require(candidate not in self.plan.reference_roots, "candidate equals reference")
        gate.require(candidate not in self.candidates and pending["update_key"] not in self.updates,
                     "previous candidate or update alias")
        self.candidates.add(candidate)
        self.updates.add(pending["update_key"])
        self.spent += 1
        self.reservation_index = index
        self.groups, self.cursor = None, 0
        alpha = evidence.per_comparison(self.plan.total_alpha_ppm, pending["trial"])
        self.arms = [evidence.Comparison(s.minimum_gain_ppm, alpha) for s in STRATA for _ in range(2)]
        self.last = dict(study=self.ordinal, trial=pending["trial"], alpha=str(alpha),
                         status="reserved", reserved_groups=0, observed_groups=0,
                         first_crossings=[None] * 4, statistical_indication=False)

    def _challenge(self, groups, index, previous):
        gate.require(self.reservation_index <= previous, "reservation must already be pinned")
        gate.require(type(groups) is tuple and len(groups) % 2 == 0, "paired challenge")
        gate.require(len(groups) // 2 <= self._capacity(), "challenge capacity")
        for i, group in enumerate(groups):
            gate.require(type(group) is gate.Group and group.stratum == STRATA[i % 2].name,
                         "fixed gain-retain order")
            self._fresh((group.group_root, group.exposure_root))
            gate.require(group.group_root != group.exposure_root, "identical source and group")
        self.state = gate.admit_challenge(self.plan, self.state, gate.digest(self.state), groups)
        self._capacity()
        # V2 stores sorted identities. The event commitment also binds the disclosure order.
        self.groups, self.challenge_index = groups, index
        self.last.update(status="frozen", reserved_groups=len(groups))

    def _observe(self, rows, previous):
        gate.require(self.groups is not None and self.challenge_index <= previous,
                     "challenge must already be pinned")
        gate.require(type(rows) is tuple and 0 < len(rows) <= len(self.groups) - self.cursor,
                     "observation prefix length")
        for row in rows:
            group = self.groups[self.cursor]
            gate.require(type(row) is gate.Observation and row.group_root == group.group_root,
                         "observation order")
            gate.integer(row.candidate_loss_ppm, 0, gate.SCALE, "candidate loss")
            refs = row.reference_losses_ppm
            gate.require(type(refs) is tuple and len(refs) == 2, "reference coverage")
            for j, loss in enumerate(refs):
                gate.integer(loss, 0, gate.SCALE, "reference loss")
                self.arms[2 * (self.cursor % 2) + j].observe(loss - row.candidate_loss_ppm)
            self.cursor += 1
        hits = [arm.first_crossing for arm in self.arms]
        self.last.update(status="observing", observed_groups=self.cursor, first_crossings=hits,
                         statistical_indication=all(hit is not None for hit in hits))

    def step(self, event, index, previous, pin):
        if type(event) is Open:
            self._open(event)
            return
        gate.require(self.plan is not None, "no active study")
        if type(event) is Reserve:
            self._reserve(event, index)
        elif type(event) is Close:
            gate.require(self.state["pending"] is None, "pending attempt")
            self.plan, self.state = None, None
        else:
            gate.require(self.state["pending"] is not None, "no active attempt")
            if type(event) is Challenge:
                self._challenge(event.groups, index, previous)
            elif type(event) is Observe:
                self._observe(event.rows, previous)
            elif type(event) is Abort:
                self.state, _ = gate.abort_trial(self.plan, self.state, gate.digest(self.state),
                                                 event.reason, event.evidence_root)
                self.last.update(status="aborted", statistical_indication=False)
            else:
                gate.require(type(event) is Stop and self.cursor > 0, "empty statistical prefix")
                # A V3 terminal marker is local bookkeeping, never a V2 finish receipt.
                self.state["terminal_digests"].append(gate.digest([NS, "stop", asdict(pin)]))
                self.state["pending"] = None
                gate.checked_state(self.plan, self.state, gate.digest(self.state))
                self.last.update(status="stopped")


def review(policy, events, *, previous, expected):
    """Read the full externally pinned history. No head or state is persisted."""
    pin = genesis(policy)
    gate.require(type(events) is tuple and len(events) <= policy.maximum_operations, "history size")
    _pin(previous, len(events))
    _pin(expected, len(events))
    gate.require(expected.count == len(events), "missing history")
    replay = _Replay(policy)
    for i, event in enumerate(events, 1):
        if pin.count == previous.count:
            gate.require(pin == previous, "stale or substituted prior head")
        pin = extend(pin, event)
        replay.step(event, i, previous.count, pin)
    if previous.count == len(events):
        gate.require(pin == previous, "substituted history")
    gate.require(pin == expected, "owner head mismatch")
    exposed = len(replay.denied) + len(replay.exposed)
    return dict(schema=NS, owner=policy.root, pin=asdict(pin), studies=replay.ordinal,
                allocated_alpha_ppm=replay.allocated, spent_attempts=replay.spent,
                exposed_identities=exposed, additional_balanced_rounds=remaining_rounds(exposed),
                last_attempt=replay.last, replay_only=True, owner_authenticated=False,
                freeze_order_authenticated=False, durable_trial_committed=False,
                costs_measured=False, credit_authorized=False, adoption_authorized=False,
                **PERMISSIONS)
