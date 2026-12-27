"""Prior-only cell training on the original calibration partitions."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/"v10b_route_capacity"
for item,stamp in {
    HERE/"DESIGN.md":"450055b3598478c4036029ca17a02c5fa464e93bd8d46c5e0d4ccbb7cb6d95cf",
    PREVIOUS/"fit_menu.py":"4716c977fec473843738b4e0b5d207e4b768d2c1165339036982c62669f62070",
    PREVIOUS/"replay_menu.py":"8865e3a7e6745c88d652347ff442fbefc2c50c0ea65669aa487ba6950ae2978a",
    PREVIOUS/"transfer.py":"d1149f04fa49016e0b907ba8a47b1ac621c6e5c827d623a8eea0c874d37ec449",
    PREVIOUS/"readback.json":"ed3a46ebfb0699b7287bf48049d26af5a3f3f5477f0adc3a0a3919095aecaa05"
}.items():
    if sha256(item.read_bytes()).hexdigest()!=stamp:
        raise ValueError(item.name)
sys.path.insert(0,str(PREVIOUS))
from fit_menu import check,compact,default_repo,digest,exact_weights,groups,np,ratio,xy
from replay_menu import restored
from stream import Models,static
from fractions import Fraction as F


def scored(rows,core,teacher):
    x,y=xy(rows)
    logits=np.array(teacher,dtype=np.int64)@x.T
    cells=np.full(len(y),-1,dtype=np.int8)
    for idx in groups(rows):
        prefix=logits[:,idx].cumsum(axis=1)-logits[:,idx]
        unique=(prefix==prefix.max(axis=0)).sum(axis=0)==1
        cells[idx]=np.where(unique,prefix.argmax(axis=0),-1)
    votes=((np.array(core["base"])+np.array(core["deltas"]))@x.T).argmax(1)
    routes=(np.array(core["router"])@x.T).argmax(0)
    labels=np.vstack((votes[routes,np.arange(len(y))],votes))
    weights,den=exact_weights(rows)
    mass=[]
    actions=[]
    sizes=[]
    for i in (-1,0,1,2):
        selected=cells==i
        values=[int(v) for v in (labels[:,selected]==y[selected])@weights[selected]]
        sizes.append(int(selected.sum()))
        mass.append(values)
        if i>=0:
            actions.append(max(range(4),key=values.__getitem__)-1)
    after=mass[0][0]+sum(max(v) for v in mass[1:])
    before=sum(v[0] for v in mass)
    check(after>=before,"calibration expansion")
    return dict(sizes=sizes,actions=actions,weighted_hits=mass,den=den,before=ratio(F(before,den)),
                after=ratio(F(after,den)))


def generate(repo):
    earlier,parts=restored(repo)
    trials=[]
    models={}
    for record in earlier["trials"]:
        name=record["name"]
        parent,core,refs,long,train,calib=parts[name]
        pooled=static(refs["pooled"])
        selection=scored(calib,core,pooled)
        check(selection["before"]==record["arms"][0]["calibration"],"ordinary calibration")
        models[name]=Models(core,pooled,static(long),static(refs[record["reference"]]),
                            tuple(selection["actions"]))
        trials.append(dict(name=name,calibration=record["calibration_manifest"],
                           candidate=record["arms"][0]["artifact"],selection=selection))
    return dict(decisions=trials,menu=digest(compact(earlier))),models,earlier,parts


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    opts=p.parse_args()
    sys.stdout.buffer.write(compact(generate(opts.repo.resolve())[0]))
