"""One fresh writer or cold verifier. Every arm requires the same receipt-level checks."""
from pathlib import Path
import argparse
import json
import sys

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"v10b_cumulative_single"
sys.path.insert(0,str(OLD))
from service import (Store,add,check,compact,digest,FEATURE,CARRY,SCORE,ZERO,NONE,
                     effective,label,load,project,sqlite3)


def pins():
    for file,stamp in {
        HERE/"DESIGN.md":"a1c09a6299b10e3a887a85a1e3af0e74b05c071492bbec6956b0b9bc4a375118",
        OLD/"service.py":"53b8aed380fd1f76bac17cea0435adb1d99e612367ed6066b168f0db04924a17",
        OLD/"outcomes.json":"611f3ac6f1848ef8d44b08f437225d4eb8de30db44ad494c091e2bde15ce293f"
    }.items():
        check(digest(file.read_bytes())==stamp,"input pin")


PERIODS={"fixed":(8,),"variable":(4,12,6,10)}
ORDER=(("fixed","scan"),("fixed","fold"),("fixed","boundary"),
       ("variable","boundary"),("variable","fold"),("variable","scan"))
STEPS=(0,512,1024,1536,1962,1962)


def schedule(starts,offset):
    n,rest=divmod(offset,sum(starts))
    gen=n*len(starts)
    for width in starts:
        if rest<width:
            return gen,offset-rest
        rest-=width
        gen+=1
    raise ValueError("period")


class Reader(Store):
    def __init__(self,folder,plan,arm,models,infer):
        check(plan in PERIODS and arm in ("scan","fold","boundary"),"arm")
        super().__init__(folder,"scan",models,infer)
        self.arm=arm
        self.periods=PERIODS[plan]
        self.bind=digest(compact([arm,self.periods,models]))
        self.peak_tail=0

    def open(self,create=False):
        super().open(create)
        if create:
            self.db.execute("CREATE TABLE checkpoint(id INTEGER PRIMARY KEY, at INTEGER, total BLOB)")

    def rebase(self,sid,t,owner,gen):
        timer=self.cost.start()
        matrix=self.matrices[owner][gen%2]
        start=0
        total=NONE
        if self.arm=="boundary":
            self.count["checkpoint_probes"]+=1
            prior=self.db.execute("SELECT at,total FROM checkpoint WHERE id=?",(sid,)).fetchone()
            if prior is not None:
                start=prior[0]
                total=CARRY.unpack(prior[1])
                self.count["checkpoint_hits"]+=1
            check(start==schedule(self.periods,t-1)[1],"previous checkpoint offset")
        end=start
        state=ZERO
        for pos,raw in self.db.execute("""SELECT pos,x FROM receipts WHERE id=?
                                     AND pos>=? AND pos<? ORDER BY pos""",(sid,start,t)):
            check(pos==end,"ordered range")
            x=FEATURE.unpack(raw)
            if self.arm=="scan":
                state=add(state,project(matrix,x))
            else:
                total=add(total,x)
            end+=1
        check(end==t and 0<=start<t,"complete tail")
        if self.arm=="boundary":
            self.db.execute("""INSERT INTO checkpoint VALUES (?,?,?)
                          ON CONFLICT(id) DO UPDATE SET at=excluded.at,total=excluded.total""",
                          (sid,t,CARRY.pack(*total)))
            self.count["checkpoint_writes"]+=1
        if self.arm!="scan":
            state=project(matrix,total)
        self.count["migration_projections"]+=t if self.arm=="scan" else 1
        self.count["migration_reads"]+=t-start
        self.peak_tail=max(self.peak_tail,t-start)
        self.cost.stop("migration",timer)
        return state

    def accept(self,item):
        timer=self.cost.start()
        sid,t,owner,task,x=item
        p=FEATURE.pack(*x)
        gen,cut=schedule(self.periods,t)
        db=self.db
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT task, owner, generation, x, ordinary, answer FROM receipts WHERE id=? AND pos=?",
                       (sid,t)).fetchone()
        self.count["receipt_probes"]+=1
        if old is not None:
            check(old[:4]==(task,owner,gen,p),"duplicate content")
            db.execute("COMMIT")
            self.count["duplicates"]+=1
            self.cost.stop("duplicate",timer)
            return [sid,t,task,gen,old[4],old[5]],False
        prior=db.execute("SELECT n,owner,generation,score FROM progress WHERE id=?",(sid,)).fetchone()
        self.count["progress_probes"]+=1
        if t==0:
            check(prior is None,"file start")
            state=ZERO
        else:
            check(prior[:3]==(t,owner,schedule(self.periods,t-1)[0]),"ordered next input")
            self.count["progress_hits"]+=1
            state=SCORE.unpack(prior[3])
        change=t>0 and t==cut
        if change:
            state=self.rebase(sid,t,owner,gen)
            self.count["switches"]+=1
        ordinary=self.infer(self.models[owner][gen%2],[x])[0]
        row=project(self.matrices[owner][gen%2],x)
        check(label(row)==ordinary,"original inference")
        state=add(state,row)
        result=label(state)
        db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?,?)",(sid,t,task,owner,gen,p,ordinary,result))
        db.execute("""INSERT INTO progress VALUES(?,?,?,?,?,NULL)
                   ON CONFLICT(id) DO UPDATE SET n=excluded.n,generation=excluded.generation,
                   score=excluded.score""",(sid,t+1,owner,gen,SCORE.pack(*state)))
        db.execute("COMMIT")
        self.count["accepted"]+=1
        self.cost.stop("switch" if change else "steady",timer)
        return [sid,t,task,gen,ordinary,result],True

    def recover(self,history):
        timer=self.cost.start()
        self.db.execute("BEGIN")
        state={}
        checkpoints={}
        emitted={}
        for row in self.db.execute("SELECT * FROM receipts ORDER BY id,pos"):
            sid,t,task,owner,gen,p,raw,answer=row
            x=list(FEATURE.unpack(p))
            check(history[len(emitted)]==[sid,t,owner,task,x],"retained command")
            n,k,_,total,_=state.get(sid,(0,owner,0,NONE,ZERO))
            expected,cut=schedule(self.periods,t)
            check(n==t and k==owner and gen==expected,"progress invariant")
            if t and t==cut and self.arm=="boundary":
                checkpoints[sid]=(t,CARRY.pack(*total))
            total=add(total,x)
            q=project(self.matrices[owner][gen%2],total)
            check(raw==self.infer(self.models[owner][gen%2],[x])[0] and answer==label(q),
                  "fresh original and full-prefix readback")
            state[sid]=(t+1,owner,gen,total,q)
            emitted[sid,t]=[sid,t,task,gen,raw,answer]
        check(len(history)==len(emitted),"receipt count")
        progress={sid:(n,owner,g,SCORE.pack(*score),None) for sid,(n,owner,g,_,score) in state.items()}
        check(progress=={r[0]:tuple(r[1:]) for r in self.db.execute("SELECT * FROM progress")},"progress")
        check(checkpoints=={sid:(pos,v) for sid,pos,v in self.db.execute("SELECT * FROM checkpoint")},
              "exact snapshot sum")
        self.db.execute("COMMIT")
        self.count["audit_receipts"]+=len(emitted)
        self.count["audit_progress"]+=len(progress)
        self.count["audit_checkpoints"]+=len(checkpoints)
        self.cost.stop("audit",timer)
        return emitted


def execute(folder,plan,arm,models,infer,history,start,stop):
    worker=Reader(folder,plan,arm,models,infer)
    clock=worker.cost
    full=clock.start()
    worker.open(create=start==0)
    emitted=worker.recover(history[:start]) if start else {}

    def repeat(item):
        prior=worker.db.total_changes
        ack,fresh=worker.accept(item)
        check(not fresh and worker.db.total_changes==prior and ack==emitted[tuple(item[:2])],
              "unchanged committed reply")

    if start:
        repeat(history[0])
        repeat(history[start-1])
    for j in range(start,stop):
        item=history[j]
        ack,fresh=worker.accept(item)
        sid,t=item[:2]
        check(fresh and (sid,t) not in emitted,"one publication")
        emitted[sid,t]=ack
        if (j+1)%32==0:
            repeat(item)
        if t and schedule(worker.periods,t)[1]==t:
            repeat(history[j-1])
    worker.close()
    clock.stop("store",full)
    check(len(emitted)==stop,"complete slice")
    return dict(receipt=digest(compact(list(emitted.values()))),counts=dict(worker.count),
                max_tail=worker.peak_tail,clock=clock.result(),sizes=worker.sizes[0])


if __name__=="__main__":
    pins()
    p=argparse.ArgumentParser()
    p.add_argument("repo",type=Path)
    p.add_argument("fixture",type=Path)
    p.add_argument("folder",type=Path)
    p.add_argument("plan",choices=PERIODS)
    p.add_argument("arm")
    p.add_argument("slice",type=int)
    q=p.parse_args()
    raw=q.fixture.read_bytes()
    check(digest(raw)=="b664b9e49179b8b0edafae2595bb01889469f66452a2fd9e2dd47481cb94ec09","fixture")
    inputs=json.loads(raw)
    infer,loader=load(q.repo.resolve())
    models=[[loader(m) for m in pair] for pair in inputs["models"]]
    report=execute(q.folder,q.plan,q.arm,models,infer,inputs["history"],
                   STEPS[q.slice],STEPS[q.slice+1])
    report.update(sqlite=sqlite3.sqlite_version,python=list(sys.version_info[:3]))
    sys.stdout.buffer.write(compact(report))
