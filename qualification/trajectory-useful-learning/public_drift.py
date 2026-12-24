"""Sharp fixed-sample reweighting for integer margins and ratios. No data sources or permissions."""
from dataclasses import dataclass
from fractions import Fraction as F


PLAN = "719ab343cb0097c7ccbf2ac2ae1bbc25a3db0736"
PROTOCOL = "0413cd2d86da52b7d25bcf1201959a2df2e5c56175ee5473da2ac37909ff55ca"
MODELS = ("bounded","concentrated")


def require(condition,message):
    if not condition:
        raise ValueError(message)


def radius(value):
    require(type(value) in (int,F) and 0<=value<=1,"expected an exact radius in [0,1]")
    return F(value)


@dataclass(frozen=True)
class Window:
    """Valid radii are [0, end] or [0, end). None represents the empty set."""
    end: F | None
    included: bool

    def __post_init__(self):
        require(type(self.included) is bool and
                ((self.end is None and not self.included) or
                 (self.end is not None and (radius(self.end)>0 or self.included))),"invalid endpoint")

    def contains(self,r):
        q = radius(r)
        return self.end is not None and (q < self.end or (q == self.end and self.included))


def both(*windows):
    require(windows and all(type(w) is Window for w in windows),"expected at least one window")
    if any(w.end is None for w in windows):
        return Window(None,False)
    end = min(w.end for w in windows)
    return Window(end,all(w.contains(end) for w in windows))


@dataclass(frozen=True)
class Linear:
    center: int
    down: int
    up: int

    def __post_init__(self):
        require(type(self.center) is type(self.down) is type(self.up) is int and
                self.down>=0 and self.up>=0,"invalid linear extrema")

    def limits(self,r):
        q = radius(r)
        return self.center-q*self.down,self.center+q*self.up

    def valid(self,*,strict):
        require(type(strict) is bool,"threshold must specify strictness")
        if self.center < 0 or (strict and self.center == 0):
            return Window(None,False)
        if not self.down or self.center>self.down:
            return Window(F(1),True)
        return Window(F(self.center,self.down),not strict)


def coefficients(values,model):
    require(type(model) is str and model in MODELS and 0<len(values)<=100000
            and all(type(x) is int for x in values),"invalid fixed integer sequence")
    n = len(values)
    total = sum(values)
    if model=="concentrated":
        return Linear(total,total-n*min(values),n*max(values)-total)
    order = sorted(values)
    spread = sum(order[n-n//2:])-sum(order[:n//2])
    return Linear(total,spread,spread)


@dataclass(frozen=True)
class Ratio:
    defined: tuple | None
    zero_possible: bool


def validate(rows,model):
    require(type(model) is str and model in MODELS and 0<len(rows)<=100000
            and all(type(a) is type(b) is int and b>=0 and (b or a==0) for a,b in rows),
            "invalid ratio pairs or model")


def threshold(rows,model,level):
    """All admissible weights must have positive denominator and ratio >= level."""
    validate(rows,model)
    require(type(level) in (F,int),"inexact threshold")
    q = F(level)
    margin = coefficients([a*q.denominator-b*q.numerator for a,b in rows],model)
    denominator = coefficients([b for a,b in rows],model)
    return both(margin.valid(strict=False),denominator.valid(strict=True))


def bounded_ratio(rows,u,v,top,bottom,sign):
    """Fractional optimization. A strict improvement changes the ratio, never revisits it."""
    n = len(rows)
    q = F(top,bottom)
    for _ in range(n*(n-1)+2):
        order = sorted(rows,key=lambda z:sign*(z[0]*q.denominator-z[1]*q.numerator))
        lo,hi = order[:n//2],order[n-n//2:]
        a = v*top+u*(sum(t[0] for t in hi)-sum(t[0] for t in lo))
        b = v*bottom+u*(sum(t[1] for t in hi)-sum(t[1] for t in lo))
        score = sign*(a*q.denominator-b*q.numerator)
        if score==0:
            return q
        require(score>0 and b>0,"invalid optimizer")
        q = F(a,b)
    raise ValueError("too many distinct optimal orders")


def ratios(rows,model,r):
    validate(rows,model)
    q = radius(r)
    n = len(rows)
    top,bottom = map(sum,zip(*rows))
    if bottom==0:
        return Ratio(None,True)
    u,v = q.numerator,q.denominator
    if model=="concentrated":
        candidates = [((v-u)*top+u*n*a,(v-u)*bottom+u*n*b) for a,b in rows]
        values = [F(a,b) for a,b in candidates if b]
        return Ratio((min(values),max(values)),len(values)<n)
    zero = coefficients([b for a,b in rows],model).limits(q)[0]==0
    bounds = tuple(bounded_ratio(rows,u,v,top,bottom,sign) for sign in (-1,1))
    return Ratio(bounds,zero)
