"""Replay public lookups with a caller-side policy. The past comes only from successful replies."""
import argparse
from collections import Counter,defaultdict
from contextlib import contextmanager
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
from random import Random

import public_fit_dispatch as d
import public_fit_dispatch_run as prior
import public_fit_quality_seal as fit
from public_fit_order import adjacent,ahead,history_mean,pairing
from public_native_fit import HERE,identity,require

METHODS = ("frequency","last","candidate","hybrid","single","full_index")
INSTALL = dict(last="frequency",hybrid="candidate")
ORDERS = ("original","reverse","shuffle")


def arrangements(n,seed,part):
    idx = list(range(n))
    Random(seed+"/"+part).shuffle(idx)
    return dict(original=list(range(n)),reverse=list(reversed(range(n))),shuffle=idx)


def deliver(conn,payloads):
    calls = sent = received = 0
    try:
        while True:
            packet = conn.recv_bytes()
            if packet==b"!":
                conn.send_bytes(d.COUNT.pack(calls,received,sent))
                return
            require(len(packet)==2 and packet[0]==73,"bad delivery request")
            answer = packet+payloads[METHODS[packet[1]]]
            calls += 1
            received += len(packet)
            sent += len(answer)
            conn.send_bytes(answer)
    finally:
        conn.close()


@contextmanager
def start(payloads):
    ctx = mp.get_context("spawn")
    peers = []
    server = None
    try:
        port,remote = ctx.Pipe()
        server = ctx.Process(target=deliver,args=(remote,payloads))
        server.start()
        remote.close()
        for _ in d.ROLES:
            peers.append(prior.Endpoint(ctx,False))
        yield port,peers
    finally:
        for endpoint in peers:
            endpoint.conn.close()
        port.close()
        for proc in [p.process for p in peers]+([server] if server and server.pid else []):
            proc.join(5)
            if proc.is_alive():
                proc.terminate()
                proc.join()
    require(server.exitcode==0 and all(p.process.exitcode==0 for p in peers),"exit")


def request(port,method):
    cmd = bytes((73,METHODS.index(method)))
    port.send_bytes(cmd)
    require(port.poll(120),"plan delivery timeout")
    reply = port.recv_bytes()
    require(reply.startswith(cmd),"plan mismatch")
    return reply[2:],len(cmd)+len(reply)


def find(peers,seq,key,order):
    require(sorted(order)==list(d.ROLES),"out of range")
    for k,i in enumerate(order,1):
        reply = peers[i].ask(d.ASK.pack(seq,key))
        num,hit = d.MISS.unpack_from(reply)
        require(num==seq and hit in (0,1) and (len(reply)>d.MISS.size)==bool(hit),"fragment reply")
        if hit:
            return i,k,reply[d.MISS.size:]
    raise ValueError("missing location")


def client(peers,packets,method,fn):
    # No file names or labels on this path. The order is selected before the archive sees the query.
    last = None
    found = []
    for seq,(key,x) in enumerate(packets):
        order = fn(key,x)
        if method in ("hybrid","last"):
            order = ahead(order,last)
        last,count,where = find(peers,seq,key,order)
        found.append((last,count,where,order))
    return found


def service(port,peers,method,partition,idx,payloads):
    code,delivery = request(port,method)
    require(code==payloads[method],"wrong plan")
    fn = d.decoder(code)
    packets = [(bytes.fromhex(partition[j]["source_content_sha256"]),partition[j]["x"]) for j in idx]
    before = [p.mark() for p in peers]
    found,clock = prior.timed(lambda:client(peers,packets,method,fn))
    used,flow = zip(*[(p.calls-a,p.sent+p.received-b) for (a,b),p in zip(before,peers,strict=True)],strict=True)
    result = {}
    counts,roles = Counter(),Counter()
    groups = defaultdict(list)
    for j,(i,n,where,rank) in zip(idx,found,strict=True):
        row = partition[j]
        require(i==row["label"]==rank[n-1] and d.location(row)==where and j not in result,"location")
        roles.update(rank[:n])
        groups[row["file"]].append(n)
        result[j] = where
        counts[n] += 1
    h = sha256()
    for j,row in enumerate(partition):
        h.update(bytes.fromhex(row["source_content_sha256"])+result[j])
    require(used==tuple(roles[i] for i in d.ROLES) and
            sum(flow)==sum(used)*(d.ASK.size+d.MISS.size)+sum(map(len,result.values())),"wire")
    return dict(items=len(found),first=counts[1],second=counts[2],third=counts[3],lookups=sum(used),
                calls=used,period=sum(flow),delivery=delivery,cold=delivery+sum(flow),
                file_average=str(d.average(groups)),receipt=h.hexdigest()),clock


def analyze(rows,payloads,old):
    labels = [r["label"] for r in rows]
    def priorities(method):
        fn = d.decoder(payloads[method])
        return [fn(bytes.fromhex(r["source_content_sha256"]),r["x"]) for r in rows]
    ranks = priorities("candidate")
    null = pairing(ranks,labels)
    for k,q in null.items():
        require((q["observed"],q["shift"])==(old["candidate"][k],old["shift"][k]),"anchor")
    return dict(pairing=null,file=adjacent([r["file"] for r in rows]),owner=adjacent(labels),
                last=history_mean(priorities("frequency"),labels),hybrid=history_mean(ranks,labels))


def evaluate(material,seed,reverse):
    lock,_,bundle,_,groups,_ = material
    prev = json.loads((HERE/"public_fit_dispatch_results.json").read_bytes())
    require(identity(fit.serialize(lock).encode())==prev["training"],"training")
    require(len(bytes.fromhex(seed))==16 and len(seed)==32,"seed")
    payloads = {m:d.encode(INSTALL.get(m,m),groups,bundle) for m in METHODS}
    archive = [r for rows in groups.values() for r in rows]
    require(len({r["source_content_sha256"] for r in archive})==len(archive)==prev["inventory"],"public")
    output,clocks = {},{}
    total = probes = delivered = 0
    with start(payloads) as (port,peers):
        for i,p in enumerate(peers):
            local = [x for x in archive if x["label"]==i]
            require(p.ask(d.pack_shard(local))==d.VERSION.pack(len(local)),"shard")
        init = sum(p.mark()[1] for p in peers)
        require(init==prev["archive"],"archive")
        for part in prior.PARTS:
            rows = groups[part]
            old = prev["panels"][part]
            record = analyze(rows,payloads,old)
            arrangements_here = arrangements(len(rows),seed,part)
            records = {}
            clocks[part] = {}
            for kind,idx in arrangements_here.items():
                batch,elapsed = {},{}
                for m in reversed(METHODS) if reverse else METHODS:
                    r,t = service(port,peers,m,rows,idx,payloads)
                    require(r["receipt"]==old["candidate"]["receipt"],"answer differs")
                    if m not in INSTALL:
                        require(r["lookups"]==old[m]["lookups"] and r["first"]==old[m]["first"],"replay")
                    batch[m],elapsed[m] = r,t
                    total += r["cold"]
                    delivered += r["delivery"]
                    probes += r["lookups"]
                records[kind] = batch
                clocks[part][kind] = elapsed
            a = records["original"]
            record["candidate_gate"] = (record["pairing"]["lookups"]["below_005"] and
                all(a["candidate"]["lookups"]<a[x]["lookups"] for x in ("single","last")))
            record["hybrid_better"] = {k:{m:all(r["hybrid"][k]<r[m][k] for r in records.values())
                for m in ("last","candidate")} for k in ("lookups","cold")}
            output[part] = dict(record,observations=records)
        bills = [p.check() for p in peers]
        port.send_bytes(b"!")
        require(port.poll(120),"delivery close")
        calls,rx,tx = d.COUNT.unpack(port.recv_bytes())
        require(calls==len(METHODS)*len(ORDERS)*len(prior.PARTS) and rx==2*calls and tx+rx==delivered,
                "delivery bytes")
        bills.append(dict(calls=calls,tx=rx,rx=tx,close=1+d.COUNT.size))
    require(sum(b["tx"]+b["rx"] for b in bills)==total+init,"accounting")
    return dict(seed=seed,source=prev["source"],training=prev["training"],partitions=output,
                deliveries=delivered,archive=init,workers=bills,probes=probes,
                total_with_close=total+init+sum(x["close"] for x in bills),
                candidate_gate=all(x["candidate_gate"] for x in output.values()),
                new_independent_files=0,external_consumers=0,payment=False,production=False),clocks


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--reverse",action="store_true")
    opt = parser.parse_args()
    opt.out.mkdir(exist_ok=False)
    seed = (HERE/"public_fit_order_seed.txt").read_text().strip()
    material,setup = prior.timed(fit.setup)
    (data,runs),timing = prior.timed(lambda:evaluate(material,seed,opt.reverse))
    clocks = dict(setup=setup,active=timing,reverse=opt.reverse,service=runs)
    for name,item in (("results",data),("time",clocks)):
        with (opt.out/(name+".json")).open("x") as h:
            print(json.dumps(item,indent=2,sort_keys=True,allow_nan=False),file=h)
    print(data["candidate_gate"],data["probes"],data["total_with_close"])
