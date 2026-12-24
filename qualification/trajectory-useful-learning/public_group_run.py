"""Local public-archive audit. Does not create claims, rewards, actions or policy changes."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from multiprocessing import get_context
import os
from pathlib import Path
import platform
import random
from shutil import copyfile
from tempfile import TemporaryDirectory

import public_group as game
import public_group_inbox as inbox
import public_group_native as bench
import public_observed as observed
import public_transfer_data as exposure
from public_group import check


def _finisher(path, scope, digest, barrier, results):
    barrier.wait(timeout=30)
    results.put(int(inbox.complete(path, scope, digest)))


def race(path, scope, digest):
    ctx = get_context("spawn")
    barrier, results = ctx.Barrier(2), ctx.Queue()
    workers = [ctx.Process(target=_finisher, args=(path, scope, digest, barrier, results)) for _ in range(2)]
    for worker in workers:
        worker.start()
    try:
        for worker in workers:
            worker.join(timeout=45)
            check(worker.exitcode == 0, "finalizer failed")
        check(sorted(results.get(timeout=10) for _ in workers) == [0, 1], "completion race")
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join()
        results.close()


def expect_refusal(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise ValueError("invalid operation accepted")


def exercise(root, cat):
    ordered = cat.packets
    scope = cat.scope
    shuffled = list(ordered)
    random.Random(241226).shuffle(shuffled)
    chunks = [tuple(p for p in ordered if cat.physical(p.source) == j) for j in range(2*game.N)]
    routes = dict(batch=[ordered], shards=chunks[::-1], tasks=[(p,) for p in shuffled],
                  overlapping=[ordered[:(3*len(ordered)+4)//5], ordered[2*len(ordered)//5:], ordered[::-1]])
    claim = root/"batch"
    coverage = {}
    reversed_rows = tuple(replace(p, rows=p.rows[::-1]) for p in ordered[::-1])
    for name, deliveries in routes.items():
        db = root/name
        inbox.initialize(db, scope)
        first = sum(inbox.accept(db, cat, batch) for batch in deliveries)
        check(first == scope.slots and not inbox.accept(db, cat, reversed_rows)
              and inbox.ready(db, scope), "duplicate credit or omitted slot")
        coverage[name] = dict(distinct=first, received=sum(map(len, deliveries))+len(ordered))
    negative = root/"fault"
    inbox.initialize(negative, scope)
    expect_refusal(inbox.ready, negative, scope)
    expect_refusal(inbox.complete, negative, scope, inbox.digest("before coverage"))
    expect_refusal(inbox.ready, claim, replace(scope, version=inbox.digest("different history")))
    expect_refusal(inbox.accept, negative, cat, ordered[:1]*(inbox.MAX_SLOTS+1))
    expect_refusal(inbox.accept, negative, cat, ())
    check(inbox.accept(negative, cat, ordered[:-1]) == len(ordered)-1, "prefix")
    expect_refusal(inbox.ready, negative, scope)
    attempts = Counter()
    for p in ordered:
        cases = dict(new_identity=replace(p, source="unknown"),
                     changed_subject=replace(p, owner=(p.owner+1) % game.N))
        if p.rows:
            first, *rest = p.rows
            cases.update(duplicate=replace(p, rows=p.rows+p.rows[:1]),
                         changed=replace(p, rows=(replace(first, y=first.y+1), *rest)),
                         omitted=replace(p, rows=tuple(rest)),
                         new_event=replace(p, rows=(replace(first, sample="unknown"), *rest)))
        for name, packet in cases.items():
            expect_refusal(inbox.accept, negative, cat, (ordered[-1], packet))
            attempts[name] += 1
    check(inbox.accept(negative, cat, ordered[-1:]) == 1, "partial write on failed request")
    check(inbox.ready(negative, scope), "before withdrawal")
    inbox.withdraw(negative, scope)
    expect_refusal(inbox.ready, negative, scope)
    expect_refusal(inbox.complete, negative, scope, inbox.digest("revoked"))
    expect_refusal(inbox.accept, negative, cat, ordered)
    return claim, dict(coverage=coverage, rejected=dict(attempts), failed_batch_atomic=True,
                       stale_scope_refused=True, withdrawal_after_read_refused=True,
                       pending_scope_refused=True, request_size_checked=True)


def finalize(root, claim, cat, report):
    scope, fingerprint = cat.scope, inbox.digest(report)
    snapshot = root/"old"
    copyfile(claim, snapshot)
    race(claim, scope, fingerprint)
    check(not inbox.complete(claim, scope, fingerprint), "duplicate completion")
    expect_refusal(inbox.complete, claim, scope, inbox.digest("altered result"))
    check(not inbox.accept(claim, cat, cat.packets), "retry after commit")
    inbox.withdraw(claim, scope)
    expect_refusal(inbox.complete, claim, scope, fingerprint)
    claim.unlink()
    expect_refusal(inbox.complete, claim, scope, fingerprint)
    # No external anchor. A complete old file at the same name looks current again.
    copyfile(snapshot, claim)
    check(inbox.complete(claim, scope, fingerprint), "rollback control missing")
    return dict(processes=2, first_completions=1, changed_report_rejected=True, replay_after_commit_new=0,
                completion_after_withdrawal_refused=True, missing_progress_refused=True,
                rollback_detected=False, stale_copy_allowed_another_completion=True)


def run(source, archive, build, exe):
    check(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS",
              "OPENBLAS_NUM_THREADS")), "set thread limits to one")
    contexts, pipes, measurements = bench.prepare(source, archive, build, exe)
    import numpy
    from threadpoolctl import threadpool_info

    libraries = [item for item in threadpool_info() if item["user_api"] == "blas"]
    check(libraries and all(item["num_threads"] == 1 for item in libraries), "BLAS threading")
    history = exposure.inventory()
    check(len(history) == 423 and observed.history.frozen_prior() <= history, "exclusion rollback")
    pins = [exposure.v1.LOCK, exposure.v2.LOCK, exposure.v3.LOCK]
    source_pins = {k: bench.cpu.digest(bench.HERE/k) for k in (
        "public_group.py", "public_group_inbox.py", "public_group_native.py", "public_group_run.py",
        "public_cost.py", "public_cost_run.py", "public_observed.py", "public_split.py", "public_transfer_data.py",
        "public_shadow_wire.py", "../../formal/pon-nakamoto-v1/adopted_attribution.py")}
    catalogue = inbox.Catalogue([(c[0].domain,c[1],c[2]) for c in contexts],
                                [pins, observed.Scope().panel, measurements["binary"], source_pins])
    check(catalogue.scope.slots == 109, "wrong roster")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        claim, controls = exercise(root, catalogue)
        check(inbox.ready(claim, catalogue.scope), "not ready")
        comparison, rows, details = bench.evaluate(contexts, catalogue, source, exe, pipes)
        check(bench.validate(source, build, exe) == measurements["binary"], "changed program")
        check(all(bench.cpu.digest(bench.HERE/k) == v for k, v in source_pins.items()), "analysis drift")
        controls.update(finalize(root, claim, catalogue, comparison))
    measurements.update(details)
    host = dict(python=platform.python_version(), numpy=numpy.__version__,
                blas=[{k: item[k] for k in ("internal_api", "version", "num_threads")} for item in libraries])
    report = observed.prior._scope()
    report.update(schema="trajectory-useful-learning/public-group-research-v1", plan=game.PLAN,
                  protocol_sha256=game.PROTOCOL, hepta=observed.HEPTA, panel=observed.Scope().panel,
                  consumer=bench.PROFILE, source_pins=source_pins, host=host, version_locks=pins,
                  history_excluded=len(history), historical_decision="Aborted", real_users=0,
                  synthetic_subjects=game.N, fresh_groups=0, new_attempts=0, additional_alpha_ppm=0,
                  issued_receipt=False, costs=dict.fromkeys(observed.gate.COST_FIELDS),
                  dimensions=dict(tasks=109, held_tasks=55, held_steps=2530, **rows),
                  delivery=controls, models=comparison, local_measurements=measurements)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("source", "archive", "build", "exe"):
        parser.add_argument(field, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True, indent=2, allow_nan=False))
