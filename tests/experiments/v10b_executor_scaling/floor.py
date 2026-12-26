"""Conditional upper bounds with an unchanged measured root step."""
import json
from statistics import median

from verify import HERE, CASES, verify_folder, verify_trial, check


def reconstruct():
    path = HERE / "observations"
    check(verify_folder(path) == json.loads((HERE / "summary.json").read_text()), "retained results")
    meta = json.loads((path / "receipt.json").read_text())
    batches = []
    for index, record in enumerate(meta["runs"]):
        check(index == record["process"], "position")
        raw = (path / f"run-{index}.jsonl").read_bytes()
        _, rows = verify_trial(raw, record, "rustix" in meta["linked"])
        batches.append(rows)
    return batches


def read(pairs):
    def metric(fn):
        return round(median(fn(p) for p in pairs), 5)

    return dict(
        pairs=len(pairs),
        share_at_eight=metric(lambda p: p[8][4] / p[8][2]),
        eight_over_four_speedup=metric(lambda p: p[4][2] / p[8][2]),
        eight_faster_than_four=sum(p[8][2] < p[4][2] for p in pairs),
        max_further_factor_with_root_fixed=metric(lambda p: p[8][2] / p[8][4]),
        max_factor_from_one_with_eight_root_fixed=metric(lambda p: p[1][2] / p[8][4]),
        double_from_eight_impossible_with_root_fixed=sum(2 * p[8][4] > p[8][2] for p in pairs),
    )


if __name__ == "__main__":
    trials = reconstruct()
    result = {k: read([p for t in trials for p in t[i]]) for i, k in enumerate(CASES)}
    print(json.dumps(result, indent=2, sort_keys=True))
