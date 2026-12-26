"""Recheck workload identities, exact lengths, native call paths and paired timings offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PIN="8c48a904c93552e760ddc6d2531e575a28058c34659cc7de2264e927946b1f1e"
LIBS=("trnm_mvcc_fee","trnm_protocol","trnm_crypto_primitives","hex","serde_json")
ORDERS=((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1))
FULL="FullRoot(KeyBudget)"
PATHS=(None,(FULL,FULL),("RebuiltTree","CheckedApply"),("CheckedApply","CheckedApply"))
METHODS=("direct","full","cold","prior")
NAMES=("shared_2","shared_64","shared_256","distinct_256")


def check(ok,label):
    if not ok:
        raise ValueError(label)


def sha(p):
    h=sha256()
    with p.open("rb") as f:
        while chunk:=f.read(1<<20):
            h.update(chunk)
    return h.hexdigest()


def valid(s):
    return isinstance(s,str) and len(s)==64 and len(bytes.fromhex(s))==32


def size(value):
    return len(json.dumps(value,separators=(",",":")).encode())


def expected(case):
    # Model only the ledger effects of the executed transfer fixture.
    n=(512,2048)[case//4]
    p=(2,64,256,256)[case%4]
    d=256 if case%4==3 else 1
    ak=len("account:")+64
    ik=len("meta:issued")
    bal=10**9
    wallet=size(dict(balance=bal,nonce=0))
    sender=size(dict(balance=bal-300*(256//p),nonce=256//p))
    receiver=size(dict(balance=bal+256//d,nonce=0))
    reward=len("reward:")+64+size(dict(owner="a"*64,amount=77544,maturity=21))
    issue=size(n*bal)
    extra=size(n*bal+1000)
    old=(ak+wallet)*n+len("model:current")+size("0"*64)+ik+issue
    new=old+p*(sender-wallet)+d*(receiver-wallet)+extra-issue+reward
    diff=p*(ak+wallet+sender)+d*(ak+wallet+receiver)+ik+issue+extra+reward
    return dict(state_keys=[n+2,n+3],payload_bytes=[old,new],changed=[p+d+2,diff],fees=76544)


def verify_trial(raw,record):
    process=record["process"]
    check(record["exit"]==record["stderr_bytes"]==0 and sha256(raw).hexdigest()==record["stdout"],
          "successful process and stdout")
    cases=list(map(json.loads,raw.splitlines()))
    check(process in range(4) and len(cases)==8,"eight cohorts")
    check(sha(HERE/"pins.json")==PIN,"manifest")
    prior=json.loads((HERE/"pins.json").read_bytes())["prior"]
    fixed={}
    samples={}
    wall=0
    for position,item in enumerate(cases):
        c=(2*process+position)%8
        check((item["process"],item["case"])==(process,c),"cohort order")
        check(all(item[k]==v for k,v in expected(c).items()),"state and delta accounting")
        check(item["seed_ns"]>0 and item["seed_charge"]>item["payload_bytes"][0],"seeding")
        check(all(valid(item[k]) for k in prior[0]),"native identities")
        source=prior[(0,1,3,4)[c%4]]
        check(all(item[k]==source[k] for k in ("input","receipts")),"prior transaction and receipt identities")
        if c<4:
            check(item["parent"]==prior[3]["parent"],"same 514-key parent")
            if c>=2:
                check(item["root"]==source["root"],"prior successor root")
        reference={k:v for k,v in item.items() if k not in ("samples","seed_ns","process")}
        charges={}
        check(len(item["samples"])==20,"warm-up and four rotations")
        groups=[{} for _ in range(5)]
        for i,line in enumerate(item["samples"]):
            r,a,t,b,tr,rt,sigs,spec,committed,replay,obs=line
            check(r==i//4 and a==ORDERS[(process+c+r)%4][i%4],"balanced order")
            check(all(type(x) is int for x in line[:-1]) and min(tr,rt)>0 and t>=b+tr+rt and
                  (b==0 if a==0 else b>0),"nested timers")
            check([sigs,spec,committed,replay]==[256,256 if c%4==3 else 1,256,0],"native accounting")
            if a==0:
                check(obs is None,"standalone execution")
            else:
                bind,after,pc,sc,retained,d,payload=obs
                check((bind,after)==PATHS[a] and [d,payload]==item["changed"],"parent and successor paths")
                check(pc>=item["seed_charge"] and sc>=max(item["payload_bytes"]),"workspace charge")
                check((retained is None) if a==1 else retained>item["payload_bytes"][1],"retained charge")
                check(charges.setdefault(a,obs[2:5])==obs[2:5],"stable path charges")
            groups[r][a]=line
            wall+=t
        check(charges[2]==charges[3],"common checked apply charges")
        reference["charges"]=charges
        fixed[c]=reference
        samples[c]=(item["seed_ns"],groups[1:])
    check(len({x["root"] for x in fixed.values()})==8,"different successors")
    check(len({fixed[c]["parent"] for c in range(4,8)})==1 and
          fixed[4]["parent"]!=fixed[0]["parent"],"same large parent")
    check(record["wall_ns"]>=wall>0 and record["process_cpu_ns"]>0,"outer clocks")
    return fixed,samples


def mid_ms(values):
    return round(median(values)/1e6,5)


def contrast(groups,x,y,field):
    ratios=[g[x][field]/g[y][field] for g in groups]
    return dict(median=round(median(ratios),4),faster=sum(r>1 for r in ratios),
                by_process=[round(median(ratios[i:i+4]),4) for i in range(0,16,4)])


def summarize(fixed,trials):
    output={}
    for case in range(8):
        f=fixed[case]
        key=f'{f["state_keys"][0]}_{NAMES[case%4]}'
        groups=[group for t in trials for group in t[case][1]]
        check(len(groups)==16,"balanced repetitions")
        timings={}
        for arm,method in enumerate(METHODS):
            times=[g[arm] for g in groups]
            timings[method]=dict(wall_ms=mid_ms(x[2] for x in times),
                                 binding_ms=mid_ms(x[3] for x in times) if arm else None,
                                 transition_ms=mid_ms(x[4] for x in times),
                                 successor_ms=mid_ms(x[5] for x in times))
        output[key]=dict(keys=f["state_keys"],changed=f["changed"],payload_bytes=f["payload_bytes"],
                         retained_seed_charge=f["seed_charge"],successor_charge=f["charges"][3][2],
                         seed_ms=mid_ms(t[case][0] for t in trials),timing=timings,
                         full_over_prior=contrast(groups,1,3,2),cold_over_prior=contrast(groups,2,3,2),
                         direct_over_prior=contrast(groups,0,3,2),direct_root_over_prior_stage=contrast(groups,0,3,5),
                         full_stage_over_prior_stage=contrast(groups,1,3,5))
    return output


def verify_folder(folder):
    meta=json.loads((folder/"receipt.json").read_bytes())
    check(meta["revision"]==REV and meta["rustc"].startswith("rustc 1.95.0 ")
          and meta["profile"]["opt_level"]=="3" and meta["profile"]["test"] is False,"release profile")
    check(meta["scripts"]=={k:sha(HERE/k) for k in ("run.py","pins.json","observer.rs","verify.py")},
          "observer sources")
    check(set(meta["linked"])==set(LIBS) and
          all(valid(v) for v in [meta["binary"],meta["helpers"],meta["cargo_json"],*meta["linked"].values()]),
          "library evidence")
    check(len(meta["runs"])==4,"four processes")
    trials=[]
    reference=None
    for i,r in enumerate(meta["runs"]):
        check(r["process"]==i,"process order")
        fixed,trial=verify_trial((folder/f"run-{i}.jsonl").read_bytes(),r)
        if reference is None:
            reference=fixed
        check(reference==fixed,"cross-process identities, state, charges and receipts")
        trials.append(trial)
    return summarize(reference,trials)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(verify_folder(cli.parse_args().folder),sort_keys=True,indent=2))
