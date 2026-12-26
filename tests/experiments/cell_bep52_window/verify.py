"""Validate source isolation, weights, costs, request windows and paired order offline."""
import argparse
import base64
from collections import Counter, defaultdict
import importlib.util
import json
from pathlib import Path
import statistics
import zlib

import run_window as experiment
from run_window import HERE, SCALE, check, compact, sha

spec = importlib.util.spec_from_file_location("scale_checker", SCALE/"verify.py")
scale = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scale)

MIB = 1048576
ORIGINAL = "e84ad3522aba3b5b17251cb5aca6fe028421baf521f1cadb97e59046e8181941"
CONFIG = [(0, 0), (1, 1000), (2, 0), (4, 1000), (1, 0), (2, 1000), (4, 0)]


def source_check(meta, work, cache):
    check(sha(SCALE/"verify.py") == ORIGINAL and meta["scripts"] == experiment.scripts()
          and meta["sources"] == experiment.probe.source_id() and meta["snapshot"] == experiment.probe.SNAP
          and (meta["jobs"], meta["nice"]) == (1, 10) and meta["rustc"].startswith("rustc 1.95.0 "),
          "original source profile")
    from hashlib import sha256
    src = Path("src")/experiment.PEER
    extra = src.parent/"window.rs"
    inventory = meta["artifacts"]
    check(set(inventory) == {str(src), str(extra), "scale.rs", "control", "candidate", "libtest_window.rlib"}
          and inventory[str(src)] == sha256(experiment.candidate().encode()).hexdigest()
          and inventory[str(extra)] == sha(HERE/"window.rs") and inventory["scale.rs"] == sha(SCALE/"scale.rs")
          and inventory["control"] != inventory["candidate"]
          and set(meta["linked"]) == set(experiment.probe.LIBS) | set(experiment.DIRECT)
          and all(len(bytes.fromhex(d)) == 32 for d in [*inventory.values(), *meta["linked"].values()]),
          "isolated loop build")
    if work:
        check(inventory == experiment.artifacts(work) and
              meta["linked"] == {n: sha(p) for n, p in experiment.libraries((cache or work).resolve()).items()},
              "binary identity")
        def tree(path):
            return {p.relative_to(path): sha(p) for p in path.rglob("*") if p.is_file()}
        expected = tree(experiment.M09)
        expected[experiment.PEER] = inventory[str(src)]
        expected[experiment.PEER.parent/"window.rs"] = inventory[str(extra)]
        check(tree(work/"src") == expected, "only the declared local edits")


def queue(case, row, iterator, total):
    depth, floor = case["depth"], case["delay"]*1000
    parked = elapsed = accepted = 0
    for _, _, _, payload, server in row["tally"]["rows"]:
        if not server[0] or not depth:
            continue
        d, us, bins, n, aggregate, low, middle, tail, high, slept, duration = next(iterator)
        check(d == depth and us*1000 == floor and n == server[4]-4, "member frames and settings")
        # Exactly the observed workload, without repeated pieces or sparse gaps within a requested piece.
        sizes = [min(MIB, payload-j) for j in range(0, payload, MIB)]
        counts = [(size+16383)//16384 for size in sizes]
        expected = [0]*4
        for count in counts:
            for remaining in range(count, 0, -1):
                expected[min(remaining, depth)-1] += 1
        check(expected == bins and sum(bins) == n, "queue occupancy")
        check(floor <= low <= middle <= tail <= high < 5*10**9 and 0 < n*low <= aggregate <= n*high
              and aggregate <= depth*duration and 0 <= slept <= duration and (floor or not slept),
              "per-request clock bounds")
        # The application gate applies after send. Replies are retired in order and each storage
        # chunk starts with an empty queue. A short final chunk also costs at least one gate.
        waves = sum((c+depth-1)//depth for c in counts)
        check(waves*floor <= duration and slept <= aggregate, "piece-local time floor")
        elapsed += duration
        parked += slept
        accepted += n
        total.update(measured_connections=1, measured_blocks=n)
    check(elapsed < row["ns"][2] and parked <= elapsed, "nested fetch time")
    return parked, accepted


def samples(ns):
    n = len(ns)
    check(n == 21, "replication")
    return [round(t/1e6, 3) for t in
            (sum(ns)/n, statistics.median(ns), sorted(ns)[(95*n+99)//100-1], max(ns))]


def rounds(folder):
    for number in range(21):
        path = folder/f"round-{number:02d}.txt"
        yield path, json.loads(zlib.decompress(base64.b64decode(path.read_bytes().strip(), validate=True)))


def limits():
    # Unit-duration requests. Start immediately when a slot becomes free.
    # A chunk must finish before the next can start.
    def ticks(count, depth):
        done = []
        for i in range(count):
            issue = done[i-depth] if i >= depth else 0
            done.append(issue+1)
        direct = (count+depth-1)//depth
        check(done[-1] == direct, "ideal per-piece queue bound")
        return direct
    for n in range(1, 257):
        for width in (1, 2, 4):
            ticks(n, width)
    def waves(whole, width):
        # One short Base tail plus Adapter, Configuration and environment.
        return whole*ticks(64, width)+4
    sample = {d: [waves(16, d), 1, waves(16, d)-4] for d in (1, 2, 4)}
    one = {d: waves(1024, d)*10 for d in (1, 2, 4)}
    first = next(d for d in range(1, 65) if waves(1024, d)*10 < 30000)
    check(first == 32 and waves(1024, 64)*100 > 30000, "conditional 1 GiB time floor")
    return dict(gate_1ms_minimum_ms=sample, one_gib_10ms_minimum_ms=one,
                one_gib_10ms_necessary_depth_under_30s=first)


def verify(folder, work=None, cache=None):
    meta = json.loads((folder/"receipt.json").read_bytes())
    source_check(meta, work, cache)
    check(len(meta["rounds"]) == 21, "round count")
    # Do not allocate a second 16 MiB fixture per observation.
    generated = {k: v for k, v in scale.files() if k[:2] == (MIB, True)}
    tally, fixed, intervals, peaks = Counter(), {}, defaultdict(list), []
    native, local = {}, defaultdict(list)
    order_counts = Counter()
    for i, (path, cases) in enumerate(rounds(folder)):
        check(meta["rounds"][path.name] == sha(path) and len(cases) == 7, "round digest")
        group, rotation = divmod(i, 7)
        base = CONFIG[::-1] if group == 1 else CONFIG
        for slot, case in enumerate(cases):
            arm = case["depth"], case["delay"]
            check(arm == base[(rotation+slot) % 7] and case["piece"] == MIB and case["split"] is True
                  and case["reverse"] == bool(i % 2), "balanced order and cache sequence")
            order_counts[arm, slot] += 1
            peaks.append(case["rss_kib"])
            local[arm].append((case["elapsed"], case["cpu_us"]*1000))
            scale.trace(case, generated, fixed, intervals, tally)
            stream = iter(case["connections"])
            for row in case["reads"]:
                phase = row["change"]
                key = (phase, case["reverse"])
                baseline = {k: v for k, v in row.items() if k != "ns"}
                check(native.setdefault(key, baseline) == baseline,
                      "all source and receiver ledgers, weights and cache state unchanged")
                parked, accepted = queue(case, row, stream, tally)
                check(accepted == ([1028, 1, 1024][phase] if arm[0] else 0), "gate count")
                pub, start, fetch, complete, auth, typed = row["ns"]
                local[arm, phase].append((fetch, typed, parked, complete, auth, pub))
            check(next(stream, None) is None, "all connection clocks accounted")
    check(len(order_counts) == 49 and set(order_counts.values()) == {3} and len(native) == 6,
          "participant order and complete histories")
    check(tally["transfers"] == 441 and tally["blocks"] == 2053*147
          and tally["measured_blocks"] == 2053*126 and tally["measured_connections"] == 756,
          "overall coverage")
    table = []
    process = []
    for arm in sorted(CONFIG, key=lambda a: a[::-1]):
        elapsed, cpu = zip(*local[arm])
        process.append([*arm, samples(elapsed), samples(cpu)])
        for phase in (0, 1, 2):
            rows = local[arm, phase]
            fetch, typed, parked, complete, auth, pub = zip(*rows)
            ref = local[(1, arm[1]), phase]
            wins = sum(y < x[1] for x, y in zip(ref, typed, strict=True))
            body = [16777444, 128, 16777216][phase]
            fetched = round(len(rows)*body*1e9/sum(fetch))
            logical = round(len(rows)*16*MIB*1e9/sum(typed))
            table.append(dict(depth=arm[0], floor_us=arm[1], change=phase, fetch_ms=samples(fetch),
                              receiver_ms=samples(typed), gated_ms=samples(parked), faster=wins,
                              complete_ms=samples(complete), authorized_ms=samples(auth),
                              publish_ms=samples(pub), fetch_Bps=fetched, typed_logical_Bps=logical))
    return dict(status="PASS", totals=tally, process=process, max_rss_kib=max(peaks),
                fs=meta["filesystem"], table=table, model=limits())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--work", type=Path)
    p.add_argument("--cached", type=Path)
    a = p.parse_args()
    print(compact(verify(a.records, a.work, a.cached)).decode())
