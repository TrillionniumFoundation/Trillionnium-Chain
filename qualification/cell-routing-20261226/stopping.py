"""Independent exact-integer audit of fixed public simulation decisions."""
from hashlib import sha256
from math import comb
import json
from pathlib import Path
from random import Random
import sys

from replay import check

REV = "6ff2b1c650b97f56f93afb95092806e0017c163b"
PINS = {
    "readout_result":"7ab2f11616e6d47cf953fb483584c320bacc7b5e6e1726b986d784446f32d14f",
    "sequential_result":"6d8208a8f794be6d6b6d033a816d986fedaaa111562ced2ea8ef76af68daf554",
}
N = 4**8
LO = N*3//100
HI = N//20+1
LIMIT = 20*384


def source(folder,name):
    with (folder/(name+".json")).open("rb") as f:
        data = f.read(32769)
    check(len(data)<=32768 and sha256(data).hexdigest()==PINS[name],"version")
    return json.loads(data)


def count_cases(k):
    if not k:
        return 0
    return 3**3*4**(6-k)


def discrepancy(item,loc,k):
    if not loc or k==0:
        return False
    values = [(item//(4**j))%4 for j in range(8)]
    unused = [j for j in range(8) if j not in loc]
    return all(values[j] for j in loc) and all(values[j]==3 for j in unused[:k-1])


def replay(seed,loc,k,claimed):
    check(len(claimed)==3 and all(type(v) is int for v in claimed),"record")
    stop,errs,decision = claimed
    check(1<=stop<=N and 0<=errs<=stop and decision in (0,1),"header")
    # Full permutation array instead of a lazy map. Exact products, with no rescaling.
    gen = Random(seed)
    deck = list(range(N))
    a = b = 1
    wrong = right = 0
    for t in range(1,stop+1):
        pick = gen.randrange(len(deck))
        item = deck[pick]
        deck[pick] = deck[-1]
        deck.pop()
        if discrepancy(item,loc,k):
            a *= LO-wrong
            b *= HI-wrong
            wrong += 1
        else:
            a *= N-LO-right
            b *= N-HI-right
            right += 1
        win = int(a>=LIMIT*b)
        lose = int(b>=LIMIT*a)
        if win or lose:
            check(t==stop and win+lose==1 and decision==win and wrong==errs,"crossing")
            left = comb(LO,wrong)*comb(N-LO,right)
            right_value = comb(HI,wrong)*comb(N-HI,right)
            check(a*right_value==b*left and ((left>=LIMIT*right_value) if win
                      else (right_value>=LIMIT*left)),"exact endpoint")
            return
    raise ValueError("no crossing")


def audit(first,second):
    q = first["ledger"]
    k = q["budget"]
    check(first["comparisons"]==96*N and q["size"]==N and q["family"]==384 and
          q["bad"]==HI and q["per_test"]=="1/7680","population")
    check(type(k) is int and 1<=k<=N and comb(N-HI,k)*LIMIT<=comb(N,k) and
          comb(N-HI,k-1)*LIMIT>comb(N,k-1),"minimal fixed size")
    runs = second["runs"]
    triples = second["triple"]
    check(len(runs)==len(triples)==len(q["rows"])==96,"contexts")
    check(sum(bool(t) for t in triples)==48,"arity mass")
    rejected = [0]*4
    spent = [0]*4
    earlier,earlier_fp,tp,fp,fn,tn = 0,0,0,0,0,0
    for j,loc in enumerate(triples):
        check(len(loc) in (0,3) and all(type(v) is int and 0<=v<8 for v in loc)
              and sorted(set(loc))==loc,"coordinate")
        check(len(runs[j])==len(q["rows"][j])==4,"conditions")
        for i,row in enumerate(runs[j]):
            m = count_cases(i) if loc else 0
            orig = q["rows"][j][i]
            check(orig[0]==m and orig[1]==0 and orig[2]==(27 if loc and i==1 else 0),
                  "full population")
            check(orig[3] in (0,1) and 1<=orig[4]<=k and (orig[3] or orig[4]==k),"fixed test")
            earlier += orig[4]
            earlier_fp += int(orig[3] and m<=LO)
            replay(90261226+4*j+i,loc,i,row)
            accept = row[2]
            rejected[i] += 1-accept
            spent[i] += row[0]
            if m<=LO:
                tn += accept
                fp += 1-accept
            if m>=HI:
                fn += accept
                tp += 1-accept
    check([b["observations"] for b in second["by_case"]]==spent and
          [96-b["accepted"] for b in second["by_case"]]==rejected,"aggregates")
    return {"commit":REV,"verdicts":len(runs)*4,"upper":HI,"lower":LO,
            "ratio":LIMIT, "rejected_high":tp,"accepted_high":fn,
            "rejected_low":fp,"accepted_low":tn,"rejections_by_condition":rejected,
            "first_observations":earlier,"first_rejected_low":earlier_fp,
            "sequential_observations":sum(spent),"observations_by_condition":spent,
            "decisions_eligible_for_payment":0}


def verify(folder):
    return audit(*(source(folder,name) for name in PINS))


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),indent=2,sort_keys=True))
