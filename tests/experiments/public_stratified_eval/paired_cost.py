"""A finite, synthetic paired-score experiment. Python 3.10+, standard library only."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import lcm
from struct import Struct

PREVALENCE = F(1,8)
BIAS = F(1,28)
LEVEL_INVERSE = 40
BETS = (4,2,1)  # units of 1/8
RECORD = Struct(">QbbbB")  # synthetic ordinal, stratum, reference, trial, status


def require(cond, label):
    if not cond:
        raise ArithmeticError(label)


@dataclass(frozen=True)
class Law:
    q: F      # trial wins on a high-priority unit
    cold: F   # rate of trial-only failures on other units

    def __post_init__(self):
        require(all(type(x) is F and 0<=x<=1 for x in (self.q,self.cold)), 'law')

    @property
    def mass(self):
        # Keys are high-priority indicator, reference outcome, trial outcome.
        h = PREVALENCE
        equal = (1-h)*(1-self.cold)/2
        return {(1,0,1): h*self.q, (1,1,0): h*(1-self.q),
                (0,0,0):equal, (0,1,1):equal, (0,1,0):(1-h)*self.cold}

    @property
    def gain(self):
        return sum(v*(t-r) for (h,r,t),v in self.mass.items())

    def nonzero(self,method):
        # Return unconditional positive and negative event probabilities.
        p=self.mass
        require(sum(p.values())==1, 'normalization')
        if method=='independent':
            t=sum(v*i for (h,r,i),v in p.items())
            r=sum(v*i for (h,i,t2),v in p.items())
            return (t*(1-r),r*(1-t))
        if method=='paired':
            return (sum(v for (h,r,t),v in p.items() if t>r),
                    sum(v for (h,r,t),v in p.items() if r>t))
        if method.startswith('screen'):
            return PREVALENCE*self.q,PREVALENCE*(1-self.q)
        if method.startswith('focus'):
            return self.q,1-self.q
        raise ValueError('unknown method')


def adjusted_ratio(bias):
    # A normalized score takes values +ratio and -1 on high-priority units.
    d=(1-PREVALENCE)*bias/PREVALENCE
    require(0<=d<1,'strict gain impossible under this bias certificate')
    return (1-d)/(1+d)


class Stream:
    """Integer arithmetic for the three-component mixture. IDs must be checked upstream."""
    def __init__(self,ratio,threshold=LEVEL_INVERSE):
        require(type(ratio) is F and 0<ratio<=1,'ratio')
        require(type(threshold) is int and threshold>1,'threshold')
        self.threshold=threshold
        self.d=8*ratio.denominator
        self.up=tuple(self.d+h*ratio.numerator for h in BETS)
        self.down=tuple(self.d-h*ratio.denominator for h in BETS)
        self.products=(1,)*len(BETS)
        self.den=1
        self.passed=False

    def update(self,sign):
        require(type(sign) is int and sign in (-1,0,1),'sign')
        if not self.passed and sign:
            factors=self.up if sign>0 else self.down
            self.products=tuple(a*b for a,b in zip(self.products,factors))
            self.den*=self.d
            self.passed=sum(self.products)>=len(BETS)*self.threshold*self.den
        return self.passed

    def integer_payload_bound(self,n):
        # Four unsigned magnitudes. No Python object overhead or identity ledger included.
        return sum((pow(k,n).bit_length()+7)//8 for k in self.up+(self.d,))


@lru_cache(maxsize=4096)
def first_winning_count(m,ratio,threshold=LEVEL_INVERSE):
    e=Stream(ratio,threshold)
    target=len(BETS)*threshold*e.d**m
    lo,hi=0,m+1
    while lo<hi:
        k=(lo+hi)//2
        total=sum(u**k*d**(m-k) for u,d in zip(e.up,e.down))
        if total>=target:
            hi=k
        else:
            lo=k+1
    return lo


@dataclass(frozen=True)
class Counts:
    probability: F
    expected_pairs: F
    expected_given_pass: F | None


class StopLaw:
    """Compress all early-stopped event paths without generating a single outcome."""
    def __init__(self,positive,negative,ratio,threshold=LEVEL_INVERSE):
        require(type(positive) is F and type(negative) is F and
                min(positive,negative)>=0 and 0<positive+negative<=1,'probabilities')
        d=lcm(positive.denominator,negative.denominator)
        self.u,self.v=int(positive*d),int(negative*d)
        self.e=self.u+self.v
        self.d=d
        self.ratio,self.threshold=ratio,threshold
        self.live=[1]
        self.totals=[1]
        self.transitions=0
        self.peak_entries=1

    def extend(self,n):
        while len(self.totals)<=n:
            m=len(self.totals)
            cut=first_winning_count(m,self.ratio,self.threshold)
            nxt=[0]*cut
            for k,w in enumerate(self.live):
                if k<cut:
                    nxt[k]+=w*self.v
                if k+1<cut:
                    nxt[k+1]+=w*self.u
            self.transitions+=2*len(self.live)
            self.peak_entries=max(self.peak_entries,len(self.live)+len(nxt)+len(self.totals))
            self.live=nxt
            self.totals.append(sum(nxt))

    def at(self,n):
        require(type(n) is int and n>=1,'positive horizon')
        self.extend(n)
        # For m nonzero events A_m is the integer mass of surviving ordered sign strings.
        # Write D_m for the binomial tail numerator divided by e**(m+1).
        # D_(m-1) = C(n,m) * z**(n-m) + e*D_m. This avoids per-term rational division.
        survival=work=tail=0
        z=self.d-self.e
        null_power=choose=1
        for m in range(n,-1,-1):
            coeff=choose*null_power
            survival+=coeff*self.totals[m]
            work+=tail*self.totals[m]
            tail=coeff+self.e*tail
            if m:
                choose=choose*m//(n-m+1)
                null_power*=z
        total=self.d**n
        require(tail==total,'binomial normalization')
        prob=1-F(survival,total)
        expected=F(work*self.d,total)
        condition=(expected-n*(1-prob))/prob if prob else None
        require(1<=expected<=n and (condition is None or 1<=condition<=n),'stopping cost')
        return Counts(prob,expected,condition)

    def at_least(self,n,target=F(4,5)):
        """Smallest cap at which the decision probability reaches target, or None."""
        require(0<target<=1,'target')
        lo,hi=0,n+1
        while hi-lo>1:
            m=(lo+hi)//2
            if self.at(m).probability>=target:
                hi=m
            else:
                lo=m
        return hi if hi<=n else None


def audit_length(bias=BIAS,threshold=LEVEL_INVERSE):
    require(0<bias<1 and threshold>1,'audit design')
    n=1
    while (1-bias)**n*threshold>1:
        n+=1
    return n


METHODS=('independent','paired','screen_equal','focus_equal','screen_bound',
         'focus_bound','focus_audit')


def run(law,method,world_cap=512):
    require(method in METHODS,'method')
    audit=method=='focus_audit'
    screened=method.startswith('screen')
    independent=method=='independent'
    certified=method.endswith('_bound')
    exact=method.endswith('_equal')
    valid=(not exact or law.cold==0) and (not certified or law.cold<=BIAS)
    ratio=adjusted_ratio(BIAS) if audit or certified else F(1)
    cold_cap=audit_length() if audit else 0
    n=(world_cap-cold_cap)//(2 if independent else 1)
    engine=StopLaw(*law.nonzero(method),ratio)
    out=engine.at(n)
    # Audit requires no observed adverse unit among all scheduled cold samples.
    cold_success=(1-law.cold)**cold_cap
    cold_cost=(1-cold_success)/law.cold if law.cold else F(cold_cap)
    hot_cost=cold_success*out.expected_pairs
    prob=cold_success*out.probability
    worlds=cold_cost+(2 if independent else 1)*hot_cost
    pairs=cold_cost+(PREVALENCE if screened else 1)*hot_cost
    updates=hot_cost*sum(law.nonzero(method))
    conditional=(cold_cap+(2 if independent else 1)*out.expected_given_pass
                 if prob else None)
    target=F(4,5)
    event_cap=(engine.at_least(n,target/cold_success) if cold_success>=target else None)
    target_cap=(cold_cap+(2 if independent else 1)*event_cap if event_cap else None)
    if valid and law.gain<=0:
        require(prob<=F(1,LEVEL_INVERSE),'false pass control')
    require(1<=worlds<=world_cap and pairs<=worlds,'budget')
    def display(x):
        return round(float(x),10) if x is not None else None
    return dict(method=method,assumptions_satisfied=valid,pass_probability=display(prob),
        nonpass_probability=float(1-prob),expected_worlds=display(worlds),
        expected_worlds_if_pass=display(conditional),
        mean_model_calls=display(2*pairs),mean_screened_units=display(hot_cost if screened else 0),
        mean_bet_updates=display(updates),mean_log_bytes=display(RECORD.size*worlds),
        first_80pct_world_cap=target_cap if valid else None,
        integer_state_bytes_upper=Stream(ratio).integer_payload_bound(n),
        enumerator_peak_integer_entries=engine.peak_entries,
        enumerator_sign_transitions=engine.transitions)
