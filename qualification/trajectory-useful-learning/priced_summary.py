"""Compare saved exact charges and replay a shard on its named Python version."""
from collections import Counter
from pathlib import Path
from fractions import Fraction as F
import json
import sys
from priced_trials import SHARDS,COUNT,CASES,arms,FEE,PEERS,PILOT,H,N,run,need

HERE=Path(__file__).parent
FIELDS=set("audits proxy rounds price change bad less more disagreement".split())


def collect(records):
    need(len(records)==SHARDS)
    table={k:{t:Counter() for t in arms()} for k in CASES}
    for i,shard in enumerate(records):
        need(set(shard)=={"count","shard","version","data"})
        need(shard["shard"]==i and shard["count"]==COUNT and
             shard["version"]==([3,12,3] if i in (1,4) else [3,14,4]))
        need(shard["data"].keys()==CASES.keys())
        for name,rows in shard["data"].items():
            need(rows.keys()==arms().keys())
            for key,r in rows.items():
                need(r.keys()==FIELDS and all(type(v) is int and v>=0 for v in r.values()))
                need(max(r["bad"],r["change"],r["less"]+r["more"],r["disagreement"])<=COUNT)
                need(PEERS*PILOT*COUNT<=r["audits"]<=PEERS*H*COUNT and r["proxy"]<=PEERS*N*COUNT)
                need(COUNT<=r["rounds"]<=(6+len(arms()[key]))*COUNT)
                need(r["price"]==100*(r["audits"]+FEE*r["rounds"])+r["proxy"])
                if key=="dense":
                    need(not (r["less"] or r["more"] or r["change"]))
                table[name][key].update(r)
    for entries in table.values():
        d=entries["dense"]
        for r in entries.values():
            r["extra_cents"]=r["price"]-d["price"]
            delta=d["rounds"]-r["rounds"]
            r["break_even_fee"]=str(F(100*(r["audits"]-d["audits"])+r["proxy"]-d["proxy"],100*delta)) if delta>0 else None
    return dict(panels=SHARDS*COUNT,fee=FEE,totals=table,payment=False,production=False)


if __name__=="__main__":
    records=json.loads((HERE/"priced_shards.json").read_bytes())
    result=collect(records)
    if len(sys.argv)==1:
        print(json.dumps(result,sort_keys=True,indent=2))
    else:
        i=int(sys.argv[1])
        need(len(sys.argv)==2 and 0<=i<SHARDS and records[i]["version"]==list(sys.version_info[:3]))
        need(run((HERE/"priced_seed.txt").read_text().strip(),i)==records[i])
        print("verified",i)
