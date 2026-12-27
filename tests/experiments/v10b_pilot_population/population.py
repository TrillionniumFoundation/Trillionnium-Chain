"""Cross-check every size-20 first-input set by splitting distinct files into two halves."""
from itertools import combinations
import json
from math import comb
from time import perf_counter
import torch

PANELS=[["consumer",[1,4,0,1,2,19],[0,2,2,1,2,19],[141,806]],["evaluation_a",[0,2,1,2,2,18],[0,2,2,1,2,19],[141,806]],["evaluation_b",[0,3,1,1,0,22],[0,2,2,1,2,19],[141,806]],["outer-0",[1,1,1,6,0,22],[0,2,0,1,0,27],[31,190]],["outer-1",[1,1,0,1,1,26],[1,2,2,1,0,24],[31,190]],["outer-2",[1,3,0,3,1,22],[1,3,2,2,0,22],[89,510]],["outer-3",[1,3,1,3,1,21],[1,3,0,1,3,21],[97,522]],["outer-4",[0,4,1,1,1,22],[3,1,0,5,1,21],[210,589]],["transfer",[2,8,2,6,5,6],[0,2,2,1,2,19],[141,806]]]


def piece(labels,k,device):
    items=[]
    for group in combinations(labels,k):
        items.append([group.count(i)for i in range(6)])
    return torch.tensor(items,dtype=torch.int32,device=device)


def grade(hist,center,limit,device):
    # Repeated labels have distinct file identities. Each mask occurs once.
    files=[i for i,n in enumerate(hist)for _ in range(n)]
    n=len(files)
    middle=n//2
    mass=sum(center)
    summary=torch.zeros(6,dtype=torch.int64,device=device)
    minimum=torch.tensor(40*mass,dtype=torch.int32,device=device)
    maximum=torch.tensor(0,dtype=torch.int32,device=device)
    target=20*torch.tensor(center,dtype=torch.int32,device=device)
    for k in range(max(0,20-(n-middle)),min(middle,20)+1):
        a=piece(files[:middle],k,device)
        b=piece(files[middle:],20-k,device)
        assert a.size(0)*b.size(0)==comb(middle,k)*comb(n-middle,20-k)
        for block in a.split(max(1,800000//b.size(0))):
            dist=((block[:,None,:]+b[None,:,:])*mass-target).abs().sum(dim=2,dtype=torch.int32)
            minimum=torch.minimum(minimum,dist.min())
            maximum=torch.maximum(maximum,dist.max())
            left=dist*limit[1]
            right=40*mass*limit[0]
            summary[0]+=dist.numel()
            summary[1]+=(left<=right).sum()
            summary[2]+=(left==right).sum()
            summary[3]+=dist.sum()
            summary[4]+=(dist*dist).sum()
            summary[5]+=((left>right)&((dist-2*mass)*limit[1]<=right)).sum()
    assert summary[0].item()==comb(n,20)
    return summary.tolist()+[minimum.item(),maximum.item()]


def main():
    device="cuda" if torch.cuda.is_available() else "cpu"
    started=perf_counter()
    answers={name:grade(a,b,l,device)for name,a,b,l in PANELS}
    info=dict(engine=device,torch=str(torch.__version__),elapsed=perf_counter()-started,
              gpu=torch.cuda.get_device_name(0) if device=="cuda"else None,results=answers)
    blob=json.dumps(info,sort_keys=True,separators=(",",":"))
    print(blob)
    with open("population.json","w",encoding="utf-8")as f:
        f.write(blob+"\n")


if __name__=="__main__":
    main()
