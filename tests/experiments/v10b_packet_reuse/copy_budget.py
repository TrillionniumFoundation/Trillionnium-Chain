"""A lower bound on ordinary misses and payload copies from retained-pool occupancy."""
import argparse
from itertools import combinations
from pathlib import Path
import sys

import service_mix as z
from service_mix import check

BASE=49508
PROOF=49188
PER_TX=199
BATCH=256
EXTRA=(PER_TX+2)*BATCH
FLOOR=1024


def loaded(height):
    n,left=divmod(height,16)
    return 10*n+min(left,10)


def capacity(entries,charge):
    check(0<=entries<=64 and (BASE+FLOOR)*entries<=charge<=4*1024*1024,"pool dimensions")
    return min(entries,(charge-(BASE+FLOOR)*entries)//EXTRA)


def interval(d,k,j):
    return max(0,d-k),max(0,loaded(d)-j)


def wire(height):
    return height*BASE+loaded(height)*EXTRA


def stats(x,mode):
    forced,total,forced_loaded,all_loaded=0,0,0,0
    avoided=present=0
    pool=set()
    for r,meter in zip(x["tail"]["trace"],x["tail"]["meters"],strict=True):
        h=r[0]
        for i,depths in enumerate(((h-1,h),(h,))):
            # End of phase. Retention never evicts an earlier entry here.
            entries,charge=meter[5][i+1][2:4]
            cap=capacity(entries,charge)
            pool.add((entries,charge,cap))
            obs=meter[3+i]
            count=lambda name:obs[z.FIELDS.index(name)]
            packets=count("packet_hits")+count("packet_computations")
            check(packets==(2*h+7 if i==0 else h+1) and count("packet_calls")==packets+(4 if i==0 else 2),
                  "actual packet and genesis calls")
            old=wire(h-1)
            expected=(2*old+5*(old-wire(h-2))+4*(wire(h)-old)) if i==0 else (old+2*(wire(h)-old))
            check(count("packet_bytes_observed")==expected,"complete wire coverage")
            n,rmd=divmod(expected-BASE*packets,EXTRA)
            check(rmd==0 and 0<=n<=packets,"loaded shape")
            minima=[interval(d,entries,cap) for d in depths]
            lo=sum(b[0] for b in minima)
            bound=sum(b[1] for b in minima)
            miss=count("packet_computations")
            check(miss>=lo and bound<=n,"ordinary miss floor")
            if mode:
                observed=meter[i][1]//BATCH
                check(bound<=observed<=n and n-observed<=count("packet_hits"),"loaded miss floor")
                present+=observed
                avoided+=meter[i][2]+meter[i][3]
            forced+=lo
            total+=miss
            forced_loaded+=bound
            all_loaded+=n
    check(not mode or avoided==total*PROOF+present*BATCH*PER_TX,"all projected payloads")
    return dict(phase_end_occupancy=sorted(pool),minimum_misses=forced,misses=total,
                minimum_loaded_misses=forced_loaded,total_loaded_calls=all_loaded,
                observed_loaded_misses=present if mode else None,
                minimum_payload_exposure=forced*PROOF+forced_loaded*BATCH*PER_TX,
                minimum_repeat_tags=509*forced_loaded,projected_payload_bytes=avoided if mode else None)


def finite():
    count=0
    for n in range(1,14):
        for k in range(n+1):
            for indices in combinations(range(1,n+1),k):
                heavy=sum((j-1)%16<10 for j in indices)
                for entry_size in (0,552,2048):
                    charge=(BASE+FLOOR+entry_size)*k+EXTRA*heavy
                    limit=capacity(k,charge)
                    check(limit>=heavy,"count of charged loaded values")
                    for d in (n,n-1):
                        low,body=interval(d,k,limit)
                        misses=[j for j in range(1,d+1) if j not in indices]
                        check(low<=len(misses) and body<=sum((j-1)%16<10 for j in misses),"nested prefix")
                        count+=1
    return count


def report(folder):
    _,x,_=z.prior.p.recover(z.PREVIOUS/"observations","dense_plain")
    data={"prior_dense":stats(x,0)}
    for name,(x,m) in z.p.read(folder).items():
        data[name]=stats(x,z.a.STAGES[name][-1])
    return z.compact(data)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=z.HERE/"observations")
    args=parser.parse_args()
    sys.stdout.buffer.write(report(args.folder))
