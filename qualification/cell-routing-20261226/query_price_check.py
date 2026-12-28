"""Independent per-graph accounting and continuous-price certificates."""
from fractions import Fraction as F
from pathlib import Path
import json

from available_check import ROOT,integer,original,verify
from information_check import table
from signal_check import EPS,q,search
from sunk_check import need

HERE=Path(__file__).resolve().parent
A=(1,2,12,8)
B=(1,10,4,8)
C=(9,2,4,8)
SCHEDULE=(None,0,1,2,4,8,16,32,64,128)


def reconstruct(legal):
    tables=[{} for _ in range(16)]
    for (d,g),(scores,delta,pay) in legal.items():
        n=[len({pay[i] for i,s in enumerate(scores) if s==x}) for x in scores]
        if max(n)>4:
            continue
        tables[d][g]=tuple((a,int(b>1)) for a,b in zip(delta,n,strict=True))
    need(all(tables))
    return tables


def tabulate(tables,t):
    return [{g:tuple(b if t is None else a+b*t for a,b in pairs) for g,pairs in state.items()}
            for state in tables]


def peak(tables,t):
    rows=tabulate(tables,t)
    return max(min(max(v) for v in state.values()) for state in rows)


def cap_intervals(tables):
    # Every graph's peak is max(a,b+t) or is constant/affine alone.
    # All intersections are integers and no positive intersection exceeds limit.
    limit=max(a for state in tables for opts in state.values() for a,b in opts)
    values=[peak(tables,n) for n in range(limit+2)]
    result=[]
    for i,(u,v) in enumerate(zip(values,values[1:])):
        slope=v-u
        need(slope in (0,1))
        if not result or result[-1]["slope"]!=slope:
            result.append(dict(start=i,intercept=u-slope*i,slope=slope))
    need(result[-1]["slope"]==1)
    return result


def max_fee(tables,budget):
    # Maximum fee compatible with the stated hard cap, independent of the expected optimum.
    need(integer(budget))
    answer={}
    for d,state in enumerate(tables):
        room=[]
        for pairs in state.values():
            if any(a>budget for a,b in pairs):
                continue
            asked=[a for a,b in pairs if b]
            room.append(budget-max(asked) if asked else None)
        need(room)
        if None not in room:
            answer[d]=max(room)
    need(answer)
    fee=min(answer.values())
    return dict(budget=budget,maximum=fee,binding=[d for d,v in answer.items() if v==fee])


def high(tables,proof):
    # D=8 panels 2 and 4, with a channel which flips exactly 10%.
    # The likelihood of choosing a non-C graph on 2 is at most 9 times
    # the likelihood on 4, irrespective of the binary classification.
    rows=tables[8]
    need(set(rows)=={A,B,C})
    for g in rows:
        need(rows[g][2]==((8,1) if g==C else (0,0)))
        need(rows[g][4]==((0,1) if g==C else (2,1)))
    # Other supply states keep the price-16 plan forever. Their expected
    # cost increases by at most one per unit fee on each outcome.
    need(proof["mask"]==25 and proof["records"][8]["value"]=="1752/109")
    need(max(q(r["value"]) for d,r in enumerate(proof["records"]) if d!=8)<=16)
    # At d=8, message zero uses C, message one mixes A with probability
    # 80/(9t+74) and C otherwise. Multiply both sides by (9t+74)>0.
    # Evaluate residual coefficients in s=t-16, using exact interpolation.
    tight=[]
    for j in range(7):
        for error in (F(0),EPS):
            prob_one=error if 25>>j&1 else 1-error
            def slack(s):
                t=s+16
                h=9*t+74
                a,b=rows[A][j]
                c,d=rows[C][j]
                return t*h+16-(h-80*prob_one)*(c+d*t)-80*prob_one*(a+b*t)
            u,v,w=map(slack,(0,1,2))
            quad=(w-2*v+u)/2
            linear=v-u-quad
            need(min(quad,linear,u)>=0)
            if quad==linear==u==0:
                tight.append([j,str(error)])
    need(tight==[[2,"1/10"],[4,"1/10"]])
    return tight


def audit(legal,report,e):
    need(integer(report["cost"]) and report["cost"]==e and
         integer(report["symbols"]) and report["symbols"]==4 and report["error"]=="1/10")
    tables=reconstruct(legal)
    result=[]
    last=None
    for expected,record in zip(SCHEDULE,report["cases"],strict=True):
        t=record["fee"]
        need(t==expected and (t is None or integer(t)))
        opt=record["optimum"]
        v=search(tabulate(tables,t),opt)
        z=peak(tables,t)
        need(integer(record["minimum_peak"]) and z==record["minimum_peak"])
        if t is None:
            need(v==1)
        else:
            if last:
                need(last[1]<=v<=last[1]+t-last[0])
            last=t,v
            need(v>=t+F(16,9*t+74))
            if t>=16:
                need(v==t+F(16,9*t+74))
        result.append(dict(fee=t,expected=str(v),minimum_peak=z,
                           expected_plan_peak=max(x["peak"] for x in opt["records"])))
    tight=high(tables,report["cases"][SCHEDULE.index(16)]["optimum"])
    budget=max_fee(tables,30)
    need(peak(tables,budget["maximum"])==30 and peak(tables,budget["maximum"]+1)>30)
    return dict(cost=e,rows=result,hard_cap=budget,intervals=cap_intervals(tables),tight=tight)


def main():
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    deviations=verify(prior,data)
    results=[]
    for e in (0,1):
        report=json.loads((HERE/f"query_price_{e}.json").read_bytes())
        results.append(audit(table(data,prior,e),report,e))
    return dict(results=results,cuts=2*len(SCHEDULE)*63,states=2*len(SCHEDULE)*16,
                deviations=sum(deviations))


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
