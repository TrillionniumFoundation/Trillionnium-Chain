"""Synthetic exercise with an independent full-score oracle in integer eighths."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from paired_gate import Gate, Plan, require

PATH = Path(__file__).with_name("plan.json")
EXAMPLES = {
    "net_shortfall": ("loss", "level", "gain", "level", "level", "level"),
    "cost_and_retention": ("saving", "shortcut", "level", "level", "restore", "level"),
    "legacy_failure": ("gain", "shortcut", "gain", "level", "level", "level"),
    "strict_tie": ("saving", "level", "level", "level", "level", "level"),
    "accepted": ("gain", "shortcut", "saving", "level", "restore", "level"),
}


def full_score(doc, labels):
    """Slow reference for this fixture only. It never uses the suffix table."""
    require(doc["call_price"] == [1,4] and doc["fixed_charge"] == [1,8]
            and doc["strict_margin"] == [1,8], "reference scale")
    raw_delta = call_delta = total_calls = 0
    old = Counter()
    for (_,group,choices),label in zip(doc["slots"], labels, strict=True):
        require(label in choices, "reference support")
        b,c,u,v = doc["outcomes"][label]
        raw_delta += c-b
        call_delta += v-u
        total_calls += u+v
        if group:
            old[group] += c-b
    score_eighths = 8*raw_delta-2*call_delta-1
    eligible = all(x>=0 for x in old.values())
    return eligible and score_eighths>1, eligible, score_eighths, total_calls


def enumerate_reference(doc):
    """Record the best retention-feasible full score under every prefix."""
    best, rows = {}, []
    for labels in product(*(slot[2] for slot in doc["slots"])):
        accepted, eligible, value, calls = full_score(doc, labels)
        rows.append((labels,accepted,calls))
        for i in range(len(labels)+1):
            prefix = labels[:i]
            incumbent = best.setdefault(prefix,None)
            if eligible and (incumbent is None or value>incumbent):
                best[prefix] = value
    return rows,best


def check_bounds(doc, gate, best):
    """Compare the dynamic program with the independent enumeration at every prefix."""
    for prefix,reference in best.items():
        raw = Counter()
        score = -1
        for label,(_,group,_) in zip(prefix,doc["slots"]):
            old,new,u,v = doc["outcomes"][label]
            raw[group] += new-old
            score += 8*(new-old)-2*(v-u)
        upper = gate._best(len(prefix), Fraction(score,8), raw)
        require((None if upper is None else 8*upper) == reference, "prefix value")


def run():
    doc = json.loads(PATH.read_text())
    plan = Plan.load(PATH)
    gate = Gate(plan)
    rows,best = enumerate_reference(doc)
    check_bounds(doc,gate,best)
    examples = {}
    totals = Counter()
    for labels,accepted,total_calls in rows:
        first = next((i for i in range(len(labels)+1)
                      if best[labels[:i]] is None or best[labels[:i]]<=1),len(labels))
        requested = []

        def observe(key):
            i = len(requested)
            require(i < first and key == doc["slots"][i][0], "unexpected read")
            requested.append(key)
            return labels[i]

        decision = gate.evaluate(observe)
        require(decision.pairs == first == len(requested), "earliest permissible decision")
        require((decision.status == "pass") == accepted, "changed full decision")
        require(not accepted or decision.pairs == len(labels), "early acceptance")
        billed = sum(sum(doc["outcomes"][label][2:]) for label in labels[:first])
        require(decision.evaluation_calls == billed, "billed calls")
        totals[decision.status] += 1
        totals["early_rejections"] += int(first<len(labels))
        totals["full_pairs"] += len(labels)
        totals["read_pairs"] += first
        totals["full_calls"] += total_calls
        totals["read_calls"] += billed
        for key,example in EXAMPLES.items():
            if labels == example:
                examples[key] = {
                    "status":decision.status, "pairs_read":first, "full_would_pass":accepted,
                    "calls_read":billed, "calls_full":total_calls,
                    "net_prefix_less_fixed":str(decision.earned_less_fixed),
                    "best_possible_final":None if decision.best_possible_final is None
                        else str(decision.best_possible_final),
                }
    require(len(examples)==len(EXAMPLES), "missing example")
    return {
        "plan_sha256":sha256(PATH.read_bytes()).hexdigest(),
        "scope":"All synthetic traces counted once. Call counts are simulated.",
        "complete_traces":len(rows), "prefixes_checked":len(best),
        "decision_mismatches":0, "prefix_bound_mismatches":0,
        "totals":dict(totals),
        "pairs_skipped":totals["full_pairs"]-totals["read_pairs"],
        "calls_skipped":totals["full_calls"]-totals["read_calls"],
        "examples":examples,
    }


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
