"""Conditional FIFO report guarantees for a specified upper bound on extra lag."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

import replay as r
from schedule import Record, check

check(sha256((r.HERE / "RESERVE.md").read_bytes()).hexdigest() ==
      "1c37f73ddc992d7dcddafaf26840b7b2a30b3d6d4c0580e3a2a6268839f4abe6", "secondary plan")
LAG = 10**6
AGE = 10**9


def dispatch_grades(rows, lag, max_age=None, *, pointwise=False):
    """Preserve all grades that even immediate dispatch can guarantee."""
    check(type(lag) is int and 0 <= lag, "nonnegative lag")
    check(max_age is None or (type(max_age) is int and max_age >= lag), "attainable hold cap")
    result = []
    for row in rows:
        # A deadline earlier than availability is immaterial. Zero is valid here
        # because all measured completions are strictly positive.
        check(row.done > 0, "positive completion")
        deadlines = tuple(max(d-lag, row.done if pointwise and d >= row.done else 0)
                          for d in row.deadlines)
        if max_age is not None:
            deadlines += (row.done+max_age-lag,)
        result.append(Record(row.done, deadlines))
    return result


def slack(name, rows):
    for i, row in enumerate(rows):
        for j, deadline in enumerate(row.deadlines):
            if row.done <= deadline:
                yield (deadline-row.done, name, i+129, j, deadline, row.done)


def immediate(rows, claims, lag):
    return r.score(rows, claims, [row.done+lag for row in rows])


def measured(items):
    prepared = [(name, x, *r.inputs(x), r.segments(x)[0]) for name, x, _ in items]
    best, witness, height, bit, deadline, ready = min(
        candidate for name, _, rows, _, _ in prepared for candidate in slack(name, rows))
    boundary = dict(lag_ns=best, name=witness, height=height, deadline_ns=deadline,
                    origin_height=height if bit<4 else height-6,
                    grade=r.LABELS[bit%4], completion_ns=ready)
    zero = [sum(v) for v in zip(*(immediate(rows, claims, 0) for _,_,rows,claims,_ in prepared))]
    for extra in (0, 1):
        shifted = [sum(v) for v in zip(*(immediate(rows, claims, best+extra)
                                         for _,_,rows,claims,_ in prepared))]
        check(all(a >= b for a,b in zip(zero, shifted)) and (shifted == zero) == (extra == 0),
              "sharp universal lag bound")
        boundary["achieved_plus_"+str(extra)] = shifted

    def scenario(lag, *, protected=True, age=None, pointwise=False):
        ledger = []
        for name, x, rows, claims, epochs in prepared:
            adjusted = dispatch_grades(rows, lag, age, pointwise=pointwise) if protected else rows
            at, _, stats, plan = r.emit(x, adjusted, epochs, r.CAP)
            received = [t+lag for t in at]
            actual = r.score(rows, claims, received)
            best_here = immediate(rows, claims, lag)
            check(all(a <= b for a,b in zip(actual, best_here)), "no improved deadlines")
            if protected:
                for row, t in zip(rows, received, strict=True):
                    check(row.labels(t) == row.labels(row.done+lag), "guaranteed label equivalence")
            if pointwise:
                for row, t in zip(rows, at, strict=True):
                    for d in row.deadlines:
                        if d >= row.done:
                            check(t+min(lag, d-row.done) <= d, "same-lag equivalence at critical tick")
            holds = [t-row.done for t,row in zip(received, rows, strict=True)]
            check(age is None or max(holds) <= age, "total age cap")
            ledger.append(dict(name=name, count=stats["timer"], wait_ns=sum(holds),
                               latest_ns=max(holds), achieved=actual,
                               after_window=sum(t>epochs[-1][-1] for t in received),
                               plan_sha256=r.stamp(plan)))
        result = [sum(v) for v in zip(*(i["achieved"] for i in ledger))]
        return dict(lag_ns=lag, reserved=protected, age_cap_ns=age, same_lag=pointwise, rows=ledger,
                    count=sum(i["count"] for i in ledger), achieved=result,
                    wait_ns=sum(i["wait_ns"] for i in ledger),
                    latest_ns=max(i["latest_ns"] for i in ledger),
                    after_window=sum(i["after_window"] for i in ledger),
                    lost=[a-b for a,b in zip(zero,result,strict=True)])
    out = dict(immediate=zero, tight=boundary, unprotected_ns=scenario(1, protected=False),
               reserve=scenario(LAG), reserve_age=scenario(LAG, age=AGE),
               pointwise_age=scenario(LAG, age=AGE, pointwise=True),
               tight_retrospective=scenario(best, pointwise=True))
    check(out["reserve"]["achieved"] == out["reserve_age"]["achieved"] ==
          out["pointwise_age"]["achieved"], "same guaranteed grades")
    check(out["tight_retrospective"]["achieved"] == zero, "grade-preserving diagnostic")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=r.old.DEFAULT_SOURCE)
    args = parser.parse_args()
    _, trials = r.old.restore(args.source.resolve())
    sys.stdout.buffer.write(r.old.compact(measured(trials)))
