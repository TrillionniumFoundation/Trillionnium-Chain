"""Report component and complete-process clocks separately."""
from statistics import median
import inputs as v
from inputs import need,compact


def rank(values,q):
    data=sorted(values)
    need(data and 0<q<=100,"nearest rank")
    return data[(q*len(data)+99)//100-1]


def arm(values):
    return dict(p50_ns=rank(values,50),p99_ns=rank(values,99),sum_ns=sum(values),n=len(values))


def compare(pairs):
    a,z=zip(*pairs,strict=True)
    return dict(base=arm(a),current=arm(z),wins=sum(x>y for x,y in pairs),ties=sum(x==y for x,y in pairs),
                paired_median_ns=median(x-y for x,y in pairs),
                ratio_of_sums=round(sum(a)/sum(z),6),ratio_of_p50=round(rank(a,50)/rank(z,50),6))


def accounts(batch):
    result=[]
    for case in range(6):
        trials=[]
        sums=[]
        for i,_,_,_,rows in batch:
            s=[x for x in rows if x.get("case")==case]
            recorded={(r["pair"],r["arm"]):r["elapsed_ns"] for r in s}
            pairs=[(recorded[k,"original"],recorded[k,"current"]) for k in range(8)]
            need(len(s)==16,"all pairs")
            trials.extend(pairs)
            sums.append([i,sum(a for a,b in pairs),sum(b for a,b in pairs)])
        result.append(dict(case=case,accounts=s[0]["account_count"],wall=compare(trials),
                           process_sums=sums,by_first=[compare(trials[j::2])for j in range(2)]))
    return result


def group_root(rows,count,warm):
    src=[x for x in rows if x["kind"]=="root" and x["accounts"]==count and
         x["temperature"]==("warm" if warm else "cold")]
    pairs=[]
    for a,z in zip(src[::2],src[1::2],strict=True):
        need((a["round"],a["instance"])==(z["round"],z["instance"])and
             {a["arm"],z["arm"]}=={0,1},"same round and instance")
        pairs.append((a,z,a["arm"]) if a["arm"]==0 else (z,a,a["arm"]))
    need(len(pairs)==(100 if warm else 2),"all pairs")
    return pairs


def roots(batch):
    result=[]
    for count in (1024,9216):
        for warm in (False,True):
            pairs=[]
            by_owner=[]
            def info(ab,key):
                return compare([(a[key],z[key])for a,z,_ in ab])
            for i,_,_,_,rows in batch:
                sub=group_root(rows,count,warm)
                pairs+=sub
                by_owner.append([i]+[sum(r[j][key] for r in sub)for key in
                                ("elapsed_ns","thread_cpu_ns")for j in (0,1)])
            result.append(dict(accounts=count,warm=warm,wall=info(pairs,"elapsed_ns"),
                      thread=info(pairs,"thread_cpu_ns"),by_process=by_owner,
                      by_first=[info([r for r in pairs if r[-1]==a],"elapsed_ns") for a in range(2)]))
    return result


def main():
    pilot_a,pilot_b,*rows=v.load()
    need([r[1] for r in [pilot_a,pilot_b]]==[454,459] and len(rows)==16,"pilot split")
    groups=[]
    for index in (454,459):
        runs=[r for r in rows if r[1]==index]
        for pct in (100,25):
            batch=[r for r in runs if r[2]==pct]
            need(len(batch)==4,"equal strata")
            groups.append(dict(index=index,quota=pct,runs=[dict(run=i,**c) for i,_,_,c,_ in batch],
                               values=(accounts if index==454 else roots)(batch)))
    pairs=[]
    for start in range(0,len(rows),4):
        for i in (0,1):
            t=rows[start+i]
            u=rows[start+3-i]
            need(t[1]==u[1]and {t[2],u[2]}=={25,100},"process pair")
            a,b=sorted((t,u),key=lambda x:x[2])
            pairs.append(dict(index=t[1],first=t[2],ids=[a[0],b[0]],
                wall_ratio=round(a[3]["elapsed_ns"]/b[3]["elapsed_ns"],6),
                cpu_ratio=round(a[3]["cpu_us"]/b[3]["cpu_us"],6)))
    return dict(groups=groups,process_pairs=pairs,pilots_excluded=2,startup_failures=1,
                whole_node_performance_qualified=False,independent_hosts=False)


if __name__=="__main__":
    print(compact(main()),end="")
