"""Deterministic local read budgets. All projections are in rational accuracy ticks."""
from fractions import Fraction as F
from math import comb

import public_prefix as rules
from public_extreme import CHUNK, Prefix
from public_group import check

PLAN = "66e196d71b2adad4fbfb396541662ed3b1218c14"
PROTOCOL = "e692da1b421973403db5effcfbdaa411fcdc98977ba58469c46417f189d89344"
LEVELS = (F(), F(1,4), F(1,2), F(2,3), F(4,5), F(9,10), F(1))
METHODS = ("rounds","width")
CPU_CAPS = (1,2,3,4,6,10)


def width(projected):
    total = F()
    for intervals in projected:
        check(bool(intervals) and all(l <= h for l,h in intervals),"nonempty exact projection")
        total += sum(h-l for l,h in intervals)/F(len(intervals))
    return total


def weights(x,lower,upper):
    """Per-mask contribution to mean single width plus mean pair width, before any suffix reads."""
    m = rules.oracle.width(x)
    check(m >= 2 and rules.oracle.width(lower) == rules.oracle.width(upper) == m
          and all(l <= h for l,h in zip(lower,upper)), "wrong projection inputs")
    scale,w = rules.oracle.coefficients(2*m)
    buckets = rules.oracle.buckets(x)
    maximum = max(x)
    result = []
    for mask,(l,h) in enumerate(zip(lower,upper)):
        if l >= maximum or l == h:
            result.append(F())
            continue
        size = mask.bit_count()
        gap = [b-a for a,b in zip(rules.oracle.sums(l,buckets),rules.oracle.sums(h,buckets))]
        inc = sum(w[k+size-1]*v for k,v in enumerate(gap)) if size else 0
        out = sum(w[k+size]*v for k,v in enumerate(gap)) if size<m else 0
        singles = F(size*inc + (m-size)*out,scale*m)
        differences = F(size*(m-size)*(inc+out),scale*comb(m,2))
        result.append(singles+differences)
    check(all(v>=0 for v in result),"negative uncertainty")
    return result


def pivot(height):
    check(type(height) is int and 1 <= height <= 2048,"unsupported panel")
    return (7*height//(8*CHUNK))*CHUNK


def pending(p,cut):
    return [i for i,k in enumerate(p.offsets) if k < p.width and p.lower[i] < cut]


def schedule(p,cut):
    p.verify()
    ids = pending(p,cut)
    base = pivot(p.width)
    check(all(p.offsets[i] == base for i in ids) and max(p.offsets) <= base,"not a pivot")
    caps = {}
    for ratio in LEVELS:
        # Small panels may produce several threshold names at one budget.
        count = len(ids)*ratio.numerator//ratio.denominator
        cap = p.rows+count*(p.width-base)
        caps.setdefault(cap,[]).append(str(ratio))
    return caps


def ordering(p,x,method,reverse=False):
    check(type(reverse) is bool and method in METHODS and len(p.lower) == len(x), "invalid policy")
    ids = pending(p,max(x))
    if method == "rounds":
        return ids[::-1] if reverse else ids
    portions = weights(x,p.lower,p.upper)
    return sorted(ids,key=lambda i:(-portions[i],-i if reverse else i))


def send(p,reader,masks,step):
    ids = sorted(masks)
    start = p.offsets[ids[0]]
    end = start+step
    p.add(ids,start,end,reader(ids,start,end))


def advance(p,reader,cut,order,method,cap):
    """Finish priority masks in affordable batches or serve one round at a time."""
    check(type(cap) is int and p.rows <= cap <= len(p.offsets)*p.width and method in METHODS,
          "invalid row budget")
    check(all(type(i) is int and 0 <= i < len(p.offsets) for i in order)
          and len(set(order)) == len(order) and set(pending(p,cut)) <= set(order),"invalid queue")
    while p.rows < cap:
        live = [i for i in order if p.offsets[i] < p.width and p.lower[i] < cut]
        if not live:
            break
        left = cap-p.rows
        if method == "rounds":
            # A checkpoint may land inside a 16-row block. Respect the same canonical order.
            first = min(p.offsets[i]//CHUNK for i in live)
            queue = [i for i in live if p.offsets[i]//CHUNK == first]
            start = p.offsets[queue[0]]
            common = []
            for i in queue:
                if p.offsets[i] != start:
                    break
                common.append(i)
            step = min(p.width-start,CHUNK-start%CHUNK,left)
            send(p,reader,common[:left//step],step)
        else:
            # The first k masks fit even if no early saturation occurs. After saving rows,
            # refill from exactly the next mask. At most one live mask is partially processed.
            first = live[0]
            begin = p.offsets[first]
            chunk = min(CHUNK-begin%CHUNK,p.width-begin,left)
            if left < p.width-begin or begin != pivot(p.width):
                send(p,reader,[first],chunk)
                continue
            affordable = live[:left//(p.width-begin)]
            for start in range(begin,p.width,CHUNK):
                if not affordable:
                    break
                send(p,reader,affordable,min(CHUNK,p.width-start))
                affordable = [i for i in affordable if p.lower[i] < cut]
    p.verify()
    check(p.rows <= cap and (p.rows == cap or not pending(p,cut)), "partial policy")


def measure(p,x,unit):
    projected = rules.project(x,p.lower,p.upper)
    result = rules.summary(projected,unit)
    result.update(remaining=len(pending(p,max(x))),full_masks=p.offsets.count(p.width),
                  rows=p.rows,width_ppm=round(float(width(projected)*10**6/unit),9))
    return projected,result


def classify_cpu(rows):
    used = [r["cpu_ns"] for r in rows]
    check(all(type(t) is int and t>0 for t in used) and used == sorted(used),"nonmonotone timing")
    return {str(sec):max((r["cap"] for r in rows if r["cpu_ns"] <= sec*10**9),default=None)
            for sec in CPU_CAPS}
