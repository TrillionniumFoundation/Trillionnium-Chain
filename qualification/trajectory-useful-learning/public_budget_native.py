"""Build a private, temporary exact table of 2 x 4096 regional games. No individual reports."""
import argparse
from dataclasses import asdict
from fractions import Fraction as F
import json
from math import lcm
import os
from pathlib import Path
import platform
import sys
from tempfile import NamedTemporaryFile
from unittest.mock import patch

import public_group as previous
import public_group_inbox as fixed
import public_group_native as native
from public_group import check
import public_transfer_data as exposure


HERE = Path(__file__).resolve().parent
PLAN = "aba3d8135a938e958c6758690687908cd8c80813"
PROTOCOL = "e2be3a42a43402d5a7a5dcbe6a6ca33180d32f2cb2e947e729757f78bcacd3d3"
PRIOR = "b659e745d79ce0f96761e1150b54ef671cd5194abfb69293322a3e0500581267"
SIZE = 12
COUNT = 1 << SIZE
SPOTS = (0, 1, 2, 3, 2047, 4094, 4095)
ROLES = ("reference", "candidate")
DOMAINS = ("airline", "retail")


def validate():
    check(native.cpu.digest(HERE/"public_budget_protocol.md") == PROTOCOL, "experiment plan")
    prior = native.observed.prior._sealed("public_group_results.json", PRIOR)
    check(all(native.cpu.digest(HERE/k) == v for k, v in prior["source_pins"].items()), "implementation drift")
    denied = exposure.inventory()
    check(len(denied) == prior["history_excluded"] == 423
          and native.observed.history.frozen_prior() <= denied, "prior exclusions")
    check(previous.FULL == COUNT-1, "wrong number of physical groups")
    return prior


class RegionalKeys:
    """The previous two-part position p corresponds to index p//2 + 6*(p%2) in this domain."""
    def __init__(self, catalogue):
        self.catalogue = catalogue

    def physical(self, source):
        p = self.catalogue.physical(source)
        return p//2 + 6*(p%2)


def value(model, mask):
    from attribution import study, retrain as fit

    if mask in SPOTS:
        # Same three calls, with independent checks from the retained raw design.
        return model.value(mask)
    omitted = {h: sum(p[h] for i, p in enumerate(model.parts[:-1]) if not mask >> i & 1)
               for h in fit.HEADS[1:]}
    output, _ = native.cpu.deletion(model.context, None, omitted, model.plan)
    return {k: study.accuracy(output[k], *model.context[-2:]) for k in ROLES}


def ticks(x, unit):
    scale = x*unit
    check(type(scale) is F and scale.denominator == 1, "inexact task weighting")
    return int(scale)


def store_private(path, contents):
    """Single trusted process. Publish a fully written snapshot or leave the old one intact."""
    with NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as stream:
        json.dump(dict(record=contents,checksum=fixed.digest(contents)),stream,
                  sort_keys=True,separators=(",",":"))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name,path)
    directory = os.open(path.parent,os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def restore(path, binding):
    if not path.exists():
        return [],[],native.cost.Meter()
    check(path.is_file() and not path.is_symlink() and path.stat().st_mode & 0o077 == 0
          and path.stat().st_size < 8*1024*1024, "non-private checkpoint")
    saved = json.loads(path.read_bytes())
    record = saved["record"]
    check(saved["checksum"] == fixed.digest(record) and record["binding"] == binding, "changed checkpoint")
    rows, costs = record["rows"], record["costs"]
    elapsed = native.cost.Meter(**record["meter"])
    check(len(rows) == len(costs) and 0 < len(rows) <= COUNT and not len(rows)%128
          and elapsed.replay_calls == 3*len(rows) and sum(costs) <= elapsed.cpu_ns
          and all(type(x) is int and x > 0 for x in costs), "checkpoint prefix")
    return rows,costs,elapsed


def build(source, archive, binaries, shadow, temp):
    check(not temp.exists() and temp.parent.stat().st_mode & 0o077 == 0,
          "use a fresh file under a private temporary directory")
    check(all(os.environ.get(k) == "1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")),
          "set single-threaded numerical libraries")
    prediction_source = native.cpu.digest(Path(__file__))
    prior = validate()
    contexts, meter, work = native.prepare(source, archive, binaries, shadow)
    import moments
    import numpy
    from attribution import study
    from threadpoolctl import threadpool_info

    libraries = [item for item in threadpool_info() if item["user_api"] == "blas"]
    check(libraries and all(item["num_threads"] == 1 for item in libraries), "BLAS threading")
    check(tuple(c[0].domain for c in contexts) == DOMAINS and study.MODELS == ROLES, "domain order")
    start = meter.now()
    catalog = fixed.Catalogue([(c[0].domain,c[1],c[2]) for c in contexts],
                              [PROTOCOL, prior["version_locks"], prior["panel"], work["binary"]])
    keys = RegionalKeys(catalog)
    check(all(keys.physical(s) == i % SIZE for c in contexts for i,s in enumerate(c[1])), "owner mismatch")
    consumer = native.shadow(contexts, source, shadow)
    elapsed = meter.now()-start
    consumer.update(cpu_ns=elapsed.cpu_ns, wall_ns=elapsed.wall_ns)
    work["consumer_and_inventory"] = consumer
    # One accuracy tick is a rational multiple of every fixed per-step weight and of the floor.
    unit = lcm(20, *(len(c[-1])*len(i) for c in contexts for i in c[-1]))
    tables, controls, charges = [], [], []
    with patch.object(moments, "native", meter):
        start = meter.now()
        models = [native.Regional(c, keys) for c in contexts]
        check(all(len(m.parts) == 1+SIZE for m in models), "wrong cache size")
        work["shards"] = native.measurement(meter.now()-start)
        check(work["shards"]["stat_rows"] == 7725, "incomplete inventory")
        for name, model, floor in zip(DOMAINS, models, study.FLOORS, strict=True):
            controls.append(ticks(max(model.fixed["reference"], model.fixed["parent"])+floor, unit))
            checkpoint = temp.with_name(temp.name+"."+name)
            binding = fixed.digest([catalog.scope.version,name,unit,controls,prediction_source,
                                    platform.python_version(),numpy.__version__])
            table,costs,prior_cost = restore(checkpoint,binding)
            resumed = len(table)
            begin = meter.now()
            for mask in range(resumed,COUNT):
                start = meter.now()
                score = value(model, mask)
                row = [ticks(score[k], unit) for k in ROLES]
                delta = meter.now()-start
                check(delta.replay_calls == 3 and delta.cpu_ns > 0, "missing replay or measurement")
                table.append(row)
                costs.append(delta.cpu_ns)
                if (mask+1) % 128 == 0:
                    store_private(checkpoint,dict(binding=binding,rows=table,costs=costs,
                                                  meter=asdict(prior_cost+(meter.now()-begin))))
                if (mask+1) % 512 == 0:
                    print(name, mask+1, "of", COUNT, file=sys.stderr, flush=True)
            work[name] = native.measurement(prior_cost+(meter.now()-begin))
            work[name]["resumed_masks"] = resumed
            check(work[name]["replay_calls"] == 3*COUNT and sum(costs) <= work[name]["cpu_ns"],
                  "inconsistent accounting")
            tables.append(table)
            charges.append(costs)
    check(native.validate(source, binaries, shadow) == work["binary"] and prior == validate()
          and native.cpu.digest(Path(__file__)) == prediction_source, "source drift")
    host = dict(python=platform.python_version(), numpy=numpy.__version__,
                blas=[{k:x[k] for k in ("internal_api","version","num_threads")} for x in libraries])
    report = dict(schema="private-budget-workspace-v1", plan=PLAN, implementation=prediction_source,
                  controls=controls, unit=unit, tables=tables, charges=charges, work=work, host=host)
    store_private(temp,report)
    for name in DOMAINS:
        temp.with_name(temp.name+"."+name).unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "binaries", "shadow", "temp"):
        parser.add_argument(name, type=Path)
    build(**vars(parser.parse_args()))
