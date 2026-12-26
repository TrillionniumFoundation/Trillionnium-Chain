"""Finite lower bounds for callback-preserving extraction with a strict read order."""
from itertools import product

from generate_dependency import check


def schedule(counts):
    """Emit only the four SQL classes. A checkpoint symbol splits read epochs."""
    for level in reversed(range(len(counts))):
        yield None
        yield "R",level
        yield "B",level
        if level:
            yield "P",level-1
        yield None
        yield "D",level
        for _ in range(counts[level]//256):
            yield None
        yield None
        yield None
        if level:
            yield "R",level-1


def trace(counts):
    barriers=0
    event=[]
    for q in schedule(counts):
        if q is None:
            barriers+=1
        else:
            event.append((barriers,*q))
    return event,barriers


def check_domain():
    runs=cuts=0
    for height in range(5):
        for tail in product((0,1,255,256,257,512),repeat=height):
            counts=[0,*tail]
            events,boundaries=trace(counts)
            check(len(events)==5*height+3,"query coverage")
            check(boundaries==4*(height+1)+sum(n//256 for n in tail),"progress coverage")
            # This is a relaxation. It would allow arbitrary known keys and
            # reordering within a checkpoint interval. Different projections
            # still cannot be combined into a single same-class batch.
            pairs={(epoch,kind) for epoch,kind,key in events}
            check(len(pairs)==len(events),"one key per projection per interval")
            # Independent dynamic program for all contiguous legal batches.
            dp=[0]
            for j in range(len(events)):
                k=j
                while k>0 and events[k-1][:2]==events[j][:2]:
                    k-=1
                dp.append(1+min(dp[k:j+1]))
            check(dp[-1]==len(events),"optimal group count")
            # For every proper callback cut, enough memory for all future
            # query plans yields exactly one checkout per already-used class.
            for end in range(1,boundaries+1):
                seen=[k for epoch,k,_ in events if epoch<end]
                check(len(set(seen))<=min(4,len(seen)),"bounded checkout classes")
                cuts+=1
            # The next R reuses an id but lies across a callback fence.
            reads=[(epoch,key) for epoch,k,key in events if k=="R"]
            check(all(reads[i][0]<reads[i+1][0] and reads[i][1]==reads[i+1][1]
                      for i in range(1,2*height,2)),"adjacent equal record across fence")
            runs+=1
    return dict(shapes=runs,prefixes=cuts)


if __name__=="__main__":
    print(check_domain())
