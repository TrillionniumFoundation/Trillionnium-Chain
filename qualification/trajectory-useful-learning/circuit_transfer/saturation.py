"""Use both endpoints of the same deployed clip in the statistical bound."""
from functools import lru_cache
import json
import dense as d
from dense import F,N,SCALE,t


def top(n,p,v,w,z):
    a = 1+p*(z-1)
    tilted = p*z/a
    left = 1-t.tail_range(n,p,v)[0]
    right = z**w*t.tail_range(n,p,v+w)[1]
    middle = a**n/z**v*(t.tail_range(n,tilted,v)[1]-t.tail_range(n,tilted,v+w)[0])
    y = left+middle+right
    return F(t.ceil(y.numerator*SCALE,y.denominator),SCALE)


@lru_cache(None)
def change(i,v,c,w):
    n,p,h = t.EVENTS[i]
    z = 1+F(c,1000)
    new = t.log_bounds(top(n,p,v,w,z))[1]
    return t.exponential(i,v,c)[0]-new


def costs(m,f):
    r = t.ceil(m*f.numerator,f.denominator)
    a,b = [d.geometry(m,r,n) for n in (N,d.PILOT)]
    params = t.KNOBS[f]
    forms = []
    for i,(v,c) in enumerate(params):
        log,need,penalty,step = d.terms(i,v,c,m,r,a if i<2 else b,f)
        if i<2:
            log -= m*change(i,v,c,penalty)
        forms.append((log,need,penalty,step))
    return forms


def certify(m,f):
    forms = costs(m,f)
    # Independently walk the integer boundary in increasing order.
    for i in range(m+1):
        trial = d.costs(forms,i)
        if not trial["sufficient"]:
            return dict(m=m,r=t.ceil(m*f.numerator,f.denominator),fraction=str(f),base=d.costs(forms,0),
                        accepted=d.costs(forms,i-1) if i else None,first_unproven=trial)
    raise ValueError("no finite boundary")


def run():
    return dict(scale=SCALE,rows=[certify(m,f) for f in t.KNOBS for m in t.SIZES],production=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
