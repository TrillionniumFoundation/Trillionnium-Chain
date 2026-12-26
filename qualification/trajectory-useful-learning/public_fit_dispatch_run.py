"""Independent lookups on three immutable public shards, using local processes only."""
import argparse
from collections import Counter,defaultdict
from contextlib import contextmanager
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
from time import perf_counter_ns,process_time_ns

import public_fit_dispatch as d
import public_fit_quality_seal as fit
import public_fit_quality_run as prior
from public_native_fit import require,HERE,identity
from model_contract import infer

METHODS = d.MODES
PARTS = ("consumer","evaluation_a","evaluation_b")


def timed(fn):
    cpu,wall = process_time_ns(),perf_counter_ns()
    value = fn()
    return value,dict(parent_cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-wall)


class Endpoint:
    def __init__(self,ctx,is_router):
        self.calls = self.sent = self.received = 0
        self.conn,peer = ctx.Pipe()
        self.process = ctx.Process(target=d.service,args=(peer,is_router))
        self.process.start()
        peer.close()

    def ask(self,packet):
        self.conn.send_bytes(packet)
        require(self.conn.poll(180),"local response missing")
        reply = self.conn.recv_bytes()
        self.sent += len(packet)
        self.received += len(reply)
        self.calls += 1
        return reply

    def mark(self):
        return self.calls,self.sent+self.received

    def check(self):
        report = self.ask(b"!")
        calls,received,sent = d.COUNT.unpack(report)
        require((self.calls,self.sent,self.received)==(calls+1,received+1,sent+len(report)),"byte ledger")
        return dict(calls=calls,tx=received,rx=sent,close=1+len(report))


@contextmanager
def started():
    procs = []
    try:
        for i in range(4):
            procs.append(Endpoint(mp.get_context("spawn"),not i))
        yield procs
    finally:
        for endpoint in procs:
            endpoint.conn.close()
            endpoint.process.join(5)
            if endpoint.process.is_alive():
                endpoint.process.terminate()
                endpoint.process.join()
    require(all(p.process.exitcode==0 for p in procs),"incomplete local close")


def install(peers,v,payload):
    router = peers[0]
    command = b"I"+d.VERSION.pack(v)
    require(router.ask(command+payload)==command,"installation")
    return 2*len(command)+len(payload)


def query(v,j,row,vec):
    return b"Q"+d.QUERY.pack(v,j,bytes.fromhex(row["source_content_sha256"]),*vec)


def reference(rows,mode,bundle):
    vecs = [row["x"] for row in rows]
    if mode=="shift":
        vecs = vecs[1:]+vecs[:1]
    if mode in d.MODEL:
        model = bundle["controls"][bundle["selected"]] if mode=="single" else bundle["candidate"]
        expected = [k for j in range(0,len(vecs),64) for k in infer(model,vecs[j:j+64])]
    else:
        expected = [None]*len(rows)
    return vecs,expected


def lookup(v,peers,packets,reverse):
    result = {}
    indexes = list(range(len(packets)))
    if reverse:
        indexes.reverse()
    for j in indexes:
        req = packets[j]
        tag,i,*order = d.ORDER.unpack(peers[0].ask(req))
        require((v,j)==(tag,i) and sorted(order)==list(d.ROLES),"mismatched order")
        _,_,key,*_ = d.QUERY.unpack(req[1:])
        for k,owner in enumerate(order,1):
            rep = peers[owner+1].ask(d.ASK.pack(j,key))
            seq,ok = d.MISS.unpack_from(rep)
            require(seq==j and ok in (0,1) and (len(rep)>d.MISS.size)==bool(ok),"lookup reply")
            if ok:
                result[j] = (order,k,owner,rep[d.MISS.size:])
                break
        require(j in result,"no answer")
    return result


def verify(rows,expected,result,before,after):
    calls,traffic = zip(*[(a-c,b-d0) for (a,b),(c,d0) in zip(after,before,strict=True)],strict=True)
    counts = Counter()
    work = Counter()
    total,path_bytes = 0,0
    by_file = defaultdict(list)
    digest = sha256()
    for j,row in enumerate(rows):
        ordering,n,owner,value = result[j]
        require(expected[j] is None or ordering[0]==expected[j],"formal cold prediction")
        require(value==d.location(row) and owner==row["label"] and ordering[n-1]==owner,"wrong returned location")
        counts[n] += 1
        work.update(ordering[:n])
        total += n
        by_file[row["file"]].append(n)
        path_bytes += len(value)
        digest.update(bytes.fromhex(row["source_content_sha256"])+value)
    require(calls[0]==len(rows) and list(calls[1:])==[work[k] for k in d.ROLES],"probe counters")
    require(traffic[0]==len(rows)*(1+d.QUERY.size+d.ORDER.size) and
            sum(traffic[1:])==total*(d.ASK.size+d.MISS.size)+path_bytes,"wire counters")
    return dict(requests=len(rows),files=len(by_file),lookups=total,
                file_average=str(d.average(by_file)),per_request=total/len(rows),
                first=counts[1],second=counts[2],third=counts[3],worst=max(counts),calls=calls,
                busiest_shard=max(calls[1:]),bytes=traffic,router_bytes=traffic[0],
                lookup_bytes=sum(traffic[1:]),period=sum(traffic),receipt=digest.hexdigest())


def monitor(peers,v,rows,bundle,mode,reverse):
    (vecs,expected),cpu = timed(lambda:reference(rows,mode,bundle))
    packets,encode = timed(lambda:[query(v,j,r,x) for j,(r,x) in enumerate(zip(rows,vecs,strict=True))])
    before = [e.mark() for e in peers]
    response,wall = timed(lambda:lookup(v,peers,packets,reverse))
    after = [e.mark() for e in peers]
    report,check = timed(lambda:verify(rows,expected,response,before,after))
    return report,dict(reference=cpu,encode=encode,service=wall,verify=check)


def evaluate(material,reverse=False):
    lock,_,bundle,_,groups,_ = material
    require(fit.serialize(lock).encode()==(HERE/"public_fit_quality_lock.json").read_bytes(),"training mismatch")
    require(identity(fit.serialize(lock).encode())==prior.SEALED,"locked payload")
    public = [r for g in groups.values() for r in g]
    require(len(public)==len({r["source_content_sha256"] for r in public})==2829,"dataset")
    payloads,build_time = {},{}
    for m in METHODS:
        payloads[m],build_time[m] = timed(lambda:d.encode(m,groups,bundle))
    records = {p:{} for p in PARTS}
    clock = dict(prepare=build_time,runs={})
    with started() as peers:
        def share():
            shared = 0
            for i in d.ROLES:
                rows = [r for r in public if r["label"]==i]
                data = d.pack_shard(rows)
                require(peers[i+1].ask(data)==d.VERSION.pack(len(rows)),"worker directory")
                shared += len(data)+4
            return shared
        amount,clock["archive"] = timed(share)
        # A stale probe must fail at initial startup, immediately after retirement and after replacement.
        def reject(stale):
            row = groups["consumer"][0]
            packet = query(stale,0,row,row["x"])
            require(peers[0].ask(packet)==b"X"+d.VERSION.pack(stale),"stale route")
            return len(packet)+5
        audit = reject(0)
        for v,m in enumerate(METHODS,1):
            setup,distribution = timed(lambda:install(peers,v,payloads[m]))
            stats = dict(distribute=distribution)
            audit += reject(v-1)
            for part in PARTS:
                panel,timing = monitor(peers,v,groups[part],bundle,m,reverse)
                panel.update(install=setup,cold=setup+panel["period"])
                records[part][m] = panel
                stats[part] = timing
            retire = b"X"+d.VERSION.pack(v)
            require(peers[0].ask(retire)==retire,"retire")
            audit += 2*len(retire)+reject(v)
            clock["runs"][m] = stats
        counters = [peer.check() for peer in peers]
    eligible = {}
    bills = 0
    for p,panels in records.items():
        require(len({r["receipt"] for r in panels.values()})==1,"archive contents disagree")
        cand = panels["candidate"]
        # A service with one cached routing plan pays once for all three partitions.
        bills += sum(r["period"] for r in panels.values())
        for m,r in panels.items():
            r["break_even"] = {k:d.break_even(r["install"],r["period"],q["install"],q["period"])
                               for k,q in panels.items() if k!=m}
        eligible[p] = all(cand["lookups"]<panels[m]["lookups"] for m in ("frequency","single","full_index"))
    initial = sum(r["install"] for r in records["consumer"].values())
    require(bills+amount+initial+audit==sum(x["tx"]+x["rx"] for x in counters),"aggregate accounting")
    return dict(schema="public-archive-routing-v1",source=fit.raw.SOURCE,training=prior.SEALED,
                panels=records,archive=amount,retirement_and_tests=audit,
                probes=sum(r["lookups"] for e in records.values() for r in e.values()),
                inventory=len(public),workers=counters,total_with_close=bills+amount+initial+audit+
                sum(x["close"] for x in counters),stale_rejections=1+2*len(METHODS),
                comparison=eligible,all_pass=all(eligible.values()),independent_files=0,
                production=False,external_consumers=0,payment=False),clock


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--reverse",action="store_true")
    opt = parser.parse_args()
    opt.out.mkdir(exist_ok=False)
    material,setup = timed(fit.setup)
    (report,measure),active = timed(lambda:evaluate(material,opt.reverse))
    measure.update(rebuild=setup,fit=material[-1],active=active,reverse=opt.reverse)
    for name,item in (("results",report),("time",measure)):
        with (opt.out/(name+".json")).open("x") as handle:
            print(json.dumps(item,sort_keys=True,indent=2,allow_nan=False),file=handle)
    print(report["comparison"],report["probes"],report["total_with_close"])
