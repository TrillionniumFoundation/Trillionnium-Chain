"""An equal-service-time scheduling diagnostic. No replay clocks are changed."""
from fractions import Fraction
from itertools import combinations_with_replacement, product
from cost_ledger import require,OFFSETS,D,S
from reconcile import RUN,ARCHIVE,MANIFEST,HEAD,TREE,EXTRA


def limit(releases,end,m):
    require(m>0 and releases and end>=max(releases),"eligible inputs")
    t=sorted(releases)
    return min(Fraction(end-r,(len(t)-i+m-1)//m)for i,r in enumerate(t))


def brute(arrivals,end,lanes):
    # Independent state space over all job and lane choices. Start each
    # next assigned job as soon as both the job and its lane are ready.
    def feasible(p):
        seen=set()
        def step(pending,free):
            if not pending:
                return True
            if (pending,free)in seen:
                return False
            seen.add((pending,free))
            for i,t in enumerate(pending):
                for j,u in enumerate(free):
                    done=max(t,u)+p
                    if done>end:
                        continue
                    tail=tuple(sorted(free[:j]+free[j+1:]+(done,)))
                    if step(pending[:i]+pending[i+1:],tail):
                        return True
            return False
        return step(tuple(arrivals),(0,)*lanes)
    return max(q for q in range(end+1) if feasible(q))


def compare():
    cases=0
    for end,n,m in product(range(1,6),range(1,5),range(1,4)):
        for t in combinations_with_replacement(range(end+1),n):
            p=limit(t,end,m)
            require(brute(t,end,m)==int(p),"exhaustive integer frontier")
            cases+=1
    return cases


def stats(group):
    def extent(items):
        return [min(items),max(items)]
    eligible=[t for x in group for t in x["times"]if t[2]=="validated"]
    unknown=sum(t[2]=="unknown"for x in group for t in x["times"])
    observed=sum(len(x["times"])for x in group)
    require(observed==len(eligible)+unknown,"supported outcomes")
    def total(k):
        return sum(x[k]for x in group)
    def pair(k):
        return [sum(x[k][i]for x in group)for i in [0,1]]
    def nominal(x):
        return x["cpu"]-x["setup"]
    return dict(planned=3*len(group),observed=observed,confirmed=len(eligible),unknown=unknown,
                absent=3*len(group)-observed,
                elapsed=extent([b-a for a,b,_ in eligible])if eligible else None,
                phase_total=total("wall"),submit=pair("submit"),history=pair("history"),
                receiver=total("receiver_records"),imports=total("import_count"),
                checkpoint_calls=total("check_count"),
                checkpoint_ns=extent([x["check_cpu"]for x in group]),
                cpu_after_setup=extent([nominal(x) for x in group]),
                unknown_end_minus_window=extent([x["times"][-1][1]-D for x in group]),
                count_above_nominal=sum(nominal(x)>15*S//2 for x in group))


def summarize(rows):
    group=[]
    attempts=[]
    archives=[]
    sources={RUN:[ARCHIVE,MANIFEST,HEAD,TREE],**EXTRA}
    require([r["run"]for r in rows]==list(sources),"pinned campaign order")
    for r in rows:
        meta=sources[r["run"]]
        require([r["manifest"],r["source"],r["tree"]]==meta[1:]and r["qualification"]=="HOLD_NO_GO"
                and len(r["attempts"])==3,"source and attempts")
        local=[]
        for a in r["attempts"]:
            attempts.append(a["report"])
            require(a["exit"]==101 and [q["mode"]for q in a["phases"]]==
                    ["baseline","from-zero","late-product"],"incomplete attempt")
            for q in a["phases"]:
                require(0<q["setup"]<q["cpu"]and q["wall"]>D and q["history"][0]==q["import_count"],
                        "nested costs")
                require([w[2]for w in q["times"]]in (["validated","unknown"],["unknown"]),
                        "fixed observation patterns")
                cursor=0
                for (start,end,outcome),offset in zip(q["times"],OFFSETS):
                    require(max(offset,cursor)<=start<end and (end<=D)==(outcome=="validated"),
                            "sequential execution, confirmed inside window")
                    cursor=end
                local.append(q)
        archives.append([r["source"][:8],stats(local)])
        group.extend(local)
    require(len(set(attempts))==12 and len(set(tuple(q["identity"])for q in group))==1,
            "different reports, same scheduled transactions")
    modes=[[k,stats([q for q in group if q["mode"]==k])]for k in ["baseline","from-zero","late-product"]]
    thresholds=[limit(OFFSETS,D,m)for m in range(1,4)]
    times=[q["times"][0][1]-q["times"][0][0]for q in group if q["times"][0][2]=="validated"]
    return dict(campaigns=archives,modes=modes,all=stats(group),
                distinct_validated_ids=len({q["identity"][i]for q in group
                    for i,w in enumerate(q["times"])if w[2]=="validated"}),
                equal_service_limit_ns=[[v.numerator,v.denominator]for v in thresholds],
                within_equal_service=[sum(t<=v for t in times)for v in thresholds],
                production=False,network_capacity=None)
