"""Validate each round, including failed ones, before reporting any summary."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from replay import check, digest, names, ORDER, SOURCE

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2] / "trillionnium/crates/trnm-pon-node/tests/native_packet_observer.rs"
TARGET = "92545af19e17a423bd33ff56389580267024cd533e327416848cd5b782b21877"
PINS = {"discovery.jsonl": "1c1c1604c04772bc2efd90f897b198761b52325c44f321d37dcb819d50128d93",
        "paired.jsonl": "9e6649cb16d6a104797396c117efc4516b607e515f4fe141d4c7aa568242d5d9",
        "replay.py": "8caad8c52714d1ec514810229031b51bcfb4ba8cc54e3f1722cd242a01e49ee3"}


def summarize(rows, discovery=False, target=TARGET):
    cases = names(SRC)
    order = (2, 1, 1, 2) * 10 if discovery else ORDER
    arms = {}
    check(len(rows) == len(order), "round count")
    for index, (arm, row) in enumerate(zip(order, rows, strict=True)):
        check(type(row["run"]) is int and row["run"] == index, "run")
        check(type(row["nanos"]) is int and row["nanos"] > 0, "time")
        check(row["target"] == target, "binary")
        if discovery:
            check(type(row["threads"]) is int and row["threads"] == arm, "thread count")
            failed = row["failed"]
            check(row["exit"] == (101 if failed else 0), "exit")
            check(type(row["busy"]) is int and 0 <= row["busy"] <= len(failed), "node busy")
        else:
            check(row["arm"] == arm and row["source"] == SOURCE and row["cases"] == cases, "arm")
            check(row["processes"] == (1 if arm == "shared" else 15), "process count")
            failed = row["failures"]
            check(set(row["busy"]) <= {"RESOURCE_OWNER_NODE_BUSY", "RESOURCE_OWNER_BUSY"}
                  and len(row["busy"]) <= len(failed), "busy")
        check(isinstance(failed, list) and set(failed) <= set(cases) and
              len(failed) == len(set(failed)), "failed roster")
        bucket = arms.setdefault(str(arm), [[], []])
        bucket[0].append(row["nanos"])
        bucket[1].append(failed)
    return {arm: {"rounds": len(times), "failed_rounds": sum(map(bool, failures)),
                  "failed_tests": sum(map(len, failures)), "cases": len(cases) * len(times),
                  "median_ms": median(times) / 1e6, "failures_by_name": dict(Counter(
                      name for failure in failures for name in failure))}
            for arm, (times, failures) in arms.items()}


def report():
    for name, pin in PINS.items():
        check(digest(HERE / name) == pin, name)
    return {name: summarize(list(map(json.loads, (HERE / name).read_text().splitlines())),
                            name == "discovery.jsonl") for name in PINS if name.endswith(".jsonl")}


if __name__ == "__main__":
    if len(sys.argv) == 1:
        result = report()
    else:
        _, path, binary = sys.argv
        result = summarize(list(map(json.loads, Path(path).read_text().splitlines())), target=digest(Path(binary)))
    print(json.dumps(result, indent=2, sort_keys=True))
