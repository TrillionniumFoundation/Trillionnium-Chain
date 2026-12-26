"""Replay all quotas, complete-client identities and results of a reservation experiment."""
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("reservations", HERE / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def check(condition, why):
    if not condition:
        raise ValueError(why)


def collect(path):
    meta = json.loads((path / "metadata.json").read_text())
    check(meta["probe_sha256"] == hashlib.sha256(run.probe()).hexdigest(), "source")
    files = [run.ROOT / "trillionnium/Cargo.lock", HERE / "run.py",
             run.ROOT / "formal/throughput-v1/release_admission.py",
             run.ROOT / "formal/throughput-v1/release_capacity.py", *run.bursts.PATCHES.values()]
    check(meta["inputs"] == {str(p.relative_to(run.ROOT)): run.digest(p) for p in files}, "inputs")
    check(set(run.ARMS) == set(meta["binary_sha256"]) and
          len(set(meta["binary_sha256"].values())) == 3, "binary identities")
    if isinstance(meta["links"], dict):
        prev = HERE.parent / "cell_contention_profiles/capacity-01.jsonl"
        libs = json.loads(prev.read_text().splitlines()[0])["rlib_sha256"]
        check(meta["links"]["rlib_sha256"] == libs, "capacity library hashes")
    parts = [path / f"part-{i}.jsonl" for i in range(1, 4)]
    check(meta["parts"] == {f.name: run.digest(f) for f in parts}, "raw observations")
    rows = []
    for f in parts:
        block = [json.loads(s) for s in f.read_text().splitlines()]
        check(len(block) == 48, "incomplete part")
        rows.extend(block)
    return summarize(rows)


def summarize(rows):
    check(len(rows) == 144, "wrong observation count")
    groups = {}
    for r, (i, arm, profile, mask) in zip(rows, run.schedule()):
        check((r["round"], r["arm"], r["profile"], r["mask"]) == (i, arm, profile, mask), "order")
        policy = "unreserved" if mask == 15 else "reserved"
        ids = [k for k in range(4) if mask & (1 << k)]
        clients = r["clients"]
        check([c["id"] for c in clients] == ids, "client set")
        check(len(ids) == (4 if policy == "unreserved" else 3), "admission count")
        check((r["budget"], r["workers"]) == (789357, 4), "resource control")
        check(r["accepted"] == len(ids) and r["overloaded"] == 0, "unexpected refusal")
        check(0 < r["peak"] <= len(ids) and 0 <= r["completed"] <= r["read_slots"] <= 128
              and r["read_slots"] - r["completed"] <= len(ids), "service counters")
        check(min(c["start_ns"] for c in clients) == 0, "origin")
        credited = complete = 0
        published = []
        for c in clients:
            check(0 <= c["chunks"] <= 16 and c["manifest"] is True, "cache")
            check(c["elapsed_ns"] > 0 and c["start_ns"] >= 0, "time")
            complete += 1 + c["chunks"]
            if c["result"] == "published":
                check(c["chunks"] == 16 and c["receipt"] == {
                    "dials": 1, "rejected": 0, "requests": 15 + profile,
                    "rx": run.COST[profile]}, "success receipt")
                credited += run.COST[profile]
                complete += profile - 2
                published.append(c["id"])
            else:
                check(c["receipt"] is None and c["result"] in ("io", "local_budget", "unavailable"),
                      "failure receipt")
                credited += 820 + c["chunks"] * 16393
        check(credited <= r["sent"] <= r["budget"] and complete <= r["completed"], "accounting")
        if len(published) == len(ids):
            check(credited == r["sent"] and complete == r["completed"], "exact ledger")
        groups.setdefault((arm, profile, policy), []).append((
            published, len(clients), r["sent"], max(c["start_ns"] + c["elapsed_ns"] for c in clients)))
    result = []
    for arm in run.ARMS:
        for p in (2, 3):
            pair = [groups[arm, p, method] for method in ("unreserved", "reserved")]
            wins = sum(len(a[0]) < len(b[0]) for a, b in zip(*pair))
            for policy, group in zip(("unreserved", "reserved"), pair):
                clients = Counter(k for s, *_ in group for k in s)
                total = sum(clients.values())
                sent = sum(t[2] for t in group)
                times = [t[3] for t in group]
                result.append(dict(arm=arm, profile=p, policy=policy, offers=48,
                    connections=sum(t[1] for t in group), published=total,
                    by_client=[clients[k] for k in range(4)], response_bytes=sent,
                    median_burst_ms=statistics.median(times) / 1e6,
                    published_mib_per_timed_second=total * 0.25e9 / sum(times),
                    paired_more_published_with_reservations=wins))
    return result


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "observations"),
                     indent=2))
