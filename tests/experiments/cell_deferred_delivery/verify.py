"""Validate persistent TCQ3 client state and both fixed service ledgers."""
import argparse
from collections import Counter
import hashlib
import importlib.util
from itertools import permutations
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "cell_contention_profiles"
SPEC = importlib.util.spec_from_file_location("cold", PREVIOUS / "verify.py")
cold = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cold)
ARMS = cold.ARMS
require = cold.require
CHUNKS, MANIFEST, PUBLISHED = 65535, 65536, 131072
FINISHED = CHUNKS | MANIFEST | PUBLISHED
PIN = "d3ddc0cab41989562e256caf628ca3cadc2d6b2a3c5760404ed15689a553844b"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chunks(word):
    return (word & CHUNKS).bit_count()


def pending(state):
    return sum(1 << i for i, word in enumerate(state) if word != FINISHED)


def check_window(window, phase, before, mask):
    require(window["phase"] == phase and window["pin"] == PIN, "phase and version")
    require(window["before"] == before and window["mask"] == mask, "resume state and selected IDs")
    require((window["request_ms"], window["overall_ms"], window["workers"], window["budget"])
            == (3000, 10000, 4, cold.LIMITED), "unchanged limits")
    require(0 < window["service_ns"] < window["process_ns"], "service timing")
    clients = window["clients"]
    active = [i for i in range(4) if mask & (1 << i)]
    require([c["id"] for c in clients] == active, "clients")
    require(min(c["start_ns"] for c in clients) == 0, "client time origin")
    require(len(window["after"]) == 4, "receiver count")
    accepted, overloaded = window["accepted"], window["overloaded"]
    require(0 <= overloaded <= accepted <= 64, "connection limits")
    n = accepted - overloaded
    require(0 <= window["peak"] <= min(4, n), "worker limits")
    require(window["completed"] <= window["read_slots"] <= min(n * 32, 128), "read slot limits")
    require(0 <= window["read_slots"] - window["completed"] <= n, "terminal read slots")
    frames = charged = successes = 0
    for i, (old, new) in enumerate(zip(before, window["after"])):
        require(type(new) is int and 0 <= new <= FINISHED and (old & new) == old, "cache lost state")
        require(new == 0 or new & MANIFEST, "chunks missing manifest")
        require(not new & PUBLISHED or new == FINISHED, "incomplete publication")
        if i not in active:
            require(new == old, "inactive client changed")
            continue
        c = clients[active.index(i)]
        require(0 <= c["start_ns"] and 0 < c["elapsed_ns"] <= window["process_ns"], "client time")
        added = chunks(new) - chunks(old)
        fetched_manifest = int(bool((new ^ old) & MANIFEST))
        frames += fetched_manifest + added
        cost = fetched_manifest * 820 + added * 16393
        if c["status"] == "published":
            successes += 1
            require(new == FINISHED, "success requires the exact output and cache")
            inventory = int(added > 0)
            frames += inventory
            cost += 11 * inventory
            require(c["receipt"] == {
                "cached": chunks(old), "downloaded": added, "payload": 16384 * added,
                "rx": cost, "dials": int(cost > 0), "requests": fetched_manifest + added + inventory,
                "rejected": 0,
            }, "successful native counters")
        else:
            require(c["status"] in ("io", "unavailable", "local_budget")
                    and new != FINISHED and c["receipt"] is None, "failure result")
        charged += cost
    require(charged <= window["sent"] <= window["budget"], "response charge")
    require(frames <= window["completed"], "complete frames")
    if successes == len(active):
        require((charged, frames) == (window["sent"], window["completed"]), "complete ledger")


def check(row, rnd, arm, policy):
    require((row["round"],row["arm"],row["policy"]) == (rnd,arm,policy), "schedule")
    first, second, offline = row["first"], row["second"], row["offline"]
    selected = [i for i in range(4) if policy == "all" or i != (rnd - 1) % 4]
    check_window(first, 1, [0]*4, sum(1 << i for i in selected))
    if policy == "all":
        # Reuse the original public four-client validator on the matching cold arm.
        clients = [dict(c, result=c["status"], chunks=chunks(word), manifest=bool(word & MANIFEST))
                   for c,word in zip(first["clients"], first["after"])]
        cold.check(dict(first, clients=clients, arm=arm, round=rnd, profile=3),
                   (rnd,arm,3,4,cold.LIMITED))
    check_window(second, 2, first["after"], pending(first["after"]))
    require(second["after"] == offline["state"], "post-exit state")
    expected = [(i,p) for i,word in enumerate(second["after"]) if word == FINISHED for p in (0,1)]
    require([tuple(r[:2]) for r in offline["reads"]] == expected, "repeat read coverage")
    for item in offline["reads"]:
        require(0 < item[2] <= offline["process_ns"] and item[3:] == [16,0,0,0],
                "offline cache or network counters")


def read(folder):
    meta = json.loads((folder / "metadata.json").read_text())
    with (PREVIOUS / "capacity-01.jsonl").open() as stream:
        old = json.loads(next(stream))
    require(meta["format"] == "M09 TCQ3 two-window delivery v1", "format")
    require(meta["lock_sha256"] == old["cargo_lock_sha256"]
            and meta["patch_sha256"] == old["patch_sha256"], "original inputs")
    require(meta["retained_rlib_sha256"] in (None, old["rlib_sha256"]), "library identities")
    require(meta["probe_sha256"] == digest(HERE / "delivery.rs")
            and meta["runner_sha256"] == digest(HERE / "run.py"), "probe or runner changed")
    require(set(meta["binary_sha256"]) == set(ARMS)
            and len(set(meta["binary_sha256"].values())) == 3, "distinct binaries")
    parts = [folder / f"part-{i}.jsonl" for i in range(1,7)]
    require(meta["parts"] == {p.name:digest(p) for p in parts}, "record digest")
    records = []
    for p in parts:
        rows = [json.loads(line) for line in p.read_text().splitlines()]
        require(len(rows) == 12, "two complete rounds per part")
        records.extend(rows)
    orders = list(permutations(ARMS))
    for idx, row in enumerate(records):
        rnd, pos = divmod(idx, 6)
        arm = orders[rnd % 6][pos // 2]
        policy = ("all", "reserve")[(rnd + pos) % 2]
        try:
            check(row, rnd, arm, policy)
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f"bad record {idx} {arm} {policy}") from error
    return records


def summarize(rows):
    first = [r["first"] for r in rows]
    second = [r["second"] for r in rows]
    reads = [z for r in rows for z in r["offline"]["reads"]]
    select = lambda w: [c for win in w for c in win["clients"]]
    wall = lambda w: max(c["start_ns"] + c["elapsed_ns"] for c in w["clients"])
    missing = lambda w: sum(pending(s["after"]).bit_count() for s in w)
    offers = len(rows) * 4
    retried = select(second)
    recovered = Counter()
    for a,b in zip(first,second):
        for c in b["clients"]:
            i = c["id"]
            group = ("deferred" if not a["mask"] & (1 << i)
                     else "cached" if chunks(a["after"][i]) else "other_failure")
            recovered[group + "_attempts"] += 1
            recovered[group + "_published"] += int(c["status"] == "published")
    return dict(
        offers=offers, first_started=len(select(first)), first_published=offers-missing(first),
        first_failed=len(select(first))-(offers-missing(first)), first_deferred=offers-len(select(first)),
        first_response_bytes=sum(s["sent"] for s in first),
        first_retained_blocks=sum(chunks(x) for s in first for x in s["after"]),
        second_started=len(retried), second_published=missing(first)-missing(second),
        second_response_bytes=sum(s["sent"] for s in second),
        second_retained_hits=sum(c["receipt"]["cached"] for c in retried if c["receipt"]),
        second_downloaded_blocks=sum(c["receipt"]["downloaded"] for c in retried if c["receipt"]),
        recovered=dict(recovered), published_by_end=offers-missing(second), unfinished=missing(second),
        offline_reads=len(reads), offline_received=sum(r[-1] for r in reads),
        first_median_burst_ms=median(map(wall,first))/1e6, second_median_burst_ms=median(map(wall,second))/1e6,
        median_sum_of_bursts_ms=median(wall(a)+wall(b) for a,b in zip(first,second))/1e6,
        max_client_ms=max(c["elapsed_ns"] for c in select(first+second))/1e6,
        max_service_ms=max(w["service_ns"] for w in first+second)/1e6,
        clients_over_overall=sum(c["elapsed_ns"]>10**10 for c in select(first+second)),
        service_windows_over_overall=sum(w["service_ns"]>10**10 for w in first+second),
        total_response_bytes=sum(s["sent"] for s in first+second),
        accepted=sum(s["accepted"] for s in first+second),
        overloaded=sum(s["overloaded"] for s in first+second))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=HERE / "observations")
    rows = read(parser.parse_args().folder)
    print(json.dumps({arm: {policy: summarize([r for r in rows if r["policy"] == policy
                         and (arm == "overall" or r["arm"] == arm)]) for policy in ("all","reserve")}
                      for arm in ("overall", *ARMS)}, indent=2))
