"""Tight bounds on incremental changes from published summaries, no event identifiers."""
from pathlib import Path
import hashlib
import json
import sys

SHA = "d745c1e731d59fc1880d582b466223f892817b855291796ff58cb3ebe33f0637"
NAMES = tuple(m+"/"+a for m in ("cue","path") for a in ("frozen","all","other","same"))+("identity",)


def require(v):
    if not v:
        raise ValueError("inconsistent counts")


def change(n,a,b):
    """Old positives a, new positives b on a common set of size n."""
    require(0<=a<=n and 0<=b<=n)
    lo,hi = max(0,a+b-n),min(a,b)
    return (b-hi,b-lo,a-hi,a-lo)


def totals(rows):
    return [sum(col) for col in zip(*rows,strict=True)]


def one(panel,model,first):
    require(set(panel)==set(NAMES))
    f,j,d,s = [panel[model+"/"+k] for k in ("frozen","all","other","same")]
    n,c = f[:2]
    require(f[8:]==[0,0])
    for r in (f,j,d,s,panel["identity"]):
        require(len(r)==10 and all(type(x) is int and x>=0 for x in r))
        require(r[0]==n and r[5]==f[5] and r[1]<=r[2]<=r[7]<=n and r[1]<=r[3]<=n)
        require(r[4]<=min(r[5],r[6]))
        if r is not panel["identity"] or model=="cue":
            require(r[8]<=n-c and r[9]<=c and c+r[8]-r[9]==r[1])
    if first:
        require(f==s and j==d)
    bounds = totals([change(c,c-s[9],c-j[9]),change(n-c,s[8],j[8])])
    require(bounds[0]-bounds[2]==bounds[1]-bounds[3]==j[1]-s[1])
    return [n,c,s[1],d[1],j[1],j[1]-s[1],*bounds]


def collect(folds,model,group):
    rows = []
    domains = {}
    for label,blocks in folds.items():
        domain = label.split("/")[0]
        for batch in blocks.values():
            require(set(batch)=={"new","repeat"})
            a = one(batch[group],model,group=="new")
            rows.append(a)
            domains.setdefault(domain,[]).append(a)
    n,c,s,d,j,net,low,high,loss_min,loss_max = totals(rows)
    require(low-loss_min==high-loss_max==net)
    per = {k:totals(v) for k,v in domains.items()}
    return dict(n=n,correct=[c,s,d,j],extra=net,gained=[low,high],lost=[loss_min,loss_max],
                twice_average=[s-c+j-d,d-c+j-s],interaction=j-s-d+c,
                domains=per,signs=[sum(r[5]>0 for r in rows),sum(r[5]<0 for r in rows)],
                if_accepted_in_hindsight=sum(max(0,r[5]) for r in rows))


def review(data):
    require(data["live"] is False)
    folds = data["folds"]
    require(set(folds)=={d+"/"+t for d in ("airline","retail","mms_issue","service_issue","mobile_data_issue")
                         for t in ("claude","gpt","mini","o4")})
    require(all(set(v)<=set("0123") for v in folds.values()))
    for g in ("new","repeat"):
        for k in NAMES:
            require(totals(batch[g][k] for v in folds.values() for batch in v.values())==data["summary"][g][k])
    for k in NAMES:
        require(totals(data["summary"][g][k] for g in ("new","repeat"))==data["summary"]["total"][k])
    return dict(results={m:{g:collect(folds,m,g) for g in ("new","repeat")} for m in ("path","cue")},
                eligible=False,payment=False)


def read(file):
    raw = Path(file).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==SHA)
    return review(json.loads(raw))


if __name__=="__main__":
    print(json.dumps(read(sys.argv[1]),sort_keys=True,separators=(",",":")))
