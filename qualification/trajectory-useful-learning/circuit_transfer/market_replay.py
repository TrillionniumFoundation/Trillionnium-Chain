"""Independent synchronous replay on a joined public table. No training library imports."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from market_data import (CABINS,COUNT,CREDIT,NODES,ROUNDS,SIZE,TOPICS,acquire,blob,
                         pinned,require,stamp)

DR=("plain","negative","prediction","residual")
OPTIONAL=("always","cut")
KEYS=("n","ok","mandatory","opportunities","improvable","chosen","probes","feedback",
      "learned","delivered","hits","probe_hits","served_hits","calls","fifths","reference",
      "actual_queries","avoided","bytes","changed_batches","down","draws","estimated","idle_pulls",
      "improved","lost","pulls","realized","switches","up")


def link(rule,t,candidates,profits):
    n=len(candidates)
    if n==0 or not t or rule in ("local","always","cut"):
        return []
    if rule=="all":
        return candidates
    if rule in ("one","two","three"):
        j=("one","two","three").index(rule)+1
        require(j in candidates,"fixed provider missing")
        return [j]
    if rule=="rotate" or t<=n:
        return [candidates[(t-1)%n]]
    if t%4==0:
        return [candidates[(t//4-1)%n]]
    require(rule=="choose" or rule in DR,"router")
    return [max(candidates,key=lambda j:Q(sum(profits[j]),len(profits[j])))]


def credit(rule,before,seen,observed):
    # Called only when borrowing suppressed the ordinary query.
    baseline=(-1 if rule=="negative" else
              Q(before,5+seen) if rule in ("prediction","residual") else 0)
    if observed is None or rule=="prediction":
        return -baseline
    return 7*baseline-8*observed


def at_price(x):
    return Q(x["fifths"],5)-Q(x["bytes"],65536)


def exchange_frame(t,i,j,source):
    marker=b"LNK1"+bytes([t,i,j])
    return marker+b"\0"+marker+b"\1"+b"".join(int(v).to_bytes(
        2,byteorder="little",signed=True) for v in source)


class Endpoint:
    def __init__(self,identity,rule,seed,mask,thresholds):
        self.i=identity
        self.seed=seed
        self.rule=rule.removeprefix("zero_")
        self.initial=0 if rule.startswith("zero_") else 4
        self.thresholds=thresholds
        self.allowed=[j for j in (1,2,3) if mask&(1<<((identity+j)%4))]
        self.profits={k:[] for k in self.allowed}
        self.scores=[0]*96
        self.observed=[0]*96
        self.messages=sha256()
        self.trace=[]
        self.balance=Counter()
        self.answers=[]
        self.history=[]

    def batch(self,t,snapshots,requests):
        m=self.balance
        moves=link(self.rule,t,self.allowed,self.profits)
        senders=sorted((j+self.i)%4 for j in moves)
        imports=[0]*96
        for src in senders:
            frame=exchange_frame(t,self.i,src,snapshots[src])
            m["bytes"]+=len(frame)
            m["pulls"]+=1
            self.messages.update(frame)
            imports=[x+y for x,y in zip(imports,snapshots[src],strict=True)]
        if t>=2 and self.trace[-1][0] and self.trace[-1][0]!=moves:
            m["switches"]+=1
        changes=[]
        gain=true=0
        for q,a,b,draws in requests:
            select=probe=False
            off=0
            sample=draws[self.seed]
            if a is not None:
                if self.rule=="always":
                    select=True
                elif self.rule=="cut":
                    limit=self.thresholds[q[3]]
                    select=limit is not None and a>=limit
                else:
                    idx=32*CABINS.index(q[3])+min(31,a//25)
                    old=self.scores[idx]
                    count=self.observed[idx]
                    select=old+self.initial+imports[idx]>0
                    off=int(select)-int(old+self.initial>0)
                    probe=not select and sample
            release=a is None or select or probe
            returned=b if release else None
            answer=returned if a is None or (returned is not None and returned<a) else a
            self.answers.append((q,a,select,probe,release,returned,answer))
            wins=returned is not None and a is not None and returned<a
            r=(4 if wins else -1) if select or probe else None
            if off==1:
                gain+=r
            elif off==-1:
                gain+=credit(self.rule,old,count,r)
            if self.rule not in OPTIONAL and r is not None:
                self.scores[idx]+=r
                self.observed[idx]+=1
            # These retrospective labels feed only the verifier and its error statistics.
            best=b if a is None or (b is not None and b<a) else a
            cheaper=a is not None and a!=best
            m["mandatory"]+=a is None
            m["chosen"]+=select
            m["probes"]+=probe
            m["improvable"]+=cheaper
            m["hits"]+=select and wins
            m["probe_hits"]+=probe and wins
            m["ok"]+=answer==best
            if off:
                full=4 if cheaper else -1
                true+=off*full
                changes.append((off,old,count,r,full))
                m["up" if off>0 else "down"]+=1
                if not sample:
                    m["actual_queries"]+=off
                    m["avoided"]+=off<0
                    m["improved" if off>0 else "lost"]+=cheaper
        if changes:
            m["changed_batches"]+=1
        else:
            m["idle_pulls"]+=len(moves)
        self.history.append(changes)
        if len(moves)==1:
            self.profits[moves[0]].append(gain)
        self.trace.append([moves,gain,true])
        m["estimated"]+=gain
        m["realized"]+=true

    def finish(self):
        m=self.balance
        m["n"]=n=len(self.answers)
        m["feedback"]=m["delivered"]=m["chosen"]+m["probes"]
        m["calls"]=n+m["mandatory"]+m["feedback"]
        m["served_hits"]=m["hits"]+m["probe_hits"]
        m["learned"]=sum(self.observed)
        m["opportunities"]=n-m["mandatory"]
        m["draws"]=m["up"]+m["down"]
        m["reference"]=2*n
        m["fifths"]=5*m["ok"]-m["calls"]
        require(m["ok"]==n-m["improvable"]+m["served_hits"],"answer ledger")
        d={k:m[k] for k in KEYS}
        d.update(net=str(at_price(m)),seal=stamp(self.answers),
                 path=stamp([(q,a,x,y,b) for q,a,x,y,_,b,_ in self.answers]))
        if self.rule not in OPTIONAL:
            d.update(trace=self.trace,wire=self.messages.hexdigest())
        return d


def replay(rows,rule,seed,mask=15,thresholds=None):
    require(type(mask) is int and 0<=mask<16 and len(rows)==4 and
            all(len(r)==COUNT for r in rows),"replay")
    ends=[Endpoint(i,rule,seed,mask,thresholds) for i in NODES]
    for t in range(ROUNDS):
        snapshots=[tuple(e.scores) for e in ends]
        for i,e in enumerate(ends):
            e.batch(t,snapshots,rows[i][SIZE*t:SIZE*(t+1)])
    parts=[e.finish() for e in ends]
    total={k:sum(x[k] for x in parts) for k in KEYS}
    total["net"]=str(at_price(total))
    return dict(parts=parts,total=total),ends


def fixed_history(data,case):
    require(len(data)==ROUNDS and not data[0],"incoming history")
    for rule,report in case.items():
        errors=Counter()
        for items in data[1:]:
            truth=pred=0
            for change,before,n,reward,full in items:
                truth+=change*full
                if change>0:
                    pred+=reward
                else:
                    m=credit(rule,before,n,None)
                    pred+=credit(rule,before,n,reward)
                    if rule!="prediction":
                        errors["variance_terms"]+=7*(full+m)**2
            errors["estimate"]+=pred
            errors["true_sum"]+=truth
            errors["batches"]+=1
            errors["nonzero"]+=truth!=0
            errors["discord"]+=truth!=0 and pred*truth<=0
            errors["sse"]+=(truth-pred)**2
        require(all(errors[k]==Q(v) for k,v in report.items()),"credit errors")


def shorter(observed,prior):
    columns=("bytes","calls","feedback","fifths","n","ok","probes","reference","switches","net")
    parts=[]
    for x,base in zip(observed["parts"],prior["choose"]["parts"],strict=True):
        row={k:x[k] for k in (*columns,"seal","wire")}
        links=[e[0] for e in x["trace"]]
        row["links"]=stamp(links)
        row["changed"]=sum(a!=b[0] for a,b in zip(links,base["trace"],strict=True))
        row["vs_old"]=str(at_price(x)-at_price(base))
        parts.append(row)
    total={k:observed["total"][k] for k in columns}
    total["changed"]=sum(p["changed"] for p in parts)
    for k in ("choose","rotate"):
        total["vs_"+k]=str(at_price(total)-at_price(prior[k]["total"]))
    return dict(total=total,parts=parts)


def calibration_seal(rows):
    # Always use the second query for threshold calibration, even on mandatory cases.
    obs=[(q,a,a is not None,False,True,b,min([x for x in (a,b) if x is not None],default=None))
         for q,a,b,_ in rows]
    return stamp(obs)


def review(folder,source):
    inputs,panels=acquire(folder,source)
    credit_root=json.loads(pinned(folder,"credit_result.json",CREDIT))
    stats=Counter()
    reduced={}
    sets={}
    for live,(manifest,train,held,cuts,cases) in panels.items():
        require(calibration_seal(train)==manifest["calibration"]["source"]["seal"],"fit paths")
        stats["calibration"]+=len(train)
        counts=Counter()
        for tag,results in cases.items():
            seed=int(tag[-1])
            rows=held if tag.startswith("forward") else [x[::-1] for x in held]
            for kind,posted in results.items():
                rebuilt,_=replay(rows,kind,seed,thresholds=cuts)
                require(rebuilt==posted,"policy "+kind+" "+tag)
                stats["policies"]+=1
                counts.update({k:rebuilt["total"][k] for k in manifest["costs"]})
            if not live:
                continue
            sets[tag]=rows
            path="credit_"+tag+".json"
            receipt=json.loads(pinned(folder,path,credit_root["files"][path]))
            tips={}
            for rule in DR:
                new,states=replay(rows,rule,seed)
                require(shorter(new,results)==receipt["results"][rule],"counterfactual "+rule)
                if rule=="plain":
                    require(new==results["choose"],"original estimator")
                    for e,z in zip(states,receipt["fixed"],strict=True):
                        fixed_history(e.history,z)
                        stats["error_batches"]+=ROUNDS-1
                tips[rule]=new["total"]["net"]
                stats["alternatives"]+=1
                for key in ("n","bytes","calls","reference"):
                    stats["alternative_"+key]+=new["total"][key]
            reduced[tag]=tips
        require(dict(counts)==manifest["costs"] and
                counts["calls"]+2*len(train)==manifest["simulator_calls"],"work totals")
        stats.update(counts)
    require(all(stats["alternative_"+k]==v for k,v in credit_root["simulated"].items()),"replay totals")
    return dict(source=inputs,inputs=24,totals=dict(stats),net=reduced),sets


if __name__=="__main__":
    print(blob(review(*map(Path,sys.argv[1:]))[0]).decode(),end="")
