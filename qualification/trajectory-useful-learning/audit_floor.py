"""Paid-label lower bounds from two laws with the same observable proxy distribution."""
from fractions import Fraction as F
import json
from paired_control import Q,A,logs,need
from randomized_audit import PEERS,plan,study

U=10**12
R=(A+Q)/2
G=(A-Q)/2
P=F(19,20)
ALPHA=F(1,1000)


def kl(a,b,side):
    need(0<a<1 and 0<b<1 and side in (0,1))
    return a*logs(a/b)[side]+(1-a)*logs((1-a)/(1-b))[side]


def floor(x):
    return x.numerator//x.denominator


def lower(eta=None):
    # Each row is (probability of X=1 given W=0, probability of X=1 given W=1).
    if eta is None:
        alt=(A,A)
        null=(Q,Q)
    else:
        need(type(eta) is F and G<eta<1-R)
        large=(eta+G)/2
        small=(eta-G)/2
        null=(small/(1-R),1-large/R)
        alt=(large/(1-R),1-small/R)
        for case in (null,alt):
            need((1-R)*case[0]+R*(1-case[1])==eta)
    for case,p in ((null,Q),(alt,A)):
        need((1-R)*case[0]+R*case[1]==p)
    event=kl(P,ALPHA,0)
    def ratio(budget):
        return floor(event*U/budget)
    pair=[kl(a,b,1) for a,b in zip(alt,null,strict=True)]
    blind=(1-R)*pair[0]+R*pair[1]
    # A clean trial without a proxy costs one label as well.
    need(max(pair)>=blind and blind>=kl(A,Q,0))
    return dict(eta=None if eta is None else str(eta),null=list(map(str,null)),
                strong=list(map(str,alt)),conditional_kl_ceil=[-floor(-v*U) for v in pair],
                adaptive_floor=ratio(max(pair)),blind_floor=ratio(max(blind,kl(A,Q,1))))


def run():
    observed=lower()
    rows=[lower(F(k,1000)) for k in (4,5,10,20,50,100)]
    top=study(64,F(1,250))
    need(rows[0]["blind_floor"]<top["expected_audits"]*U)
    h=plan(1,F())["per_peer"]
    return dict(unit=U,event_kl_floor=floor(kl(P,ALPHA,0)*U),q=str(Q),a=str(A),
                same_proxy=str(R),unrestricted=observed,rows=rows,
                clean_cap=PEERS*h,certified_expected=top["expected_audits"],payment=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
