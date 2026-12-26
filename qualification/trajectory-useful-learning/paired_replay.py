"""Vector simulation plus a reproducible binary prefix for independent scorers."""
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from paired_control import (A,Q,F,D,C,CUT,K,OWNERS,Panel,advance,build,fair,law,need,json)

EPS=F(1,2000)
TRIALS=1024
TRACE=32


def masses(p,z,e):
    # No joint successes beyond exactly what the two marginals force.
    return law(p+z,C+z+e)


def experiments():
    return (("null",Q,-D,-EPS),("strong",A,-D,EPS),
            ("null_inverse",1-Q,-D,EPS),("strong_inverse",1-A,-D,-EPS),
            ("fair",F(1,2),-D,-EPS),("adaptive",A,None,EPS),
            ("untracked",Q,D,-2*D),("ambiguous",(Q+A)/2,F(),F()))


def draws(rng,p,z,e,block,counts):
    if z is not None:
        return rng.multinomial(block,list(map(float,masses(p,z,e))),size=(len(counts),OWNERS))
    # The next shared shift is a function of the preceding completed window.
    side=counts[:,:,0].sum(axis=1)%2
    out=np.empty_like(counts)
    for value,bias in enumerate((-D,D)):
        which=np.flatnonzero(side==value)
        if len(which):
            a=list(map(float,masses(p,bias,e)))
            out[which]=rng.multinomial(block,a,size=(len(which),OWNERS))
    return out


def evaluate(name,p,z,e,seed,config,sink,n=TRIALS,keep=TRACE):
    rng=np.random.Generator(np.random.PCG64(seed))
    cap=config["per_member"]
    start=fair(config)["checkpoint"]
    ends=list(range(start,cap,256))+[cap]
    weights=np.array([[config[side][k][::step] for k in ("enable","stop")]
                      for side,step in (("direct",1),("inverse",-1))],dtype=np.int64)
    scores=weights.reshape(4,3).T
    pos=np.arange(n)
    checks={i:Panel(config) for i in range(keep)}
    counts=np.zeros((n,OWNERS,3),dtype=np.int64)
    state=np.zeros((n,K,2),dtype=np.int64)
    used=np.zeros(n,dtype=np.int64)
    actions=np.zeros((n,K),dtype=np.int8)
    previous=0
    digest=sha256()
    records=0
    for end in ends:
        inc=draws(rng,p,z,e,end-previous,counts)
        digest.update(inc.astype("<u2").tobytes())
        counts+=inc
        total=counts.sum(axis=1,keepdims=True)
        rows=np.concatenate((total-counts,total),axis=1)
        values=(rows@scores).reshape(len(pos),K,2,2)
        hit=np.where(values[:,:,:,0]>=CUT,1,np.where(values[:,:,:,1]>=CUT,-1,0))
        after=np.where(state==0,hit,state)
        frozen=(after!=0).all(axis=(1,2)) | (end==cap)
        length=int((pos<keep).sum())
        if length:
            # Five u32 inputs then two u32 expected statuses. Stored trits use +1.
            packet=np.concatenate((rows[:length],state[:length]+1,after[:length]+1),axis=2)
            sink.update(packet.astype("<u4").tobytes())
            records+=length*K
            for j in range(length):
                oracle=checks[int(pos[j])]
                need(oracle.update(counts[j].tolist())==frozen[j])
                need(oracle.state==list(map(tuple,after[j].tolist())))
        used[pos[frozen]]=end*OWNERS
        decision=(after[:,:,0]==1).astype(np.int8)-(after[:,:,1]==1).astype(np.int8)
        actions[pos[frozen]]=decision[frozen]
        previous=end
        pos,counts,state=pos[~frozen],counts[~frozen],after[~frozen]
        if not len(pos):
            break
    need(not len(pos) and (used>0).all())
    return dict(trials=n,pairs=int(used.sum()),max_pairs=int(used.max()),
                first=int((used==start*OWNERS).sum()),frames=records,
                unanimous={str(k):int((actions==k).all(axis=1).sum()) for k in (-1,0,1)},
                any={str(k):int((actions==k).any(axis=1).sum()) for k in (-1,0,1)},
                outcomes=digest.hexdigest(),
                decisions=sha256(actions.tobytes()+used.astype("<u4").tobytes()).hexdigest())


class Trace:
    def __init__(self,writer):
        self.writer=writer
        self.digest=sha256()
        self.n=0

    def update(self,data):
        self.n+=len(data)
        self.digest.update(data)
        if self.writer is not None:
            self.writer.write(data)


def run(writer=None):
    s=Trace(writer)
    config=build()
    rows={name:evaluate(name,p,z,e,2026122610+i,config,s) for i,(name,p,z,e) in enumerate(experiments())}
    need(s.n==28*sum(row["frames"] for row in rows.values()))
    return dict(rows=rows,config=config,trace=s.digest.hexdigest(),bytes=s.n,
                numpy=np.__version__,production=False,payment=False)


if __name__=="__main__":
    if len(sys.argv)==2:
        with Path(sys.argv[1]).open("xb") as stream:
            output=run(stream)
    else:
        output=run()
    print(json.dumps(output,sort_keys=True,indent=2))
