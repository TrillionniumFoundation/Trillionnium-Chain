"""Private in-memory controller for a single claim-free, frozen historical run."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

import public_budget_native as bench
import public_extreme as game
from public_group import check
from public_group_native import cpu, inbox

HERE = Path(__file__).resolve().parent
RUST = "2b207e3f1bb48b910200ecc201bda1abae8392cc453ee6b6a2e4e8625c680c08"
CLASSES = (15,16)


def compile_local(path):
    file = HERE/"public_extreme_score.rs"
    check(cpu.digest(file) == RUST and not path.exists(), "scorer source")
    version = subprocess.check_output(["rustc","--version"],text=True).strip()
    subprocess.run(["rustc","--edition","2021","-Dwarnings","-O",str(file),"-o",str(path)],
                   check=True,timeout=120)
    return dict(toolchain=version,executable=cpu.digest(path))


def rejected(action):
    try:
        action()
    except ValueError:
        return True
    return False


def inventory(catalogue):
    """Exercise the pinned historical packet identity check and the new local grouping."""
    packets = catalogue.packets
    check(len(packets) == 109 and catalogue.validate(packets) == catalogue.scope.full, "roster")
    first,second = [p for p in packets if p.rows][:2]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"progress"
        inbox.initialize(path,catalogue.scope)
        add = lambda *items: inbox.accept(path,catalogue,items)
        ready = lambda: inbox.ready(path,catalogue.scope)
        check(rejected(lambda: add(replace(first,source=second.source))) and
              rejected(lambda: add(replace(first,owner=first.owner+1))) and
              rejected(lambda: add(replace(first,rows=first.rows+first.rows[:1]))) and
              rejected(lambda: add(replace(first,rows=first.rows[1:]))), "accepted reassigned event")
        check(add(*packets[:-1]) == 108 and rejected(ready)
              and add(*packets[::-1]) == 1 and ready() and add(*packets) == 0, "retry or omission")
        inbox.withdraw(path,catalogue.scope)
        check(rejected(ready) and rejected(lambda: add(*packets)), "accepted withdrawn progress")
    return dict(authorized_simulation_slots=len(packets),duplicate_slots_added=0,
                incomplete_blocked=True,reassignment_blocked=True,withdrawn_blocked=True)


def design(models,unit):
    import numpy as np

    out = []
    for model,c in zip(models,CLASSES,strict=True):
        test,_,labels,groups = model.context[-4:]
        features = [s.x for s in test]
        keys,hist = game.histogram(features,labels.tolist(),[g.tolist() for g in groups],c,unit)
        check(len(keys) == len(model.plan["reference"][0]) ==
              len(model.plan["after_user"][0])+len(model.plan["after_tool"][0]), "compact support")
        where = {key:i for i,key in enumerate(keys)}
        bins = np.zeros((len(keys),256),dtype=object)
        bins[:,:c] = hist
        encoded = [sum(t << i for i,t in enumerate(x)) for x in keys]
        out.append(dict(bits=struct.pack("<"+"Q"*len(encoded),*encoded),hist=bins,
                        lookup=[where[x] for x in features],bounds=list(map(max,hist))))
    return out


def fit_masks(model,c):
    import numpy as np
    from attribution import retrain as fit

    weights = np.empty((bench.COUNT,3,c,65),dtype="<i4")
    # Gray order permits exact single-addend updates to unregularized integer matrices.
    local = {h:t.copy() for h,t in model.parts[-1].items()}
    check(fit.HEADS == ("reference","after_user","after_tool")
          and set(local) == set(fit.HEADS[1:]) and fit.Q == 1 << 24, "model scope")
    prev = 0
    for j in range(bench.COUNT):
        mask = j ^ (j >> 1)
        if j:
            change = prev ^ mask
            part = model.parts[change.bit_length()-1]
            for h in local:
                if mask & change:
                    local[h] += part[h]
                else:
                    local[h] -= part[h]
        matrices = dict(reference=sum(local.values()),**local)
        for k,h in enumerate(fit.HEADS):
            weights[mask,k] = fit.solve(matrices[h])
        prev = mask
    check(weights.min() >= -(8 << 24) and weights.max() <= 8 << 24, "invalid coefficient")
    weights.setflags(write=False)
    return weights


def direct(model,weights,spots,table,unit,control,lookup):
    """Check retained raw rows, then call the original Rust protocol for each spot."""
    import numpy as np
    from attribution import retrain as fit, study

    _,_,_,_,test,pred,labels,groups = model.context
    checks = Counter()
    for mask in bench.SPOTS:
        legacy = {}
        for k,h in enumerate(fit.HEADS):
            x,y,flags = model.raw[h]
            keep = flags & ~mask == 0
            raw = x[keep]
            matrix = fit.matrices(raw.T @ raw,y[keep].T @ raw)
            w = fit.solve(matrix)
            check(np.array_equal(np.array(w),weights[mask,k]),"retained design disagreement")
            rows,indices,take = model.plan[h]
            result = model.context[0].score(w,rows,"retrained")
            full = np.full(len(test),-1,dtype=np.int64)
            full[indices] = result[take]
            legacy[h] = full
            checks.update(direct_heads=1,legacy_rows=len(rows))
        for j,(role,output) in enumerate(fit.route(test,legacy).items()):
            check(role == bench.ROLES[j] and
                  np.array_equal(np.where(output < 0,255,output),spots[j][mask][lookup]) and
                  bench.ticks(study.accuracy(output,labels,groups),unit)-control == table[j][mask],
                  "legacy label mismatch")
            if mask == bench.COUNT-1 or (not mask and not j):
                check(np.array_equal(output,pred[role if mask else "parent"]), "frozen endpoints")
            checks.update(expanded_winners=len(test),checked_values=1)
    return checks


@contextmanager
def stream(exe,d,weight,panel,totals,spots=None):
    """Trusted compiler and parent. Width, progress and payload lengths are checked on both ends."""
    import numpy as np

    c = CLASSES[d]
    k = len(panel["bounds"])
    check(weight.dtype == np.dtype("<i4") and weight.shape == (bench.COUNT,3,c,65)
          and weight.flags.c_contiguous and len(panel["bits"]) == 8*k, "wrong input width")
    proc = subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE)

    def push(block):
        check(proc.stdin.write(block) == len(block), "truncated send")
        totals.update(stdin_bytes=len(block))

    def read(n):
        proc.stdin.flush()
        body = proc.stdout.read(n)
        check(len(body) == n, "aborted scorer")
        totals.update(stdout_bytes=n)
        return body

    def apply(role,ids,start,end):
        push(struct.pack("<BHHH",role,start,end,len(ids)))
        push(np.asarray(ids,dtype="<u2").tobytes())
        n = len(ids)*(end-start)
        values = np.frombuffer(read(n),dtype=np.uint8).reshape(len(ids),end-start)
        check(((values < c) | (values == 255)).all(),"invalid action")
        totals.update(batches=1,scored=n,coordinates=n*c)
        if spots is not None:
            check(len(ids) == bench.COUNT and all(ids[i] == i for i in bench.SPOTS),"partial audit")
            for i in bench.SPOTS:
                spots[role][i][start:end] = values[i]
        return panel["hist"][np.arange(start,end),values].sum(axis=1).tolist()

    try:
        push(struct.pack("<4sBBHH",b"EX01",d,c,bench.COUNT,k))
        push(panel["bits"])
        push(memoryview(weight).cast("B"))
        check(read(2) == b"OK","reader initialization failed")
        yield apply
        push(b"\xff")
        proc.stdin.close()
        check(proc.wait(timeout=20) == 0 and not proc.stdout.read(1), "unexpected reader exit")
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdin.close()
        proc.stdout.close()
