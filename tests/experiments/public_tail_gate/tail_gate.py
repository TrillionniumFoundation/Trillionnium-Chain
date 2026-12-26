"""Fixed paired trials with pooled finite-support tail loss, Python 3.10+."""
from dataclasses import dataclass
from fractions import Fraction as Q
from math import lcm


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


@dataclass(frozen=True)
class Pair:
    base: int
    trial: int
    base_calls: int
    trial_calls: int

    def __post_init__(self):
        check(all(type(n) is int for n in vars(self).values()), "integer fields")
        check(min(self.base_calls, self.trial_calls) >= 0, "negative calls")


@dataclass(frozen=True)
class Slot:
    name: str
    mass: int
    old: str
    outcomes: tuple[Pair, ...]

    def __post_init__(self):
        check(type(self.name) is str and self.name and type(self.old) is str, "slot names")
        check(type(self.mass) is int and self.mass > 0, "positive integer mass")
        check(type(self.outcomes) is tuple and self.outcomes and
              all(type(x) is Pair for x in self.outcomes), "nonempty paired support")


@dataclass(frozen=True)
class Plan:
    slots: tuple[Slot, ...]
    alpha: Q
    risk: Q
    price: Q
    fee: Q
    margin: Q

    def __post_init__(self):
        check(type(self.slots) is tuple and self.slots and
              all(type(s) is Slot for s in self.slots), "nonempty plan")
        check(len(set(s.name for s in self.slots)) == len(self.slots), "duplicate slot")
        check(all(type(x) is Q for x in (self.alpha,self.risk,self.price,self.fee,self.margin)),
              "use fractions for coefficients")
        check(0 < self.alpha <= 1 and min(self.risk,self.price,self.fee,self.margin) >= 0,
              "invalid coefficients")


@dataclass(frozen=True)
class Bound:
    upper: Q | None  # None means no completion can retain old capabilities.
    exact: bool
    peak: int  # peak entries in either of the two rolling maps


@dataclass(frozen=True)
class Result:
    passed: bool
    reads: int
    work_calls: int
    final_bound: Bound


class Gate:
    """Public method bound() uses only the fixed plan and observed labels."""

    def __init__(self, plan):
        check(type(plan) is Plan, "plan required")
        self.plan = plan
        self.mass = sum(s.mass for s in plan.slots)
        self.base = sorted({x.base for s in plan.slots for x in s.outcomes})
        self.trial = sorted({x.trial for s in plan.slots for x in s.outcomes})
        self.groups = {g:i for i,g in enumerate(sorted({s.old for s in plan.slots if s.old}))}
        a = plan.alpha
        self.above = (a*self.mass)//1
        self.below = ((1-a)*self.mass)//1
        rates = (plan.price, plan.risk, plan.fee, plan.risk/a)
        d = lcm(*(x.denominator for x in rates))
        self.scale = d
        self.price, self.risk, self.fee, self.tail = (int(x*d) for x in rates)

    @staticmethod
    def lookup(slot, label):
        check(type(label) is int and 0 <= label < len(slot.outcomes), "invalid outcome label")
        return slot.outcomes[label]

    def _term(self, s, x, b, c):
        return s.mass * (self.scale*(x.base-x.trial)
                         - self.price*(x.trial_calls-x.base_calls)
                         + self.tail*(max(0,x.base-b)-max(0,x.trial-c)))

    def _offset(self, b, c):
        return self.mass*(self.risk*(b-c)-self.fee)

    def _relaxed(self, slots):
        # For each candidate threshold, upper bound max_completion min_b
        # by min_b max_completion. Discard retention only in this net bound.
        return max(min(self._offset(b,c) + sum(
            max(self._term(s,x,b,c) for x in choices) for s,choices in slots)
                       for b in self.base) for c in self.trial)

    def bound(self, prefix, cap=512):
        check(type(cap) is int and cap >= 0, "nonnegative integer cap")
        check(type(prefix) is tuple and len(prefix) <= len(self.plan.slots), "invalid prefix")
        slots = tuple((s, (self.lookup(s,prefix[i]),) if i < len(prefix) else s.outcomes)
                      for i,s in enumerate(self.plan.slots))
        optimistic = [0]*len(self.groups)
        for s,choices in slots:
            if s.old:
                optimistic[self.groups[s.old]] += s.mass*max(x.base-x.trial for x in choices)
        if any(v < 0 for v in optimistic):
            return Bound(None, True, 0)
        denom = self.scale*self.mass
        complete = len(prefix) == len(slots)
        if complete or cap == 0:
            # At full length each maximum has just one available label.
            return Bound(Q(self._relaxed(slots),denom), complete, 0)
        best = None
        peak = 1
        for c in self.trial:
            for b in self.base:
                states = {(0,0,(0,)*len(self.groups)): self._offset(b,c)}
                for s,choices in slots:
                    nxt = {}
                    j = self.groups.get(s.old)
                    for x in choices:
                        add = self._term(s,x,b,c)
                        for (above,below,raw),value in states.items():
                            hi = above + s.mass*(x.base > b)
                            lo = below + s.mass*(x.base < b)
                            if hi > self.above or lo > self.below:
                                continue
                            change = raw
                            if j is not None:
                                v = raw[j] + s.mass*(x.base-x.trial)
                                change = raw[:j] + (v,) + raw[j+1:]
                            key = hi,lo,change
                            if key not in nxt:
                                if len(nxt) >= cap:
                                    # Never treat a truncated set of completions as an upper bound.
                                    return Bound(Q(self._relaxed(slots),denom),False,cap)
                                nxt[key] = value+add
                            elif value+add > nxt[key]:
                                nxt[key] = value+add
                    states = nxt
                    peak = max(peak,len(states))
                    if not states:
                        break
                for (_,_,raw),value in states.items():
                    if all(v >= 0 for v in raw) and (best is None or value > best):
                        best = value
        if best is None:
            raise ArithmeticError("retention-feasible product needs a baseline quantile")
        return Bound(Q(best,denom),True,peak)

    def run(self, read, cap=512):
        prefix = ()
        calls = 0
        while True:
            bound = self.bound(prefix,cap)
            if bound.upper is None or bound.upper <= self.plan.margin:
                return Result(False,len(prefix),calls,bound)
            if len(prefix) == len(self.plan.slots):
                return Result(True,len(prefix),calls,bound)
            slot = self.plan.slots[len(prefix)]
            label = read(slot.name)
            pair = self.lookup(slot,label)
            calls += pair.base_calls + pair.trial_calls
            prefix += (label,)
