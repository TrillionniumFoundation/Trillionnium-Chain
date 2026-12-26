"""Finite service accounting for a syncing participant on a single retained path."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
REPLAY=HERE.parent/"v10b_confirmation_overlap"
sys.path.insert(0,str(REPLAY))
import verify_pairs as v

SECOND=10**9
SPACING=10*SECOND
GAMMA=SECOND
PATH=SECOND//10
BUDGETS=(6*SECOND,8*SECOND)
RATE=8_000_000
COUNTS=(1,16,32,64,96,112,120,127)
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
check=v.check


@dataclass(frozen=True)
class Job:
    ready:int
    due:int
    transfer:int
    service:int
    eligible:int


def schedule(jobs,join,setup=0,path=0,extra=0):
    """Charges setup before the first download. Path delay does not occupy the link."""
    check(min(join,setup,path,extra)>=0,"nonnegative times")
    link=receiver=join+setup
    result=[]
    last_ready=last_due=-1
    for x in jobs:
        check(last_ready<=x.ready<=x.due and x.due>=last_due and
              min(x.transfer,x.service,x.eligible,x.ready)>=0,"ordered jobs")
        link=max(link,x.ready)+x.transfer
        gate=max(link+path,x.eligible)
        receiver=max(receiver,gate)+x.service+extra
        result.append((link,gate,receiver))
        last_ready,last_due=x.ready,x.due
    return result


def earliest(jobs,times,join):
    """A participant must catch up to every matured floor and inherit pending deadlines."""
    return max([join]+[t[2] for j,t in zip(jobs,times,strict=True) if t[2]>j.due])


def slack(jobs,times,cut):
    """Largest uniform extra service in integer ticks per block. Negative means infeasible."""
    limits=[]
    for i,job in enumerate(jobs):
        demand=0
        for q in range(i,-1,-1):
            demand+=jobs[q].service
            available=max(cut,job.due)-times[q][1]-demand
            limits.append((available//(i-q+1),q+1,i+1,available))
    return min(limits)


def length(size,rate):
    check(size>0 and rate>0,"positive serialization inputs")
    return (8*size*SECOND+rate-1)//rate


@dataclass(frozen=True)
class Profile:
    sizes:tuple
    service:tuple
    setup:int

    def jobs(self,rate,delta):
        return [Job(h*SPACING,h*SPACING+delta,length(n,rate),y,h*SPACING)
                for h,(n,y) in enumerate(zip(self.sizes,self.service,strict=True),1)]

    def trial(self,b,rate,delta):
        jobs=self.jobs(rate,delta)
        check(1<=b<len(jobs) and 0<delta+GAMMA<SPACING,"inherited horizon")
        join=jobs[b-1].ready
        times=schedule(jobs,join,self.setup,PATH)
        return jobs,times,earliest(jobs,times,join+self.setup)

    def qualifies(self,b,rate,delta):
        jobs,times,q=self.trial(b,rate,delta)
        return q<=jobs[b-1].due

    def minimum(self,b,delta):
        # Above this serialization rate every packet still needs one tick.
        lo,hi=0,8*max(self.sizes)*SECOND
        if not self.qualifies(b,hi,delta):
            return None
        while hi-lo>1:
            mid=(lo+hi)//2
            if self.qualifies(b,mid,delta):
                hi=mid
            else:
                lo=mid
        return hi

    def row(self,b,delta):
        jobs,times,q=self.trial(b,RATE,delta)
        entry=jobs[b-1]
        allowance=slack(jobs,times,entry.due)
        check((allowance[0]>=0)==(q<=entry.due),"equivalent entry tests")
        threshold=self.minimum(b,delta)
        if threshold is not None:
            check(self.qualifies(b,threshold,delta) and
                  (threshold==1 or not self.qualifies(b,threshold-1,delta)),"tight rate")
        check((threshold is not None and RATE>=threshold)==(q<=entry.due),"rate feasibility")
        return dict(backlog=b,minimum_bps=threshold,at_fixed_rate=dict(
            earliest_after_join_ns=q-entry.ready,meets_original_deadline=q<=entry.due,
            added_service_limit_ns=allowance[0] if allowance[0]>=0 else None,
            binding_start=allowance[1],binding_end=allowance[2],binding_residual_ns=allowance[3]))

    def capacity(self,delta,rate):
        choices=[b for b in range(1,len(self.sizes)) if self.qualifies(b,rate,delta)]
        check(choices==list(range(1,len(choices)+1)),"observed prefix of feasible lags")
        return max(choices,default=0)


def extract(s):
    """Charge the entire online interval except the four timed producer operations."""
    rows=s["rows"]
    receiver=[]
    producer=[]
    residual=[]
    stamp=0
    for row in rows:
        producer.append(sum(row[:4]))
        receiver.append(row[5]+row[6])
        residual.append(row[-1]-stamp-producer[-1])
        check(residual[-1]>=sum(row[4:8]),"receiver envelope")
        stamp=row[-1]
    # Include the remaining end-of-loop cost with the final block.
    residual[-1]+=s["online"]-stamp
    check(sum(producer)+sum(residual)==s["online"] and max(producer)<=GAMMA,"time partition")
    return dict(opened=s["opened"],receiver_ns=sum(receiver),
                legacy_admit_activate_ns=sum(row[2]+row[3] for row in rows),
                maximum_producer_ns=max(producer),service=residual)


def profiles():
    historical=v.c.BASE/"observations"
    v.prior.verified(historical)
    check(v.prior.packed(historical/"receipt.json")["build"]["revision"]==REV,"V10b artifacts")
    original=[v.prior.packed(historical/f"sample-{i}.json") for i in range(4)]
    repeated=[x[1] for key,x in v.read(REPLAY/"observations").items()
              if key[-1]=="direct" and key[1]==128]
    for batch in (64,256):
        base=[extract(s) for s in original if s["batch"]==batch]
        held=[extract(s) for s in repeated if s["batch"]==batch]
        check((len(base),len(held))==(2,3),"two original and three held-out traces")
        hist=v.prior.history(128,batch)
        sizes=tuple(r[6] for r in hist["blocks"])
        check(len(sizes)==128 and all(x["receiver_ns"]>x["legacy_admit_activate_ns"]
                                      for x in base+held),"receiver is the heavier observed store")
        maximum=lambda xs:Profile(sizes,tuple(max(g) for g in zip(*(x["service"] for x in xs),strict=True)),
                                  max(x["opened"] for x in xs))
        fit=maximum(base)
        full=maximum(base+held)
        def evidence(r):
            differences=[t-cap for t,cap in zip(r["service"],fit.service,strict=True)]
            return {**{k:n for k,n in r.items() if k!="service"},
                    "service_ns":sum(r["service"]),"max_stage_ns":max(r["service"]),
                    "over_fit_count":sum(t>0 for t in differences),
                    "max_excess_ns":max(0,max(differences)),"over_opened_fit":r["opened"]>fit.setup}
        yield batch,full,dict(original=[evidence(x) for x in base],held_out=[evidence(x) for x in held],
                              fit_service_ns=sum(fit.service),profile_service_ns=sum(full.service),
                              profile_opened_ns=full.setup,bytes=sum(full.sizes),
                              per_height_service_ns=full.service)


def report():
    out=dict(revision=REV,spacing_ns=SPACING,gamma_ns=GAMMA,path_ns=PATH,
             fixed_bps=RATE,horizon=128,loads={})
    for batch,p,evidence in profiles():
        results=[]
        for delta in BUDGETS:
            rows=[p.row(b,delta) for b in COUNTS]
            results.append(dict(deadline_ns=delta,rows=rows,max_backlog_fixed=p.capacity(delta,RATE),
                                max_backlog_one_tick=p.capacity(delta,8*max(p.sizes)*SECOND)))
        out["loads"][str(batch)]={"evidence":evidence,"results":results}
    return v.compact(out)


if __name__=="__main__":
    sys.stdout.buffer.write(report())
