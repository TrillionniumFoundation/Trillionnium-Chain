"""Aggregate costs and errors. Run a whole shard with its recorded Python interpreter."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from pilot_trials import COUNT,SHARDS,CASES,run,need

HERE=Path(__file__).resolve().parent


def check_shard(shard):
    r=json.loads((HERE/"pilot_shards.json").read_text())[shard]
    need(r["version"]==list(sys.version_info[:3]))
    seed=(HERE/"pilot_seed.txt").read_text().strip()
    need(r==run(seed,shard))


def aggregate(rows):
    need(len(rows)==SHARDS and [s["shard"] for s in rows]==list(range(SHARDS)))
    totals={}
    for name in CASES:
        c=Counter()
        for row in rows:
            need(set(row["data"])==set(CASES))
            v=row["data"][name]
            need(all(type(x) is int and x>=0 for x in v.values()) and v["n"]==COUNT)
            need(sum(x for k,x in v.items() if k.startswith("mode_"))==COUNT)
            need(v["less"]+v["more"]<=COUNT and v["discordant"]<=v["bad"]<=COUNT)
            c.update(v)
        delta=c["baseline"]-c["paid"]
        totals[name]=dict(counts=dict(c),valid=name!="untrusted",
                          draws_saved=delta,
                          round_delta=c["rounds"]-c["direct_rounds"],
                          ceiling=str(F(delta,c["proxy"])) if c["proxy"] and name!="untrusted" else None,
                          savings_units_100={str(k):100*delta-k*c["proxy"] for k in (0,1,5,10,20,25)}
                          if name!="untrusted" else None)
    return totals


if __name__=="__main__":
    if len(sys.argv)==1:
        print(json.dumps(aggregate(json.loads((HERE/"pilot_shards.json").read_text())),sort_keys=True,indent=2))
    else:
        check_shard(int(sys.argv[1]))
