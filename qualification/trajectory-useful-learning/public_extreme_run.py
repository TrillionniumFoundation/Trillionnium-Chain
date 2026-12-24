"""Recover strict support without consulting an older support count, gap or path probability."""
import argparse
from collections import Counter
from contextlib import ExitStack
from fractions import Fraction as F
import json
from math import lcm
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import public_budget_exact as oracle
import public_budget_full as scalar
from public_budget_tail import hits
import public_conditional as conditional
import public_extreme as game
import public_extreme_native as replay
from public_extreme_native import bench, check, cpu
import public_group_native as native

HERE = Path(__file__).resolve().parent
HISTORY = "8c21a366faf8b2f42ab8aaeab380ea0375ca8594b576883b03d59dd8a3e20dc2"
DEPENDENCIES = {
    "public_budget_native.py": "87d11856ee281ff5b77911b6893b6a6a35932eccdc300d4385c964a0d22ff2b4",
    "public_budget_exact.py": "1499fddffaf2dcb8309e356579386e4fd987a2fdf1391d5734553871ed2c973d",
    "public_budget_tail.py": "5514475dcd2bc50cd4eccc4ae212cbe21164ce05b4d42243b399f23cd6d2a0b0",
    "public_conditional.py": "61df835a0a68f38488720af1e07523b3cc0abe465d7da75c56a670946da18dab",
    "public_extreme_protocol.md": game.PROTOCOL,
    "public_extreme_score.rs": replay.RUST,
}


def pins():
    check(all(cpu.digest(HERE/n) == h for n,h in DEPENDENCIES.items()), "drift")
    names = ("public_extreme.py","public_extreme_native.py","public_extreme_run.py","public_budget_full.py")
    return {**DEPENDENCIES,**{f:cpu.digest(HERE/f) for f in names}}


def elapsed(start,pipes):
    delta = pipes.now()-start
    return dict(cpu_ns=delta.cpu_ns,analyst_ns=delta.analyst_ns,
                children_us=delta.children_us,wall_ns=delta.wall_ns)


def quantify(m,states,unit):
    pairs,H = game.identify(*states)
    prob = hits(2*m,{i | j<<m for i,j in pairs})
    intervals = conditional.sparse(m,pairs,[s.lower for s in states],len(pairs),H,prob)[m:]
    check(all(lo == hi for lo,hi in intervals), "uncertified")
    values = tuple(lo for lo,hi in intervals)
    summary = conditional.certification(intervals,unit)
    summary.update(positive=sum(v>0 for v in values),negative=sum(v<0 for v in values),
                   mean_absolute_retail_ppm=round(float(sum(map(abs,values))/(m*unit))*1e6,6),
                   rare_coalitions=len(pairs),maximum_positive_gap_ppm=round(H*1e6/unit,6),
                   unit_hit_probability=float(prob),hit_fraction=str(prob))
    return pairs,values,summary


def compare(m,states,screened,pairs,values,unit):
    x,y = (s.lower for s in states)
    for s,t in zip(states,screened,strict=True):
        check(all(a == b and u <= a <= v for a,b,u,v in zip(
            s.lower,s.upper,t.lower,t.upper,strict=True)), "suffix coverage")
    full = oracle.minimum(x,y)
    check(tuple(full[m:]) == values,"Shapley disagreement")
    expected = scalar.limiting_domains(x,y,unit)
    check(expected["retail"] == len(pairs) and all(x[i] > y[j] for i,j in pairs),"support mismatch")
    return expected


def previous(limits,summaries):
    # Only after both local measurements. No earlier 24-owner aggregate is needed for either.
    prior = native.observed.prior._sealed("public_budget_results.json",HISTORY)
    check(prior["supplementary_explicit_audit"]["limiting_domains"] == limits,
          "historical gap disagreement")
    for summary,old in zip(summaries,prior["supplementary_sparse_paths"],strict=True):
        check(summary["rare_coalitions"] == old["rare_coalitions"]
              and summary["unit_hit_probability"] == old["independent"]["unit_hit_probability"]
              and summary["strict_signs"] == old["nonzero_retail_signs"]
              and summary["mean_absolute_retail_ppm"] == old["mean_absolute_retail_ppm"],
              "historical rare signals disagree")
    return dict(source=HISTORY,all_checked_aggregates_equal=True)


def measure(exe,pipes,weights,panels,controls,screen):
    import numpy as np
    start = pipes.now()
    work = Counter()
    detail,outputs,spots = {},[],[]
    with ExitStack() as stack:
        readers = []
        for d,t in enumerate(panels):
            spots.append(None if screen else [
                {i:np.empty(len(t["bounds"]),dtype=np.uint8) for i in bench.SPOTS} for _ in range(2)])
            reader = replay.stream(exe,d,weights[d],t,work,spots[d])
            readers.append(stack.enter_context(reader))
        for j,role in enumerate(bench.ROLES):
            def block(d,ids,lo,hi):
                return readers[d](j,ids,lo,hi)
            result = game.scan(bench.SIZE,[t["bounds"] for t in panels],controls,block,screen)
            detail[role] = {
                d:dict(rows=p.rows,full_masks=p.offsets.count(p.width),untouched=p.offsets.count(0),
                       min_features=min(p.offsets),max_features=max(p.offsets),unique_inputs=p.width)
                for d,p in zip(bench.DOMAINS,result,strict=True)}
            outputs.append(result)
    check(work["scored"] == sum(p.rows for result in outputs for p in result)
          and work["scored"]+4 == work["stdout_bytes"], "score accounting")
    costs = dict(**elapsed(start,pipes),**work,coverage=detail,
                 pipe_bytes=work["stdin_bytes"]+work["stdout_bytes"])
    return outputs,costs,spots


def run(source,archive,binaries,shadow,folder):
    bindings = pins()
    check(all(os.environ.get(k) == "1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")),
          "single-threaded numerical libraries required")
    prior = bench.validate()
    contexts,pipes,work = native.prepare(source,archive,binaries,shadow)
    import moments
    import numpy as np
    from attribution import study
    from threadpoolctl import threadpool_info

    libraries = [item for item in threadpool_info() if item["user_api"] == "blas"]
    check(libraries and all(item["num_threads"] == 1 for item in libraries), "BLAS threading")
    check(tuple(c[0].domain for c in contexts) == bench.DOMAINS and study.MODELS == bench.ROLES,
          "changed scope")
    host = dict(python=platform.python_version(),numpy=np.__version__,
                blas=[{k:x[k] for k in ("internal_api","version","num_threads")} for x in libraries])
    start = pipes.now()
    exe = folder/"extreme"
    rust = replay.compile_local(exe)
    work["compile"] = dict(**rust,**elapsed(start,pipes))
    start = pipes.now()
    catalog = bench.fixed.Catalogue([(c[0].domain,c[1],c[2]) for c in contexts],
                                    [game.PROTOCOL,prior["version_locks"],prior["panel"],work["binary"]])
    keys = bench.RegionalKeys(catalog)
    check(all(keys.physical(s) == i % bench.SIZE for c in contexts for i,s in enumerate(c[1])),
          "owner mismatch")
    evidence = replay.inventory(catalog)
    consumer = native.shadow(contexts,source,shadow)
    work["original_consumer_and_inventory"] = dict(**consumer,**elapsed(start,pipes))
    unit = lcm(20,*(len(c[-1])*len(g) for c in contexts for g in c[-1]))
    start = pipes.now()
    with patch.object(moments,"native",pipes):
        models = [native.Regional(c,keys) for c in contexts]
    work["shards"] = native.measurement(pipes.now()-start)
    check(work["shards"]["stat_rows"] == 7725 and work["shards"]["stat_calls"] == 52,
          "incomplete partitions")
    start = pipes.now()
    controls = [bench.ticks(max(m.fixed["reference"],m.fixed["parent"])+f,unit)
                for m,f in zip(models,study.FLOORS,strict=True)]
    panels = replay.design(models,unit)
    work["histograms"] = dict(**elapsed(start,pipes),steps=sum(len(t["lookup"]) for t in panels),
                              conflict_bins=[int(((t["hist"]>0).sum(axis=1)>1).sum()) for t in panels])
    start = pipes.now()
    weights = [replay.fit_masks(m,c) for m,c in zip(models,replay.CLASSES,strict=True)]
    work["shared_fit"] = dict(**elapsed(start,pipes),regional_masks=2*bench.COUNT,
                              heads=6*bench.COUNT,coefficient_bytes=sum(w.nbytes for w in weights))
    print("fits completed",file=sys.stderr)
    screened,work["screen"],_ = measure(exe,pipes,weights,panels,controls,True)
    start = pipes.now()
    grouped = [quantify(bench.SIZE,s,unit) for s in screened]
    work["screen_support_and_shares"] = elapsed(start,pipes)
    print("screen and attribution completed",file=sys.stderr)
    complete,work["full"],spots = measure(exe,pipes,weights,panels,controls,False)
    start = pipes.now()
    limits = [compare(bench.SIZE,states,partial,group[0],group[1],unit)
              for states,partial,group in zip(complete,screened,grouped,strict=True)]
    work["full_ordinal_check"] = elapsed(start,pipes)
    start = pipes.now()
    samples = Counter()
    with patch.object(moments,"native",pipes):
        for d,m in enumerate(models):
            samples += replay.direct(m,weights[d],spots[d],[r[d].lower for r in complete],
                                     unit,controls[d],panels[d]["lookup"])
    work["legacy_spots"] = dict(**samples,**native.measurement(pipes.now()-start))
    check(work["legacy_spots"]["replay_calls"] == len(bench.SPOTS)*6 == samples["direct_heads"]
          and samples["legacy_rows"]*bench.COUNT == work["full"]["scored"]*len(bench.SPOTS),
          "legacy audit coverage")
    summaries = [g[2] for g in grouped]
    validation = previous(limits,summaries)
    check(pins() == bindings and prior == bench.validate() and rust["executable"] == cpu.digest(exe)
          and native.validate(source,binaries,shadow) == work["binary"],"source drift")
    return dict(schema="public-extreme-v1",plan=game.PLAN,sources=bindings,host=host,work=work,
                audit=validation,inventory=evidence,full_limits=limits,
                screen_result=dict(zip(bench.ROLES,summaries,strict=True)),
                previous_decision="Aborted",historical_exclusions=423,new_independent_groups=0,
                real_beneficiary=None,admission=False,credit=False,reward=False,consensus=False,
                production=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source","archive","binaries","shadow"):
        parser.add_argument(name,type=Path)
    with TemporaryDirectory() as temp:
        report = run(**vars(parser.parse_args()),folder=Path(temp))
    print(json.dumps(report,indent=2,sort_keys=True))
