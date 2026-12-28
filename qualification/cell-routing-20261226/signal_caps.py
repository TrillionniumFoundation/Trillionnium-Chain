"""All 63 static one-bit classifiers at specified funding ceilings."""
import json
import sys

from noisy_signal import ROOT,STATES,original,prepare,verify,rows
from signal_budget import EPS,search


def run():
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    results=[]
    for e in (0,1):
        opt,choices,_=prepare(data,prior,e)
        cases=[]
        for cap in (30,55):
            tables=[rows(opt,choices,d,cap) for d in STATES]
            best=search(tables)
            print(e,cap,best["mask"],best["value"],file=sys.stderr,flush=True)
            cases.append(dict(cap=cap,search=best))
        results.append(dict(cost=e,cases=cases))
    return dict(error=str(EPS),order=list(data),cases=results)


if __name__=="__main__":
    sys.stdout.write(json.dumps(run(),sort_keys=True,separators=(",",":"))+"\n")
