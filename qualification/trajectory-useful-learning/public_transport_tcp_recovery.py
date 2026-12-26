"""Fault and race probes against the same durable authority and loopback workers."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import public_transport_ledger as durable
from public_transport_source import HERE, PARTS, digest, require


def actor():
    path,scope,count,action = sys.argv[2:]
    ledger = durable.Journal(path,bytes.fromhex(scope),int(count))
    if action == "exit_after_prepare":
        ledger.begin(4)
        os._exit(73)
    sys.stdout.buffer.write(b"+")
    sys.stdout.buffer.flush()
    require(sys.stdin.buffer.read(1)==b"+","start signal")
    ledger.withdraw(action)


if __name__=="__main__" and sys.argv[1:2]==["--actor"]:
    actor()
    sys.exit(0)


import public_transport_batch as b
import public_transport_batch_run as local
import public_transport_fit as fit
import public_transport_native as native
import public_transport_run as prior
import public_transport_session as process
import public_transport_tcp_run as normal


def reject(fn, expected):
    try:
        fn()
    except ValueError as exc:
        require(str(exc)==expected, f"unexpected refusal {exc}")
        return
    raise ValueError(f"missing refusal {expected}")


def command(root,scope,count,action):
    return [sys.executable,"-I","-B",str(Path(__file__).resolve()),"--actor",
            str(root),scope.hex(),str(count),action]


def compete(root,scope,count):
    actors = []
    try:
        for action in ("owner3","owner7"):
            actors.append(subprocess.Popen(command(root,scope,count,action),stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE,stderr=subprocess.PIPE))
        for p in actors:
            require(p.stdout.read(1)==b"+","withdrawal worker unavailable")
        for p in actors:
            p.stdin.write(b"+")
            p.stdin.flush()
        for p in actors:
            require(p.wait(timeout=30)==0 and not p.stderr.read(1),"withdrawal failed")
    finally:
        for p in actors:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=30)
            p.stdin.close()
            p.stdout.close()
            p.stderr.close()


def consume(journal,ticket,owner,model):
    with journal.delivery(ticket,owner,model):
        return sha256(model).digest()


def probe(root,name,raw,cases,base):
    mode = "owner_sum"
    scope = b.profile(name,mode)
    count = len(raw)
    journal = durable.Journal(root,scope,count,create=True)
    with process.Session(journal,name,mode,raw) as running:
        running.prepare(0,*cases[0])
        stale = running.collect()[0]
        running.commit()
        ticket,receipt,models = running.last
        consume(journal,ticket,3,models[3])
        before = journal.history.read_bytes()
        running.peers[3].abort()
        require(running.peers[3].process.returncode!=0,"process not interrupted")
        journal.withdraw("first")
        reject(lambda:consume(journal,ticket,0,models[0]),"stale use")
        pending = running.prepare(1,*cases[1])
        reject(running.collect,"offline endpoint")
        reject(lambda:running.receiver.read(0,models[0]),"expired use")
        reject(lambda:journal.release(pending,receipt,models),"unapproved receipt")
        # Both independent writers race against a previously prepared but incomplete send.
        compete(root,scope,count)
        closed = journal.snapshot()
        require(closed.bans==7 and not closed.accepted and not closed.ticket,"lost withdrawal")
        reject(lambda:journal.release(pending,running.expected,running.targets),"stale ticket")
        reject(lambda:journal.begin(2),"wrong frontier")
        for notice in durable.NOTICES:
            require(journal.withdraw(notice)==closed,"non-idempotent withdrawal")
    # The publishing process exits without cleanup immediately after the new
    # stage is durable. Its in-memory model and manifest are not reused.
    killed = subprocess.run(command(root,scope,count,"exit_after_prepare"),
                            capture_output=True,timeout=30)
    require(killed.returncode==73 and not killed.stderr,"process crash boundary")
    reopened = durable.Journal(root,scope,count)
    lost = reopened.snapshot()
    require(lost.bans==7 and lost.stage==4 and lost.ticket and not lost.accepted,"crash recovery")
    reject(lambda:consume(reopened,ticket,3,models[3]),"stale use")
    current = reopened.history.read_bytes()
    reopened.history.write_bytes(before)
    try:
        reject(lambda:durable.Journal(root,scope,count),"history rollback or damaged floor")
    finally:
        reopened.history.write_bytes(current)
    restored = durable.Journal(root,scope,count)
    require(restored.snapshot()==lost,"restored evidence")
    survivors = set(durable.live_set(count,7))
    sanitized = [data if i in survivors else None for i,data in enumerate(raw)]
    with process.Session(restored,name,mode,sanitized) as fresh:
        renewal = fresh.prepare(4,*cases[4])
        require(set(fresh.peers)=={0,1,2,4,5,6,8},"revoked worker recreated")
        require(renewal!=lost.ticket,"old ticket reused")
        real = fresh.collect()
        reject(lambda:fresh.receiver.commit(fresh.control,fresh.acks,[stale]+real[1:]),"frame")
        reject(lambda:restored.release(lost.ticket,fresh.expected,fresh.targets),"stale ticket")
        result = fresh.commit()
        normal.check_local(base,fresh.account(True),cases[4][0],result)
        new_ticket,_,new_models = fresh.last
    final = durable.Journal(root,scope,count)
    for i in range(8):
        reject(lambda:consume(final,ticket,i,models[i]),"stale use")
        reject(lambda:consume(final,new_ticket,i,models[i]),"stale use")
        if i in new_models:
            consume(final,new_ticket,i,new_models[i])
    return dict(surviving_files=len(survivors),final_owners=len(new_models),
                height=final.snapshot().height,withdrawals=3,worker_interrupted=True,
                pending_release_refused=True,rollback_refused=True,old_frame_refused=True,
                old_deliveries_refused=16,missing_ack_blocked=True,stale_ticket_refused=True,
                recovered_readout=base["head"])


def run(args):
    source = normal.pins()
    base,previous = normal.inputs()
    lock,_,_,stream,cache,_ = prior.frozen(args)
    outcomes = {}
    with TemporaryDirectory() as work:
        for name in PARTS[2:]:
            raw,files = local.panel(stream,args.inputs,name,cache,args.build,previous["panels"][name])
            cases = {}
            for step in (0,1,4):
                rows = [row for i,file in enumerate(files) if b.active(i,step) for row in file]
                matrix = native.moments(args.build,"visibility",rows)
                cases[step]=(matrix,native.solve(matrix))
            original = base["panels"][name]["methods"]["owner_sum"]["rebuild"]
            outcomes[name] = probe(Path(work)/name,name,raw,cases,original)
            print(name,"complete",file=sys.stderr,flush=True)
    require(lock["sources"]==fit.pins() and normal.pins()==source,"source drift")
    return dict(protocol=durable.PLAN,base=durable.BASE,pins=source,panels=outcomes,
                probe=digest((HERE/"public_transport_tcp_recovery.py").read_bytes()))


if __name__=="__main__":
    args = fit.arguments()
    start = fit.now()
    report = run(args)
    with args.times.open("x") as handle:
        handle.write(fit.show(fit.elapsed(start)))
    print(fit.show(report),end="")
