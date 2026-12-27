"""Read from a single entry point. The process has no site list or source files."""
from pathlib import Path
from time import monotonic_ns as now
from hashlib import sha256
import json
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"cell_directory_discovery"))
from wire import request,require
from reader import discover,collect,decode,restore,save


def locate(port,tag):
    ledger={}
    masks=[]
    for g in range(2,8):
        body=request(port,tag,b"V",bytes([g]),ledger)
        ts,n=struct.unpack_from(">QB",body)
        require(n in (0,3) and len(body)==9+66*n,"listing")
        mask=0
        for i in range(n):
            _,limit,inventory=struct.unpack_from(">HQ56s",body,9+66*i)
            require(inventory[:4]==b"DIR1" and inventory[7]==i and ts<=now()<limit,"current offer")
            offered=sum(1<<(v-2) for v,role,length,end in struct.iter_unpack(">BBHI",inventory[8:])
                        if role<3 and length>0 and end>0)
            if i:
                require(mask==offered,"same origin subset")
            mask=offered
        masks.append(mask)
    return [masks,ledger]


def read(port,tag,g,pages,waiting):
    start=now()
    ledger={}
    try:
        endpoints,offers,bindings,clock=discover("cached",port,tag,g,ledger)
    except ValueError as problem:
        if str(problem)!="live catalog" or ledger!={"V":[1,10,13]}:
            raise
        return [g,None,ledger,[0,0,0],0,len(pages),0,now()-start]
    sizes=dict(bindings)
    needed=sizes.keys()-pages.keys()
    lane,role=collect(tag,endpoints,offers,needed,waiting,ledger)
    slack=clock[1]-now()
    require(slack>0,"lease through transfer")
    selected={}
    for k in needed:
        selected.setdefault(k[:3],[]).append(k)
    for key in selected:
        data=decode(waiting,*key)
        require(data is not None,"complete pair")
        for xy in selected[key]:
            pages[xy]=data[xy[3]:xy[3]+sizes[xy]]
    output=b"".join(pages[k] for k,_ in bindings)
    return [g,sha256(output).hexdigest(),ledger,lane,role,len(pages),slack,now()-start]


def main():
    q=json.load(sys.stdin)
    port,tag=q["port"],q["tag"].encode()
    result={}
    if q["locate"]:
        result["probes"]=locate(port,tag)
    warm,cold=q["warm"],q["cold"]
    if warm:
        previous=q["previous"]
        pages,waiting={},{}
        if previous:
            state=Path(previous).read_bytes()
            result["input"]=len(state)
            pages,waiting=restore(state)
        result["warm"]=[read(port,tag,g,pages,waiting) for g in warm]
        if q["save"]:
            result["state"]=save(Path(q["save"]),pages,waiting)[0]
    if cold:
        result["cold"]=[read(port,tag,g,{},{}) for g in range(2,8)]
    print(json.dumps(result,separators=(",",":")))


if __name__=="__main__":
    main()
