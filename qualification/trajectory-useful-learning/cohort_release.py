"""Screen proposed additive releases. Accept source membership only, no values."""
from fractions import Fraction


def _mask(n,ids):
    if type(ids) not in (list,tuple) or any(type(i) is not int or not 0<=i<n for i in ids):
        raise ValueError("invalid source list")
    if len(set(ids))!=len(ids):
        raise ValueError("repeated source")
    return set(ids)


def _rank(rows):
    pivots = {}
    for row in rows:
        x = [Fraction(i) for i in row]
        for j in range(len(x)):
            c = x[j]
            if not c:
                continue
            if j not in pivots:
                pivots[j] = [v/c for v in x]
                break
            x = [a-c*b for a,b in zip(x,pivots[j],strict=True)]
    return len(pivots)


def inspect(n,known,releases):
    if type(n) is not int or n<1 or type(releases) not in (list,tuple):
        raise ValueError("schedule")
    fixed = _mask(n,known)
    free = sorted(set(range(n))-fixed)
    rows = []
    for release in releases:
        ids = _mask(n,release)
        if not ids:
            raise ValueError("empty release")
        rows.append([int(i in ids) for i in free])
    r = _rank(rows)
    isolated = [i for i in free if _rank(rows+[[int(i==j) for j in free]])==r]
    return dict(unknown=len(free),rank=r,isolated=isolated,
                ambiguous=bool(free and rows and not isolated),authorized=False)


def partition(n,size,recipient,final=False):
    if type(size) is not int or size<1 or n%size or not 0<=recipient<n:
        raise ValueError("partition")
    home = recipient//size
    outside = [j for j in range(n) if j//size!=home]
    groups = sorted({i//size for i in outside})
    sets = [outside] if outside else []
    if len(groups)>=2:
        sets += [[i for i in outside if i//size!=g] for g in groups]
    if final:
        sets.append(list(range(n)))
    return sets,len(groups)>=2


def summary(n=8):
    out = {}
    for width in (1,2,4):
        for total in (False,True):
            for extra in (False,True):
                key = f"{width}_final{int(total)}_extra{int(extra)}"
                rows = []
                for p in range(n):
                    plan,viable = partition(n,width,p,total)
                    fixed = [p]+([(p+1)%n] if extra else [])
                    s = inspect(n,fixed,plan)
                    visible = set(range(n)) if total else {j for j in range(n) if j//width!=p//width}
                    # In this fixed design only whole sums for the visible groups are resolved.
                    expected = sorted(i for i in visible-set(fixed) if
                        len([j for j in visible-set(fixed) if j//width==i//width])==1)
                    if s["isolated"]!=expected:
                        raise ValueError("group check")
                    rows.append(dict(recipient=p,known=fixed,inner_training_possible=viable,**s))
                out[key] = rows
    out["single"] = [inspect(n,[p],[list(range(n))]) for p in range(n)]
    return out


if __name__=="__main__":
    import json
    print(json.dumps(summary(),sort_keys=True,indent=2))
