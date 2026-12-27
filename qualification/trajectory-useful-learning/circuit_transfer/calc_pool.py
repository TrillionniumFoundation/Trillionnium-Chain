"""Held-out cross-corpus check of fixed vs. contingent payments, in arithmetic score units."""
from fractions import Fraction as F
from hashlib import sha1,sha256
from itertools import chain
from pathlib import Path
import json
import re
import sys

import numpy as np
import calc_settle as z
from calc_outcome import DEC, PIN, encode, files, locked, require

COG = "6a23a10e79e5e565128740ae24ffcefc57098a9f7647e3be787e23e8671d0da6"
SV = "aad093525105c6331581d7082250b9c22578271e"
CC = "23ee9f8525a080a010174a06f421c2da8f3160bd"
FULL = (3,7,9,10,11,13,14,15)
MAIN = (11,10,9,3)
OWNERS = range(4)


def read(path,h):
    data = path.read_bytes()
    require(sha1(b"blob %d\0"%len(data)+data).hexdigest()==h)
    return json.loads(data,parse_float=str)


def new_data(rows,sv,gsm):
    def key(text):
        return " ".join(text.lower().split())
    known = {key(d["question"]) for d in chain(gsm["train"],gsm["test"])}
    known.update(key(d["Body"]+" "+d["Question"]) for d in sv)
    split = re.compile(r"(?<=[.!])\s+")
    items = []
    for r in rows:
        text = r["sQuestion"].strip()
        if r["iIndex"]==1232857298 or key(text) in known:
            continue
        known.add(key(text))
        cut = list(split.finditer(text))
        body,question = (text[:cut[-1].start()],text[cut[-1].end():]) if cut else (text,"")
        nums = re.findall(DEC,text)
        hits = [0]*4
        if len(nums)>=2 and max(map(len,nums[:2]))<=18:
            u,v = sorted(F(s.replace(",","")) for s in nums[:2])
            for ans in r["lSolutions"]:
                actual = F(ans)
                for k,t in enumerate((v-u,v+u,v*u,v/u if u else None)):
                    hits[k] |= int(t==actual)
        items.append((body,question,hits))
    return items


def design(items):
    return np.stack([z.features(a,b) for a,b,v in items]),np.asarray([y for _,_,y in items],dtype=int)


def model(x,y,idx):
    u = x[idx]
    return np.linalg.solve(np.eye(x.shape[1])+u.T@u,u.T@y[idx])


def choose(x,w):
    return np.round(x@w,12).argmax(axis=1)


def episodes(ids,x,y,masklist,archive=None):
    n = len(ids)
    ledger = {m:[] for m in masklist}
    for b in range(8):
        index = [i for j,i in enumerate(ids) if 8*j//n==b]
        past = ids[:(b*n+7)//8]
        require(not set(past).intersection(index))
        choices = {m:choose(x[index],model(x,y,[k for k in past if (1<<(k%4))&m])) for m in masklist}
        if archive is not None:
            seals,name,d,frozen = archive
            logged = locked(seals/(name+str(b)+".json"),d["seals"][b])
            expect = [[i,int(frozen[i]),[int(choices[m][j]) for m in masklist]] for j,i in enumerate(index)]
            require(encode(logged)==encode(expect),"external choice")
        for m in masklist:
            groups = [[0,0,0,0] for _ in OWNERS]
            for j,i in enumerate(index):
                k = i%4
                training = b<7 and bool(m & (1<<k))
                a = choices[m][j]
                v = groups[k]
                v[0] += int(y[i,a])
                v[1] += int(y[i,0])
                v[2] += int(training)*3
                v[3] += int(not training and a!=0)
            ledger[m].append(groups)
    return ledger


def total(ledger):
    return [list(map(sum,zip(*(g[k] for g in ledger),strict=True))) for k in OWNERS]


def validate_aggregate(rows,x,y,prior,base,folder):
    ref = locked(base/"calc_replicate.json",COG)
    ids = list(range(len(rows)))
    require(len(ids)==ref["n"])
    forecast = choose(x,prior)
    result = {}
    for name,order in (("source",ids),("reverse",ids[::-1]),("shuffled",sorted(ids,key=lambda k:sha256(rows[k][0].encode()).digest()))):
        d = ref["panels"][name]
        require(sum(y[ids,forecast])==d["frozen"]["hits"])
        all_paths = episodes(order,x,y,FULL,(folder,name,d,forecast))
        for m,g in all_paths.items():
            v = d["masks"][str(m)]
            require([r[0] for r in total(g)]==v["owners"] and [r[2] for r in total(g)]==v["extra"])
            if m in MAIN:
                result[name+"-"+str(m)] = g
    return result


def validate_svamp(rows,x,y,here):
    baseline = json.loads((here/"calc_settle.json").read_bytes())["joint"]["raw"]
    result = {}
    for name,expected in baseline.items():
        odds = episodes(z.arrangement(name,rows),x,y,MAIN)
        for m,g in odds.items():
            require([[r[0] for r in total(g)],[r[2] for r in total(g)]]==expected[m])
            result[name+"-"+str(m)] = g
    return result


def limits(paths):
    # Utility, costs, and collateral here are integers in 1/200 units.
    retain = F(1)
    out = {}
    for name,ledger in paths.items():
        cash = [0]*4
        reserves = 0
        batches = []
        for groups in ledger:
            change = [200*(hit-old)-extra-audit for hit,old,extra,audit in groups]
            cash = [u+v for u,v in zip(cash,change,strict=True)]
            reserves = max(reserves,-sum(cash))
            batches.append(sum(change))
        net = sum(cash)
        require(net>=0)
        for u in cash:
            if u<0:
                retain = min(retain,F(net,net-4*u))
        out[name] = dict(net=net,owners=cash,steps=batches,capital=reserves,audits=sum(v[3] for v in total(ledger)))
    return out,retain


def minima(groups,price):
    # Normalize each scenario to points per 1,000 tasks.
    return [min(F(1000,n)*(r[0]-r[1]-price*r[2]) for n,paths in groups for v in paths.values()
                for r in [total(v)[i]]) for i in OWNERS]


def report(gsm,sv_path,cc_path,base,folder):
    source = files(gsm,locked(base/"calc_sources.json",PIN["calc_sources"]))
    sv,cc = read(sv_path,SV),read(cc_path,CC)
    items = new_data(cc,sv,source)
    x,y = design([(r["Body"],r["Question"],z.payoff(r)) for r in sv])
    sv_paths = validate_svamp(sv,x,y,Path(__file__).resolve().parent)
    parent = model(x,y,[j for j in range(len(sv)) if j%4!=2])
    cc_paths = validate_aggregate(items,*design(items),parent,base,folder)
    combined = [(len(sv),sv_paths),(len(items),cc_paths)]
    fixed = []
    for price in [F(0),F(1,200)]:
        low = minima(combined,price)
        fixed.append(dict(price=str(price),floor=list(map(str,low)),sum=str(sum(low))))
    svbill,a = limits(sv_paths)
    ccbill,b = limits(cc_paths)
    retained = min(a,b)
    data = {"sv":svbill,"cc":ccbill}
    all_rows = list(chain(svbill.values(),ccbill.values()))
    for row in all_rows:
        shares = [retained*v+(1-retained)*F(row["net"],4) for v in row["owners"]]
        require(min(shares)>=0 and sum(shares)==row["net"],"mix")
    return dict(paths=data,prior=fixed,keep=str(retained),
          extra=sum(r["audits"] for r in all_rows),worst=min(r["net"] for r in all_rows),
          capital=max(r["capital"] for r in all_rows),negative_periods=sum(v<0 for r in all_rows for v in r["steps"]),
          choices=[len(sv)*len(MAIN)*3,len(items)*len(FULL)*3,len(items)*3],
          unit="1/200",settlement=False,production=False)


if __name__=="__main__":
    print(encode(report(*map(Path,sys.argv[1:]))).decode())
