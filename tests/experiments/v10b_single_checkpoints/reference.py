"""Reference outputs and exact logical counts with independent per-file expansion."""
from collections import Counter
from itertools import cycle
import json

from checkpoint import PERIODS
from checkpoint import OLD,STEPS,check,compact,digest


def oracle(data,plan):
    import numpy as np
    sequence=[]
    for ordinal,width in enumerate(cycle(PERIODS[plan])):
        sequence.extend([(ordinal,len(sequence),width)]*width)
        if len(sequence)>=32768:
            break
    models=np.array([[model["base"] for model in pair] for pair in data["models"]],dtype=np.int64)
    check(all(all(not x for expert in m["deltas"] for row in expert for x in row)
              for pair in data["models"] for m in pair),"fixed zero-delta controls")
    bound=[]
    for n in STEPS[1:]:
        rows=data["history"][:n]
        prior={}
        sums={}
        emitted=[]
        for sid,t,k,task,x in rows:
            g,cut,_=sequence[t]
            matrix=models[k,g%2]
            total=sums.get(sid,np.zeros(257,dtype=np.int64))+x
            emitted.append([sid,t,task,g,int((matrix@x).argmax()),int((matrix@total).argmax())])
            sums[sid]=total
        bound.append(digest(compact(emitted)))
    if plan=="fixed":
        base=json.loads((OLD/"outcomes.json").read_bytes())
        check(bound[-1]==base["outcomes"][5],"same fixed migration outcome")
    sizes=Counter(i[0] for i in data["history"])
    slices=[]
    for a,b in zip(STEPS,STEPS[1:]):
        active=Counter(i[0] for i in data["history"][:a])
        checks=sum(sequence[n-1][0]>0 for n in active.values())
        fresh=data["history"][a:b]
        cuts=[i[1] for i in fresh if i[1]>0 and sequence[i[1]][1]==i[1]]
        tails=[t-sequence[t-1][1] for t in cuts]
        slices.append(dict(accepted=b-a,progress_hits=sum(i[1]>0 for i in fresh),switches=len(cuts),
                           duplicates=b//32-a//32+len(cuts)+2*int(a>0),full=sum(cuts),suffix=sum(tails),
                           checkpoint_hits=sum(sequence[t-1][1]>0 for t in cuts),
                           max_full=max(cuts,default=0),max_suffix=max(tails,default=0),
                           audit_receipts=a,audit_progress=len(active),checkpoints=checks))
    return dict(outputs=bound,cost=slices,files=len(sizes),max_file=max(sizes.values()))
