"""Separately pinned calibration profile. Does not authorize a new binary for any prior experiment."""
from fractions import Fraction as F
from math import lcm
from pathlib import Path
import sys
from unittest.mock import patch

import public_group as prior
import public_group_inbox as fixed
import public_group_native as native
from public_group import check


HERE = Path(__file__).resolve().parent
COMMIT = "47d90f13cd20ab550f562520232079d286c26674"
NOTE = "b4c8f7b1d40f63265002edcbcb6e063f86c8a39e3f5a707b26a026d5b1f24d78"
LOCK = "0737340352b28543570cdc1411dbc7023d25c6824f6fe9194c261ce2979c045b"
BIN = {
    "head_contract_merge": "7ecb7a4eb84e44182722dd55e96ae7573633332fba8d137cad21fa7cdeeb7751",
    "replay": "0f35a35978e22989b732232837c81922dd656b77a7d788d2c6b8978661b0cd67",
    "shadow": "2bdccd922653c519766e88045d6cdc2997d9f3a583bd86aaaa0796a50f68787a",
}


def verify(source, build, exe, lock):
    check(native.cpu.digest(HERE/"public_budget_rebuild.md") == NOTE and native.cpu.digest(lock) == LOCK,
          "wrong rebuild plan or lock")
    check(native.cpu.digest(HERE/"public_group_protocol.md") == prior.PROTOCOL, "wrong original plan")
    check(all(native.cpu.digest(source/k) == v for k,v in native.cpu.SOURCES.items()), "source mismatch")
    old = native.observed.prior._sealed("public_shadow_results.json",native.PROFILE)
    check(all(native.cpu.digest(HERE/k) == v for k,v in old["sources"].items()), "consumer source drift")
    check(native.cpu.digest(exe) == old["executable"] == BIN["shadow"]
          and all(native.cpu.digest(build/k) == BIN[k] != old["native_bins"][k] for k in native.cpu.BINS),
          "wrong binary for rebuilt profile")
    return dict(BIN)


def prepare(source, archive, build, exe, lock):
    binary = verify(source,build,exe,lock)
    sys.path.insert(0,str(source.resolve()))
    import moments
    from attribution import study

    check(study.HERE.parent == source.resolve(), "wrong research package")
    meters = native.cpu.Pipes(moments.encoded)
    start = meters.now()
    native.observed.review(source,native.observed.Scope())
    with patch.object(moments,"native",meters):
        contexts = study.prepare(archive,build)
    return contexts,meters,dict(prepare=native.measurement(meters.now()-start),binary=binary)


def packed(score, unit):
    check(type(score) is F and (score*unit).denominator == 1, "non-integral ticks")
    return int(score*unit)


def calibrate(contexts, catalog, meter, source, shadow, old, unit):
    """Rerun the previous physical order. The larger experiment uses a different mask layout."""
    import moments
    from attribution import study

    check(unit == lcm(20, *(len(c[-1])*len(i) for c in contexts for i in c[-1])), "wrong tick scale")
    start = meter.now()
    consumer = native.shadow(contexts,source,shadow)
    old_consumer = old["local_measurements"]["consumer"]
    check(all(old_consumer[k] == v for k,v in consumer.items()), "old readback changed")
    consumer.update(cpu_ns=(meter.now()-start).cpu_ns)
    tables = {role:{name:{} for name in ("joint_margin","airline","retail")} for role in study.MODELS}
    packed_values = {}
    start = meter.now()
    with patch.object(moments,"native",meter):
        models = [native.Regional(c,catalog) for c in contexts]
        controls = [max(m.fixed["reference"],m.fixed["parent"])+f
                    for m,f in zip(models,study.FLOORS,strict=True)]
        for i,mask in enumerate(prior.design(),1):
            scores = [m.value(mask) for m in models]
            packed_values[str(mask)] = [[packed(row[k],unit) for k in study.MODELS] for row in scores]
            for role in study.MODELS:
                a,b = (row[role] for row in scores)
                tables[role]["airline"][mask] = a
                tables[role]["retail"][mask] = b
                tables[role]["joint_margin"][mask] = min(a-controls[0],b-controls[1])
            if i % 64 == 0:
                print("rebuild calibration",i,"of 448",file=sys.stderr,flush=True)
    computed = {role:{k:prior.compare(v) for k,v in group.items()} for role,group in tables.items()}
    measured = native.measurement(meter.now()-start)
    check(computed == old["models"] and len(packed_values) == 448, "old summary changed")
    check(measured["replay_calls"] == 2688 and measured["stat_rows"] == 7725, "partial calibration")
    return dict(values=packed_values, audit=dict(plan=COMMIT, note=NOTE, lock=LOCK,
                native=measured,shadow=consumer,aggregate_games_checked=132,direct_heads_checked=2688,
                previous_individual_values_available=False, matched_all_old_aggregates=True))


def validate_mapping(values, tables):
    check(len(values) == 448, "missing calibration")
    for mask in prior.design():
        m = sum(1 << (i//2+6*(i%2)) for i in range(12) if mask >> i & 1)
        check(values[str(mask)] == [table[m] for table in tables], "regional projection differs")
    return 448*2*2


def run(source,archive,build,exe,lock,temp):
    import public_budget_native as bench

    check(not temp.exists() and temp.parent.stat().st_mode & 0o077 == 0, "private calibration path")
    implementation = native.cpu.digest(Path(__file__))
    old = bench.validate()
    contexts,meter,work = prepare(source,archive,build,exe,lock)
    catalog = fixed.Catalogue([(c[0].domain,c[1],c[2]) for c in contexts],
                              [NOTE,old["version_locks"],old["panel"],work["binary"]])
    unit = lcm(20, *(len(c[-1])*len(i) for c in contexts for i in c[-1]))
    result = calibrate(contexts,catalog,meter,source,exe,old,unit)
    check(verify(source,build,exe,lock) == work["binary"] and old == bench.validate()
          and implementation == native.cpu.digest(Path(__file__)), "changed rebuild")
    result["audit"].update(implementation=implementation,**work)
    bench.store_private(temp,result)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source","archive","build","exe","lock","temp"):
        parser.add_argument(name,type=Path)
    run(**vars(parser.parse_args()))
