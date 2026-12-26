"""Recheck both orders and summarize equally weighted cold-first and warm-first trials."""
import argparse
from collections import Counter, defaultdict
import itertools
import json
from pathlib import Path

import verify as audit


def compare(original, mirror):
    study = [json.loads((directory / "metadata.json").read_text()) for directory in (original, mirror)]
    for metadata in study:
        audit.sources(metadata)
    audit.check("mirror" not in study[0] and
                study[1]["mirror"] == audit.digest(audit.HERE / "mirror.py"), "order drivers")
    for field in ("source", "lock", "probe", "previous", "native", "libraries", "rustc"):
        audit.check(study[0][field] == study[1][field], "same build inputs")
    old = audit.release(2)
    new = audit.release(3, bytes.fromhex(old[1]["root"]))
    before, after = audit.typed(*old), audit.typed(*new)
    audit.check(audit.inventory(old[0]+new[0]) == [2111730, 134, 10], "warm union")
    cases = list(itertools.permutations(audit.MODES))
    keys = [f"cycle-{i+1}.json" for i in range(len(cases))]
    totals, groups, first, seen = Counter(), defaultdict(list), Counter(), set()
    for data, metadata, reverse in ((original, study[0], False), (mirror, study[1], True)):
        audit.check(set(metadata["records"]) == set(keys), "complete run order")
        for i, key in enumerate(keys):
            path = data / key
            audit.check(audit.digest(path) == metadata["records"][key], "record digest")
            run = json.loads(path.read_text())
            audit.inspect(run["origin"], "direct", False, old, None, before, seen, totals)
            order = [(mode, bool((i+j+k) % 2))
                     for j, mode in enumerate(cases[i]) for k in range(2)]
            if reverse:
                order.reverse()
            for pos, ((name, warm), row) in enumerate(zip(order, run["tests"], strict=True)):
                if pos % 2 == 0:
                    first[name, warm] += 1
                groups[warm, name].append(audit.inspect(row, name, warm, new, old, after, seen, totals))
    audit.check(first == Counter({(name, warm): 6 for name in audit.MODES for warm in (False, True)}),
                "six cold-first and six warm-first pairs per method")
    audit.check(len(seen) == 168 and totals["releases"] == 84 and totals["tcp"] == 348, "coverage")
    report = dict(status="PASS", totals=totals, same_probe_binaries=all(
        study[0][which] == study[1][which] for which in ("peer", "receiver")))
    for warm, label in ((False, "cold"), (True, "warm")):
        group = {name: audit.stats(groups[warm, name]) for name in audit.MODES}
        parallel = groups[warm, "parallel"]
        group["overlap_trials"] = sum(sample["overlap"] > 0 for sample in parallel)
        for alt in ("serial", "direct"):
            for phase in ("fetch", "verified", "typed"):
                wins = [a[phase] < b[phase] for a, b in zip(parallel, groups[warm, alt], strict=True)]
                group[f"parallel_faster_than_{alt}_{phase}"] = [sum(wins[:6]), sum(wins[6:])]
        report[label] = group
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, nargs="?", default=audit.HERE / "records")
    parser.add_argument("mirror", type=Path, nargs="?", default=audit.HERE / "mirror")
    args = parser.parse_args()
    compare(args.original, args.mirror)
