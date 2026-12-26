"""Rebuild, certify and reconcile every threshold claim for the fixed price experiment."""
from itertools import permutations
import json
from pathlib import Path
import sys

from market_data import pinned, require, stamp
from risk_dual import PARTS, NAMES, grid, check_rows, verify, Q
from risk_raw import PACK, FREEZE, SCORES, DELTA, CUTS


def run(folder):
    packet = json.loads(pinned(folder,"pool_packet.json",PACK))
    report = json.loads(pinned(folder,"pool_delta.json",DELTA))
    full = json.loads(pinned(folder,"pool_score.json",SCORES))
    require(full["freeze"] == packet["freeze"] == FREEZE and packet["ticks"] == CUTS
            and set(packet["partitions"]) == set(report) == set(PARTS), "instance")
    winners = None
    results = {}
    checks = 0
    for tag,k in PARTS.items():
        n = 5280//k
        part = packet["partitions"][tag]
        require(set(part) == set(NAMES) and all(len(rows)==k for rows in part.values()),"all groups")
        matrices = {}
        for name,rows in part.items():
            check_rows(rows,n)
            matrix = grid(rows)
            score = full["scores"][name]
            require(list(map(sum,zip(*rows))) == score["histogram"]
                    and Q(max(map(sum,matrix)),5280*200)==Q(score["J"]), "combined score")
            matrices[name] = matrix
        records = {}
        for a,b in permutations(NAMES,2):
            key = a+">"+b
            d = verify(matrices[a],matrices[b],n,report[tag][key])
            records[key] = d
            checks += d["rows"]
        require(set(records) == set(report[tag]), "pair labels")
        passed = {k for k,v in records.items() if v["positive"]}
        winners = passed if winners is None else winners&passed
        results[tag] = dict(pairs=len(records),thresholds=len(records)*12,
                            nonintegral=sum(r["fractional"] for r in records.values()),
                            worse_discrete=sum(Q(r["gap"])>0 for r in records.values()),
                            false_negatives=sum(Q(r["discrete"])<0<=Q(r["bound"]) for r in records.values()),
                            largest_gap=str(max(Q(r["gap"]) for r in records.values())),
                            interior=sum(r["strict"] for r in records.values()),
                            accepted=len(passed), certificate_digest=stamp(records),
                            example=records["all>dedup_risk"])
    return dict(packet=PACK, lower_inequalities=checks, groups=results,
                consistent=sorted(winners), duality_gaps=0, acceptance_for_payment=False)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
