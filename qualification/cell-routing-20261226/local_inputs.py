"""Read public coordinates independently and certify every required action with integer bounds."""
from pathlib import Path
import numpy as np

from arrival_exact import PANELS,PANEL,N,guard,get,problem,solve,decode,matrix,stream,source
from coalition_data import TEST,ordering


def inputs(folder,panels=PANELS):
    x,y,_,h,tasks = problem(folder,panels)
    accepted,_,_ = source(folder)
    peer = np.zeros(N,dtype=int)
    for i,b,a in accepted:
        guard(y[i]==a and peer[i]==0,"one training owner")
        peer[i] = b
    doc = get(folder/"massive_panel.json",PANEL)
    dev = ordering(doc)[N:TEST]
    dest = np.asarray([j for _,j,a in dev])
    guard(len(dev)==472 and np.bincount(dest).tolist()==[118]*4,"development")
    rows = [(matrix(np.array(stream(folder,"e","features")[N:TEST],dtype=np.int64)),
             np.asarray([a for _,_,a in dev]),dest,np.zeros(len(dev),dtype=int))]
    for k,(pin,part) in panels.items():
        ids,_,_,_ = decode(folder,k,pin,part)
        q,t = tasks[k]
        lang = np.tile(np.arange(10),len(ids))
        addr = np.where(lang<4,lang,np.repeat(ids,10)%4)
        rows.append((q,t,addr,(lang>=4).astype(int)))
    q = np.vstack([row[0] for row in rows])
    base,proof = solve(x[:0],y[:0],h,q)
    receipt = {0:proof}
    scores = {k:[{} for _ in range(4)] for k in ("dev",*panels)}
    for mask in range(1,16):
        take = (peer&mask)>0
        labels = y[take]
        guess,receipt[mask] = solve(x[take],labels,h,q)
        good = np.isin(base,labels)&np.isin(guess,labels)
        pred = np.where(good,guess,base)
        pos = 0
        for k,(_,truth,loc,block) in zip(scores,rows,strict=True):
            hit = pred[pos:pos+len(truth)]==truth
            for i in range(4):
                if mask&(1<<i):
                    counts = np.bincount(block[(loc==i)&hit],minlength=2).tolist()
                    scores[k][i][mask] = counts[0] if k=="dev" else counts
            pos += len(truth)
        guard(pos==len(pred),"rows")
    return scores,receipt


def compare(file,version,scores):
    reference = get(Path(file),version)
    def match(rows):
        return [{int(k):v for k,v in r.items()} for r in rows]
    guard(match(reference["policy"]["dev"])==scores["dev"],"development matches")
    for k,v in reference["tests"].items():
        guard(match(v["table"])==scores[k],"test matches")
    return reference["policy"]["best"]
