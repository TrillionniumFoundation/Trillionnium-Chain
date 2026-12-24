"""Finite summaries, exact arithmetic. No sources, identities, processor access or economic decisions."""
from dataclasses import dataclass
from fractions import Fraction as F
from math import ceil,floor

PLAN = "cad93589be3a899f72972c07251bfb1ab86e2adf"
PROTOCOL = "5bb74baec9260d0cbb903f7b440a783c5e145b3d57635adeb54c81b7e20cdb7a"


def require(value,message):
    if not value:
        raise ValueError(message)


def exact(value):
    require(type(value) in (int,F),"unknown or inexact utility")
    return F(value)


def natural(value):
    require(type(value) is int and value >= 0,"expected nonnegative count")
    return value


@dataclass(frozen=True)
class Band:
    count: int
    minimum: int
    maximum: int
    increment: F

    def __post_init__(self):
        require(natural(self.minimum)<=natural(self.maximum)<=natural(self.count),
                "inconsistent eligibility")
        exact(self.increment)


@dataclass(frozen=True)
class Bounds:
    relative: tuple
    absolute: tuple


def envelope(bands,eligible,chosen,*,baseline,processing):
    """Eligibility counts unknown within bands, selection unknown among eligible units."""
    require(type(bands) is tuple and 0<len(bands)<=4096 and all(type(v) is Band for v in bands),
            "unrecognized categories")
    require(natural(chosen)<=natural(eligible)
            and sum(v.minimum for v in bands)<=eligible<=sum(v.maximum for v in bands),
            "infeasible population")
    base,fee = exact(baseline),exact(processing)
    require(fee>=0,"negative charge")
    def endpoint(reverse):
        spare = eligible-sum(v.minimum for v in bands)
        left = chosen
        value = -fee
        for band in sorted(bands,key=lambda v:v.increment,reverse=reverse):
            assign = min(spare,band.maximum-band.minimum)
            use = min(left,band.minimum+assign)
            value += use*band.increment
            left -= use
            spare -= assign
        require(left==spare==0,"unresolved allocation")
        return value
    relative = endpoint(False),endpoint(True)
    return Bounds(relative,tuple(base+v for v in relative))


@dataclass(frozen=True)
class Nested:
    available: int
    correct: int
    subset_correct: int
    target_count: int

    def __post_init__(self):
        require(natural(self.subset_correct)<=natural(self.correct)<=natural(self.available)
                and 0<natural(self.target_count) and self.subset_correct<=self.target_count,
                "inconsistent nested totals")

    def limits(self,k):
        require(0<natural(k)<=self.available,"zero or impossible selection")
        def interval(s):
            return max(0,k-(self.available-s)),min(k,s)
        return interval(self.correct),interval(self.subset_correct)

    def windows(self,precision,coverage):
        """Inclusive ranges of positive selection counts satisfying both inequalities."""
        p,r = exact(precision),exact(coverage)
        require(0<=p<=1 and 0<=r<=1,"invalid thresholds")
        quota = ceil(r*self.target_count)
        if self.subset_correct<quota or self.available==0:
            return None,None
        best_end = min(self.available,floor(self.correct/p)) if p else self.available
        best_start = max(1,quota)
        if best_start>best_end:
            return None,None
        needed = [1]
        if quota:
            needed.append(self.available-self.subset_correct+quota)
        if p==1:
            if self.correct<self.available:
                return (best_start,best_end),None
        elif p:
            needed.append(ceil((self.available-self.correct)/(1-p)))
        start = max(needed)
        return (best_start,best_end),((start,self.available) if start<=self.available else None)


@dataclass(frozen=True)
class FixedDesign:
    """An assumption supplied externally. Independent groups, known deterministic bounds, one look."""
    groups: int
    minimum: F
    maximum: F
    comparisons: int
    risk: F

    def __post_init__(self):
        require(natural(self.groups)>0 and natural(self.comparisons)>0
                and exact(self.minimum)<exact(self.maximum) and 0<exact(self.risk)<1,
                "invalid external design")


def conditional_positive(total_lower,design):
    """Conditional one-sided statement about the mean group increment. None without a design."""
    if design is None or total_lower is None:
        return None
    require(type(design) is FixedDesign,"missing design")
    lower = exact(total_lower)
    n = design.groups
    a,b = exact(design.minimum),exact(design.maximum)
    require(n*a <= lower <= n*b,"inconsistent group bound")
    power = (ceil(F(design.comparisons)/design.risk)-1).bit_length()
    return lower>0 and 2*lower*lower > n*(b-a)**2*power
