"""Read-only verification of source bindings, native observations and the finite proof."""
import json
from bounds import (advance, depth_bound, eligible_through, guaranteed, high_only,
                    need, require)
from enumerate_small import run
from native import HERE, digest, inputs, sha, tx_source

CASES = {
    "single": ([1]*8, [[4, 4096]]),
    "count": ([2, 3, 1, 2], [[4, 4096]]),
    "bytes": ([2, 3, 1, 2], [[8, 597]]),
    "vary": ([2, 3, 1, 2], [[4, 4096], [4, 398]]),
}


def receipt():
    prior, ledger = inputs()
    record = json.loads((HERE/"receipt.json").read_bytes())
    require(sha(HERE/"receipt.json") ==
            "5ed360f2ee9fb2be4cc432aaedf15b17b660e0d80dfecb48da4b3e84c154c52b", "receipt")
    for key in ("flags", "node_profile", "linked_sha256", "rustc"):
        require(prior[key] == record[key], "build detail " + key)
    require(record["exit"] == record["stderr_bytes"] == 0, "observer exit")
    require(digest(tx_source()) == record["transfers_sha256"], "transfer source")
    require(sha(HERE/"observer.rs") == record["observer_sha256"], "observer")
    require(sha(HERE/"observed.json") == record["stdout_sha256"], "observations")
    return ledger


def check_one(trial):
    label = trial["case"]
    sizes, caps = CASES[label]
    demands = [[r, 199*r] for r in sizes]
    require(trial["demand"] == demands and trial["reopened"] is True, "group demand / reopen")
    require(len(set(trial["groups"])) == len(trial["groups"]) == len(demands), "group IDs")
    require(len(set(trial["tx"])) == len(trial["tx"]) == 8, "transaction IDs")
    lo, hi = caps[-1], caps[0]
    width, q = len(caps), 1
    pack = guaranteed(demands, lo, hi, width, q)
    coarse = high_only(need(demands, hi), width, q)
    require(eligible_through(0, pack, 1000), "expiry")
    # Only these short, fixed development histories are tested for constant
    # credits. Both required and attained work are independently checked below.
    depth = depth_bound(6, 6, 2, 2, 2, 1, 2)
    k = wire = calls = 0
    heights = []
    first = [None] * 8
    records = []
    for h, row in enumerate(trial["rows"], 1):
        cap = caps[(h-1) % len(caps)]
        require(h == row["h"] and cap == row["cap"], "budget schedule")
        end = advance(demands, k, cap)
        require(end-k == row["groups"], "packing")
        n = sum(sizes[k:end])
        heights.extend([h] * n)
        k = end
        records.append(n)
        require(row["wire"] == 49508 + 201*n, "fixture wire length")
        wire += row["wire"]
        require(len(row["obs"]) == len(heights), "observation count")
        for i, values in enumerate(row["obs"]):
            t, d, w, required, ok = values
            require(t == heights[i] and d == h-t, "inclusion and depth")
            require(w == 2*d and required == 12, "work history")
            require(ok == int(d >= 6 and w >= required), "confirmation")
            if ok and first[i] is None:
                first[i] = h
            calls += 1
    require(len(heights) == 8 and max(heights) == pack, "witness of latest inclusion")
    require(first == [h + depth for h in heights], "first successful observations")
    require(max(first) == len(trial["rows"]) == pack+depth, "fixture cutoff")
    return {"transactions_by_height_through_inclusion": records[:pack],
            "first_confirmed_heights": first, "inclusion_heights": heights,
            "latest_inclusion_bound": pack, "high_only_bound": coarse,
            "last_first_confirmation": max(first), "wire_through_confirmation": wire,
            "query_rows_per_owner_before_reopen": calls}


def compare(trials):
    require(len(trials) == 8, "history count")
    require(len({tuple(t["tx"]) for t in trials}) == 1, "same transfers")
    require(len({tuple(t["groups"]) for t in trials if t["case"] != "single"}) == 1,
            "same groups")
    results = {}
    for i, label in enumerate(CASES):
        a, b = trials[i], trials[i + 4]
        require(a["case"] == label and a["auth"] is False and b["auth"] is True,
                "owner and case")
        require({**a, "auth": True} == b, "owner replay disagreement")
        results[label] = check_one(a)
    return results


def summary():
    ledger = receipt()
    trials = json.loads((HERE/"observed.json").read_bytes())
    return {"business_liveness": ledger, "native_histories": len(trials),
            "native_by_case_per_owner_order": compare(trials), "finite": run()}


if __name__ == "__main__":
    current = summary()
    require(current == json.loads((HERE/"summary.json").read_bytes()), "summary mismatch")
    print("PASS: eight development histories, finite checks, unchanged open ledger.")
