"""Rebuild proposal contacts, partitions, size counts and transfer decisions from public receipts."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

LOCK = "82e6ed897259c2e8d2b041f320c565d7bc3b657d428c0a6a59cb656c4d55e5ed"
SCORE = "2e8c4c63ed8d56fdfb0d6360a7416d6a5c72f58ee844ee8484b00f465cf90599"
NAMES = ("claude", "gpt", "mini", "o4")
METHODS = ("local", "source", "pool", "random", "selected")
SIZES = (1, 2, 4, 8)
CONDITIONS = {**{"fixed_"+str(i): i for i in SIZES}, **{"more_"+str(i): i for i in SIZES[:-1]}}


def require(ok, name):
    if not ok:
        raise ValueError(name)


def pinned(folder, path, digest):
    raw = (folder/path).read_bytes()
    require(sha256(raw).hexdigest() == digest, path)
    return raw


def contacts(active, seed, tick):
    def key(block):
        args = ["contacts-v1", seed, tick, block]
        data = json.dumps(args, separators=(",", ":")).encode()
        return sha256(data).digest(), block
    seq = sorted(active, key=key)
    edges = set()
    for i, j in combinations(range(len(seq)), 2):
        if min(j-i, len(seq)-j+i) <= 2:
            edges.add(tuple(sorted((seq[i], seq[j]))))
    return edges


def inspect(trace, width, seed):
    n = 3*width
    active = {(i,): 0 for i in range(n)}
    events = trace["history"]
    count = changes = offered = 0
    seen = set()
    require(len(trace["rounds"]) == 2*(n-1).bit_length(), "round limit")
    for tick, row in enumerate(trace["rounds"]):
        possible = contacts(active, seed, tick)
        m = len(active)
        require(len(possible) == m*min(m-1, 4)//2 == row[0], "degree")
        count += len(possible)
        seen.update(possible)
        offered += row[1]
        chosen = [(tuple(a), tuple(b)) for k, a, b in events if k == tick]
        require(row[2] == len(chosen) and 0 <= row[2] <= row[1] <= row[0]
                and bool(row[2]) == bool(row[1]), "proposal counts")
        require(len(set(b for e in chosen for b in e)) == 2*len(chosen), "overlap")
        for pair in chosen:
            require(pair in possible, "contact missing")
            a, b = pair
            depth = 1+max(active.pop(a), active.pop(b))
            active[tuple(sorted(a+b))] = depth
            changes += 1
    require(count == trace["candidates"] and changes == len(events) == n-len(active), "merge totals")
    require([list(k) for k in sorted(active)] == trace["parts"], "members")
    cross = [g for g in active if len({j//width for j in g}) > 1]
    require(trace["cross"] == len(cross) and trace["cross_leaves"] == sum(map(len, cross)), "owners")
    a, b, v = (Q(trace[k]) for k in ("start", "end", "gain"))
    require(0 <= a <= b <= 1 and b-a == v and bool(changes) == bool(v), "net gain")
    return dict(contacts=count, distinct=len(seen), viable=offered, selected=changes,
                components=len(active), depth=max(active.values()), cross=len(cross),
                mixed_members=sum(map(len, cross)), calibration=v, members=n)


def partition(fold, held):
    require(set(fold) == set(CONDITIONS), "conditions")
    names = [v for v in NAMES if v != held]
    end = fold["fixed_8"]["counts"]
    require(len(end) == 24 and all(type(x) is int and x > 0 for x in end), "base shards")
    records = {}
    for name, entry in fold.items():
        width = CONDITIONS[name]
        leaves = []
        for k in range(3):
            row = end[k*8:k*8+8]
            leaves.extend(row[:width] if name.startswith("more_") else
                          [sum(row[j::width]) for j in range(width)])
        require(leaves == entry["counts"] and names == entry["sources"], "sample budget")
        require(len(entry["runs"]) == 4 and len({r["start"] for r in entry["runs"]}) == 1, "seeds")
        records[name] = [inspect(trace, width, seed) for seed, trace in enumerate(entry["runs"])]
    return records


def assess(item):
    table = item["scores"]
    require(set(table) == set(CONDITIONS), "curve")
    n = Q(table["fixed_8"]["pool"]["positions"])
    require(n > 0 and n.denominator == 1, "positions")
    for name, bank in table.items():
        require(set(bank) == set(METHODS), "methods")
        for method, stats in bank.items():
            full, tools, hits, p = (Q(stats[k]) for k in ("full", "tools", "hits", "positions"))
            repeat = 48 if method == "random" else 4 if method == "selected" else 1
            require(p == n and 0 <= full <= 1 and 0 <= tools <= 1 and 0 <= hits <= n
                    and (hits*repeat).denominator == 1, "rates")
            if name.startswith("fixed_") and method in ("pool", "source"):
                require(stats == table["fixed_8"][method], "fixed data")
        if CONDITIONS[name] == 1:
            require(bank["local"] == bank["source"], "one cell per source")
    terminal = table["fixed_8"]
    delta = {k: Q(terminal["selected"]["full"])-Q(terminal[k]["full"]) for k in METHODS[:-1]}
    wins = {k: v > 0 for k, v in delta.items()}
    rises = {}
    for track in ("fixed", "more"):
        path = [track+"_"+str(s) for s in SIZES[:-1]]+["fixed_8"]
        curve = [Q(table[k]["selected"]["full"]) for k in path]
        rises[track] = curve == sorted(curve)
    require(rises == item["monotone"] and wins == item["wins"], "claimed advantages")
    return dict(deltas=delta, wins=wins, monotone=rises, all_controls=all(wins.values()),
                positions=int(n), random_hit_delta=Q(terminal["selected"]["hits"])-Q(terminal["random"]["hits"]))


def totals(runs):
    return dict(experiments=len(runs), depth=max(r["depth"] for r in runs),
                calibration=sum(r["calibration"] for r in runs)/len(runs),
                with_cross=sum(bool(r["cross"]) for r in runs),
                **{k: sum(r[k] for r in runs) for k in
                   ("contacts", "distinct", "viable", "selected", "components", "mixed_members", "members")})


def run(folder):
    lock = json.loads(pinned(folder, "grow_lock.json", LOCK))
    scores = json.loads(pinned(folder, "grow_score.json", SCORE))
    require(scores["lock"] == LOCK, "lock binding")
    for name, expected in lock["files"].items():
        pinned(folder, name, expected)
    targets, runs = {}, {k: [] for k in CONDITIONS}
    training = {}
    for domain in ("airline", "retail"):
        for held in NAMES:
            tag = domain+"_"+held
            records = json.loads(pinned(folder, "grow_"+tag+".json", lock["records"][tag]))
            for key, values in partition(records, held).items():
                runs[key].extend(values)
            terminal = records["fixed_8"]
            for i, teacher in enumerate(terminal["sources"]):
                shards = terminal["counts"][8*i:8*i+8]
                require(training.setdefault(domain+"_"+teacher, shards) == shards, "shared source")
            targets[tag] = assess(scores["folds"][tag])
    require(set(targets) == set(lock["records"]) == set(scores["folds"]), "target inventory")
    n = sum(v["positions"] for v in targets.values())
    winners = {k: sum(v["wins"][k] for v in targets.values()) for k in METHODS[:-1]}
    increases = {k: sum(v["monotone"][k] for v in targets.values()) for k in ("fixed", "more")}
    passed = sum(v["all_controls"] for v in targets.values())
    require(increases == scores["monotone"] and passed == scores["all_controls"], "gate")
    return dict(inputs=dict(lock=LOCK, score=SCORE), traces={k: totals(r) for k, r in runs.items()},
                targets=targets, total=totals([v for batch in runs.values() for v in batch]),
                training_counts=[sum(sum(row[:s]) for row in training.values()) for s in SIZES],
                independent_test_positions_claimed=False, unique_panel_positions=n, wins=winners,
                monotone=increases, pass_count=passed, passing_all=passed == len(targets),
                net_random_hits=sum(v["random_hit_delta"] for v in targets.values()),
                permits_acceptance_or_payment=False)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, default=str, indent=2))
