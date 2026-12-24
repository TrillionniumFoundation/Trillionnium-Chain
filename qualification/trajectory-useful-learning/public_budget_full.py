"""Independent audit of every scalar minimum, without sorting or retaining the joint table."""
from bisect import bisect_left, bisect_right
from fractions import Fraction as F
from math import factorial

from public_budget_exact import width
from public_group import check


def joint(left, right):
    """Count marginal coefficients in n! equiprobable orders of n owners."""
    p,q = width(left),width(right)
    n = p+q
    minus = [factorial(k)*factorial(n-1-k) for k in range(n)]+[0]
    change = [v+minus[k-1] for k,v in enumerate(minus)]
    inactive = 0
    acts_left,acts_right = [0]*len(left),[0]*len(right)
    rhs = [(m,m.bit_count(),v) for m,v in enumerate(right)]
    for i,x in enumerate(left):
        size = i.bit_count()
        subtotal = 0
        for j,k,y in rhs:
            value = x if x <= y else y
            inactive -= minus[size+k]*value
            extra = change[size+k]*value
            subtotal += extra
            acts_right[j] += extra
        acts_left[i] = subtotal
    result = []
    for m,acted in ((p,acts_left),(q,acts_right)):
        for i in range(m):
            value = inactive+sum(v for mask,v in enumerate(acted) if mask >> i & 1)
            result.append(F(value,factorial(n)))
    return tuple(result)


def limiting_domains(a,b,unit):
    ordered = sorted(b)
    retail = sum(bisect_left(ordered,x) for x in a)
    airline = sum(len(b)-bisect_right(ordered,x) for x in a)
    return dict(airline=airline,retail=retail,tie=len(a)*len(b)-airline-retail,
                gap_ppm=round((min(b)-max(a))*1e6/unit,6))


def verify(tables, controls, truth, unit):
    size = len(tables[0])*len(tables[1])
    check(size == 1 << 24, "incomplete scalar audit")
    limits = []
    for role in range(2):
        a,b = [[v[role]-floor for v in table] for table,floor in zip(tables,controls,strict=True)]
        limits.append(limiting_domains(a,b,unit))
        check(joint(a,b) == truth[3*role], "explicit joint-coalition disagreement")
    return dict(joint_masks_per_model=size, exact_signed_values_matched=48,
                native_calls=0, joint_table_materialized=False, limiting_domains=limits)
