"""Check every binary pre/post split using a separately reconstructed dispatch catalog."""
import json
from pathlib import Path

from available_check import ROOT,integer,original,verify
from information_check import table
from signal_check import BITS,EPS,entry,lower,q
from sunk_check import need


def restrict(legal,mask):
    result=[{} for _ in range(16)]
    for (d,g),(values,gap,pay) in legal.items():
        # A function (total score, one verified bit) -> payout must exist.
        keys={(v,(mask>>j)&1) for j,v in enumerate(values)}
        pairs={(v,(mask>>j)&1,pay[j]) for j,v in enumerate(values)}
        if len(keys)==len(pairs):
            result[d][g]=tuple(gap)
    return result


def verify_fixed(report,e,data,prior):
    legal=table(data,prior,e)
    need(report["order"]==list(data) and report["error"]=="1/10")
    game=report["game"]
    pre,post=game["pre"],game["post"]
    need(integer(game["cost"]) and game["cost"]==e and
         integer(pre) and integer(post) and pre in BITS and post in BITS)
    value=q(game["value"])
    cases={a:restrict(legal,a) for a in BITS}
    valid=[a for a in BITS if all(cases[a])]
    need([x[0] for x in game["cuts"]]==valid and post in valid)
    targets=cases[post]
    solved=[entry(t,pre,EPS,r) for t,r in zip(targets,game["records"],strict=True)]
    need(max(x for x,h in solved)==value)
    tested=0
    for a,certs in game["cuts"]:
        need(integer(a) and [z[0] for z in certs]==list(BITS))
        for b,d,dual in certs:
            need(integer(b) and integer(d) and d<16)
            need(lower(cases[a][d],b,EPS,dual)>=value)
            tested+=1
    return dict(cost=e,value=str(value),valid_post=len(valid),impossible_post=len(BITS)-len(valid),
                pre=pre,post=post,certificates=tested,peak=max(h for x,h in solved),
                binding=[d for d,(x,h) in enumerate(solved) if x==value])


def run(folder):
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    return [verify_fixed(json.loads((folder/f"post_fixed_{e}.json").read_bytes()),e,data,prior)
            for e in (0,1)]


if __name__=="__main__":
    print(json.dumps(run(Path(__file__).resolve().parent),sort_keys=True))
