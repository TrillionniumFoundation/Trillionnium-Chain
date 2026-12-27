"""Largest uniform internal progress lag that still guarantees a requested count."""
import json
from growth_windows import HERE, SECOND, Trace, report
from intervals import need


def threshold(weights, marks, horizon, duration, k):
    # No use of the endpoint counting oracle here. Build the next needed
    # cumulative amount directly after every possible prefix.
    need(k > 0 and 0 < duration <= horizon, "requested service")
    n = len(weights)
    checkpoint = dict(marks[:-1])
    all_marks = dict(marks)
    cap, binding = None, None
    p = 0
    for i in range(n+1):
        p = checkpoint.get(i, p)
        j, paid = i, 0
        while j < n and paid < k:
            paid += weights[j]
            j += 1
        if paid < k:
            due = horizon + 1
            reason = "exclude_start"
            j = None
        else:
            due = next(all_marks[h] for h in sorted(all_marks) if h >= j)
            reason = "require_completion"
        required = due - duration
        if required <= int(i > 0):
            continue
        row = dict(prefix=i, prior_marker_ns=p, needed_height=j, end_ns=due, reason=reason)
        limit = p - required
        if limit < 0:
            return dict(status="impossible_even_if_immediate", witness=row)
        if cap is None or limit < cap:
            cap, binding = limit, row
    if cap is None:
        return dict(status="no_cap_needed")
    return dict(status="bounded", max_lag_ns=cap, witness=binding)


def derive():
    summary, rows, _ = report()
    horizon = summary["observer_horizon_ns"]
    marks = [(m["last"], m["received_ns"]) for m in summary["markers"]]
    weights = [r[1] for r in rows]
    out = []
    for seconds, targets in [(800, [1]), (1800, [1, 256, 4096]),
                             (3600, [1, 256, 4096, 4352, 8444, 8445])]:
        width = seconds * SECOND
        for k in targets:
            row = threshold(weights, marks, horizon, width, k)
            if row["status"] == "bounded":
                cap = row["max_lag_ns"]
                prev = Trace(horizon, weights, marks, cap).scan(width)
                nxt = Trace(horizon, weights, marks, cap+1).scan(width)
                need(nxt[0] < k <= prev[0], "sharp delay frontier")
                row.update(before=prev[:2], after=nxt[:2])
            else:
                need(row["status"] == "impossible_even_if_immediate" and
                     Trace(horizon, weights, marks, 0).scan(width)[0] < k, "already missed")
            out.append(dict(span_s=seconds, target=k, **row))
    return json.dumps(out, sort_keys=True, indent=2)+"\n"


if __name__ == "__main__":
    need((HERE / "frontier.json").read_text() == derive(), "published sensitivity")
    print("Lag frontiers and one-nanosecond boundary checks agree")
