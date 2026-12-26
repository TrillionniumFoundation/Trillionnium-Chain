"""Replay accounting, sufficient inequalities and explicit retry assumptions only."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb,isclose
from pathlib import Path
import sys

from replay import check

EARLY = "96d87a6927c0818514d38b317d91b5b4e2568f5a"
LATE = "7a2ade7bf20bac79a755de4a7e7c1593d13b3a13"
N = 26
P = 2081
PINS = {'certify1': 'dd8ca1342e243c8cac407305d0bde016f44600ff439dc690e7803057001fd4ea',
 'certify2': '5e7f8a906d02f66d3e7ab65d53e923953f631f5839acac34a73df8ffe1609629',
 'entropy1': 'aeb172bec0ca5ac581adb025d4915f3925ea9786ac5f95a77a0b7fab97458c05',
 'entropy2': '8e433d0fa9bb89b0a66c67c977226132f0691b20c72a2cd0642bbdbd576540ce',
 'interval1': 'ca588f3dead4a0734043113270520c802f107b2f412f197f7447962702f36f5e',
 'interval2': '9c75c7cc7fc82997d448f40c5bd468718a7bd90988ff6af2276e54b243cade52',
 'quant1': '9f6920658afcde3091aff8990ca12e29db533687c5ef5083b841f2444d6b8e1e',
 'quant2': 'ce1f94117bf8c73c5bf63777b373657cc5852fdcdf4aaa9bb410907f2cfab79d',
 'vector1': 'c28c0f9361beb9e984dc055b3d55f06ea6b93693cde6c38a294941fbb417b87c',
 'vector2': '413b5b299547a3ba814011c842650025e41a4e2e7412cfc7270e6382be54bc26'}


def read(root,k):
    with (root/(k+".json")).open("rb") as stream:
        raw = stream.read(49153)
    check(len(raw)<=49152 and sha256(raw).hexdigest()==PINS[k],"version")
    return json.loads(raw)


def pair(root,k):
    a,b = (read(root,k+str(i)) for i in (1,2))
    for d in (a,b):
        del d["ns"]
    check(a==b,"two executions")
    return a


def costs(root):
    i,v,q,c,e = [pair(root,k) for k in ("interval","vector","quant","certify","entropy")]
    rows = [t["rows"] for t in i["peers"]]
    check(len(rows)==N and sum(rows)==i["rows"]==164982 and rows==v["rows"]==q["rows"]==c["rows"],
          "membership")
    for name,r in i["totals"].items():
        lengths = [t["arms"][name] for t in i["peers"]]
        check(all(d["sent"]==min(d["planes"],d["words"]) for d in lengths)
              and sum(d["sent"] for d in lengths)==r["sent"],"peer sums")
    limit = min(t["sent"] for t in i["totals"].values())
    check(limit==e["limit"]==v["reference"]["bytes"]==q["limit"]==c["limit"]==7046652,
          "traffic reference")
    ref = q["reference"]
    check(c["reference"]==e["reference"]==ref and all(v["reference"][k]==r for k,r in ref.items()),
          "offline reference")
    dim = v["support"]
    check(len(dim)==N and dim==q["support"]==c["support"]
          and all(type(k) is int and 1<=k<=P for k in dim),"dimensions")
    first = N*(16+4*P)
    sizes = {h:2*(N*(16+(8 if h<64 else 0))+sum(dim)*h//8) for h in (8,16,64)}
    check(first==v["initial"]==q["initial"]==c["initial"] and sizes[64]==v["round_bytes"]
          and {str(k):n for k,n in sizes.items()}==q["charges"]==c["charges"],"uncoded charges")
    steps = 0
    for method in v["methods"].values():
        for r in method["stages"]:
            check(r["bytes"]==first+r["step"]*sizes[64],"baseline")
        steps += r["step"]
    check(steps==v["total_steps"] and first+steps*sizes[64]==v["total_wire_bytes"],"combined")
    steps = 0
    sent = first
    for r in q["methods"].values():
        z = sizes[r["bits"]]*r["attempted"]+sizes[64]*r["checks"]
        check(z+first==r["bytes"]<=limit,"quantized")
        sent += z
        steps += r["attempted"]+r["checks"]
    check((steps,sent)==(q["total_rounds"],q["total_bytes"]),"quantized experiment")
    check(c["total_rounds"]==94 and c["total_bytes"]==first+58*sizes[16]+36*sizes[64],"exact")
    for d in c["methods"]:
        check(d["bytes"]==first+d["step"]*sizes[16]+sizes[64],"exact budget")
        check(not inequalities(d,ref["objective"]),"uncompressed threshold")
    check(len(c["methods"])==36 and c["binary"]==q["binary"]==e["binary"],"identity")
    check(e["maximum"]=={str(k):sizes[k]+2*N for k in (16,64)},"coded reserve")
    return e,sizes,first


def inequalities(d,reference):
    obj = F(d["obj"])
    check(obj>0 and d["integer_limit"]<2**53,"range")
    prev = obj+F(d["isotropic"]["absolute"])
    for k in ("isotropic","projected"):
        u = F(d[k]["absolute"])
        check(0<=u<=prev,"nonnegative or tighter")
        passes = [i for i in (100,1000,10000) if obj>u and u/(obj-u)<=F(1,i)]
        check(passes==d[k]["passes"] and
              (str(u/(obj-u)) if obj>u else None)==d[k]["relative"],"rational test")
        prev = u
    check(isclose(float(obj)/reference-1,d["relative_gap"],rel_tol=1e-8,abs_tol=1e-10)
          and float(obj)-reference<=float(prev)+1e-7,"offline number")
    return 100 in passes


def prefixes(costs,start,cap,check_bytes,limit):
    check(0<start and start+check_bytes<=limit and all(0<n<=cap for n in costs),"bounds")
    safe = after = 0
    total = start
    for j,x in enumerate(costs):
        if j==safe and total+cap+check_bytes<=limit:
            safe += 1
        total += x
        if total+check_bytes<=limit:
            after += 1
    check(safe<=after,"online order")
    return safe,after


def attempt(n,k,q=F(1,1000)):
    check(type(n) is int and n>0 and type(k) is int and k>=0 and 0<=q<=1,"retry assumptions")
    length = n+k
    iid = sum(comb(length,j)*q**j*(1-q)**(length-j) for j in range(k+1))
    lower = max(F(0),1-length*q/(k+1))
    check(0<=lower<=iid<=1,"probability")
    return dict(required=n,retries=k,independent=float(iid),any_dependence=str(lower),
                failure_per_attempt=str(q),max_marginal_for_95pct=str(F(k+1,20*length)))


def pooled(n,m,budget,early,late,q=F(1,1000)):
    """Two fixed sequences of latent attempt outcomes. Costs cover full repeated exchanges."""
    check(all(type(x) is int and x>0 for x in (n,m,budget,early,late)) and 0<=q<=1,"inputs")
    s,t = budget//early,budget//late
    check((s,t)==(11,2) and [(budget-j*late)//early for j in range(t+1)]==[11,7,3],
          "only the registered integer capacity")
    iid = F(0)
    for j in range(t+1):
        finals = comb(m+j-1,j)*(1-q)**m*q**j
        k = s-4*j
        prefix = sum(comb(n+k,i)*q**i*(1-q)**(n+k-i) for i in range(k+1))
        iid += finals*prefix
    # If A+4B<=11 in both longest lists of potential attempts, completion is certain.
    # For sharpness use a mixture of all clean, a uniform 12-failure set in the first
    # list, and a uniform 3-failure set in the second. Each of the latter two fails.
    p,r = F(n+s,s+1)*q,F(m+t,t+1)*q
    check(p+r<=1,"mixture range")
    good = 1-p-r
    check(good==1-F(n+s+4*(m+t),12)*q and 0<=good<=iid<=1,"moment bound")
    check(p*(s+1)/(n+s)==r*(t+1)/(m+t)==q,"marginals")
    return dict(early_exchanges=n,final_exchanges=m,early_retry_limit=early,final_retry_limit=late,
                early_attempts=n+s,final_attempts=m+t,projected_failure_rate=str(q),
                iid_success=float(iid),iid_meets_95=iid>=F(19,20),worst_completion=str(good),
                worst_meets_95=good>=F(19,20),law=list(map(str,(good,p,r))),
                maximum_marginal_for_95=str(F(12,20*(n+s+4*(m+t)))))


def summarize(root):
    d,sizes,first = costs(root)
    base,limit = d["initial"],d["limit"]
    small,final = d["maximum"]["16"],d["maximum"]["64"]
    total = base
    allowed = {}
    origins = {}
    for name,r in d["streams"].items():
        steps = r["charges"]
        check(len(steps)==64,"length")
        total += sum(steps)
        for row in r["targets"]:
            cap = row["limit"]
            a,b = prefixes(steps,base,small,final,cap)
            check((a,b)==(row["online"],row["offline"]),"prefix count")
            for j in (a,b):
                allowed[name,j] = base+sum(steps[:j])
            if cap==limit:
                origins[name] = a
    seen = set()
    passed = []
    for r in d["methods"]:
        name,j,mode = r["return_type"],r["step"],r["mode"]
        key = (name,j,mode)
        check(key not in seen and allowed[name,j]==r["prefix"] and 0<r["last"]<=final
              and allowed[name,j]+r["last"]==r["bytes"]<=limit,"account")
        seen.add(key)
        total += r["last"]
        if inequalities(r,d["reference"]["objective"]):
            passed.append(dict(direction=name,steps=j,mode=mode,online=origins[name]==j,
                               bytes=r["bytes"],upper=r["projected"]["relative"],different=r["different"]))
    check(seen=={(name,j,k) for name,j in allowed for k in ("recurrence","euclidean","source")},
          "coverage")
    check(len(seen)+128==d["rounds"] and total==d["actual"]==sum(d["directions"].values())
          and first+128*sizes[16]+len(seen)*sizes[64]==d["uncoded"],"actual cost")
    check(sum(d["modes"].values())==N*(2*d["rounds"]+1),"frame count")
    j = origins["raw"]
    required = (j+2)*N
    slack = limit-allowed["raw",j]-final
    most = max(17+4*P,2*(17+8+2*P),2*(17+8*P))
    k = slack//most
    check(0<=slack<small,"final reserve")
    return dict(sources=[EARLY,LATE],pins=PINS,all_cases=len(seen),passed=passed,
                limit=limit,full_comparison_bytes=total,uncoded_bytes=d["uncoded"],
                initial_bytes=base,step_bytes_upper=small,final_bytes_upper=final,
                fixed_direct_prefix=j,reserved_slack=slack,per_retry_upper=most,
                hypothetical_retry=[attempt(required,r) for r in range(k+1)],
                one_round=attempt(N,0),network_retries_measured=False,
                pooled_retries=pooled(required-N,N,slack,max(17+4*P,2*(17+8+2*P)),most),
                conclusion="Arithmetic on supplied summaries. No truth, consent, adoption or payment claim.")


if __name__=="__main__":
    print(json.dumps(summarize(Path(sys.argv[1])),sort_keys=True,indent=2))
