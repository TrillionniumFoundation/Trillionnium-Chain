"""Optional offline PN5 read/repair pairing. No permission or network proof."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import check_pn5_receipts as R


def paired(m, obs, side, reg, journal, root, fetch, plan, pin):
    """Use an independently retained plan pin and the original local reader."""
    base = R.review(m, obs, side, reg, journal, root, fetch)
    R.W.exact_keys(plan, {"schema", "registration_sha256", "pairs"}, "PLAN")
    if (plan["schema"] != "local-pn5-pairs-v1" or R.H(plan) != R.W.digest(pin, "PIN")
            or plan["registration_sha256"] != root):
        raise ValueError("PLAN_BINDING")
    out = dict(R.C.DISABLED, schema="local-pn5-paired-review-v1", arithmetic_only=True,
               base=base, pairs_sha256=pin, required=6, satisfied=0,
               local_checks_met=False, measured=[])
    if not base["local_checks_met"]:
        return out
    ops = set(base["fixed_operators"])
    required = {(op, ref) for op in ops for ref in base["registered_cell_versions"].values()}
    rows = {r["id"]: r for r in obs}
    tasks = {r["id"]: r for r in m["schedule"]}
    kinds = {r["id"]: r["kind"] for r in m["cohorts"]}
    reasons, objects, used = set(), R.Objects(fetch), set()
    index = R.versions(side["profile"], objects, reasons)
    timely, _, _ = R.deadlines(m, rows, ops, index, reasons)
    if reasons or objects.bad:
        raise ValueError("VERSION_OR_DEADLINE_RECHECK")
    for p in R.C.array(plan["pairs"], "PAIRS", 6):
        R.W.exact_keys(p, {"lost", "read", "repair", "ms", "io", "funding"}, "PAIR")
        lost, a, b = p["lost"], p["read"], p["repair"]
        ta, tb = tasks[a], tasks[b]
        ea, eb = ta["expected"], tb["expected"]
        if (kinds[ta["cohort"]] != "cell_retrieval" or kinds[tb["cohort"]] != "replica_repair"
                or {a, b} & used or (lost, ea["manifest_sha256"]) not in required):
            raise ValueError("PLAN_PAIR")
        required.remove((lost, ea["manifest_sha256"]))
        used.update((a, b))
        limits = [R.W.v2_integer(p[k], k) for k in ("ms", "io", "funding")]
        event = dict(lost=lost, read=a, repair=b, manifest_sha256=ea["manifest_sha256"],
                     not_timely=sorted({a, b} - timely), ok=False)
        out["measured"].append(event)
        if event["not_timely"]:
            continue
        x, y = rows[a], rows[b]
        costs = [y["terminal_unix_ms"] - ta["scheduled_unix_ms"],
                 sum(r["resources"][k] for r in (x, y) for k in ("rx_bytes", "tx_bytes")),
                 sum(r["resources"]["funding_units"] for r in (x, y))]
        ok = (ta["operator"] in ops - {lost} and tb["operator"] in ops
              and lost in ea["forbidden_source_operators"]
              and set(x["result"]["source_operators"]) == ops - {lost}
              and ops <= set(y["result"]["complete_replica_operators"])
              and all(ea[k] == eb[k] for k in R.CELL)
              and ta["scheduled_unix_ms"] <= tb["scheduled_unix_ms"]
              and x["terminal_unix_ms"] <= y["started_unix_ms"]
              and all(c <= limit for c, limit in zip(costs, limits)))
        event.update(ms=costs[0], io=costs[1], funding=costs[2], ok=ok)
        out["satisfied"] += int(ok)
    out["unassigned"] = sorted(required)
    out["local_checks_met"] = not required and out["satisfied"] == 6
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = ("manifest", "observations", "sidecar", "registration", "journal", "pairs")
    for field in inputs:
        parser.add_argument(field)
    parser.add_argument("--registration-sha256", required=True)
    parser.add_argument("--pairs-sha256", required=True)
    parser.add_argument("--objects", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = {k: R.W.bounded(getattr(args, k)) for k in inputs}
        obs = [R.W.decode(line) for line in raw["observations"].splitlines() if line.strip()]
        out = paired(R.W.decode(raw["manifest"]), obs, R.W.decode(raw["sidecar"]),
                     R.W.decode(raw["registration"]), R.W.decode(raw["journal"]),
                     args.registration_sha256, lambda k: R.W.bounded(args.objects / k),
                     R.W.decode(raw["pairs"]), args.pairs_sha256)
        out["raw_input_sha256"] = {k: sha256(v).hexdigest() for k, v in raw.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        out = dict(R.C.DISABLED, local_checks_met=False, input_error=str(exc))
    print(json.dumps(out, sort_keys=True, indent=2))
    return 0 if out["local_checks_met"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
