"""Measure conditional switching costs on the fixed 25 percent CPU arrays."""
import json
from pathlib import Path
import sys
import envelope as e

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_retained_stream"))
import joint
from joint import t
from period import observed
S=10**9


def blocks(samples,length):
    chunks={}
    b=0
    for name,x in samples:
        a,w,start,lead,p=observed(x)
        e.need(lead==10*S and len(a)%length==0,"exact coverage")
        b=max(b,start)
        for i in range(0,len(a),length):
            k=f"{name}.{i}"
            e.need(k not in chunks,"one paired cost")
            chunks[k]=a[i:i+length],w[i:i+length]
    return chunks,b


def panel(samples,length):
    groups,b=blocks(samples,length)
    runs=[]
    for period in (250_000_000,S,1_500_000_000):
        for d in (6*S,8*S):
            case=e.compare(groups,period,b,10*S,d)
            case["joint_ok"]=case["startup_ok"]and case["max_delay_ns"]is not None
            runs.append(case)
    return dict(word_length=length,members=len(groups),scenarios=runs)


def report():
    jobs=t.collect(t.HERE/"observations")[1:]
    result=[]
    for keep in (115,120):
        for selected in ("one-second","all"):
            trials=[(name,x)for name,k,ms,res,x,dif in jobs if k==keep and
                    (selected=="all" or ms==1000)]
            e.need(len(trials)==(6 if selected=="all"else 2),"balanced panel")
            result.append(dict(keep=keep,selection=selected,arms=[q[0]for q in trials],
                               panels=[panel(trials,n)for n in (80,16,1)]))
    return dict(experiments=result,production=False,forecast=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,separators=(",",":")))
