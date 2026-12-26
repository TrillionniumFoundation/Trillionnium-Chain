"""Offline bounds for one coded representation. This tool emits no WAN receipts."""
import argparse
import itertools
import json
import math
from pathlib import Path

from audit import HERE, check, inventory, unpack, verify


def combinatorics(masks):
    # Three labelled independent storage locations, each holding exactly four
    # *whole* streams. Count the extra condition that any two can recreate the
    # original six-stream union without recomputing parity.
    full = set("012345")
    total = 0
    covered = 0
    example = None
    for placement in itertools.product(masks, repeat=3):
        total += 1
        if all(set(x+y)==full for x,y in itertools.combinations(placement,2)):
            covered += 1
            if example is None:
                example = placement
    # Every slot has to occur exactly twice, so the three omission pairs form
    # a partition of six labelled slots into three labelled size-two parts.
    check(total==15**3 and covered==math.factorial(6)//(2**3),"enumeration")
    return total, covered, example


def coverage(matrix, replica):
    sizes, lineage = inventory(replica)
    verify(matrix,sizes,lineage)
    obj = unpack(matrix)
    check("matrix" in obj,"actual four-slot matrix required")
    sets = [run["steps"][0]["selected"] for run in obj["runs"] if run["complete"]]
    check(len(sets)==15, "all measured masks required")
    total, covered, example = combinatorics(sets)
    owner = (replica/"owner.json").read_bytes()
    inv = json.loads(owner)["inventory"]
    envelope = sum(inv[name][0] for name in ("parent","packed","plan-7.crp1"))
    slot = sum(sizes[:13])
    four = 4*slot
    cas = four + 4*13*339
    receiver = obj["runs"][0]["steps"][-1]["row"]["receiver"][0]
    print(json.dumps(dict(scope="local content feasibility only",verified_slot_sets=sets,
          labelled_placements=total,any_two_keep_six=covered,illustration=example,
          crs1_4_per_location=four,crs1_4_across_three=3*four,tcv2_crp1_per_location=envelope,
          owner_per_location=len(owner),uncompressed_files_and_owner_across_three=3*(four+envelope+len(owner)),
          coded_cas_logical_per_location=cas,materialized_cas_logical_per_location=receiver,
          two_caches_and_control_across_three=3*(cas+receiver+envelope+len(owner)),
          two_empty_targets_crs1_if_refilled_whole=2*four),sort_keys=True))


def limits(deadline):
    # Necessary conditions only. One overall interval, common positive deadline.
    span_ms = 72*3600*1000
    min_ms = span_ms+deadline
    check(min_ms-deadline==span_ms and min_ms-1-deadline<span_ms, "time bound")
    print(json.dumps(dict(scope="arithmetic illustration only",example_deadline_ms=deadline,
          minimum_span_ms=span_ms,minimum_interval_ms=min_ms,
          external_independence_verified=False,physical_duration_verified=False,
          pn5_accepted=False),sort_keys=True))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--replica",type=Path,default=HERE.parent/"cell_v10b_passive_replica")
    p.add_argument("--matrix",type=Path,default=HERE/"records/ai395-matrix.txt")
    p.add_argument("--illustrative-deadline-ms",type=int)
    a = p.parse_args()
    coverage(a.matrix,a.replica)
    if a.illustrative_deadline_ms is not None:
        check(0<a.illustrative_deadline_ms<=2**64-1-72*3600*1000, "positive attainable arithmetic")
        limits(a.illustrative_deadline_ms)
