"""Measure exact file reductions and check each subtraction against independent fresh training."""
import argparse
from math import lcm
from pathlib import Path
from time import process_time_ns,monotonic_ns

import numpy as np

import public_fit_withdraw as w
from public_fit_withdraw_cells import running
from public_native_fit import require,canonical,HERE
from public_native_fit_run import sha
import public_fit_quality as q
import public_fit_quality_run as previous
import public_fit_quality_seal as baseline


def clock():
    return process_time_ns(),monotonic_ns()


def elapsed(before,workers=0):
    end = clock()
    return dict(parent_cpu_ns=end[0]-before[0],worker_compute_ns=workers,wall_ns=end[1]-before[1])


def difference(model,stale,rows):
    require(model["deltas"]==stale["deltas"],"expert mismatch")
    diff = np.array(model["router"])-stale["router"]
    x = np.array([r["x"] for r in rows],dtype=np.int64)
    experts = np.array(model["deltas"])+model["base"]
    def outcomes(candidate):
        selected = (x@np.array(candidate["router"]).T).argmax(1)
        predicted = np.einsum("ij,ikj->ik",x,experts[selected]).argmax(1)
        return selected,predicted
    a,b = outcomes(model)
    c,d = outcomes(stale)
    return dict(coordinates=int(np.count_nonzero(diff)),linf=int(np.abs(diff).max()),
                routes=int((a!=c).sum()),predictions=int((b!=d).sum()))


def study(train,base,cells):
    start = clock()
    shards = [[r for r in train if w.owner(r["file"])==i] for i in range(w.CELLS)]
    lengths = [len(x) for x in shards]
    sizes = [len(set(r["file"] for r in x)) for x in shards]
    require(sum(sizes)==189 and sum(lengths)==1601 and min(lengths)>0,"training split")
    require(lcm(*(w.L//d for _,d,_,_ in w.group(train)))==w.L,"denominator")
    receipt,boot_cpu = cells.boot(shards)
    records = dict(bootstrap=elapsed(start,boot_cpu))
    start = clock()
    parts,receipt["first"],cpu = cells.moments()
    ids = list(range(w.CELLS))
    every = w.checked_sum(list(parts.values()))
    fold,experts = w.heads(every)
    rhs,receipt["second"],t = cells.update(ids,fold)
    linear = w.checked_sum(list(rhs.values()))
    model = w.combine(every,linear,experts,base)
    records["fit"] = elapsed(start,cpu+t)
    require(canonical(model)==canonical(base),"distributed bytes")
    receipt["uncompressed"] = dict(moments=w.CELLS*w.F*w.WIDTH*16,
                                   heads=w.CELLS*fold.size*2,route=w.CELLS*w.N*3*16)
    exits,times = [],[]
    for j in ids:
        start = clock()
        left = [i for i in ids if i!=j]
        minus = every-parts[j]
        require(np.array_equal(minus,w.checked_sum([parts[i] for i in left])),"subtraction")
        other,heads = w.heads(minus)
        updated,traffic,cost = cells.update(left,other)
        repaired = w.combine(minus,w.checked_sum(list(updated.values())),heads,base)
        took = elapsed(start,cost)
        stale = w.combine(minus,linear-rhs[j],heads,base)
        subset = [r for r in train if w.owner(r["file"])!=j]
        start = clock()
        fresh,_,_ = q.fit(subset,base["base"])
        ref = elapsed(start)
        require(canonical(repaired)==canonical(fresh),"retrieval differs from fresh training")
        restored = minus+parts[j]
        need,full = w.heads(restored)
        require(np.array_equal(need,fold) and np.array_equal(full,experts),"rejoined experts")
        again,count,rejoin = cells.update(ids,need)
        restored_model = w.combine(restored,w.checked_sum(list(again.values())),full,base)
        require(canonical(restored_model)==canonical(model),"reinstatement")
        exits.append(dict(cell=j,remaining=len(subset),remaining_files=189-sizes[j],
                          fresh_equal=True,rejoined=True,bytes_model=len(canonical(repaired)),
                          removal=traffic,reinstatement=count,fold_changes=int((other!=fold).sum()),
                          refreshed_cells=sum(int(not np.array_equal(rhs[i],updated[i])) for i in left),
                          stale=difference(repaired,stale,subset)))
        times.append(dict(withdrawal=took,baseline=ref,rejoin_workers_ns=rejoin))
    records["exits"] = times
    report = dict(denominator=w.L,files=sizes,rows=lengths,receipt=receipt,exits=exits,
                  full_equal=True,full_bytes=len(canonical(model)),stop_bytes=5*w.CELLS,
                  prior=previous.SEALED,new_files=0,live=False,payment=False,
                  sources={name:sha(HERE/name) for name in ("public_fit_withdraw_protocol.md",
                           "public_fit_withdraw.py","public_fit_withdraw_cells.py",
                           "public_fit_withdraw_run.py","test_public_fit_withdraw.py")})
    return report,records


def run():
    lock,_,frozen,_,groups,old = baseline.setup()
    require(baseline.serialize(lock).encode()==previous.LOCK.read_bytes() and
            sha(previous.LOCK)==previous.SEALED,"pinned fit")
    start = clock()
    with running() as cells:
        report,timing = study(groups["train"],frozen["candidate"],cells)
    workers = timing["bootstrap"]["worker_compute_ns"]+timing["fit"]["worker_compute_ns"]
    workers += sum(t["withdrawal"]["worker_compute_ns"]+t["rejoin_workers_ns"] for t in timing["exits"])
    timing.update(total=elapsed(start,workers),original=old)
    return report,timing


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--times",type=Path,required=True)
    a = p.parse_args()
    report,timing = run()
    with a.times.open("x") as out:
        out.write(baseline.serialize(timing))
    print(baseline.serialize(report),end="")
