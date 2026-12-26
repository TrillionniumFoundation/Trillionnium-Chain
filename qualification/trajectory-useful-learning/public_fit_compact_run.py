"""Measure seven live local processes, including every reload after logical withdrawal."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import monotonic_ns,process_time_ns
import zlib

import numpy as np
import public_fit_compact as compact
from public_fit_compact_cells import running
import public_fit_quality as q
import public_fit_quality_run as previous
import public_fit_quality_seal as old
import public_fit_scatter as scatter
import public_fit_withdraw as w
import public_fit_withdraw_cells as raw
from public_native_fit import HERE,canonical,require
from public_native_fit_run import sha

IDS = tuple(range(w.CELLS))
METHODS = ("separate","packed","resend","rows","moments","eager")
PLAN = "575f8af2c9ef99d4addeae3edd0c54f824e725be"
PROGRAMS = ("public_fit_compact_protocol.md","public_fit_compact.py","public_fit_compact_cells.py",
            "public_fit_compact_run.py","public_fit_compact_test.py","public_fit_withdraw.py",
            "public_fit_withdraw_cells.py","public_fit_quality.py","public_fit_scatter.py")


def clock():
    return monotonic_ns(),process_time_ns()


def elapsed(before,worker=0):
    return dict(wall_ns=monotonic_ns()-before[0],parent_cpu_ns=process_time_ns()-before[1],
                worker_compute_ns=worker)


def reference(rows,seed):
    ridge,_,_ = q.fit(rows,seed)
    variance,_,_,_ = scatter.fit(rows,ridge)
    return canonical(ridge),canonical(variance)


class Active:
    """Only the current roster's summaries or rows and authorized precomputed subsets are retained."""
    def __init__(self,pool,method,template):
        require(method in METHODS,"method")
        self.pool,self.method = pool,method
        # The deployed shared base is fixed. Do not give this object the old trained routes or offsets.
        self.template = {k:v for k,v in template.items() if k not in ("router","deltas")}
        self.members = set()
        self.stats,self.rows,self.dense,self.spares = {},{},{},{}
        self.model = None
        self.per_command = Counter()

    def request(self,op,ids,payload=b"",tag=None):
        reply = self.pool.round(op,ids,payload)
        self.per_command[tag or op.decode()] += (17+len(payload))*len(ids)+sum(map(len,reply.values()))
        return reply

    def install(self,data):
        require(set(data).isdisjoint(self.members),"already active")
        answers = self.pool.exchange(b"B",data)
        self.per_command["B"] += sum(17+len(body) for body in data.values())
        require(not any(answers.values()),"worker boot")
        self.model = None
        self.spares.clear()
        self.members.update(data)

    def receive_rows(self,ids):
        return {i:raw.decode(zlib.decompress(v)) for i,v in self.request(b"U",ids).items()}

    def refresh(self,ids):
        require(set(ids)<=self.members,"inactive import")
        if self.method=="separate":
            a,b = self.request(b"G",ids),self.request(b"M",ids)
            for j in ids:
                self.stats[j] = np.column_stack([w.unpack(a[j],(w.F,w.WIDTH)),w.unpack(b[j],(w.F,w.TRI))])
        elif self.method=="packed":
            for j,part in self.request(b"D",ids).items():
                self.stats[j] = w.unpack(part,compact.STATS)
        elif self.method!="resend":
            self.rows.update(self.receive_rows(ids))
            if self.method in ("moments","eager"):
                for j in ids:
                    self.dense[j] = compact.fold_dense(self.rows[j])

    def distributed(self,ids):
        total = sum(self.stats[j] for j in ids)
        folds,full,gram = compact.from_integer(total)
        if self.method=="separate":
            routes = []
            for number,order in enumerate(compact.ORDER):
                payload = folds[:,list(order)].astype("<i2").tobytes()
                replies = self.request(b"R",ids,payload,tag="R"+str(number))
                routes.append(sum(w.unpack(v,(w.N,3)) for v in replies.values()))
            rhs = np.stack(routes)
        else:
            replies = self.request(b"C",ids,compact.compact_heads(folds))
            rhs = compact.restore(sum(w.unpack(v,(2,w.N,2)) for v in replies.values()))
        return compact.export(self.template,gram,full,rhs.astype(float)/float(216*w.L*w.S*w.S))

    def compute(self,ids):
        require(set(ids)<=self.members,"stale members")
        if self.method in ("separate","packed"):
            return self.distributed(ids)
        rows = self.receive_rows(ids) if self.method=="resend" else self.rows
        dense = sum(self.dense[j] for j in ids) if self.dense else None
        return compact.local_fit([f for j in ids for f in rows[j]],self.template,dense)

    def full(self,ids):
        self.refresh(ids)
        self.model = self.compute(IDS)

    def anticipate(self):
        require(self.method=="eager" and self.members==set(IDS) and not self.spares,"prepare")
        for j in IDS:
            left = tuple(i for i in IDS if i!=j)
            self.spares[left] = self.compute(left)

    def withdraw(self,j):
        require(j in self.members,"withdraw")
        self.members.remove(j)
        self.model = None
        left = tuple(sorted(self.members))
        for cache in (self.stats,self.rows,self.dense):
            cache.pop(j,None)
        prepared = self.spares.pop(left,None)
        self.spares.clear()
        require(self.request(b"E",[j])=={j:b""},"not cleared")
        if self.method=="eager":
            require(prepared is not None,"no matching subset")
            self.model = prepared
        else:
            self.model = self.compute(left)
        require(not self.spares and all(j not in c for c in (self.rows,self.dense,self.stats)),"cache scope")

    def clear(self):
        self.model = None
        for cache in (self.rows,self.stats,self.dense,self.spares):
            cache.clear()
        require(not any(self.request(b"E",sorted(self.members)).values()),"clear")
        self.members.clear()

    def storage(self):
        return dict(row_i8_with_file_headers=sum(len(raw.encode(v)) for v in self.rows.values()),
                    expanded_row_arrays=sum(x.nbytes+y.nbytes for files in self.rows.values() for _,_,x,y in files),
                    integer_stats_i128=sum(a.size*16 for a in self.stats.values()),
                    float_arrays=sum(a.nbytes for a in self.dense.values()),
                    saved_models=sum(sum(map(len,v)) for v in self.spares.values()),
                    active_models=sum(map(len,self.model)))


def experiment(pool,method,template,data,full,subsets):
    owner = Active(pool,method,template)
    sizes,cost = {},{}
    def measure(tag,call):
        pool.reset()
        owner.per_command.clear()
        start = clock()
        call()
        cost[tag] = elapsed(start,pool.cpu)
        report = pool.current.copy()
        wire = report["read"]+report["written"]
        require(wire==17*report["commands"]+report["request_payload"]+report["reply_payload"],"wire")
        sizes[tag] = dict(bytes=wire,per_command=dict(owner.per_command),**report)

    measure("bootstrap",lambda:owner.install(data))
    measure("full",lambda:owner.full(IDS))
    require(owner.model==full,"first full model")
    if method=="eager":
        measure("precompute",owner.anticipate)
    storage = owner.storage()
    for j in IDS:
        measure("exit_"+str(j),lambda:owner.withdraw(j))
        require(owner.model==subsets[j],"withdrawal result")
        measure("reload_"+str(j),lambda:owner.install({j:data[j]}))
        measure("rejoin_"+str(j),lambda:owner.full([j]))
        require(owner.model==full,"rejoin result")
        if method=="eager":
            measure("prepare_"+str(j),owner.anticipate)
    measure("clear",owner.clear)
    measure("audit",pool.audit)
    return dict(wire=sizes,storage=storage,withdrawals=7,rejoined=7,models_match=True),cost


def run(reverse=False):
    programs = {name:sha(HERE/name) for name in PROGRAMS}
    lock,_,bundle,_,groups,_ = old.setup()
    require(old.serialize(lock).encode()==previous.LOCK.read_bytes() and
            sha(previous.LOCK)==previous.SEALED,"pinned ridge")
    rows = groups["train"]
    template = bundle["candidate"]
    shards = {i:[] for i in IDS}
    for row in rows:
        shards[w.owner(row["file"])].append(row)
    data = {j:raw.encode(w.group(v)) for j,v in shards.items()}
    require(sum(map(len,data.values()))==412024 and all(shards.values()),"source allocation")
    cost = {}
    start = clock()
    full = reference(rows,template["base"])
    cost["central_full_with_checks"] = elapsed(start)
    require(full[0]==canonical(template),"original full")
    scatter_pin = json.loads((HERE/"public_fit_scatter_lock.json").read_bytes())
    from evaluation_bundle import artifact_id
    require(artifact_id(json.loads(full[1]))==scatter_pin["candidate"],"scatter artifact")
    subsets = {}
    for j in IDS:
        start = clock()
        subsets[j] = reference([r for r in rows if w.owner(r["file"])!=j],template["base"])
        cost["central_exit_with_checks_"+str(j)] = elapsed(start)
    checks = {}
    start = clock()
    with running() as pool:
        cost["spawn"] = elapsed(start)
        for method in (reversed(METHODS) if reverse else METHODS):
            checks[method],cost[method] = experiment(pool,method,template,data,full,subsets)
        pool.reset()
        start = clock()
    cost["stop"] = elapsed(start)
    require(pool.current["written"]==5*w.CELLS,"shutdown bytes")
    original = checks["separate"]["wire"]["full"]["per_command"]
    require(original["G"]==1593640 and original["R0"]==225835,"legacy first round")
    cost["reverse_order"] = reverse
    return dict(plan=PLAN,programs=programs,methods=checks,rows=len(rows),files=189,workers=w.CELLS,
                original_full_bytes=list(map(len,full)),stop_bytes=pool.current["written"],
                active_source_cleanup=True,live=False,new_files=0),cost


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--times",required=True,type=Path)
    parser.add_argument("--reverse",action="store_true")
    args = parser.parse_args()
    report,stats = run(args.reverse)
    with args.times.open("x") as out:
        out.write(old.serialize(stats))
    print(old.serialize(report),end="")
