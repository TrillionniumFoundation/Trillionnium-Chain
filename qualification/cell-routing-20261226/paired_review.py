"""Offline, finite-population paired review. No consensus or settlement side effects."""
from dataclasses import dataclass
from functools import lru_cache
from math import factorial
from random import Random

ONE = 1 << 80
DEN = (8,4,2,1)
BARRIER = 240


def need(v,reason):
    if not v:
        raise ValueError(reason)


def benefit(a,b,g):
    need(all(type(v) is int and 0<=v<16 for v in (a,b,g)) and g>0,"mask")
    w = 24//factorial(g.bit_count())
    return w*(100*(int(a==g)-int(b==g))+b.bit_count()-a.bit_count())


@dataclass(frozen=True)
class Pair:
    a:int
    b:int
    k:int = 0

    def __post_init__(self):
        need(all(type(m) is int and 0<=m<=15 for m in (self.a,self.b)) and
             type(self.k) is int and 0<=self.k<=4,"input facts")

    @lru_cache(maxsize=1280)
    def bounds(self):
        v = [benefit(self.a,self.b,g) for g in range(1,16) if not self.k or g.bit_count()==self.k]
        return min(v),max(v)

    def see(self,goal):
        d = benefit(self.a,self.b,goal)
        need(not self.k or goal.bit_count()==self.k,"declared size")
        return d


def sign(low,width):
    need(type(low) is int and type(width) is int and width>=0,"interval")
    if low>0:
        return 1
    if low+width<=0:
        return -1
    return 0


def update(accounts,residual,total,observed,span):
    """Conservative, downward-rounded wealth. Called before the interval is reduced."""
    need(len(accounts)==len(DEN) and all(type(v) is int and v>=0 for v in accounts),"accounts")
    need(all(type(x) is int for x in (residual,total,observed,span)) and
         0<=residual<total and 0<span<=total and 0<=observed<=span,"draw")
    denominator = total*span
    difference = total*observed-residual*span
    return tuple(x*(u*denominator+difference)//(u*denominator)
                 for u,x in zip(DEN,accounts,strict=True))


class Pool:
    """Integer proportional sampling from remaining widths via subtree sums."""
    def __init__(self,weights):
        need(weights and all(type(x) is int and x>=0 for x in weights),"widths")
        self.n = 1<<(len(weights)-1).bit_length()
        self.mass = [0]*(2*self.n)
        self.mass[self.n:self.n+len(weights)] = weights
        for i in range(self.n-1,0,-1):
            self.mass[i] = self.mass[2*i]+self.mass[2*i+1]

    def pop(self,ticket):
        tree = self.mass
        need(type(ticket) is int and 0<=ticket<tree[1],"ticket")
        slot = 1
        while slot<self.n:
            slot *= 2
            if ticket>=tree[slot]:
                ticket -= tree[slot]
                slot += 1
        result = slot-self.n
        amount = tree[slot]
        need(amount>0,"empty draw")
        while slot:
            tree[slot] -= amount
            slot //= 2
        return result


class Review:
    """The state has plans and optional widths, never the unqueried goals."""
    def __init__(self,pairs,weighted=False):
        need(pairs and all(isinstance(p,Pair) for p in pairs),"scope")
        self.pairs = tuple(pairs)
        self.lower,self.widths = [],[]
        for p in pairs:
            lo,hi = p.bounds()
            self.lower.append(lo)
            self.widths.append(hi-lo)
        self.low = sum(self.lower)
        self.width = sum(self.widths)
        self.seen = set()
        self.exact = sign(self.low,self.width)
        self.capital = (ONE,)*len(DEN) if weighted else None
        self.pool = Pool(self.widths) if weighted else None
        self.threshold = None
        self.pending = None

    def draw(self,rng):
        need(self.pool is not None and not self.exact and self.pending is None,"proportional")
        need(self.pool.mass[1]==self.width,"remaining weight")
        self.pending = self.pool.pop(rng.randrange(self.width))
        return self.pending

    def visit(self,i,goal):
        need(not self.exact and type(i) is int and 0<=i<len(self.pairs) and
             i not in self.seen and self.widths[i]>0,"unexpected visit")
        p = self.pairs[i]
        value = p.see(goal)-self.lower[i]
        c = self.widths[i]
        need(0<=value<=c,"actual interval")
        if self.capital is not None:
            need(i==self.pending,"prescribed draw")
            self.capital = update(self.capital,-self.low,self.width,value,c)
            self.pending = None
        self.low += value
        self.width -= c
        self.seen.add(i)
        self.exact = sign(self.low,self.width)
        if self.capital is not None and self.threshold is None and not self.exact:
            if sum(self.capital)>=BARRIER*ONE*len(DEN):
                self.threshold = len(self.seen)


def run(pairs,reveal,order,seed=0):
    """Continue to the exact decision for auditing even after an early certificate."""
    need(order in ("row","largest","random","weighted"),"order")
    r = Review(pairs,order=="weighted")
    active = [i for i,c in enumerate(r.widths) if c]
    rng = Random(seed)
    if order=="largest":
        active.sort(key=lambda i:-r.widths[i])
    if order=="random":
        rng.shuffle(active)
    read = []
    while not r.exact:
        i = r.draw(rng) if order=="weighted" else active[len(read)]
        r.visit(i,reveal(i))
        read.append(i)
    return dict(direction=r.exact,visits=read,limit=r.threshold)
