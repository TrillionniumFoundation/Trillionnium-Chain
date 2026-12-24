"""Finite populations committed before disclosure. Research-only, synthetic replay."""
from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256

import capacity_v3 as history
from capacity_v3_finite_math import FIXED, RANDOM, PairedPrefix
import useful_learning_gate as gate


NS = "trajectory-useful-learning/capacity-v3/finite-synthetic"
PROTOCOL = "462ac85e4fc4b3adf3e57fa860698ef1afd997ebe93062489801f59c00c37f81"


def protocol():
    raw = (history.HERE / "capacity_v3_finite_preregistration.md").read_bytes()
    gate.require(sha256(raw).hexdigest() == PROTOCOL, "changed finite-population protocol")
    return PROTOCOL


def task(task_root, mode=FIXED):
    gate.root(task_root)
    gate.require(type(mode) is str and mode in (FIXED, RANDOM), "sampling mode")
    return gate.digest([NS, PROTOCOL, mode, task_root])


@dataclass(frozen=True)
class Open:
    plan: gate.Plan
    task_root: str
    mode: str = FIXED


@dataclass(frozen=True)
class Manifest:
    groups: tuple
    outcome_roots: tuple


@dataclass(frozen=True)
class Reveal:
    row: gate.Observation
    nonce: str
    # In random mode this is a zero-based slot in a shrinking stratum array.
    slot: int | None = None


@dataclass(frozen=True)
class Observe:
    batch: tuple


def commitment(row, nonce):
    gate.root(nonce)
    gate.require(type(row) is gate.Observation, "paired observation")
    gate.root(row.group_root)
    gate.integer(row.candidate_loss_ppm, 0, gate.SCALE, "candidate loss")
    refs = row.reference_losses_ppm
    gate.require(type(refs) is tuple and len(refs) == 2, "paired references")
    for loss in refs:
        gate.integer(loss, 0, gate.SCALE, "reference loss")
    return gate.digest([NS, "outcome", nonce, asdict(row)])


def genesis(policy):
    return history.Pin(0, gate.digest([NS, protocol(), history.genesis(policy).root]))


def extend(pin, event):
    history._pin(pin, 65_535)
    gate.require(type(event) in (Open, history.Reserve, Manifest, Observe, history.Stop,
                                 history.Abort, history.Close), "finite event type")
    return history.Pin(pin.count + 1, gate.digest([NS, asdict(pin), type(event).__name__,
                                                  asdict(event)]))


def draw_genesis(policy):
    return history.Pin(0, gate.digest([NS, "draws", genesis(policy).root]))


def draw_extend(pin, manifest_pin, stratum, slot):
    """A separate external slot record. This arithmetic cannot certify uniformity."""
    history._pin(pin, gate.MAX_GROUPS_PER_TRIAL - 1)
    history._pin(manifest_pin, 65_536)
    gate.require(stratum in ("gain", "retain"), "draw stratum")
    gate.integer(slot, 0, gate.MAX_GROUPS_PER_TRIAL - 1, "draw slot")
    return history.Pin(pin.count + 1, gate.digest([NS, "draw", asdict(pin),
                                                  asdict(manifest_pin), stratum, slot]))


class _FiniteReplay(history._Replay):
    """Reuse V3 exposure and attempt handling. Replace all statistical updates."""

    def __init__(self, policy):
        super().__init__(policy)
        self.draw_head = draw_genesis(policy)

    def _reserve(self, event, index):
        super()._reserve(event, index)
        del self.arms  # V3's conditional-mean accounts do not apply to the finite target.
        self.last.pop("first_crossings")
        self.last.update(mode=self.mode, prefix=None)

    def _observe(self, rows, previous):
        gate.require(self.groups is not None and self.challenge_index <= previous,
                     "manifest must already be pinned")
        gate.require(type(rows) is tuple and 0 < len(rows) <= len(self.groups) - self.cursor,
                     "observation prefix length")
        for reveal in rows:
            gate.require(type(reveal) is Reveal, "atomic reveal")
            k = self.cursor % 2
            if self.mode == FIXED:
                gate.require(reveal.slot is None, "fixed order has no draws")
                pos = self.cursor
            else:
                slots = self.slots[k]
                gate.integer(reveal.slot, 0, len(slots) - 1, "remaining draw slot")
                pos = slots[reveal.slot]
                self.draw_head = draw_extend(self.draw_head, self.manifest_pin,
                                             self.groups[pos].stratum, reveal.slot)
                slots[reveal.slot] = slots[-1]
                slots.pop()
            row = reveal.row
            gate.require(commitment(row, reveal.nonce) == self.outcome_roots[pos],
                         "outcome or draw mismatch")
            gate.require(row.group_root == self.groups[pos].group_root, "group mismatch")
            self.prefix.observe(*(loss - row.candidate_loss_ppm for loss in row.reference_losses_ppm))
            self.cursor += 1
        snapshot = self.prefix.snapshot()
        self.last.update(status="observing", observed_groups=self.cursor, prefix=snapshot,
                         statistical_indication=snapshot["current"] in ("statistical_only", "certified"))

    def step(self, event, index, previous, pin):
        if type(event) is Open:
            self.mode = event.mode
            root = task(event.task_root, event.mode)
            super().step(history.Open(event.plan, root), index, previous, pin)
        elif type(event) is Manifest:
            gate.require(type(event.groups) is tuple and type(event.outcome_roots) is tuple
                         and len(event.groups) == len(event.outcome_roots), "manifest size")
            for root in event.outcome_roots:
                gate.root(root)
            gate.require(len(set(event.outcome_roots)) == len(event.groups), "duplicate commitment")
            super().step(history.Challenge(event.groups), index, previous, pin)
            self.manifest_pin = pin
            self.outcome_roots = event.outcome_roots
            n = len(event.groups)
            self.slots = [list(range(i, n, 2)) for i in range(2)]
            self.prefix = PairedPrefix(n // 2, Fraction(self.last["alpha"]), self.mode)
        elif type(event) is Observe:
            super().step(history.Observe(event.batch), index, previous, pin)
        else:
            super().step(event, index, previous, pin)


def review(policy, events, *, previous, expected, draws=None):
    """Read a pinned prefix only. Never accept tail labels as missing observations."""
    pin = genesis(policy)
    gate.require(type(events) is tuple and len(events) <= policy.maximum_operations, "history size")
    history._pin(previous, len(events))
    history._pin(expected, len(events))
    gate.require(expected.count == len(events), "missing history")
    replay = _FiniteReplay(policy)
    for i, event in enumerate(events, 1):
        if pin.count == previous.count:
            gate.require(pin == previous, "stale or substituted prior head")
        pin = extend(pin, event)
        replay.step(event, i, previous.count, pin)
    if previous.count == len(events):
        gate.require(pin == previous, "substituted history")
    gate.require(pin == expected, "owner head mismatch")
    if replay.draw_head.count or draws is not None:
        history._pin(draws, gate.MAX_GROUPS_PER_TRIAL)
        gate.require(draws == replay.draw_head, "independent draw record mismatch")
    exposed = len(replay.denied) + len(replay.exposed)
    return dict(schema=NS, owner=policy.root, pin=asdict(pin), draws=asdict(replay.draw_head),
                studies=replay.ordinal, allocated_alpha_ppm=replay.allocated,
                spent_attempts=replay.spent, exposed_identities=exposed,
                additional_balanced_rounds=history.remaining_rounds(exposed),
                last_attempt=replay.last, replay_only=True, owner_authenticated=False,
                uniformity_authenticated=False, freeze_order_authenticated=False,
                durable_trial_committed=False, costs_measured=False,
                credit_authorized=False, adoption_authorized=False, **history.PERMISSIONS)
