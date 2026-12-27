"""Small direct checks of tie decisions, prefix-only use and interleaving."""
from itertools import combinations,product
import sys

from fit_stream import Models,check,compact
from stream import Stream


def tiny():
    eye=[[int(j==k) for j in range(257)] for k in range(3)]
    zero=[[0]*257 for _ in range(3)]
    deltas=[eye,eye[1:]+eye[:1],eye[2:]+eye[:2]]
    model=dict(router=eye,base=zero,deltas=deltas)
    return Models(model,eye,eye,eye,(-1,2,1))


def signals():
    for z in ((1,0,0),(0,1,0),(0,0,1),(0,0,0)):
        yield list(z)+[0]*253+[8]


def sweep():
    model=tiny()
    inputs=list(signals())
    isolated={}
    prior_switch=teacher_switch=tied=tokens=0
    for seq in product(range(4),repeat=2):
        stream=Stream(model)
        isolated[seq]=[stream.push(inputs[k]) for k in seq]
        a,b=seq
        prior=a if a!=3 else None
        current=b if b!=3 else 0
        action=0 if prior is None else prior
        teacher_slot=(current,2,1)[action]
        prior_slot=current if prior is None else prior
        record=isolated[seq][1]
        check(record["slots"]==(current,prior_slot,teacher_slot),"direct slot choice")
        check(record["router_cell"]==record["teacher_cell"]==prior,"correct tie")
        first=isolated[seq][0]
        check(first["slots"]==(a%3,)*3,"cold start")
        prior_switch+=current!=prior_slot
        teacher_switch+=current!=teacher_slot
        tied+=prior is None
    count=0
    for seq1,seq2 in product(isolated,repeat=2):
        for left in combinations(range(4),2):
            streams=Stream(model),Stream(model)
            pos=[0,0]
            for i in range(4):
                owner=int(i not in left)
                seq=(seq1,seq2)[owner]
                slot=pos[owner]
                seen=streams[owner].push(inputs[seq[slot]])
                check(seen==isolated[seq][slot],"exact interleaved delivery")
                tokens+=1
                pos[owner]+=1
            count+=1
    return dict(traces=count,events=tokens,isolated_pairs=len(isolated),ties=tied,
                changed_prior=prior_switch,changed_teacher=teacher_switch)


if __name__=="__main__":
    sys.stdout.buffer.write(compact(sweep()))
