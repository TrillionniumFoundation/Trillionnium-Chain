"""Validate fresh lease lifetimes on all successful steps and native cancellations."""
from collections import Counter

from verify_lease import check


def row(height):
    return [2*height+1,height+1,height,height+1]


def complete(heads):
    calls=[0]*4
    opened=[0]*4
    for h in heads:
        for k,n in enumerate(row(h)):
            calls[k]+=n
            opened[k]+=int(n>0)
    return calls+opened


def partial(sequence):
    # An inactive delta cursor remains open through progress checks. A
    # statement is reused only after the previous query's borrow ends.
    opens=Counter()
    active=None
    total=Counter()
    for c in sequence:
        if c=="progress":
            yield total.copy(),opens.copy()
        elif c=="close":
            check(active=="D","one delta cursor")
            active=None
        else:
            check(active is None,"no overlaid query on this walk")
            total[c]+=1
            if not opens[c]:
                opens[c]+=1
            if c=="D":
                active=c
    check(active is None,"normal cursor release")
    yield total,opens


def events(counts):
    for level in reversed(range(len(counts))):
        yield "progress"
        yield "R"
        yield "B"
        if level:
            yield "P"
        yield "progress"
        yield "D"
        for _ in range(counts[level]//256):
            yield "progress"
        yield "progress"
        yield "close"
        yield "progress"
        if level:
            yield "R"


def finite():
    from itertools import product
    counts=0
    checked=0
    for height in range(5):
        for tail in product((0,1,255,256,257,512),repeat=height):
            widths=[0,*tail]
            states=list(partial(events(widths)))
            check(len(states)==4*(height+1)+sum(n//256 for n in widths)+1,"all callback stops")
            for calls,opened in states:
                check(sum(opened.values())<=4 and set(calls)==set(opened),"fresh lease per class")
                checked+=1
            check([bucket.get(k,0) for bucket in states[-1] for k in "RBPD"]==complete([height]),
                  "final counts")
            counts+=1
    return dict(shapes=counts,stops_and_normal_returns=checked)


def native_cuts(data):
    from native_tests import events as captured
    cases=data["cases"]
    visits=captured(cases[1])
    cancelled=[r for r in visits if not r[1]]
    check([r[2] for r in cancelled]==[*range(1,14),*range(1,21)],"all cuts in two actual append walks")
    # Each path contains one non-genesis and one genesis step, both
    # below 256 rows, then the anchor. Only the four loop classes are
    # leased, so every anchor callback has the same final core counts.
    before_anchor=list(partial(events([0,1])))
    for item in cancelled:
        state=before_anchor[min(item[2]-1,len(before_anchor)-1)]
        check(item[3:]==[bucket.get(k,0) for bucket in state for k in "RBPD"],
              "actual lease prefix at this stop")
    return len(cancelled)


def panels(data):
    reports={}
    for group,(x,m) in data.items():
        phase_counts=Counter()
        rows=x["tail"]["trace"]
        for entry,measured in zip(rows,x["tail"]["meters"],strict=True):
            h=entry[0]
            admit,activate=measured[:2]
            # The residuals were observed on the smoke pair. They are
            # fixture predictions and are not universal graph constants.
            check(admit[2]==8*h+21 and activate[2]==4*h+16,"held-out progress prediction")
            if group.endswith("_leased"):
                check(admit[3:]==complete([h,h-1]) and activate[3:]==complete([h]),"each new walk")
            phase_counts["callbacks"]+=admit[2]+activate[2]
            phase_counts["core_reads"]+=15*h+4
            phase_counts["lease_checkouts_if_enabled"]+=12
        n=len(rows)
        base=len(x["rows"])
        heights=n*(2*base+n+1)//2
        check(phase_counts["callbacks"]==12*heights+37*n,"sum of progress counts")
        check(phase_counts["core_reads"]==15*heights+4*n,"sum of all four projection reads")
        reports[group]=dict(phase_counts)
    return reports


if __name__=="__main__":
    print(finite())
