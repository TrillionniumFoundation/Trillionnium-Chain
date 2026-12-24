"""Post-plan deterministic sensitivity to unseen coalition values, without probability claims."""
from fractions import Fraction as F
from itertools import combinations

import public_budget_exact as exact
import public_budget_sample as sample
from public_group import check


def halves(left, right=None):
    """Separate the positive and negative coefficients of the Shapley linear functional."""
    p = exact.width(left)
    q = 0 if right is None else exact.width(right)
    scale, weights = exact.coefficients(p+q)
    group = [] if right is None else exact.buckets(right)
    positive, negative = [0]*p, [0]*p
    for mask,t in enumerate(left):
        k = mask.bit_count()
        totals = [t] if not group else list(exact.sums(t,group))
        plus = sum(weights[k-1+j]*v for j,v in enumerate(totals)) if k else 0
        minus = sum(weights[k+j]*v for j,v in enumerate(totals)) if k < p else 0
        for i in range(p):
            if mask >> i & 1:
                positive[i] += plus
            else:
                negative[i] += minus
    return [(F(a,scale),F(b,scale)) for a,b in zip(positive,negative,strict=True)]


def enclose(bounds, other=None):
    if other is None:
        p,q = [halves(v) for v in bounds]
    else:
        p,q = [halves(v,u) for v,u in zip(bounds,other,strict=True)]
    result = [(a-d,c-b) for (a,b),(c,d) in zip(p,q,strict=True)]
    check(all(lo <= hi for lo,hi in result), "reversed interval")
    return result


def intervals(n, seen, regional, controls, unit):
    check(n in (6,24), "unknown scale")
    only_zero = [(F(), F())]*12
    for role in range(2):
        layers = []
        for d in range(2):
            use = range(4096) if n == 24 else tuple(65*i for i in range(64))
            layer = tuple([regional[d][m][role] if (d,m) in seen else bound for m in use]
                          for bound in (0,unit))
            layers.append(layer)
        a,b = layers
        x,y = [tuple([t-controls[d] for t in values] for values in layer)
               for d,layer in enumerate(layers)]
        if n == 24:
            yield enclose(x,y)+enclose(y,x)
            yield enclose(a)+only_zero
            yield only_zero+enclose(b)
        else:
            yield enclose(tuple([min(u,v) for u,v in zip(l,r,strict=True)]
                                for l,r in zip(x,y,strict=True)))
            yield enclose(a)
            yield enclose(b)


def audit(bands, truth, unit):
    check(all(a <= x <= b for (a,b),x in zip(bands,truth,strict=True)), "exact target outside bound")
    return dict(strict_signs=sum(a > 0 or b < 0 for a,b in bands),
                known_zero=sum(a == b == 0 for a,b in bands),
                strict_pairs=sum(a > d or c > b for (a,b),(c,d) in combinations(bands,2)),
                mean_width_ppm=round(float(sum(b-a for a,b in bands)/(len(bands)*unit))*1e6,6))


def sensitivity(signed, regional, controls, score, unit, estimates):
    result = {}
    for n in (6,24):
        stages = {}
        memo = {}
        for method in sample.METHODS:
            row = estimates[str(n)][method]
            expected = {int(k):v["first"]["evaluations"] for k,v in row["fixed"].items()}
            for record in row["first_budget"]:
                if record["paths"]:
                    expected[record["paths"]] = record["evaluations"]
            masks = set()
            stages[method] = {}
            length = 0
            for order in sample.orders(n,0):
                group = [order] if method == sample.METHODS[0] else [order,order[::-1]]
                for path in group:
                    masks.update(sample.path(path,score)[1])
                    length += 1
                if length in expected:
                    check(len(masks) == expected[length], "unstable budget prefix")
                    key = frozenset(masks)
                    if key not in memo:
                        bands = intervals(n,masks,regional,controls,unit)
                        memo[key] = [audit(b,t,unit) for b,t in zip(bands,signed[n],strict=True)]
                    stages[method][str(length)] = dict(evaluations=len(masks), metrics=memo[key])
                if length == sample.LENGTHS[-1]:
                    break
        result[str(n)] = stages
    return result
