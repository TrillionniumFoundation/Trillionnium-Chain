"""Six calibration cells per fit. Scoring panels are outside this module."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import argparse
import sys

HERE=Path(__file__).resolve().parent
STREAM=HERE.parent/"v10b_causal_file_routing"
BASIC=HERE.parent/"v10b_cumulative_single"
CAP=HERE.parent/"v10b_route_capacity"
for filename,stamp in {
    HERE/"DESIGN.md":"3bc873e04d92654279a8eabc9cd9fd03cf642bede7a6038e9a7c58f9659e2721",
    STREAM/"fit_stream.py":"a10200a5ff453147bc4883f2898f71147abad8e2597a9cc7f2b5d50aa2e33aec",
    STREAM/"readback.json":"06e8f8ee0fa082585c0823042b1c130a41bfb9d472a16220321e92ae789470e8",
    BASIC/"outcomes.json":"611f3ac6f1848ef8d44b08f437225d4eb8de30db44ad494c091e2bde15ce293f",
    CAP/"readback.json":"ed3a46ebfb0699b7287bf48049d26af5a3f3f5477f0adc3a0a3919095aecaa05"
}.items():
    if sha256(filename.read_bytes()).hexdigest()!=stamp:
        raise ValueError(filename.name)
sys.path.insert(0,str(STREAM))
from fit_stream import compact,default_repo,digest,generate,groups,np,ratio,check,xy
from stream import static


def rules(cells):
    robust=[]
    plain=[]
    for gains in cells:
        total=sum(gains,F())
        plain.append(total>0)
        robust.append(total>max([F()]+gains))
    return [robust,plain,[bool(i%2) for i in range(6)]]


def decide(x,w,p):
    primary=int((w@x).argmax())
    teacher=int((p@x).argmax())
    return 2*primary+int(primary==teacher)


def fit(repo):
    from_data,_,summary,parts=generate(repo)
    check(digest(compact(from_data))=="8301a46013728707de36b1fd9b4eaca1be744228878a8e4c6c1ec71eab519e76",
          "same fitted family")
    import evaluation_bundle as e
    trials=[]
    classifiers={}
    for record in summary["trials"]:
        name=record["name"]
        _,_,controls,long,_,rows=parts[name]
        x,y=xy(rows)
        w,p=[np.array(static(m)) for m in (long,controls["pooled"])]
        single=e.predict_rows(long,rows)
        pooled=e.predict_rows(controls["pooled"],rows)
        cells=[[] for _ in range(6)]
        correct=F()
        for ids in groups(rows):
            first=ids[0]
            c=decide(x[first],w,p)
            check(c==2*single[first]+int(single[first]==pooled[first]),"original first answer")
            raw=sum(int(single[i]==y[i]) for i in ids)
            pred=(x[ids]@w.T).cumsum(axis=0).argmax(axis=1)
            new=int((pred==y[ids]).sum())
            cells[c].append(F(new-raw,len(ids)))
            correct+=F(raw,len(ids))
        n=sum(map(len,cells))
        policies=rules(cells)
        mass=[sum(row,F()) for row in cells]
        values=[(correct+sum(v for v,take in zip(mass,policy,strict=True) if take))/n
                for policy in policies]
        check(values[1]>=values[0]>=correct/n,"positive calibration contribution")
        trials.append(dict(name=name,models=[e.artifact_id(m) for m in (long,controls["pooled"])],
                           cells=[list(map(ratio,cell)) for cell in cells],policies=policies,
                           scores=list(map(ratio,[correct/n,(correct+sum(mass))/n,*values]))))
        classifiers[name]=(w,p,long,controls["pooled"])
    return dict(trials=trials,source=digest(compact(summary))),classifiers


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--repo",type=Path,default=default_repo())
    args=cli.parse_args()
    sys.stdout.buffer.write(compact(fit(args.repo.resolve())[0]))
