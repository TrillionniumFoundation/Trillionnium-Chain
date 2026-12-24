"""Prospective local rule only. No archive import, authority, identities or reward."""
from dataclasses import dataclass
from fractions import Fraction as F

import public_allocate as rule
from public_group import check


@dataclass(frozen=True)
class Panel:
    # Opaque controller-local slots and immutable revision. The controller must separately
    # verify ownership, disjoint data, independent fits, completed opposite scores and pins.
    revision: str
    opposite_slots: tuple
    target_slots: tuple
    unit: int
    target_control: int
    input_maxima: tuple
    opposite_values: tuple
    fraction: F
    method: str = "width"

    def verify(self):
        check(type(self.revision) is str and 0 < len(self.revision) <= 256 and
              all(type(v) is tuple for v in (self.opposite_slots,self.target_slots,self.input_maxima,
                                              self.opposite_values)), "mutable or missing profile")
        m = len(self.opposite_slots)
        slots = self.opposite_slots+self.target_slots
        check(2 <= m <= 12 and len(self.target_slots)==m and len(self.opposite_values)==1<<m
              and all(type(k) is int and k >= 0 for k in slots) and len(set(slots))==2*m,
              "wrong ownership model")
        check(type(self.unit) is type(self.target_control) is int and self.unit>0
              and all(type(v) is int for v in self.opposite_values), "unknown tick scale")
        check(1 <= len(self.input_maxima) <= 2048 and all(type(t) is int and t>0 for t in self.input_maxima)
              and tuple(sorted(self.input_maxima,reverse=True)) == self.input_maxima
              and sum(self.input_maxima) <= self.unit, "missing histogram")
        check(type(self.fraction) is F and self.fraction in rule.LEVELS
              and type(self.method) is str and self.method in rule.METHODS, "unregistered policy")
        return m


def observe(panel,current,score):
    """Single evaluation, one fraction fixed by the trusted controller before any scores."""
    check(type(panel) is Panel and callable(current) and callable(score),"invalid local adapter")
    m = panel.verify()
    def verify():
        check(current(panel) is True, "stale, withdrawn or unverified panel")
    def read(ids,begin,end):
        verify()
        result = score(panel,tuple(ids),begin,end)
        verify()
        check(type(result) is tuple,"expected immutable local block sums")
        return result

    verify()
    state = rule.Prefix.initial(m,panel.input_maxima,panel.target_control)
    values = panel.opposite_values
    cut = max(values)
    for begin in range(0,rule.pivot(state.width),rule.CHUNK):
        ids = rule.pending(state,cut)
        if not ids:
            break
        end = begin+rule.CHUNK
        state.add(ids,begin,end,read(ids,begin,end))
    caps = rule.schedule(state,cut)
    cap, = [k for k,labels in caps.items() if str(panel.fraction) in labels]
    order = rule.ordering(state,values,panel.method)
    rule.advance(state,read,cut,order,panel.method,cap)
    _,summary = rule.measure(state,values,panel.unit)
    verify()
    return dict(schema="prospective-local-width-v1",plan=rule.PLAN,method=panel.method,
                fraction=str(panel.fraction),target_cap=cap,**summary,
                credit=False,admission=False,reward=False,production=False)
