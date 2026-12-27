"""Ordered streaming state. The caller owns one instance per active file.
No labels, identities or future inputs are accepted by the prediction interface.
"""
from dataclasses import dataclass


def top(v):
    return max(range(3),key=lambda k:v[k])


def unique_top(v):
    k=top(v)
    return k if v.count(v[k])==1 else None


def dot(w,x):
    return tuple(sum(a*b for a,b in zip(row,x,strict=True)) for row in w)


def add(v,w):
    return tuple(a+b for a,b in zip(v,w,strict=True))


def matrix_sum(a,b):
    return tuple(add(v,w) for v,w in zip(a,b,strict=True))


def static(model):
    zeros=[0]*257
    if model["router"]!=[zeros]*3 or not model["deltas"][0]==model["deltas"][1]==model["deltas"][2]:
        raise ValueError("static model required")
    return matrix_sum(model["base"],model["deltas"][0])


@dataclass(frozen=True)
class Models:
    core: dict
    teacher: tuple
    long: tuple
    reference: tuple
    actions: tuple


class Stream:
    """Joint measurement shares projections. Each decision has a separate data dependency."""
    def __init__(self,models):
        self.models=models
        self.router=self.teacher=self.average=self.matched=self.ref=self.pool=(0,0,0)
        self.count=0

    def push(self,x):
        if (len(x)!=257 or x[-1]!=8 or any(type(v) is not int or abs(v)>8 for v in x)
                or self.count>=32768):
            raise ValueError("bounded stream")
        m=self.models
        router=dot(m.core["router"],x)
        base=dot(m.core["base"],x)
        pool=dot(m.teacher,x)
        ordinary=top(router)
        routed=unique_top(self.router)
        cell=unique_top(self.teacher)
        action=-1 if cell is None else m.actions[cell]
        slots=(ordinary,ordinary if routed is None else routed,ordinary if action==-1 else action)
        scores=[add(base,dot(m.core["deltas"][k],x)) for k in slots]
        # No stream reads the other's cumulative predictions.
        average=add(self.average,scores[0])
        single=dot(m.long,x)
        fixed=dot(m.reference,x)
        matched=add(self.matched,single)
        locked=add(self.ref,fixed)
        pooled=add(self.pool,pool)
        row=tuple(map(top,scores+[average,matched,pooled,locked]))
        result=dict(predictions=row,slots=slots,teacher_cell=cell,router_cell=routed,
                    matched=top(single),reference=top(fixed))
        self.average,self.matched,self.ref,self.pool=average,matched,locked,pooled
        self.router,self.teacher=add(self.router,router),add(self.teacher,pool)
        self.count+=1
        return result
