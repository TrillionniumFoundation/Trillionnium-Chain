"""Offline independent accounting of signed-input lifetimes and selected public reads."""
import argparse
from collections import Counter
import json
from pathlib import Path

from experiment import (HERE, WINDOW, build, check, code, compact, decision, h, old,
                        reference, sha)

CACHE = [14695, 6, 9]
ZERO = [0, 0, 0]
FULL = [1, 10204, 5]
TIMES = range(120, 143)


def schedule(u, v):
    return [[(120, 129, False), (v, 137, False), (138, 150, False)],
            [(120, 126, False), (u, 140, False), (131, 140, True)]]


def status(table, role, now):
    seq = sum(start <= now for start, _, _ in table[role])
    begin, stop, withdrawn = table[role][seq-1]
    if now >= 141:
        return seq, "key-expiry"
    if not begin <= now < stop:
        return seq, "lifetime"
    if withdrawn:
        return seq, "withdrawn"
    return seq, "current"


def bounds():
    score = Counter()
    for u in range(123, 131):
        for v in range(127, 137):
            table, selected, good = schedule(u, v), None, 0
            for now in TIMES:
                target = int(122 <= now < 131)
                if status(table, target, now)[1] == "current":
                    selected = target
                good += int(status(table, selected, now)[1] == "current")
            check(good == 20-max(0, u-126)-max(0, v-131), "coverage formula")
            score[good] += 1
    return dict(pairs=sum(score.values()), minimum=min(score), maximum=max(score),
                at_maximum=score[max(score)])


def stage(raw, pkg, idx, prior):
    files, owner = pkg["files"], pkg["owner"]
    ports, payload, sent = [], 0, 0
    slots = [0] if idx else list(range(5))
    k = len(slots)
    for slot, server in zip(slots, raw["sources"], strict=True):
        ready = server["ready"]
        f, port = files[slot], ready["port"]
        check(ready["slot"] == slot and ready["id"] == f["key"].hex() and
              ready["cache"] == reference.inventory([f], files) and port not in ports
              and 0 < port <= 65535, "isolated seed")
        ports.append(port)
        size = len(f["data"])+10*k+9
        check(server["ledger"] == [1, 1, 0, k+2, k+1, size] and size <= 8192 and k+2 <= 8
              and server["input"] == len(compact(old.source_input(files, slot))), "server")
        payload += len(f["data"])
        sent += size
    r = raw["receipt"]
    check(r["cache"] == [reference.inventory(prior), reference.inventory(prior, files),
                         reference.inventory(prior+files)] and r["readback"] == [5, 10204, 5]
          and r["transport"] == [k, k*(k+1), sent, 5-k, k, payload, 0] and sent <= 16384
          and r["suppliers"] == sorted(ports)
          and raw["input"] == len(compact(dict(owner=owner, ports=ports))), "TCQ3 transfer")
    a, b, c = r["ns"]
    check(0 < a < b <= c < 15_000_000_000 and b-a < 10_000_000_000, "bounded timing")
    return Counter(tcp=k, requests=k*(k+1), payload=payload, wire=sent+43*k*k+37*k)


def verify_case(data, arm, mode, items, pins, predictions, seen, totals):
    check(data["arm"] == arm and data["mode"] == mode, "paired order")
    table = schedule(125, 128) if mode == "early" else schedule(128, 133)
    owners = [items[i]["owner"] for i in (0, arm)]
    pair = [pins[i] for i in (0, arm)]
    keys = [h(compact(predictions[i])).hex() for i in (0, arm)]
    check(data["panels"] == {k: predictions[i] for k, i in zip(keys, (0, arm), strict=True)},
          "independent H, A and B predictions")
    check(data["documents"] == 2*2047+6*3573 and len(bytes.fromhex(data["cas_hash"])) == 32
          and min(data["store"], data["cas_files"], data["elapsed_ns"]) > 0, "host accounting")
    prior = []
    for j, (idx, raw) in enumerate(zip((0, arm), data["fetched"], strict=True)):
        totals.update(stage(raw, items[idx], j, prior))
        prior += items[idx]["files"]
    check(reference.inventory(prior) == CACHE, "retained two-version CAS")
    counts = {}
    def count(op, obj, newline=0):
        c = counts.setdefault(op, [0, 0])
        c[0] += 1
        c[1] += len(compact(obj))+newline
    def new(digest):
        check(digest not in seen and len(bytes.fromhex(digest)) == 32, "fresh public artifacts")
        seen.add(digest)
    for slot, (pin, messages) in enumerate(zip(data["roster"], data["grants"], strict=True)):
        check(pin[0] == 2047, "roster width")
        new(pin[1])
        for seq, (expected, event) in enumerate(zip(table[slot], messages, strict=True), 1):
            check(event[:-1] == [seq, *expected, 3573], "authority timeline")
            new(event[-1])
            count("issue", dict(now=expected[0], until=expected[1], withdrawn=expected[2]), 1)
    check(len(data["roster"]) == 2, "two publishers")
    def req(slot, t, obj):
        seq, _ = status(table, slot, t)
        return dict(obj, sequence=seq, roster=data["roster"][slot][1],
                    statement=data["grants"][slot][seq-1][-1], now=t)
    floor = reference.initial(items[0]["meta"], pair[0])
    count("catalog", dict(parent=owners[0], candidates=owners))
    visits = [dict(scan=reference.scan(p, 120), result=reference.evidence(p).hex()) for p in pair]
    check(data["catalog"] == dict(cache=CACHE, floor=floor.hex(), visits=visits), "catalog")
    totals.update(scans=2, attempts=2)
    check(data["withdrawal"] == dict(cache=CACHE, revision=2, usage=ZERO,
                                     value=None, status="withdrawn"), "withdrawal before rollback")
    totals.update(attempts=1, withdrawal_checks=1)
    times = [120, 122, 131] if mode == "early" else [120, 122, 131, 132, 133]
    check([a[0] for a in data["actions"]] == times, "decision checks")
    events = {t: (slot, result) for t, slot, result in data["actions"]}
    rev, active, answers, trace, views = 0, None, Counter(), [], {}
    for t, sample in zip(TIMES, data["reads"], strict=True):
        if t == 131:
            count("withdrawal", req(1, t, dict(parent=owners[0], chosen=owners[1], floor=floor.hex())))
        if t in events:
            slot, observed = events[t]
            check(slot == int(t == 122), "decision target")
            request = req(slot, t, decision(owners[0], owners[slot], rev+1, floor.hex()))
            count("decide", request)
            _, state = status(table, slot, t)
            ok = state == "current"
            value = None
            if ok:
                rev += 1
                floor, proof = reference.transition(floor, rev, request, pair[slot])
                value = [floor.hex(), proof.hex()]
                active = slot
                trace.append(floor)
            check(observed == dict(status=state, revision=rev, usage=FULL if ok else ZERO,
                                   cache=CACHE, value=value), "exact decision or no change")
            totals.update(attempts=1, actions=int(ok), scans=int(ok), deferred=int(not ok))
        views[t] = (active, rev, floor.hex())
        seq, state = status(table, active, t)
        ok = state == "current"
        count("read", req(active, t, dict(parent=owners[0], chosen=owners[active], floor=floor.hex())))
        check(sample == [t, active, seq, rev, state, FULL if ok else ZERO, CACHE,
                         keys[active] if ok else None], "read decision and callback")
        answers.update([state])
        totals.update(attempts=1, reads=1, scans=int(ok), predictions=37*int(ok))
    check(rev == 3 and active == 0 and answers["current"] == (20 if mode == "early" else 16),
          "rollback completion and scheduled reads")
    for t, (slot, ready, reply) in zip((121, 124, 125, 130, 136, 140), data["held"], strict=True):
        which, first_rev, start_floor = views[t]
        seq, first = status(table, slot, t)
        next_seq, later = status(table, slot, t+1)
        check(slot == which and first == "current" and
              ready == dict(ready=t, sequence=seq, usage=FULL, revision=first_rev),
              "held live observation")
        count("held-start", req(slot, t, dict(parent=owners[0], chosen=owners[slot],
                                            floor=start_floor)), 1)
        count("held-end", dict(now=t+1, sequence=next_seq), 1)
        if seq != next_seq:
            later = "new-sequence"
        elif later == "lifetime":
            later = "observed-expiry"
        same = start_floor == views[t+1][2]
        check(reply == dict(status="current", usage=FULL, cache=CACHE, revision=views[t+1][1],
                            value=[later, same, next_seq]), "held recheck and independent choice")
        totals.update(attempts=1, scans=1, held=1, old_choice=int(not same))
        totals.update(["held_"+later])
    check(counts == data["inputs"], "serialized local command accounting")
    boot = sum(len(compact(dict(owner=owner)))+1 for owner in owners)
    setup = sum(stage["input"]+sum(server["input"] for server in stage["sources"])
                for stage in data["fetched"])
    controls = sum(value[1] for value in counts.values())
    totals.update(local_bootstrap=boot, local_setup=setup, local_access=controls,
                  local_stdin=boot+setup+controls, documents=data["documents"])
    return trace, answers


def verify(folder, window, work, cache):
    items, pins, predictions = build(window)
    meta = json.loads((folder/"metadata.json").read_bytes())
    check(meta["snapshot"] == old.SNAP and meta["source"] == old.source_id() and
          meta["scripts"] == {s: sha(HERE/s) for s in ("authority.rs", "experiment.py")} and
          meta["support"] == {k: h(v).hex() for k, v in {**code(), "pins.json": compact(pins)}.items()},
          "public sources")
    check(meta["nice"] == 10 and meta["jobs"] == 1 and meta["rustc"].startswith("rustc 1.95.0 ")
          and set(meta["linked"]) == set(old.LIBS) and
          all(len(bytes.fromhex(s)) == 32 for s in [meta["binary"], *meta["linked"].values()]),
          "toolchain")
    if work:
        check(sha(work/"authority") == meta["binary"] and sha(work/"authority.rs") ==
              meta["scripts"]["authority.rs"] and all(sha(work/p) == s for p, s in meta["support"].items())
              and meta["linked"] == {k: sha(v) for k, v in old.libraries((cache or work).resolve()).items()},
              "local artifacts")
    seen, totals, pairs = set(), Counter(), {}
    modes = {"early": Counter(), "late": Counter()}
    order = [(1, "early"), (1, "late"), (2, "late"), (2, "early"), (3, "early"), (3, "late")]
    check(sorted(meta["records"]) == [f"cycle-{i}.json" for i in range(6)], "six cycles")
    for j, (arm, mode) in enumerate(order):
        filename = f"cycle-{j}.json"
        check(sha(folder/filename) == meta["records"][filename], "record digest")
        record = json.loads((folder/filename).read_bytes())
        trace, answers = verify_case(record, arm, mode, items, pins, predictions, seen, totals)
        check(pairs.setdefault(arm, trace) == trace, "same three TAS1 snapshots across schedules")
        modes[mode].update(answers)
    check(len(seen) == 48 and len({entry[-1] for entry in pairs.values()}) == 3, "distinct grants and branches")
    check(totals["attempts"] == 216 and totals["scans"] == 174, "fresh authorizations")
    totals.update(reserved_bytes=totals["scans"]*FULL[1], reserved_chunks=totals["scans"]*FULL[2])
    return dict(status="PASS", pairs=len(pairs), local_snapshots_equal=True, totals=totals,
                service=modes, conditional_schedule_model=bounds())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--window", type=Path, default=WINDOW)
    p.add_argument("--work", type=Path)
    p.add_argument("--cached", type=Path)
    a = p.parse_args()
    print(compact(verify(a.records, a.window, a.work, a.cached)).decode())
