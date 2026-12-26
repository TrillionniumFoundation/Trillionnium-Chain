"""Order-statistic control for abstaining overlays on fixed complete traces."""
from fractions import Fraction
from math import isfinite


def number(x):
    if type(x) not in (float,int) or not isfinite(x):
        raise ValueError("score must be finite")
    return x


def threshold(calibration, rate):
    """None is the closed overlay. Only scores strictly above the cut can fire."""
    if not isinstance(rate,Fraction) or rate<0 or rate>=1:
        raise ValueError("use an exact rate in [0,1)")
    scores = sorted(number(x) for x in calibration)
    keep = (1-rate)*(len(scores)+1)
    k = -(-keep.numerator//keep.denominator)
    return scores[k-1] if k<=len(scores) else None


def fires(x,t):
    return t is not None and number(x)>number(t)


def ceiling(protected, positives, budget):
    """Return an optimal trigger among global thresholds, with hindsight only.

    protected contains one max score per already-correct legacy trace.
    positives contains the score at each correctly ranked new position.
    All positions are fixed. A tied block may not be split.
    """
    if type(budget) is not int or budget<0:
        raise ValueError("nonnegative integer budget")
    risk = sorted((number(x) for x in protected),reverse=True)
    hits = sorted(number(x) for x in positives)
    if budget>=len(risk):
        return dict(all_allowed=True, cut=None, lost=len(risk), hits=len(hits))
    t = risk[budget]
    return dict(all_allowed=False,cut=t,lost=sum(x>t for x in risk),hits=sum(x>t for x in hits))


def leave_one(scores,rate):
    """Number of strict rank errors for every held-out calibration trace."""
    v = [number(s) for s in scores]
    if not v:
        raise ValueError("empty rank set")
    n = len(v)
    actual = sum(fires(x,threshold(v[:i]+v[i+1:],rate)) for i,x in enumerate(v))
    upper = n*rate.numerator//rate.denominator
    if actual>upper:
        raise ArithmeticError("rank count")
    return actual,upper
