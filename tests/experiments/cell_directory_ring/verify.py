"""Replay directory ownership and exact framed charges from public file receipts."""
from pathlib import Path
import argparse
import json

HERE=Path(__file__).resolve().parent
DATA=HERE.parent/"cell_matrix_site_directory"/"records"
KIND={"fixture":"16B","normal32":"TTPPBB","normal16":"TTBPBB"}
CASES=("adjacent","repair","opposite","targeted")


def need(ok,label):
    if not ok:
        raise ValueError(label)


def bill(log,op,n,req,resp):
    if n>0:
        prev=log.get(op,(0,0,0))
        log[op]=[prev[0]+n,prev[1]+req*n,prev[2]+resp*n]


def traffic(log):
    return [sum(t[0] for t in log.values()),sum(t[1]+t[2] for t in log.values())]


def mask(old):
    return sum(1<<i for i in range(6) if (old[9]>>(3*i))&7)


def packed(p):
    return 12+p[13]+15*p[15]


class Replay:
    def __init__(self,r,prior):
        self.r=r
        self.case=r["case"]
        self.cold=prior["bench"]["none"][:6]
        self.warm=prior["resume"]["jobs"]
        self.outputs=prior["outputs"]
        self.deps=[mask(x) for x in self.cold]
        need(self.deps==r["masks"],"prior page origins")
        self.ctrl={}
        self.sites=[{} for _ in range(3)]
        self.slots=[dict(served={},sent={},routes=[],state=[]) for _ in range(4)]
        self.own=[0]*4
        self.cross={}
        self.audit={}
        self.loads=self.completed=0

    def transfer(self,row,old,count_after,can,entry,estimate):
        g,digest,ledger,sides,roles,kept,left,ns=row
        required={}
        bill(required,"V",1,10,211 if can else 13)
        bill(estimate,"V",1,10,211 if can else 13)
        need(g==old[0] and ns>0 and kept==count_after,"generation and retained pages")
        if can:
            bill(required,"M",1,10,4+old[3])
            bill(self.sites[0],"M",1,10,4+old[3])
            total=sum(old[4:7])
            calls=old[8]
            both=0
            for i in range(6):
                if mask(old)>>i&1:
                    both|=sum(1<<(3*i+(2+i+s)%3) for s in range(2))
            need(roles==both and calls%2==total%2==0,"current pair")
            need(sides==[total//2,total//2,0] and 0<left<=4_000_000_000,"source bytes and deadline")
            if calls:
                required["D"]=[calls,18*calls,4*calls+total]
                for s in range(2):
                    bill(self.sites[s],"D",calls//2,18,4)
                    self.sites[s]["D"][2]+=total//2
            need(digest==self.outputs[f"{g}-all"],"exact selected release")
        else:
            need(digest is None and roles==left==0 and not any(sides),"deferred with no provider I/O")
        need(ledger==required,"application frame accounting")
        if entry==3:
            self.loads+=1
            self.completed+=int(can)

    def dispatch(self,src,dst,op,n,reply):
        out=self.ctrl if src is None else self.slots[src]["sent"]
        bill(out,op,1,n,reply)
        bill(self.slots[dst]["served"],op,1,n,reply)

    def state(self,i):
        need(self.own[i]!=63,"no complete directory stored")
        self.slots[i]["state"].append([self.epoch,self.own[i]])

    def install(self,i,g):
        bit=1<<(g-2)
        need(not (self.own[i]&bit),"independent placement")
        self.own[i]|=bit
        self.state(i)

    def start(self):
        for i in range(3):
            bill(self.ctrl,"I",1,9,60)
            bill(self.sites[i],"I",1,9,60)
        for row in self.cold:
            bill(self.ctrl,"M",1,10,4+row[3])
            bill(self.sites[0],"M",1,10,4+row[3])
            v=row[0]
            home=(v-2)%4
            backup=(home+1)%4
            self.dispatch(None,home,"P",53,5)
            self.install(home,v)
            self.dispatch(home,backup,"Q",53,5)
            self.install(backup,v)
        need(self.own==[25,51,38,12],"initial sharding")

    def repair(self):
        # Restore two copies on the three live nodes. Each lost shard needs one copy.
        for v in ((2,6,5) if self.case=="repair" else (2,6)):
            holders=[i for i in self.live if (self.own[i]>>(v-2))&1]
            need(len(holders)==1,"one surviving copy")
            origin=holders[0]
            nxt=self.live[(self.live.index(origin)+1)%len(self.live)]
            self.dispatch(None,origin,"H",11,5)
            self.dispatch(origin,nxt,"Q",53,5)
            self.install(nxt,v)
        need(self.own[1:]==([59,55,12] if self.case=="repair" else [51,55,12]),"post-handoff shards")

    def route(self,entry,v,log):
        # Search the active cyclic order until the first copy is reached.
        pivot=self.live.index(entry)
        order=self.live[pivot:]+self.live[:pivot]
        found=True
        hops=0
        deps=self.deps[v-2]
        for g in [v]+[i+2 for i in range(6) if i+2!=v and deps>>i&1]:
            dest=next((j for j,x in enumerate(order) if (self.own[x]>>(g-2))&1),None)
            step=len(order)-1 if dest is None else dest
            for j in range(step):
                reply=5 if dest is None else 48
                self.dispatch(order[j],order[j+1],"F",12,reply)
                bill(log,"F",1,12,reply)
            hops+=step
            if dest is None:
                found=False
                break
        self.slots[entry]["routes"].append([self.epoch,v,hops,int(found)])
        bill(self.slots[entry]["served"],"V",1,10,211 if found else 13)
        return found

    def single(self):
        one=self.r["single"]
        expected={}
        bill(expected,"R",3,67,12)
        bill(expected,"V",16,10,211)
        need(self.r["single_service"]["calls"]==expected,"monolithic server")
        need(one["probes"]==[[63]*6,{"V":[6,60,1266]}],"full site record")
        for site in self.sites:
            bill(site,"R",1,67,12)
        flat={}
        for label in ("warm","cold"):
            for j,row in enumerate(one[label]):
                old=self.warm[j] if label=="warm" else self.cold[j]
                if label=="warm" and j==0:
                    old=self.cold[2]
                pages=self.warm[j if label=="warm" else 0][15]
                self.transfer(row,old,pages,True,-1,flat)
        need(flat=={"V":[10,100,2110]},"single reads")

    def replay(self):
        self.single()
        for e,phase in enumerate(self.r["phases"],1):
            self.epoch=e
            self.live=[0,1,2,3] if e==1 else [1,2,3] if e==2 else ([1,3] if self.case=="opposite" else [2,3])
            need(set(phase)==set(map(str,self.live)),"all active entry slots")
            for i in self.live:
                self.dispatch(None,i,"C",13,5)
                self.state(i)
            if e==1:
                self.start()
            for i in self.live:
                visit=phase[str(i)]
                offers=[]
                checks={}
                for v in range(2,8):
                    ok=self.route(i,v,self.audit)
                    offers.append(self.deps[v-2] if ok else 0)
                    bill(checks,"V",1,10,211 if ok else 13)
                    bill(self.audit,"V",1,10,211 if ok else 13)
                need(visit["probes"]==[offers,checks],"entry-by-version inventory")
                if i!=3:
                    continue
                if e>1:
                    need(visit["input"]==packed(self.warm[e-2]),"checkpoint read")
                if e<3:
                    need(visit["state"]==packed(self.warm[e-1]),"checkpoint write")
                schedule=[0] if e==1 else [1] if e==2 else [2,3]
                for j,row in zip(schedule,visit["warm"],strict=True):
                    ok=self.route(i,row[0],self.cross)
                    origin=self.cold[2] if j==0 else self.warm[j]
                    self.transfer(row,origin,self.warm[j if ok else 1][15],ok,i,self.cross)
                if e==3:
                    for row,prior in zip(visit["cold"],self.cold,strict=True):
                        ok=self.route(i,row[0],self.cross)
                        self.transfer(row,prior,self.warm[0][15] if ok else 0,ok,i,self.cross)
            if self.case in ("repair","targeted") and e==2:
                self.repair()
        need(self.loads==10 and self.completed==(2 if self.case=="adjacent" else 10),"service outcomes")
        need(self.ctrl==self.r["control"],"owner requests")
        for i in range(4):
            need(self.slots[i]==self.r["members"][str(i)],"replica and peer receipts")
        need(self.sites==[p["calls"] for p in self.r["services"]],"source ledgers")
        setup=traffic(self.ctrl)
        for slot in self.slots:
            n,amount=traffic({k:v for k,v in slot["sent"].items() if k=="Q"})
            setup=[setup[0]+n,setup[1]+amount]
        return setup,traffic(self.cross),traffic(self.audit)


def minimum():
    # Exhaust all possible new copies of the three records left with a single holder.
    original={1:{2,3,6,7},2:{3,4,7},3:{4,5}}
    choices=[(v,i) for i in original for v in (2,5,6) if v not in original[i]]
    need(len(choices)==6,"possible additional copies")
    qualify={key:[] for key in ("any",1,2,3)}
    for bits in range(64):
        slots={i:set(v) for i,v in original.items()}
        for j,(v,i) in enumerate(choices):
            if bits>>j&1:
                slots[i].add(v)
        covered=[i for i in slots if len(set.union(*(slots[j] for j in slots if j!=i)))==6]
        if len(covered)==3:
            covered.append("any")
        for i in covered:
            qualify[i].append(bits.bit_count())
    found={i:(min(ns),ns.count(min(ns))) for i,ns in qualify.items()}
    need(found=={"any":(3,8),1:(2,4),2:(0,1),3:(1,2)},"minimal repairs")
    print("Minimum copies and number of placements",found)


def main():
    q=argparse.ArgumentParser()
    q.add_argument("--records",type=Path,default=HERE/"records")
    directory=q.parse_args().records
    minimum()
    for kind,layout in KIND.items():
        prev=json.loads((DATA/f"{kind}-{layout}.json").read_bytes())
        for case in CASES:
            rec=json.loads((directory/f"{kind}-{case}.json").read_bytes())
            need((rec["kind"],rec["case"],rec["layout"])==(kind,case,layout),"schedule")
            need(rec["physical"]==prev["benchsites"] and 0<rec["age"]<4_000_000_000 and
                 rec["wall"]>rec["age"],"placement and lease")
            print(kind,case,*Replay(rec,prev).replay())
    print("PASS 12 schedules, 648 entry probes and 240 full requests across both policies")


if __name__=="__main__":
    main()
