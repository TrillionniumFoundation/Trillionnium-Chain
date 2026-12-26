"""Exact one-sided stopping for a fixed finite paired plan. Standard library only."""
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
from typing import Callable


def require(condition, field):
    if not condition:
        raise ValueError(field)


def unique_fields(fields):
    require(len(dict(fields)) == len(fields), "duplicate field")
    return dict(fields)


def rational(pair):
    require(type(pair) is list and len(pair) == 2 and all(type(v) is int for v in pair),
            "integer numerator and denominator")
    require(pair[0] >= 0 and pair[1] > 0, "nonnegative rational")
    return Fraction(*pair)


def name(token):
    return type(token) is str and bool(token.strip())


@dataclass(frozen=True)
class Option:
    label: str
    raw: int
    net: Fraction
    evaluation_calls: int


@dataclass(frozen=True)
class Slot:
    key: str
    group: str
    options: tuple[Option, ...]


@dataclass(frozen=True)
class Plan:
    baseline: str
    candidate: str
    fixed_charge: Fraction
    strict_margin: Fraction
    call_price: Fraction
    slots: tuple[Slot, ...]

    @classmethod
    def load(cls, path):
        doc = json.loads(Path(path).read_bytes(), object_pairs_hook=unique_fields)
        fields = {"schema","baseline","candidate","fixed_charge","strict_margin",
                  "call_price","slots","outcomes"}
        require(type(doc) is dict and set(doc) == fields and doc["schema"] == "synthetic-paired-plan-v1",
                "plan schema")
        b, c = doc["baseline"], doc["candidate"]
        require(name(b) and name(c) and b != c, "distinct versions")
        price = rational(doc["call_price"])
        options = {}
        require(type(doc["outcomes"]) is dict, "outcomes")
        for label, row in doc["outcomes"].items():
            require(name(label) and type(row) is list and len(row) == 4
                    and all(type(x) is int and x >= 0 for x in row), "nonnegative integer observations")
            old, new, before, after = row
            require(max(old, new) <= 1, "binary scores")
            net = new - old - price * (after - before)
            options[label] = Option(label, new - old, net, before + after)
        slots = []
        require(type(doc["slots"]) is list and doc["slots"], "positive budget")
        for entry in doc["slots"]:
            require(type(entry) is list and len(entry) == 3, "slot")
            key, group, labels = entry
            require(name(key) and (group == "" or name(group)), "slot and group")
            require(type(labels) is list and labels and all(name(k) and k in options for k in labels)
                    and len(labels) == len(set(labels)), "finite support")
            slots.append(Slot(key, group, tuple(options[k] for k in labels)))
        require(len({s.key for s in slots}) == len(slots), "duplicate slot")
        return cls(b, c, rational(doc["fixed_charge"]), rational(doc["strict_margin"]),
                   price, tuple(slots))


@dataclass(frozen=True)
class Decision:
    status: str
    pairs: int
    evaluation_calls: int
    earned_less_fixed: Fraction
    best_possible_final: Fraction | None


class Gate:
    """Prepare suffix supports without seeing any observed outcomes."""

    def __init__(self, plan: Plan):
        self.plan = plan
        self.groups = tuple(sorted({s.group for s in plan.slots}))
        # At each position, store each group's maximum *future* net gain
        # indexed by its remaining aggregate raw score change.
        suffix = [None] * (len(plan.slots) + 1)
        suffix[-1] = {g: {0: Fraction(0)} for g in self.groups}
        for i in reversed(range(len(plan.slots))):
            slot = plan.slots[i]
            g = slot.group
            updated = {}
            for raw, net in suffix[i + 1][g].items():
                for option in slot.options:
                    total = raw + option.raw if g else 0
                    value = net + option.net
                    if total not in updated or value > updated[total]:
                        updated[total] = value
            suffix[i] = {**suffix[i + 1], g: updated}
        self._suffix = suffix

    def _best(self, pairs, earned, retained):
        best = earned
        for group, options in self._suffix[pairs].items():
            allowed = [v for change, v in options.items()
                       if not group or retained[group] + change >= 0]
            if not allowed:
                return None
            best += max(allowed)
        return best

    def evaluate(self, observe: Callable[[str], str]) -> Decision:
        """Request at most one label per slot. Refuse invalid observations."""
        earned = -self.plan.fixed_charge
        retained = {g: 0 for g in self.groups}
        calls = 0
        for i in range(len(self.plan.slots) + 1):
            bound = self._best(i, earned, retained)
            if bound is None:
                return Decision("reject_retention", i, calls, earned, bound)
            if bound <= self.plan.strict_margin:
                return Decision("reject_net", i, calls, earned, bound)
            if i == len(self.plan.slots):
                return Decision("pass", i, calls, earned, bound)
            slot = self.plan.slots[i]
            label = observe(slot.key)
            require(name(label), "missing observation")
            row = next((o for o in slot.options if o.label == label), None)
            require(row is not None, "observation outside registered support")
            earned += row.net
            calls += row.evaluation_calls
            retained[slot.group] += row.raw
        raise RuntimeError("unreachable")
