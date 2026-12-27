"""Freeze calibration centers and thresholds before opening outcome records."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
GUARD=HERE.parent/"v10b_transfer_guard"
for key,h in {
    HERE/"DESIGN.md":"3403dfcb75f97fc12b1587c32217cb858c5386571be7972156d604b65830fb96",
    GUARD/"fit_guard.py":"c11dc619e8397142c8dff4200d4b5ba05c2970bbd5c3a31256460c5a2f9ff2a0",
    GUARD/"replay_guard.py":"7db5ed8b715fbe242c670ae3ac60fa6878bc08bc887b3368c791b7edeefb7a12",
    GUARD/"evidence.json":"9069dc0e01a573057f0e203bad34b72dc499f5ad313e8555c683f8c947793745"
}.items():
    if sha256(key.read_bytes()).hexdigest()!=h:
        raise ValueError(key.name)
sys.path.insert(0,str(GUARD))
from fit_guard import decide,fit,compact,digest,groups,np,ratio,check,default_repo
from fit_menu import Corpus,fold_ids


def distance(a,b):
    m,n=sum(a),sum(b)
    return F(sum(abs(x*n-y*m) for x,y in zip(a,b,strict=True)),2*m*n)


def counts(rows,w,p):
    result=[0]*6
    for ids in groups(rows):
        result[decide(np.array(rows[ids[0]]["x"]),w,p)]+=1
    return result


def train(repo):
    archive,models=fit(repo)
    check(digest(compact(archive))=="06be84be712bbf1fd17236e582b87f0a1e41ede84feb5fb49663d26faf66f237",
          "same six-cell fits")
    src=Corpus(repo)
    data=src.rows("model","train")
    split=fold_ids(data).tolist()
    outcomes=[]
    for k,record in enumerate(archive["trials"]):
        name=record["name"]
        w,p,_,_=models[name]
        if k==5:
            train=data
            calibration=src.rows("model","calibration")
        else:
            train=[row for t,row in zip(split,data,strict=True) if t not in (k,(k+1)%5)]
            calibration=[row for t,row in zip(split,data,strict=True) if t==(k+1)%5]
        center=counts(calibration,w,p)
        check(center==list(map(len,record["cells"])),"same first predictions")
        subgroup=fold_ids(train).tolist()
        cells=[counts([row for row,t in zip(train,subgroup,strict=True) if t==i],w,p) for i in range(5)]
        check(sum(map(sum,cells))==len(groups(train)),"one opening per training file")
        threshold=max(distance(s,center) for s in cells)
        outcomes.append(dict(name=name,center=center,subgroups=cells,limit=ratio(threshold)))
    return dict(fits=outcomes,pilot=20),models


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,default=default_repo())
    args=parser.parse_args()
    sys.stdout.buffer.write(compact(train(args.repo.resolve())[0]))
