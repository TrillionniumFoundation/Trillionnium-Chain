"""Bounds conditional on common-rate clocks for each host and the relay controller."""
from pathlib import Path
import json
from itertools import chain
HERE=Path(__file__).resolve().parent
ALL=HERE.parent/"cell_matrix_relay"/"records"
PHASE=HERE.parent/"cell_matrix_phased"/"records"
MS=10**6


def check(ok):
    if not ok:
        raise ValueError("clock evidence")


def mapping(clock,remote,host):
    # Include one full controller tick on either side. An offset is host minus controller.
    begin=(clock["start"]-1)*MS
    end=(clock["stop"]+1)*MS
    a,b=remote["utc_ns"]
    check(begin<end and a<=b)
    return dict(host=host,begin=begin,end=end,a=a,b=b,lo=b-end,hi=a-begin,
                elapsed=remote["elapsed_ns"],excess=end-begin-(b-a))


def fit(marks):
    low={}
    high={}
    for m in marks:
        k=m["host"]
        low[k]=max(low.get(k,m["lo"]),m["lo"])
        high[k]=min(high.get(k,m["hi"]),m["hi"])
    return {k:[low[k],high[k]]for k in sorted(low)}


def group(readers,consumer,bands):
    # All source clocks are distinct from the consumer.
    check(len(readers)==len({r["host"]for r in readers})==3 and
          all(r["host"]!=consumer["host"] and r["end"]<=consumer["begin"] for r in readers))
    def values(pick,position):
        return [r[position]-bands[r["host"]][pick]for r in readers]
    lo,hi=bands[consumer["host"]]
    demand=min(r["begin"]for r in readers)
    response=max(r["end"]for r in readers)
    # First two values are relative to the expanded first controller boundary.
    ready=[max(values(k,"b"))-demand for k in (1,0)]
    finish=[consumer["b"]-hi-demand,consumer["b"]-lo-demand]
    bridge=[consumer["a"]-hi-demand-ready[1],consumer["a"]-lo-demand-ready[0]]
    check(0<=ready[0]<=ready[1]<=response-demand and 0<=bridge[0]<=bridge[1])
    check(ready[1]<=finish[0]<=finish[1]<=consumer["end"]-demand)
    return dict(ready=ready,finish=finish,after_last_source=bridge,
                observed_fetch=response-demand-2*MS,
                observed_application=consumer["end"]-demand-2*MS,
                source_elapsed=[r["elapsed"]for r in readers],
                receiver_elapsed=consumer["elapsed"])


def load(folder):
    clocks=json.loads((folder/"clock.json").read_bytes())["logs"]
    marks={}
    for row in map(json.loads,(folder/"sites.jsonl").read_text().splitlines()):
        host=str(row["site"])
        key=row["op"]+host+row.get("row",{}).get("stage","")
        check(key not in marks)
        marks[key]=mapping(clocks[key],row,host)
    for k in sorted(set(clocks)-set(marks)):
        file=folder/(("result"if k=="restore"else k)+".json")
        marks[k]=mapping(clocks[k],json.loads(file.read_bytes()),"reader")
    check(sorted(marks)==sorted(clocks))
    return marks


def report(folders):
    trials=[load(x)for x in folders]
    marks=list(chain.from_iterable(row.values()for row in trials))
    windows=fit(marks)
    check(all(a<=b for a,b in windows.values()))
    results=[]
    for t in trials:
        package={}
        for op,phase in (("parent","P"),("child","C")):
            g=[t["read"+str(i)+phase] for i in range(3)]
            consumer=t[op]if op in t else t["restore"]
            package[phase]=group(g,consumer,windows)
            package[phase]["local_band"]=group(g,consumer,fit(t.values()))["after_last_source"]
        results.append(package)
    return dict(common=windows,brackets=len(marks),conditional=True,trials=results,
                production=False,qualification="HOLD_NO_GO")


def folders():
    return [ALL/"relay-1",ALL/"relay-2",PHASE/"matrix-phase-b1",PHASE/"matrix-phase-b2"]


if __name__=="__main__":
    print(json.dumps(report(folders()),sort_keys=True,separators=(",",":")))
