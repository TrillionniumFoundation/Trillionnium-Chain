"""Bounded local inference over two disjoint mask domains. No past rare-event oracle."""
from bisect import bisect_left
from dataclasses import dataclass
from itertools import accumulate

from public_group import check

PLAN = "8292338faab68c6baa7b2b487b7800831a375cc1"
PROTOCOL = "803b41da31c82bfca3ecccab69296c38070a46f4b2c10ff07c28dacfd0954d20"
CHUNK = 16


def histogram(features, labels, groups, classes, unit):
    """Score a winner once for all identical inputs. Preserve disagreements and task weights."""
    check(type(unit) is int and unit > 0 and type(classes) is int and 2 <= classes <= 16,
          "bad tick or label width")
    n = len(labels)
    check(0 < len(groups) <= n <= 2048 and len(features) == n
          and all(type(i) is int for g in groups for i in g)
          and sorted(i for g in groups for i in g) == list(range(n)), "not a partition")
    vectors = {}
    for g in groups:
        check(g and unit % (len(g)*len(groups)) == 0, "inexact group")
        weight = unit//(len(g)*len(groups))
        for i in g:
            x, y = features[i], labels[i]
            check(type(x) is tuple and len(x) == 64 and all(type(a) is int and a in (0,1) for a in x)
                  and type(y) is int and 0 <= y < classes, "invalid record")
            vectors.setdefault(x, [0]*classes)[y] += weight
    keys = sorted(vectors,key=lambda x:(-max(vectors[x]),x))
    hist = [tuple(vectors[x]) for x in keys]
    check(sum(map(sum,hist)) == unit, "lost label mass")
    return keys,hist


@dataclass
class Prefix:
    lower: list
    upper: list
    offsets: list
    tail: tuple
    rows: int = 0

    @classmethod
    def initial(cls, m, bounds, base):
        check(type(m) is int and 1 <= m <= 12 and 1 <= len(bounds) <= 2048
              and all(type(h) is int and h > 0 for h in bounds)
              and type(base) is int, "invalid local bounds")
        t = tuple(accumulate(reversed(bounds),initial=0))[::-1]
        n = 1 << m
        return cls([-base]*n,[t[0]-base]*n,[0]*n,t)

    @property
    def width(self):
        return len(self.tail)-1

    def add(self, masks, start, end, counts):
        # Validate the complete message before advancing any mask.
        check(type(start) is int and type(end) is int and 0 <= start < end <= self.width
              and end-start <= CHUNK and 0 < len(masks) == len(counts)
              and all(type(i) is int and 0 <= i < len(self.lower) and self.offsets[i] == start
                      for i in masks)
              and sorted(set(masks)) == masks
              and all(type(z) is int and 0 <= z <= self.tail[start]-self.tail[end] for z in counts),
              "invalid, duplicated or out-of-order score block")
        for i,v in zip(masks,counts,strict=True):
            self.offsets[i] = end
            self.lower[i] += v
            self.upper[i] = self.lower[i]+self.tail[end]
        self.rows += (end-start)*len(masks)

    def verify(self):
        n = len(self.lower)
        check(2 <= n <= 4096 and n & (n-1) == 0 and len(self.upper) == len(self.offsets) == n
              and all(type(k) is int and 0 <= k <= self.width and type(a) is type(b) is int
                      and b-a == self.tail[k] for a,b,k in zip(self.lower,self.upper,self.offsets))
              and self.rows == sum(self.offsets), "invalid local prefix coverage")


def active(a,b,screen):
    check(type(screen) is bool and len(a.lower) == len(b.lower), "invalid evaluation mode")
    least = min(b.lower)
    most = max(a.upper)
    return ([i for i,x in enumerate(a.upper) if a.offsets[i] < a.width and (not screen or x > least)],
            [i for i,y in enumerate(b.lower) if b.offsets[i] < b.width and (not screen or y < most)])


def scan(m, bounds, controls, score, screen):
    """Score receives precisely the domain, active masks and half-open feature block."""
    check(len(bounds) == len(controls) == 2, "two regions required")
    states = tuple(Prefix.initial(m,h,c) for h,c in zip(bounds,controls,strict=True))
    rounds = 0
    while any(batch := active(*states,screen)):
        for d,ids in enumerate(batch):
            if ids:
                p = states[d]
                start = p.offsets[ids[0]]
                end = min(start+CHUNK,p.width)
                p.add(ids,start,end,score(d,ids,start,end))
        rounds += 1
        check(rounds*CHUNK <= max(s.width for s in states)+CHUNK-1, "nonterminating prefix")
    for p in states:
        p.verify()
    return states


def identify(a,b):
    """Produce positive pairs only after every potentially positive gap is known."""
    a.verify()
    b.verify()
    check(not any(active(a,b,True)), "unresolved support")
    # At termination a partial row cannot occur in any strict pair. A strict pair is exact.
    right = sorted((v,i) for i,v in enumerate(b.lower))
    pairs = set()
    for i,x in enumerate(a.upper):
        stop = bisect_left(right,(x,))
        check(len(pairs)+stop <= 8192, "dense support outside this experiment")
        if stop:
            check(x == a.lower[i] and all(y == b.upper[j] for y,j in right[:stop]),
                  "unresolved pair")
            pairs.update((i,j) for _,j in right[:stop])
    return pairs,max(0,max(a.upper)-min(b.lower))
