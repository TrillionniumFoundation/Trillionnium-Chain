"""Independent arithmetic on fixed routing losses. No identities, minting or task claims."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations,product
import json
from pathlib import Path
import sys

from replay import check

HEPTA = "196b3a127e89ff1e9fbe13cf7efb984904c9db5b"
LOCK = {"host_results":"a945a5daacac56453d6aed5d0f20855a35f14b58c03efb40905eb8d9571afae6",
        "host_runs":"eff099ce8e4339d05d2f5d2110899f8f331b9d19c2f1f838ff5cde95af75b79a",
        "host_stability":"4052df4dad8ed0768c93f6c3936c507f2b9310e02cd663b6961cbb005e33358b"}
Q = 1<<48
FULL = 15


def read(root,name):
    with (root/(name+".json")).open("rb") as f:
        b = f.read(32769)
    check(len(b)<=32768 and sha256(b).hexdigest()==LOCK[name],"identity")
    return json.loads(b)


def wire(fit,runs,code):
    check([u["rank"] for u in runs["setup"]]==list(range(4)) and
          sum(u["rows"] for u in runs["setup"])==164982,"input partition")
    for j,part in enumerate(runs["setup"]):
        check(part["bytes"]==part["rows"]*10 and
              part["base64_bytes"]==4*((part["compressed"]+2)//3),"input bytes")
    init = 42+2*(65*66//2+65)*2
    candidate = 42+19*65*4
    val = 42+4*4+4*15*16
    check(fit["bytes"]==dict(stats=4*init,fanout=4*candidate,feedback=4*val),"payload")
    text = []
    for batch in (1,2):
        total = 0
        for phase,length,key in (("stats",init,"stats"),("val",val,"feedback")):
            run = runs[f"four{phase}{batch}"]
            check(run["phase"]==phase and run["batch"]==batch and
                  run["worker_source"]==code["host_peer.py"],"worker")
            check(len(run["peers"])==4,"node count")
            for i,p in enumerate(run["peers"]):
                check(p["sha256"]==fit[key][i] and p["rank"]==i and p["message_bytes"]==length and
                      type(p["exit"]) is int and p["exit"]==p["stderr_bytes"]==0 and not p["reused"]
                      and p["truncated"]=={"stdout":False,"stderr":False},"receipt")
                check(p["output_text_bytes"]==4*((length+2)//3)+1,"encoded")
                total += p["input_script_bytes"]+p["output_text_bytes"]
        text.append(total)
    return dict(numerical=4*(init+candidate+val),control_stdin_stdout=text,
                staged_once=sum(u["base64_bytes"] for u in runs["setup"]))


def choose(row,owner,offer):
    candidates = [m for m in range(1,16) if m&owner and m.bit_count()<=3 and m&offer==m]
    return min(candidates,key=lambda m:(row[m-1],m.bit_count(),m))


def game(row,bucket,optional):
    base = 1<<bucket
    def value(mask):
        use = choose(row,base,mask) if optional else mask
        return row[base-1]-row[use-1]
    totals = [0]*4
    negative = zero = 0
    for order in permutations([j for j in range(4) if j!=bucket]):
        s = base
        payout = 0
        for j in order:
            nxt = s|(1<<j)
            marginal = value(nxt)-value(s)
            negative += marginal<0
            zero += marginal==0
            totals[j] += marginal
            payout += marginal
            s = nxt
        check(payout==value(FULL),"telescoping")
    check(sum(totals)==6*value(FULL) and totals[bucket]==0,"efficiency")
    if optional:
        check(negative==0,"nested choice")
    # One discrete mixed derivative for each unordered pair and each background set.
    effects = []
    for i in range(4):
        for j in range(i+1,4):
            pair = (1<<i)|(1<<j)
            if pair&base:
                continue
            for t in (base,FULL^pair):
                d = value(t|pair)-value(t|1<<i)-value(t|1<<j)+value(t)
                effects.append((d,i,j,t))
    check(len(effects)==6,"pairs")
    return totals,dict(loss_reduction=str(F(value(FULL),Q)),negative=negative,zero=zero,
                       allocation=[str(F(x,6*Q)) for x in totals],
                       complements=sum(d>0 for d,*_ in effects),substitutes=sum(d<0 for d,*_ in effects),
                       largest=max(effects),smallest=min(effects))


def frontier(losses):
    # Exactly k optional external memberships. The same donor in two buckets counts twice.
    options = [[m for m in range(1,16) if m&(1<<j) and m.bit_count()<=3] for j in range(4)]
    best = {}
    for masks in product(*options):
        degree = sum(m.bit_count()-1 for m in masks)
        total = sum(losses[i][m-1] for i,m in enumerate(masks))
        best[degree] = min((total,masks),best.get(degree,(total,masks)))
    check(len(best)==9,"degree coverage")
    out = []
    for k,(v,masks) in sorted(best.items()):
        lower = max([F(0)]+[F(v-w,(j-k)*Q) for j,(w,_) in best.items() if j>k])
        upper = min((F(w-v,(k-j)*Q) for j,(w,_) in best.items() if j<k),default=None)
        valid = upper is None or lower<=upper
        out.append(dict(degree=k,masks=masks,loss=str(F(v,Q)),viable=valid,
                        low=str(lower),high=None if upper is None else str(upper)))
    return out


def inspect(doc,runs,stability):
    fit = doc["fit"]
    sizes = fit["held"]
    check(sizes==[3276,23225,7358,5] and sum(sizes)==33864,"held partition")
    losses = []
    for line in fit["aggregate_loss"]:
        check(len(line)==15 and all(type(v) is str and v.isascii() and v.isdecimal()
              and len(v)<=39 and int(v)<2**128 and str(int(v))==v for v in line),"integer losses")
        losses.append([int(v) for v in line])
    check(len(losses)==4,"buckets")
    chosen = [choose(row,1<<j,FULL) for j,row in enumerate(losses)]
    check(chosen==fit["masks"]["two"] and chosen==[b["chosen"] for b in stability["buckets"]],"selection")
    check(sum(j.bit_count()-1 for j in chosen)==5,"degree")
    panel = doc["evaluation"]["methods"]
    for key,masks in fit["masks"].items():
        if key=="all_train":
            continue
        value = sum(losses[j][m-1] for j,m in enumerate(masks))
        check(abs(fit["diagnostics"][key]["mse"]-float(F(value,Q*sum(sizes))))<1e-14,"score")
    games = {}
    for optional,key in ((True,"choice"),(False,"forced")):
        total = [0]*4
        rows = []
        unused = []
        for i,row in enumerate(losses):
            amounts,result = game(row,i,optional)
            for j,a in enumerate(amounts):
                total[j] += a
                if optional and a>0 and not (chosen[i]&(1<<j)):
                    unused.append([i,j,str(F(a,6*Q))])
            rows.append(result)
        games[key] = dict(by_bucket=rows,credits=[str(F(a,6*Q)) for a in total],
                          overall_decrease=str(F(sum(total),6*Q)),unused_with_positive_share=unused)
    a,b = [panel[k]["all"] for k in ("two","pooled")]
    saved = b["false_call"]-a["false_call"]
    missed = a["miss"]-b["miss"]
    check(saved>0 and missed>0,"tradeoff")
    return dict(hepta=HEPTA,inputs=LOCK,counts=wire(fit,runs,doc["code"]),selected=chosen,
                fit_games=games,held_frontier=frontier(losses),
                observed_test=dict(false_calls_saved=saved,extra_misses=missed,
                                   equal_cost_ratio_false_to_miss=str(F(missed,saved))),
                independent_useful_work=False)


def main(root):
    print(json.dumps(inspect(*(read(root,k) for k in LOCK)),sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
