"""Two-slot, fixed-task attribution diagnostics. No account or settlement interface."""
from dataclasses import dataclass
from fractions import Fraction as F


PROTOCOL = "85e66257ce28b00625d546a1dee7150ed481cc9b7cbde197fe349949bde02b0d"
SLOTS = ("gpt", "claude")
METRICS = ("joint_margin", "domain_margin")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _key(source, slot):
    check(type(source) is str and source and type(slot) is str and slot in SLOTS,
          "unknown task or teacher")
    return source, slot


def _signature(row):
    # Preserve multiplicity of equal features from different registered events.
    check(type(row.sample) is str and row.sample and row.success is True
          and type(row.parallel) is bool and type(row.y) is int and row.y >= 0
          and type(row.x) is tuple and len(row.x) == 64
          and all(type(x) is int and x in (0, 1) for x in row.x), "invalid projection")
    return (row.sample, *_key(row.source, row.teacher), row.x, row.y, row.parallel)


class Inventory:
    """The trusted original archive fixes all slots, including empty ones."""
    def __init__(self, sources, original):
        self._expected = {_key(s, t): set() for s in sources for t in SLOTS}
        check(len(self._expected) == 2*len(sources) > 0, "duplicate or empty roster")
        seen = set()
        for row in original:
            record = _signature(row)
            key = record[1:3]
            check(key in self._expected and record[0] not in seen, "unbound or duplicate event")
            self._expected[key].add(record)
            seen.add(record[0])
        self._accepted = set()

    def submit(self, source, teacher, rows):
        key = _key(source, teacher)
        check(key in self._expected, "unbound slot")
        expected = self._expected[key]
        rows = tuple(rows)
        check(len(rows) == len(expected) and {_signature(row) for row in rows} == expected,
              "changed or incomplete slot")
        first = key not in self._accepted
        self._accepted.add(key)
        return first

    def finish(self):
        check(self._accepted == self._expected.keys(), "pending slots")
        # Compute only from the trusted original rows after all submissions match.
        return len(self._accepted)


@dataclass(frozen=True)
class Split:
    joint: F
    delete: tuple
    signed: tuple

    @property
    def separate(self):
        return sum(self.delete)

    @property
    def bias(self):
        return self.separate-self.joint

    def clip_gap(self, pair):
        return sum(max(F(0), x) for x in pair)-max(F(0), self.joint)


def analyze(none, gpt, claude, full):
    """Absolute values, in order of retained slots. Keep all arithmetic exact."""
    args = (none, gpt, claude, full)
    check(all(type(x) in (int, F) for x in args), "non-exact score")
    n, g, c, f = map(F, args)
    deleted = (f-c, f-g)
    signed = ((g-n+f-c)/2, (c-n+f-g)/2)
    item = Split(f-n, deleted, signed)
    check(sum(signed) == item.joint and all(phi == d-item.bias/2
          for phi, d in zip(signed, deleted, strict=True)) and item.clip_gap(signed) >= 0,
          "invalid additive decomposition")
    return item


def normalized(values, budget):
    """Synthetic budget, in exact units. Return the unallocated balance as well."""
    check(type(budget) in (int, F) and budget >= 0, "invalid budget")
    values = tuple(values)
    check(all(type(x) in (int, F) for x in values), "non-exact weights")
    positive = [max(F(0), x) for x in values]
    total = sum(positive, F(0))
    shares = tuple(F(budget)*x/total if total else F(0) for x in positive)
    return shares, F(0) if total else F(budget)


def budget_check(items):
    """Caller supplies one item per frozen task after inventory completion."""
    envelopes, reserve = normalized([x.joint for x in items], 1)
    active = 0
    for item, cap in zip(items, envelopes, strict=True):
        inside, unspent = normalized(item.signed, cap)
        check(unspent == 0 and all(0 <= x <= cap for x in inside) and sum(inside) == cap,
              "task envelope exceeded")
        active += cap > 0
    check(sum(envelopes)+reserve == 1, "total envelope")
    return dict(tasks=len(items), positive_envelopes=active, reserved_units=int(reserve),
                total_units=1, within_task_conserved=True)


def ppm(x):
    return round(x*1_000_000_000)/1000


def summarize(items):
    check(items, "no tasks")

    def stats(values):
        return dict(positive=sum(x > 0 for x in values), zero=values.count(0),
                    negative=sum(x < 0 for x in values), mean_ppm=ppm(sum(values)/len(values)))

    def sign(x):
        return (x > 0)-(x < 0)

    return dict(tasks=len(items), joint=stats([x.joint for x in items]),
                separate=stats([x.separate for x in items]), bias=stats([x.bias for x in items]),
                mean_absolute_bias_ppm=ppm(sum(abs(x.bias) for x in items)/len(items)),
                unequal_sign=sum(sign(x.joint) != sign(x.separate) for x in items),
                opposite_sign=sum(x.joint*x.separate < 0 for x in items),
                deletion_clip_gap=stats([x.clip_gap(x.delete) for x in items]),
                signed_clip_gap=stats([x.clip_gap(x.signed) for x in items]),
                offsetting_signed=sum(x.signed[0]*x.signed[1] < 0 for x in items))
