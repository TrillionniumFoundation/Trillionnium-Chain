"""Fixed file-order alternatives and public reproducibility constants."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parent/"v10b_version_net"
PINS={
    HERE/"PLAN.md":"5af40cf753464ccd320aadcd4f0ad56eeb54812852bfb3f2ea2c2c8ef20a28fa",
    ORIGINAL/"replay_net.py":"48728214a3cf93d88b90f41cfe6be16ffc7414ad4bfb730122cccde4d0bda8ca",
    ORIGINAL/"serving_net.py":"d85db9a052e8f11dfd2e13e8d4778673f275f0b613ac1fa20522ba763e4d778e",
    ORIGINAL/"evidence.json":"432742cd119593a9b325f8759c88a9acbfa1194a770fdeeace246438272669a5",
    ORIGINAL/"sensitivity.json":"f3bd032ff4f4985194065a335945dfe988943257a29e8e31023be6bc69a3ac32",
}
ARMS=["parent","full","initial","batch1","batch2","batch4","batch8","batch16"]


def require(ok,message):
    if not ok:
        raise ValueError(message)


def pins():
    for path,h in PINS.items():
        require(sha256(path.read_bytes()).hexdigest()==h,path.name)
    return {path.name:h for path,h in PINS.items()}


def encode(v):
    return (json.dumps(v,separators=(",",":"),sort_keys=True,allow_nan=False)+"\n").encode()


def reference():
    return json.loads((ORIGINAL/"sensitivity.json").read_bytes())["reads"]["old72"]["full"]["new72"]


def schedule(side,k):
    order=ARMS[k:]+ARMS[:k]
    pairs=[]
    for position,arm in enumerate(order):
        for timed in (position%2,1-position%2):
            pairs.append((arm,timed))
    return pairs if side==0 else pairs[::-1]


def winner(observations):
    return min(ARMS[1:],key=lambda name:median(row[0] for row in observations[name][0]))


def choose(prior,fetch,mode,original):
    if mode=="parent":
        return False,prior,0
    size=len(prior)
    if mode=="batch1":
        return original(prior,fetch)
    if mode in ("full","initial"):
        if mode=="initial" and prior.count(1)<2:
            return False,prior,0
        child=fetch(0,size)
        take=all(child.count(k)>prior.count(k) for k in (0,2))
        return take,child if take else prior,size
    batch=int(mode[5:])
    if batch not in (2,4,8,16):
        raise ValueError("batch size")
    target0=prior.count(0)+1
    target2=prior.count(2)+1
    seen0=seen2=0
    child=[]
    while len(child)<size:
        left=size-len(child)
        need=max(0,target0-seen0)+max(0,target2-seen2)
        if need>left:
            return False,prior,len(child)
        count=min(left,max(batch,left-need+1))
        part=fetch(len(child),count)
        if len(part)!=count:
            raise ValueError("partial")
        child.extend(part)
        seen0+=part.count(0)
        seen2+=part.count(2)
    ok=seen0>=target0 and seen2>=target2
    return ok,child if ok else prior,len(child)
