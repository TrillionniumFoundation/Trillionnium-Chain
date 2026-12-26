"""Check public device records, repeated scores and the cost of role rotation."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import sys

from peer_audit import OWNERS, require

SCORE = "bb2259732c2e428e2b9d0aa85f0eca43b8c58fca4c473ff8e26fd0962718441b"
RECEIPTS = "cf7d6ca08900b9470879fe8477fef0779842600698ad67854f4ca758489696eb"
ROLES = tuple(range(4))


def load(folder):
    def raw(name, pin):
        data = (folder/name).read_bytes()
        require(sha256(data).hexdigest() == pin, name)
        return data
    values = json.loads(raw("fleet_score.json", SCORE))
    receipts = json.loads(raw("fleet_receipts.json", RECEIPTS))
    require(receipts["independent_owners"] is False and receipts["model_checks"] == SCORE
            and values["inputs"]["device_math.py"] == receipts["worker"], "same operator")
    for k, v in values["inputs"].items():
        raw(k, v)
    baseline = json.loads((folder/"teacher_scores.json").read_bytes())
    require(baseline["lock_sha256"] == values["inputs"]["teacher_lock.json"], "cohort")
    return values, receipts["jobs"], baseline["scores"]


def verify_jobs(rows):
    require(len(rows) == 8 and {(r["stage"], r["role"]) for r in rows} ==
            set(product(("root", "leaf"), ROLES)), "worker coverage")
    keys = {r[k] for k in ("request_id", "response_id") for r in rows}
    require(len(keys) == 16 and all(len(bytes.fromhex(k)) == 32 for k in keys), "job inventory")
    for r in rows:
        require(r["terminal"] == "succeeded" and r["output_complete"] is True and r["code"] == 0
                and all(type(r[k]) is int and r[k] > 0 for k in ("script_bytes", "bytes", "cpu_ns")),
                "job status")
    return {stage: {k: sum(r[k] for r in rows if r["stage"] == stage)
                    for k in ("bytes", "script_bytes", "cpu_ns")} for stage in ("leaf", "root")}


def readers(plan):
    require(len(plan) == 4, "rounds")
    work, events = [0]*4, []
    for held, readers in enumerate(plan):
        require(len(readers) == 2 and len(set(readers)) == 2 and set(readers) <= set(ROLES)-{held}, "roles")
        for i in readers:
            work[i] += 1
            events.extend((i, j) for j in ROLES if j not in (held, i))
    expected = sum((0, 2, 3, 3)[count] for count in work)
    require(expected == len(set(events)) and len(events) == 16, "visibility")
    return dict(assignments=work, cross_copies=len(events), distinct_pairs=expected, peak=max(work))


def exhaustive():
    options = [tuple(combinations(sorted(set(ROLES)-{i}), 2)) for i in ROLES]
    rows = [readers(order) for order in product(*options)]
    histogram = Counter((r["peak"], r["distinct_pairs"]) for r in rows)
    return dict(total=len(rows), counts={f"{k}/{d}": n for (k, d), n in sorted(histogram.items())},
                minimum=min(r["distinct_pairs"] for r in rows),
                balanced_minimum=min(r["distinct_pairs"] for r in rows if r["peak"] == 2))


def run(folder):
    values, jobs, baseline = load(folder)
    bill = verify_jobs(jobs)
    entries, positions, qdiff, mismatch = 0, 0, 0, 0
    gaps, traffic = {}, {}
    require(len(values["cases"]) == 8 and len(values["sources"]) == 4, "cases")
    unique, hits = 0, dict(full=0, removed=0)
    for domain, classes in (("airline", 15), ("retail", 16)):
        plan = []
        for held, teacher in enumerate(OWNERS):
            tag = domain+"_"+str(held)
            ref = baseline[domain][teacher]
            unique += ref["positions"]
            pair = values["cases"][tag]
            plan.append(pair["roots"])
            require(pair["roots"] == [(held+1) % 4, (held+2) % 4], "replica order")
            for state in hits:
                item = pair[state]
                cohort = sorted(set(ROLES)-{held}) if state == "full" else sorted(pair["roots"])
                name = "+".join(OWNERS[k] for k in cohort)
                require(item["owners"] == cohort and item["training"] == sum(
                        values["sources"][k][domain] for k in cohort), "owner scope")
                require(item["positions"] == ref["positions"] and item["entries"] == 65*classes
                        and 0 <= item["hits"] <= ref["positions"], "accounting")
                for k in ("all", "tool"):
                    require(Q(item["rates"][k]) == Q(ref[k]["rates"][name]), "prior score")
                entries += item["entries"]
                positions += item["positions"]
                qdiff += item["q24_diff"]
                mismatch += item["action_diff"]
                hits[state] += item["hits"]
            gaps[tag] = {k: Q(pair["full"]["rates"][k])-Q(pair["removed"]["rates"][k])
                         for k in ("all", "tool")}
            gaps[tag]["hits"] = pair["full"]["hits"]-pair["removed"]["hits"]
        traffic[domain] = readers(plan)
    require(values["counts"] == dict(entries=entries, positions=positions, q24_diff=qdiff, action_diff=mismatch)
            and qdiff == mismatch == 0 and positions == 2*unique, "sums")
    return dict(job_totals=bill, prior_positions=unique, repeated_positions=positions, coefficients=entries,
                gaps=gaps, full_below_reduced={k: sum(v[k] < 0 for v in gaps.values())
                                              for k in ("all", "tool", "hits")},
                hits=hits, observed=traffic, hypothetical=exhaustive(), device_receipts=RECEIPTS,
                score=SCORE, signed_device_attestation=False, fresh_utility_observations=0,
                remote_deletion_proven=False, admission=False, payout=False)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, default=str))
