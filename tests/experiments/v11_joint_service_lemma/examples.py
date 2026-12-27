"""Preserve three causal examples, with the original finite service cutoff."""
import argparse
import json
from pathlib import Path

from certificate import (BASE_HEIGHT, HERE, PUBLIC, S, Cover, bisect_right, deferred_equal,
                         inspect, need, old, readback)


def examples(source):
    inspect(source, None)
    checker, runs = old.restore(source)
    cases = []
    for name, x, project in runs:
        if name not in ("s1", "s2", "s5"):
            continue
        delay = (8 if name == "s5" else 6)*S
        raw = x["tail"]["trace"]
        ready = [row[8] for row in raw]
        doc, _, end = project(x, delay, True, False)
        origin = BASE_HEIGHT*10*S
        stop = end-origin
        eligible = bisect_right(ready, stop-delay)
        cover = Cover(ready[:eligible], S+delay)
        proof = cover.certificate(cover.cost[-2])
        positions = proof["carried"]
        row = dict(trial=name, delay_ns=delay, stop_ns=stop, live_first_height=BASE_HEIGHT+1,
                   due_prefix=eligible, prefix_proof_zero_based=proof,
                   ready_ns=ready, handovers=[dict(height=i+BASE_HEIGHT+1,
                   bound_ns=raw[i][7], ready_ns=raw[i][8], extra_wait_ns=raw[i][8]-raw[i][7])
                   for i in positions])
        base = checker(doc)
        need(base["declared_contract_holds"], "initial complete example")
        for label, cuts, defer in [("original", [], False), ("immediate", positions, False),
                                   ("after_view", positions, True)]:
            ans, selected, mature = readback(checker, doc, cuts, defer, ready, delay, stop)
            if defer:
                deferred_equal(doc, base, ans, cuts)
            row[label] = dict(paced=[i+BASE_HEIGHT+1 for i in selected],
                              deadlines_ns=[ready[i]+delay for i in selected],
                              matured=[i+BASE_HEIGHT+1 for i in mature],
                              entry_credit=ans["entry_or_carryover_credit_debt"],
                              score_floor=ans["final_score_floor"],
                              pass_finite=ans["declared_contract_holds"],
                              violations=[v["code"] for v in ans["violations"]],
                              input_sha256=ans["input_sha256"])
        cases.append(row)
    need(len(cases) == 3, "selected examples")
    return json.dumps(cases, sort_keys=True, indent=2)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PUBLIC.parents[1])
    args = parser.parse_args()
    need((HERE/"examples.json").read_text() == examples(args.source.resolve()), "example record")
    print("Three paired examples agree with the unchanged checker")
