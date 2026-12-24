"""Read-only conditional sampling. Generate a fresh, partial, local-only table from the archive."""
import argparse
from dataclasses import asdict
from math import lcm
import os
from pathlib import Path
import sys
from unittest.mock import patch

import public_budget_native as bench
import public_budget_sample as sampler
import public_group_native as native
from public_group import check


HERE = Path(__file__).resolve().parent
PLAN = "2455e9a1c7628d28622b481e9ec4adfd78e5b662"
PROTOCOL = "6ad6462a4b4f7baadc8d4d3bf5e29131809f2d63382d4bc94d4604cbed026563"
PRIOR = "8c21a366faf8b2f42ab8aaeab380ea0375ca8594b576883b03d59dd8a3e20dc2"


def validate():
    bench.validate()
    check(native.cpu.digest(HERE/"public_conditional_protocol.md") == PROTOCOL, "conditional protocol")
    old = native.observed.prior._sealed("public_budget_results.json", PRIOR)
    check(all(native.cpu.digest(HERE/k) == v for k,v in old["source_pins"].items()), "prior implementation")
    return old


def plan():
    sequence, lengths = {}, []
    for order in sampler.orders(24,0):
        masks = [0,0]
        for d in (0,1):
            sequence[(d,0)] = None
        for i in order:
            d,j = divmod(i,12)
            masks[d] |= 1<<j
            sequence[(d,masks[d])] = None
        lengths.append(len(sequence))
    first = tuple(sequence)
    coarse = tuple((d,65*m) for m in range(64) for d in range(2))
    check(lengths[4:6] == [113,132] and len(first) == 1847 and len(set(first)&set(coarse)) == 45,
          "query plan drift")
    return first,coarse,lengths


def evaluate(models, keys, meter, unit, checkpoint, binding):
    rows, prices, elapsed = bench.restore(checkpoint,binding)
    initial = len(rows)
    check(initial <= len(keys), "invalid checkpoint size")
    for index in range(initial,len(keys)):
        d,mask = keys[index]
        before = meter.now()
        score = bench.value(models[d],mask)
        rows.append([bench.ticks(score[k],unit) for k in bench.ROLES])
        delta = meter.now()-before
        check(delta.replay_calls == 3 and delta.cpu_ns > 0, "incomplete regional replay")
        prices.append(delta.cpu_ns)
        elapsed += delta
        if (index+1) % 128 == 0:
            bench.store_private(checkpoint,dict(binding=binding,rows=rows,costs=prices,meter=asdict(elapsed)))
        if (index+1) % 256 == 0 or index+1 == len(keys):
            print(index+1,"of",len(keys),file=sys.stderr,flush=True)
    check(elapsed.cpu_ns == sum(prices) and elapsed.replay_calls == 3*len(keys), "bad cost")
    return rows,prices,dict(**native.measurement(elapsed),resumed=initial,evaluations=len(keys))


def build(source,archive,build,shadow,temp):
    check(not temp.exists() and temp.parent.stat().st_mode & 0o077 == 0, "private work directory")
    check(all(os.environ.get(k)=="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")),
          "single thread required")
    old = validate()
    implementation = native.cpu.digest(Path(__file__))
    long,short,lengths = plan()
    check(len(long) == old["estimates"]["24"]["independent"]["fixed"]["128"]["first"]["evaluations"],
          "historical queries")
    contexts,meter,work = native.prepare(source,archive,build,shadow)
    import moments
    import numpy
    from threadpoolctl import threadpool_info
    from attribution import study

    libs = [x for x in threadpool_info() if x["user_api"]=="blas"]
    check(libs and all(x["num_threads"] == 1 for x in libs), "BLAS threading")
    check(tuple(c[0].domain for c in contexts) == bench.DOMAINS and study.MODELS == bench.ROLES,
          "role order")
    catalog = bench.fixed.Catalogue([(c[0].domain,c[1],c[2]) for c in contexts],
                                    [PROTOCOL,old["version_locks"],work["binary"]])
    keys = bench.RegionalKeys(catalog)
    check(all(keys.physical(s) == i%12 for c in contexts for i,s in enumerate(c[1])), "mapping")
    unit = lcm(1000,*(len(c[-1])*len(g) for c in contexts for g in c[-1]))
    start = meter.now()
    work["consumer"] = native.shadow(contexts,source,shadow)
    work["consumer"]["cpu_ns"] = (meter.now()-start).cpu_ns
    tables = {}
    with patch.object(moments,"native",meter):
        start = meter.now()
        models = [native.Regional(c,keys) for c in contexts]
        work["shards"] = native.measurement(meter.now()-start)
        controls = [bench.ticks(max(m.fixed["reference"],m.fixed["parent"])+floor,unit)
                    for m,floor in zip(models,study.FLOORS,strict=True)]
        for name,sequence in (("twelve",short),("twenty_four",long)):
            checkpoint = temp.with_name(temp.name+"."+name)
            binding = bench.fixed.digest([catalog.scope.version,implementation,name,unit,controls,
                                          numpy.__version__,sys.version_info[:3],sequence])
            values,prices,work[name] = evaluate(models,sequence,meter,unit,checkpoint,binding)
            tables[name] = values
            if name == "twenty_four":
                work["strict_prefix"] = dict(paths=5,evaluations=lengths[4],cpu_ns=sum(prices[:lengths[4]]))
    lookup = dict(zip(long,tables["twenty_four"],strict=True))
    check(all(k not in lookup or lookup[k] == row for k,row in zip(short,tables["twelve"],strict=True)),
          "cross-table score disagreement")
    check(native.validate(source,build,shadow) == work["binary"] and old == validate()
          and native.cpu.digest(Path(__file__)) == implementation, "changed input")
    bench.store_private(temp,dict(plan=PLAN,implementation=implementation,unit=unit,tables=tables,
                                 controls=controls,work=work))
    for name in tables:
        temp.with_name(temp.name+"."+name).unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source","archive","build","shadow","temp"):
        parser.add_argument(name,type=Path)
    build(**vars(parser.parse_args()))
