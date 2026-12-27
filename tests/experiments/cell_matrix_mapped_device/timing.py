"""Separate changes in storage reads, staged bytes and measured projection time."""
from pathlib import Path
from statistics import median
import json
from hashlib import sha256
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cell_matrix_weight_profiles"))
from samples import need


def profile(v):
    count=len(v)
    need(count==6,"six handoffs")
    cold,host,gpu=[[r["medians_ns"][i]for r in v]for i in range(3)]
    def total(key):
        return [sum(r[key][i]for r in v)for i in range(3)]
    return dict(cases=count,medians_ns=[sum(w) for w in (cold,host,gpu)],
                ratios=[round(sum(gpu)/sum(cold),6),round(sum(gpu)/sum(host),6)],
                device_faster=[sum(a<b for a,b in zip(gpu,w))for w in (cold,host)],
                request_counts=total("reads"),lane_bytes=total("lane_bytes"),staged_bytes=total("staged_bytes"),
                map_bytes=sum(r["map"] for r in v),decoded=total("decoded"))


def report():
    raw=(HERE/"mapped.json").read_bytes()
    need(sha256(raw).hexdigest()=="b0767757d296060f832ee68a4929145904facb0db687c17ab878bd4e166e7f34","fixed run")
    obs=json.loads(raw)
    need(obs["engine"]=="cuda" and obs["gpu"]=="Tesla T4" and obs["torch"]=="2.14.1+cu130","device")
    groups={}
    data=[]
    times=0
    for kind in ("normal32","normal16"):
        size=4 if kind=="normal32"else 2
        for a,b,width,encoding,counts,wall in obs["results"][kind]:
            key=f"{kind}-{width}-{encoding}"
            need(len(wall)==3 and all(len(w)==7 and min(w)>0 for w in wall),"samples")
            times+=sum(map(sum,wall))
            A,B,C=counts
            need(A[0]==B[0]==C[0] and B[:5]==C[:5] and A[5]==B[5],"host cache")
            need(A[4]==3*(131072*size//width+1) and C[4]<A[4] and C[5]==C[4]*(width+8)
                 and A[5]==A[4]*width and 0<C[5]<A[5],"padded rows")
            need(all(0<C[i]<=A[i]for i in (1,2,3)),"selected extents")
            medians=[median(w) for w in wall]
            row=dict(key=key,pair=[a,b],medians_ns=medians,map=A[0],
                     faster_rotations=[sum(t1<t0 for t1,t0 in zip(wall[2],w))for w in wall[:2]],
                     lane_bytes=[c[1] for c in counts],reads=[c[2] for c in counts],
                     decoded=[c[3] for c in counts],staged_bytes=[c[5]for c in counts])
            groups.setdefault(key,[]).append(row)
            data.append(row)
    need(len(data)==48 and len(groups)==8 and times<obs["elapsed"],"complete schedule")
    return dict(groups={k:profile(v)for k,v in groups.items()},rows=data,timed_calls=len(data)*3*7,
                rotations_faster=[sum(q["faster_rotations"][i]for q in data)for i in (0,1)],
                slower_than_first=[(q["key"],q["pair"])for q in data if q["medians_ns"][2]>=q["medians_ns"][0]],
                production=False)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
