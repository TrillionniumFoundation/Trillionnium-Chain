"""Single-writer local development store. No labels or future vectors enter accept()."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from struct import Struct
import sys
import time

FEATURE=Struct("<257b")
CARRY=Struct("<257i")
SCORE=Struct("<3q")
ZERO=(0,0,0)
NONE=(0,)*257
ARMS=("raw","run","carry","alternate","reset","scan","sum")


def check(ok,why):
    if not ok:
        raise ValueError(why)


def compact(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def add(a,b):
    return tuple(x+y for x,y in zip(a,b,strict=True))


def project(w,x):
    return tuple(sum(i*j for i,j in zip(row,x,strict=True)) for row in w)


def label(v):
    return max(range(3),key=v.__getitem__)


def effective(model):
    check(model["router"]==[[0]*257]*3 and model["deltas"][0]==model["deltas"][1]==model["deltas"][2],
          "static model")
    return tuple(add(a,b) for a,b in zip(model["base"],model["deltas"][0],strict=True))


def load(repo):
    root=repo/"formal/pon-nakamoto-v1"
    check(digest((root/"model_contract.py").read_bytes())==
          "e09bc14470c4115803fbb831700078f9b050d5c36d3b19693565e5047d5531bd","original model contract")
    sys.path.insert(0,str(root))
    from model_contract import infer,load_model_bytes
    from contract_wire import canonical
    return infer,lambda m:load_model_bytes(canonical(m))


class Clock:
    def __init__(self):
        self.wall=Counter()
        self.cpu=Counter()
        self.count=Counter()

    def start(self):
        return time.perf_counter_ns(),time.process_time_ns()

    def stop(self,key,pair):
        a,b=self.start()
        self.wall[key]+=a-pair[0]
        self.cpu[key]+=b-pair[1]
        self.count[key]+=1

    def result(self):
        return {k:[self.count[k],self.wall[k],self.cpu[k]] for k in self.count}


class Store:
    def __init__(self,folder,arm,models,infer):
        check(arm in ARMS,"arm")
        self.path=folder/"reader.db"
        self.arm=arm
        self.infer=infer
        self.models=models
        self.matrices=[[effective(m) for m in pair] for pair in models]
        self.alternate=arm in ("alternate","reset","scan","sum")
        self.carry=arm in ("carry","sum")
        self.run=arm not in ("raw","alternate")
        self.bind=digest(compact([arm,models]))
        self.count=Counter()
        self.cost=Clock()
        self.sizes=[]
        self.db=None

    def open(self,create=False):
        check(self.path.exists()!=create,"database lifecycle")
        db=sqlite3.connect(self.path,isolation_level=None)
        check(db.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",),"WAL")
        db.execute("PRAGMA synchronous=FULL")
        check(db.execute("PRAGMA synchronous").fetchone()==(2,),"FULL")
        if create:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE info(binding TEXT PRIMARY KEY);
                CREATE TABLE progress(id INTEGER PRIMARY KEY, n INTEGER, owner INTEGER,
                                      generation INTEGER, score BLOB, vec BLOB);
                CREATE TABLE receipts(id INTEGER, pos INTEGER, task TEXT, owner INTEGER, generation INTEGER,
                                      x BLOB, ordinary INTEGER, answer INTEGER, PRIMARY KEY(id,pos));
                COMMIT;
            """)
            db.execute("INSERT INTO info VALUES (?)",(self.bind,))
        check(db.execute("SELECT binding FROM info").fetchall()==[(self.bind,)],"run binding")
        self.db=db

    def close(self):
        sizes=[]
        for suffix in ("","-wal","-shm"):
            name=Path(str(self.path)+suffix)
            sizes.append(name.stat().st_size if name.exists() else 0)
        self.sizes.append(sizes)
        self.db.close()
        self.db=None

    def accept(self,item):
        start=self.cost.start()
        sid,offset,owner,task,x=item
        packed=FEATURE.pack(*x)
        db=self.db
        db.execute("BEGIN IMMEDIATE")
        self.count["receipt_probes"]+=1
        old=db.execute("SELECT task, owner, generation, x, ordinary, answer FROM receipts WHERE id=? AND pos=?",
                       (sid,offset)).fetchone()
        if old is not None:
            check(old[:2]==(task,owner) and old[3]==packed,"same receipt")
            db.execute("COMMIT")
            self.count["duplicates"]+=1
            self.cost.stop("duplicate",start)
            return [sid,offset,task,old[2],old[4],old[5]],False
        prior=db.execute("SELECT n, owner, generation, score, vec FROM progress WHERE id=?",(sid,)).fetchone()
        self.count["progress_probes"]+=1
        if prior is None:
            check(offset==0,"first")
            prev=0
            state=ZERO
            total=NONE
        else:
            check(prior[:2]==(offset,owner),"next offset")
            prev=prior[2]
            state=SCORE.unpack(prior[3]) if self.run else ZERO
            total=CARRY.unpack(prior[4]) if self.carry else NONE
            self.count["progress_hits"]+=1
        gen=offset//8 if self.alternate else 0
        matrix=self.matrices[owner][gen%2]
        changed=prev!=gen
        if changed:
            tick=self.cost.start()
            if self.arm=="scan":
                state=ZERO
                n=0
                for pos,payload in db.execute("SELECT pos,x FROM receipts WHERE id=? ORDER BY pos",(sid,)):
                    check(pos==n,"contiguous history")
                    state=add(state,project(matrix,FEATURE.unpack(payload)))
                    n+=1
                check(n==offset,"prior prefix")
                self.count["migration_reads"]+=n
                self.count["migration_projections"]+=n
            elif self.arm=="sum":
                state=project(matrix,total)
                self.count["migration_projections"]+=1
            else:
                state=ZERO
            self.cost.stop("migration",tick)
            self.count["switches"]+=1
        ordinary=self.infer(self.models[owner][gen%2],[x])[0]
        answer=ordinary
        if self.run:
            delta=project(matrix,x)
            check(ordinary==label(delta),"ordinary score equivalence")
            state=add(state,delta)
            answer=label(state)
        if self.carry:
            total=add(total,x)
        db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?,?)",
                   (sid,offset,task,owner,gen,packed,ordinary,answer))
        db.execute("""INSERT INTO progress VALUES(?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET n=excluded.n, generation=excluded.generation,
            score=excluded.score, vec=excluded.vec""",
            (sid,offset+1,owner,gen,SCORE.pack(*state) if self.run else None,
             CARRY.pack(*total) if self.carry else None))
        db.execute("COMMIT")
        self.count["accepted"]+=1
        self.cost.stop("switch" if changed else "steady",start)
        return [sid,offset,task,gen,ordinary,answer],True

    def audit(self,issued,inputs):
        """Independent complete read of every earlier command and all state."""
        db=self.db
        db.execute("BEGIN")
        histories={}
        n=0
        for sid,j,task,o,g,p,base,ans in db.execute("SELECT * FROM receipts ORDER BY id,pos"):
            x=list(FEATURE.unpack(p))
            check(inputs[(sid,j)]==[sid,j,o,task,x] and issued[(sid,j)]==[sid,j,task,g,base,ans],
                  "every retained receipt")
            pos,owner,prior,z,recent,_=histories.get(sid,(0,o,0,NONE,NONE,ZERO))
            check(o==owner and j==pos and g==(j//8 if self.alternate else 0),"ordered history")
            check(base==self.infer(self.models[o][g%2],[x])[0],"original readback")
            z=add(z,x)
            recent=add(recent,x) if prior==g else tuple(x)
            v=project(self.matrices[o][g%2],recent if self.arm=="reset" else z) if self.run else ZERO
            check(ans==(label(v) if self.run else base),"whole-prefix decision")
            histories[sid]=(pos+1,o,g,z,recent,v)
            n+=1
        check(n==len(issued)==len(inputs),"receipt conservation")
        q=0
        for sid,pos,o,g,s,f in db.execute("SELECT * FROM progress"):
            a,b,c,z,_,v=histories[sid]
            check((pos,o,g)==(a,b,c) and s==(SCORE.pack(*v) if self.run else None)
                  and f==(CARRY.pack(*z) if self.carry else None),"progress binding")
            q+=1
        check(q==len(histories),"all active documents")
        db.execute("COMMIT")
        self.count["audit_receipts"]+=n
        self.count["audit_progress"]+=q


def campaign(folder,arm,models,infer,history,interval=512):
    service=Store(folder,arm,models,infer)
    run_start=service.cost.start()
    service.open(create=True)
    issued={}
    inputs={}
    ordered=[]

    def repeat(key):
        before=service.db.total_changes
        ack,new=service.accept(inputs[key])
        check(not new and ack==issued[key] and service.db.total_changes==before,"duplicate delivery")

    first=tuple(history[0][:2])
    for n,item in enumerate(history,1):
        pair=tuple(item[:2])
        ack,new=service.accept(item)
        check(new and pair not in issued,"once per file offset")
        issued[pair]=ack
        inputs[pair]=item
        ordered.append(ack)
        sid,offset=pair
        if n%32==0:
            repeat(pair)
        if offset and offset%8==0:
            repeat((sid,offset-1))
        if n%interval==0 or n==len(history):
            timer=service.cost.start()
            service.close()
            service.open()
            service.audit(issued,inputs)
            service.cost.stop("reopen",timer)
            repeat(first)
            repeat(pair)
    service.close()
    service.cost.stop("campaign",run_start)
    return dict(arm=arm,receipt=digest(compact(ordered)),counts=dict(service.count),
                clock=service.cost.result(),sizes=service.sizes)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("repo",type=Path)
    parser.add_argument("fixture",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("arm",choices=ARMS)
    opts=parser.parse_args()
    raw=opts.fixture.read_bytes()
    check(digest(raw)=="b664b9e49179b8b0edafae2595bb01889469f66452a2fd9e2dd47481cb94ec09",
          "unlabeled fixture")
    data=json.loads(raw)
    infer,auth=load(opts.repo.resolve())
    models=[[auth(m) for m in pair] for pair in data["models"]]
    result=campaign(opts.folder,opts.arm,models,infer,data["history"])
    result["sqlite"]=sqlite3.sqlite_version
    result["python"]=list(sys.version_info[:3])
    result["platform"]=sys.platform
    sys.stdout.buffer.write(compact(result))
