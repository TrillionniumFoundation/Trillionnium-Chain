"""Exact incremental marginal bounds, scoped to one immutable local experiment."""
from bisect import bisect_right
from collections import Counter
from fractions import Fraction as F
from itertools import combinations

import public_allocate as policy
from public_group import check

PLAN = "d167715946e3de61988852da66dba3bc1de08978"
PROTOCOL = "022cc0d2a16e3227681d32410f3ba2cd24c6accbf50cc2aa26c269e66a02f9b5"


class Sorted:
    """Lazy suffix sums. c is the size on the target side before a player joins."""
    def __init__(self,x):
        self.m = policy.rules.oracle.width(x)
        self.scale,weights = policy.rules.oracle.coefficients(2*self.m)
        self.weights = weights
        ordered = sorted((value,i.bit_count()) for i,value in enumerate(x))
        self.values,self.sizes = zip(*ordered)
        self.prefix = [[(0,0)] for _ in range(self.m)]

    def weighted(self,c,size,y):
        if not 0 <= c < self.m or size == 0:
            return 0
        row = self.prefix[c]
        if len(row) <= size:
            total,mass = row[-1]
            for i in range(len(row),size+1):
                w = self.weights[c+self.sizes[-i]]
                total += w
                mass += w*self.values[-i]
                row.append((total,mass))
        count,mass = row[size]
        return y*count-mass

    def terms(self,b,value):
        check(type(b) is type(value) is int and 0 <= b <= self.m,"coefficient range")
        k = len(self.values)-bisect_right(self.values,value)
        return self.weighted(b-1,k,value),self.weighted(b,k,value)


class Margins:
    """Inputs may narrow, never switch inventory, control, unit, model, domain or opposite scores."""
    def __init__(self,scope,x):
        self.x = tuple(x)
        self.scope = scope
        self.index = Sorted(self.x)
        m = self.index.m
        check(scope is not None and m >= 2,"invalid bound scope")
        self.left_base = self.right_base = 0
        self.single = [[0,0] for _ in range(m)]
        self.included = [[0,0] for _ in range(m)]
        self.common = [[0]*m for _ in range(m)]
        self.pairs = tuple(combinations(range(m),2))
        self.previous = None
        self.contributions = [(0,0,0,0)]*len(self.x)
        self.counts = Counter()

    def add(self,mask,t):
        a,b,c,d = t
        self.left_base -= d
        self.right_base -= b
        common = c+d-a-b
        bits = mask
        while bits:
            i = (bits & -bits).bit_length()-1
            bits &= bits-1
            single = self.single[i]
            single[0] += a+d
            single[1] += c+b
            row = self.included[i]
            row[0] += a+b
            row[1] += c+d
            if common:
                shared = self.common[i]
                rest = bits
                while rest:
                    j = (rest & -rest).bit_length()-1
                    rest &= rest-1
                    shared[j] += common

    def update(self,scope,x,lower,upper):
        check(self.scope is scope and self.x == tuple(x)
              and len(lower) == len(upper) == len(self.x)
              and all(type(v) is int for v in x),"context changed")
        rows = tuple(zip(lower,upper))
        # Validate the whole incoming snapshot before modifying the sufficient statistics.
        check(all(type(l) is type(h) is int and l<=h for l,h in rows),"invalid interval")
        if self.previous is not None:
            check(all(a <= c <= d <= b for (a,b),(c,d) in zip(self.previous,rows)),
                  "rollback or inconsistent readout")
        changed = inserted = 0
        maximum = self.index.values[-1]
        for i,(l,h) in enumerate(rows):
            if self.previous is not None and self.previous[i] == (l,h):
                continue
            changed += 1
            size = i.bit_count()
            if l >= maximum:
                current = (0,0,0,0)
            else:
                left = self.index.terms(size,l)
                right = self.index.terms(size,h) if h != l else left
                current = left+right
            prior = self.contributions[i]
            if prior != current:
                self.add(i,tuple(n-o for n,o in zip(current,prior)))
                self.contributions[i] = current
                inserted += 1
        self.previous = rows
        self.counts.update(snapshots=1,changed=changed,nontrivial=inserted)
        return inserted

    def project(self):
        check(self.previous is not None,"incomplete basis")
        scale = self.index.scale
        singles = tuple((F(self.left_base+x,scale),F(self.right_base+y,scale)) for x,y in self.single)
        diffs = []
        for i,j in self.pairs:
            p,q = self.included[i]
            r,s = self.included[j]
            shared = self.common[i][j]
            diffs.append((F(p-s+shared,scale),F(q-r-shared,scale)))
        check(all(l<=h for l,h in singles) and
              all(singles[i][0]-singles[j][1] <= l <= h <= singles[i][1]-singles[j][0]
                  for (i,j),(l,h) in zip(self.pairs,diffs)),"invalid differential bound")
        return singles,tuple(diffs)

    def weight(self,i):
        check(type(i) is int and 0 <= i < len(self.x) and self.previous is not None,"unknown mask")
        m = self.index.m
        k = i.bit_count()
        a,b,c,d = self.contributions[i]
        return (m-1)*(k*(c-a)+(m-k)*(d-b))+2*k*(m-k)*(c+d-a-b)

    @property
    def denominator(self):
        m = self.index.m
        return m*(m-1)*self.index.scale


class Controller:
    """No persistence or cross-run sharing. A state object is owned by a single synchronous call."""
    def __init__(self,unit):
        check(type(unit) is int and unit>0,"invalid unit")
        self.unit = unit
        self.engine = None

    def ordering(self,p,x,method):
        check(self.engine is None and method in policy.METHODS,"changed policy")
        self.engine = Margins(p,x)
        queue = policy.pending(p,max(x))
        if method == "width":
            self.engine.update(p,x,p.lower,p.upper)
            queue.sort(key=lambda i:(-self.engine.weight(i),i))
        return queue

    def measure(self,p,x,unit):
        check(self.engine is not None and type(unit) is int and unit == self.unit,"changed unit")
        self.engine.update(p,x,p.lower,p.upper)
        projected = self.engine.project()
        result = policy.rules.summary(projected,unit)
        result.update(remaining=len(policy.pending(p,max(x))),full_masks=p.offsets.count(p.width),
                      rows=p.rows,width_ppm=round(float(policy.width(projected)*10**6/unit),9))
        return projected,result
