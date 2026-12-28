"""Offline mapping of normal clock observations. No network or authority output."""
from dataclasses import dataclass
from itertools import combinations

NS = 1_000_000_000
PPM = 1_000_000
UNKNOWN = None


def require(ok,message):
    if not ok:
        raise ValueError(message)


def integer(x):
    return type(x) is int


def ceildiv(a,b):
    return -(-a//b)


def interval(lo,hi):
    require(integer(lo) and integer(hi) and lo<=hi,"invalid closed interval")
    return lo,hi


def enclose(outer,phase,terminal):
    """Epoch after outer start, terminal clock read before outer finish."""
    a,b=interval(*outer)
    s,e=interval(*phase)
    f,g=interval(*terminal)
    require(0<=s<=e<=f and a+g<=b,"native timing")
    return interval(a,b-g),interval(a+s,b-g+e)


def floor_interval(floor_seconds,elapsed_boottime_ns,rate_ppm):
    """Arithmetic only. M15 upper endpoint is exclusive."""
    n,b,r=floor_seconds,elapsed_boottime_ns,rate_ppm
    require(all(map(integer,(n,b,r))) and 0<=n<2**64 and
            0<=b<=2*NS and PPM<=r<=2*PPM,"M15 range")
    return n*NS,(n+1)*NS+ceildiv(b*r,PPM)


def within(n,elapsed,rate,start,expires):
    require(integer(start) and integer(expires) and 0<=start<expires<2**64,"validity")
    lo,up=floor_interval(n,elapsed,rate)
    return lo>=start*NS and up<=expires*NS


@dataclass(frozen=True)
class Mapping:
    """Explicit additional predicates, not measured. Rate = model time / local time."""
    min_rate_ppm: int
    max_rate_ppm: int
    timestamp_error_ns: int

    def __post_init__(self):
        a,b,e=self.min_rate_ppm,self.max_rate_ppm,self.timestamp_error_ns
        require(all(map(integer,(a,b,e))) and 0<=a<=b and b>0 and e>=0,"rate contract")

    def elapsed(self,early,late):
        x,y=interval(*early)
        u,v=interval(*late)
        error=2*self.timestamp_error_ns
        require(v-x+error>=0,"incompatible causal order")
        return interval(max(0,u-y-error)*self.min_rate_ppm//PPM,
                        ceildiv((v-x+error)*self.max_rate_ppm,PPM))


def closure(n,edges):
    """Tight upper bounds d[i][j] for t_j - t_i in a finite system of differences."""
    require(integer(n) and 1<=n<=128,"finite graph")
    d=[[UNKNOWN for _ in range(n)] for _ in range(n)]
    def impose(i,j,x):
        if x is not None and (d[i][j] is None or x<d[i][j]):
            d[i][j]=x
    for i in range(n):
        d[i][i]=0
    for i,j,low,high in edges:
        require(integer(i) and integer(j) and 0<=i<n and 0<=j<n,"edge")
        require((low is None or integer(low)) and (high is None or integer(high)),"edge units")
        impose(i,j,high)
        if low is not None:
            impose(j,i,-low)
    for k in range(n):
        for i in range(n):
            if d[i][k] is None:
                continue
            for j in range(n):
                if d[k][j] is not None:
                    impose(i,j,d[i][k]+d[k][j])
    require(all(d[i][i]==0 for i in range(n)),"inconsistent timing premises")
    return d


def bounds(d,i,j):
    return (None if d[j][i] is None else -d[j][i],d[i][j])


def project(events,contracts):
    """The caller supplies verified causal order; no sort by timestamp.
    Each event carries a local clock domain, its bracket, and optionally an
    independently justified model-time anchor. No inferred cross-domain link.
    """
    require(0<len(events)<128,"event count")
    ids=[x[0] for x in events]
    require(all(type(k) is str and k for k in ids) and len(set(ids))==len(ids),"event identity")
    edges=[]
    for k,(_,domain,stamp,anchor) in enumerate(events,1):
        interval(*stamp)
        if k>1:
            edges.append((k-1,k,0,None))
        if anchor is not None:
            edges.append((0,k,*interval(*anchor)))
    for (i,(_,di,early,_)),(j,(_,dj,late,_)) in combinations(enumerate(events,1),2):
        if di is not None and di==dj and di in contracts:
            edges.append((i,j,*contracts[di].elapsed(early,late)))
    d=closure(len(events)+1,edges)
    return dict(cuts=[dict(event=name,rank=i,model_ns=bounds(d,0,i))
                      for i,name in enumerate(ids,1)],
                first_to_last_ns=bounds(d,1,len(events)))



def map_document(doc):
    """Input: ordered event list with caller-assessed domains, anchors and rate envelopes."""
    require(doc["schema"]=="development-clock-constraints-v1","schema")
    contracts={k:Mapping(**v) for k,v in doc["rates"].items()}
    events=[]
    for row in doc["events"]:
        domain=row["domain"]
        require(domain is None or (type(domain) is str and domain),"domain")
        events.append((row["label"],domain,row["local_ns"],row["model_anchor_ns"]))
    return dict(schema="development-clock-ranges-v1",production_qualification=False,
                authority=False,conditioned_on_input=True,**project(events,contracts))


if __name__=="__main__":
    import sys,json
    print(json.dumps(map_document(json.load(sys.stdin)),indent=2,sort_keys=True))
