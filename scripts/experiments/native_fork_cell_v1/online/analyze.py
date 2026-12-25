"""Verify actual omission trials against the public V6 model and all eight provider subsets."""
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from readback import check, require

EXPECTED = "ba6e6933e7efd168b237f920b102fcb2dbc47603ff4a3448b0d18a06493fcea7"
CHUNKS = (52, 3644, 1028, 3084)
INITIAL = (1, 1, 2, 4)
REPLICAS = (3, 3, 6, 5)


def missing(placement):
    require(len(placement) == 4, "placement count")
    return [sum(b for b, holders in zip(CHUNKS, placement, strict=True) if not mask & holders)
            for mask in range(8)]


def bound():
    survivors = Counter()
    least = None
    for placement in itertools.product(range(1, 8), repeat=4):
        coverage = missing(placement)
        if any(coverage[s] for s in (3, 5, 6)):
            continue
        total = sum(b * holders.bit_count() for b, holders in zip(CHUNKS, placement, strict=True))
        survivors[total] += 1
        least = min(survivors) if least is None else min(least, total)
    require(least == 2 * sum(CHUNKS) and survivors[least] == 81, "minimum physical payload")
    return least


def verify_event(event, base):
    require(set(event) == set(base) - {"public_row_hits"}, "event fields")
    for k in event:
        require(event[k] == base[k], k)


def validate(report):
    require(report["schema"] == "native-fork-live-control-v1", "schema")
    require(all(report[k] is False for k in ["provider_discovery", "wan", "current_hepta_use",
                                              "production_activation"]), "scope")
    require(report["single_missing"] == missing(INITIAL) and report["double_missing"] == missing(REPLICAS),
            "subset coverage")
    require(report["replication_payload"] == [7808, 1028], "replica writes")
    base = HERE.parent / "measured.json"
    check(base)
    first, second, surviving = json.loads(base.read_bytes())["timeline"]
    verify_event(report["equal"], second)
    same = report["unchanged"]
    require(same["generation"] == 128 and same["tip"] != first["tip"] and
            same["state_root"] != first["state_root"], "unmodified parent on later tip")
    for k in ("artifact", "release", "version", "predictions"):
        require(same[k] == first[k], "same selection")
    require([r["absent"] for r in report["reports"]] == [0, 1, 2], "omission cases")
    for row in report["reports"]:
        verify_event(row["first"], first)
        verify_event(row["second"], second)
        verify_event(row["surviving"], surviving)
        require(row["warm_supplier"] in {1, 2} - {row["absent"]}, "supplier")
        for key in ("first_transfer", "cold_second_transfer"):
            require(row[key] == dict(accepts=2, cached=0, payload=7808, requests=16, response_bytes=9012,
                                     suppliers=2), "cold")
        require(row["second_transfer"] == dict(accepts=1, cached=3, payload=1028, requests=5,
                                              response_bytes=1863, suppliers=1), "warm")
    return {"surviving_sets": [report[k].count(0) for k in ("single_missing", "double_missing")],
            "first_min_payload": bound(), "two_version_min_payload": 2 * (sum(CHUNKS) + 1028),
            "transfers": 9, "restored_receivers": 3}


def review(path):
    raw = path.read_bytes()
    observed = validate(json.loads(raw))
    require(hashlib.sha256(raw).hexdigest() == EXPECTED, "different complete observation")
    return observed


if __name__ == "__main__":
    print(json.dumps(review(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "measured.json")))
