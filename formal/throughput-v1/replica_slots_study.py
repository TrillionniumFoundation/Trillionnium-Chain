"""Project the retained SmolLM record counts into explicit hypothetical placements."""
from dataclasses import asdict
import json
from pathlib import Path
from math import prod

import cell_model_metrics as cell
from replica_slots import assign, minimum_window, outages, schedules

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "evidence/pon-throughput-20261108/cell-model/input-manifest.json"
PIN = "9e3c64afcd03bb17ac8746d1146a98c78d214000ccaf71ed2aed0ea96a6a3d25"
PAIRS = (3, 5, 9, 6, 10, 12)


def study():
    manifest, raw = cell.load_bundle(FIXTURE, PIN)
    record = cell.project(manifest, raw)
    members = cell.parse(raw["actual/research-result.json"])["transport"]["members"]
    jobs = [(m["name"], j) for m in members for j in range(m["pack"]["chunks"])]
    if len(jobs) != manifest["expected_release"]["chunks"] or len(set(jobs)) != len(jobs):
        raise ValueError("release coverage")
    layouts = {
        "pair_by_member": tuple(PAIRS[i % 6] for i, m in enumerate(members)
                                for _ in range(m["pack"]["chunks"])),
        "pair_by_chunk": tuple(PAIRS[i % 6] for i in range(len(jobs))),
        "triple_by_chunk": tuple(15 ^ (1 << (i % 4)) for i in range(len(jobs))),
    }
    results = []
    for rates in [(3, 3, 3, 3), (1, 2, 4, 5)]:
        # A heuristic for this fixture, not a generally optimal placement.
        weights = [prod(r for d, r in enumerate(rates) if pair & (1 << d))
                   for pair in PAIRS]
        cycle = [p for i in range(max(weights)) for p, w in zip(PAIRS, weights) if i < w]
        layouts["weighted_pair"] = tuple(cycle[i % len(cycle)] for i in range(len(jobs)))
        for name, holders in layouts.items():
            for losses in (0, 1, 2):
                window = minimum_window(holders, rates, 12, losses)
                verified = 0
                if window.ticks is not None:
                    for offline in outages(len(rates), losses):
                        mapping = assign(holders, rates, 12, window.ticks, offline)
                        if mapping is None:
                            raise ValueError("nonconstructive bound")
                        batches = schedules(mapping, rates, 12, window.ticks)
                        if sorted(j for row in batches for j in row) != list(range(len(jobs))):
                            raise ValueError("missing job")
                        for row in batches:
                            if len(row) > 12 or any(
                                sum(mapping[j] == d for j in row) > r for d, r in enumerate(rates)
                            ):
                                raise ValueError("slot quota")
                            if not all(holders[j] & ~offline & (1 << mapping[j]) for j in row):
                                raise ValueError("unavailable assignment")
                        verified += 1
                short = len(jobs) if window.ticks is None else window.ticks - 1
                if assign(holders, rates, 12, short, window.offline) is not None:
                    raise ValueError("witness did not bind")
                results.append(dict(layout=name, rates=rates, losses=losses,
                                    copy_slots=sum(m.bit_count() for m in holders),
                                    window=asdict(window), verified_schedules=verified))
    return {"scope": "hypothetical equal-slot schedule on historical chunk counts only",
            "input_sha256": PIN, "cohort": manifest["expected_release"],
            "input_records": record["raw_file_count"], "receiver_slots_per_tick": 12,
            "wan_time_seconds": None, "observed_custody": False,
            "qualification": "HOLD_NO_GO", "results": results}


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
